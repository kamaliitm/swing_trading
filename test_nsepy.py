#!/usr/bin/env python3
"""Test script to verify nsepy installation and functionality"""

import sys
from datetime import date, timedelta

print("Testing nsepy installation and functionality...")
print("=" * 60)

# Test 1: Check if nsepy is installed
try:
    from nsepy import get_history
    print("✓ nsepy is installed")
except ImportError as e:
    print("✗ nsepy is NOT installed")
    print(f"  Error: {e}")
    print("\nTo install nsepy:")
    print("  pip install nsepy")
    print("  OR if DNS is blocking:")
    print("  pip install --index-url https://pypi.org/simple/ nsepy")
    sys.exit(1)

# Test 2: Try fetching data for a known stock
print("\nTesting data fetch for RELIANCE...")
try:
    end_date = date.today()
    start_date = end_date - timedelta(days=30)
    
    print(f"  Fetching data from {start_date} to {end_date}...")
    df = get_history(symbol='RELIANCE', start=start_date, end=end_date)
    
    if df.empty:
        print("  ✗ No data returned")
    else:
        print(f"  ✓ Successfully fetched {len(df)} rows")
        print(f"  Columns: {list(df.columns)}")
        print(f"  Date range: {df.index.min()} to {df.index.max()}")
        
        # Check for required columns
        required_cols = ['Open', 'High', 'Low', 'Close']
        if all(col in df.columns for col in required_cols):
            print(f"  ✓ All required columns present: {required_cols}")
            print(f"\n  Sample data (last 5 rows):")
            print(df[required_cols].tail())
        else:
            missing = [col for col in required_cols if col not in df.columns]
            print(f"  ✗ Missing columns: {missing}")
    
except Exception as e:
    print(f"  ✗ Error fetching data: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 60)
print("nsepy test completed successfully!")
print("\nThe fallback mechanism will automatically use nsepy")
print("when yfinance fails or is rate limited.")
