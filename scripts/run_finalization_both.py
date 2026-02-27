#!/usr/bin/env python3
"""
Run finalization job with both midcap enabled and disabled.
Creates two output files: final_stocks.csv (all stocks) and final_stocks_midcap.csv (midcap only)
"""

import sys
import os
import argparse
from datetime import datetime
import pytz

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.pool_creation_job import create_pool
from src.finalization_job import finalize_stocks
from config import stocks


def is_trading_day() -> bool:
    """Check if today is a trading day (weekday, not a holiday)."""
    ist = pytz.timezone('Asia/Kolkata')
    now_ist = datetime.now(ist)
    is_weekday = now_ist.weekday() < 5
    return is_weekday


def main():
    """Main entry point."""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Finalization Job (Both Configs) - Runs with midcap enabled and disabled',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/run_finalization_both.py          # Use yfinance (default)
  python scripts/run_finalization_both.py yf     # Use yfinance
  python scripts/run_finalization_both.py av     # Use Alpha Vantage
        """
    )
    parser.add_argument(
        'source',
        nargs='?',
        default='yf',
        choices=['yf', 'yfinance', 'av', 'alphavantage', 'alpha'],
        help='Data source: yf/yfinance (default) or av/alphavantage/alpha'
    )
    
    args = parser.parse_args()
    
    # Determine preference based on argument
    prefer_alpha_vantage = args.source.lower() in ['av', 'alphavantage', 'alpha']
    source_name = 'Alpha Vantage' if prefer_alpha_vantage else 'yfinance'
    
    ist = pytz.timezone('Asia/Kolkata')
    now_ist = datetime.now(ist)
    
    print(f"Finalization Job (Both Configs) - Started at {now_ist.strftime('%Y-%m-%d %H:%M:%S IST')}")
    print(f"Data source: {source_name}")
    
    # Validate it's a trading day
    if not is_trading_day():
        print(f"Today is not a trading day. Skipping finalization.")
        sys.exit(0)
    
    try:
        # ===== MIDCAP ENABLED =====
        print("\n" + "="*60)
        print("STEP 1: Creating pool with MIDCAP filter ENABLED")
        print("="*60)
        stocks.FILTER_BY_MARKET_CAP = True
        create_pool(output_file="data/pool_midcap.csv", prefer_alpha_vantage=prefer_alpha_vantage)
        
        print("\n" + "="*60)
        print("STEP 2: Running finalization on MIDCAP pool")
        print("="*60)
        finalize_stocks(
            pool_file="data/pool_midcap.csv",
            output_file="data/final_stocks_midcap.csv",
            prefer_alpha_vantage=prefer_alpha_vantage
        )
        
        # ===== MIDCAP DISABLED =====
        print("\n" + "="*60)
        print("STEP 3: Creating pool with MIDCAP filter DISABLED")
        print("="*60)
        stocks.FILTER_BY_MARKET_CAP = False
        create_pool(output_file="data/pool.csv", prefer_alpha_vantage=prefer_alpha_vantage)
        
        print("\n" + "="*60)
        print("STEP 4: Running finalization on ALL stocks pool")
        print("="*60)
        finalize_stocks(
            pool_file="data/pool.csv",
            output_file="data/final_stocks.csv",
            prefer_alpha_vantage=prefer_alpha_vantage
        )
        
        print("\n" + "="*60)
        print("COMPLETED: Both finalization jobs finished")
        print("="*60)
        print(f"Results:")
        print(f"  - Midcap stocks: data/final_stocks_midcap.csv")
        print(f"  - All stocks: data/final_stocks.csv")
        
        print(f"\nFinalization Job (Both Configs) - Completed at {datetime.now(ist).strftime('%Y-%m-%d %H:%M:%S IST')}")
        sys.exit(0)
    
    except Exception as e:
        print(f"Error in finalization job: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

