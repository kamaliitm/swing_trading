"""Pool creation job - scans stocks and identifies trends"""

import pandas as pd
import os
import logging
from typing import List
from datetime import datetime
import time

from .data_fetcher import fetch_stock_data_by_days, get_market_cap_crores
from .heiken_ashi import calculate_heiken_ashi
from .trend_detector import find_trends_in_stock
from config.stocks import (
    NIFTY_500_STOCKS, LOOKBACK_DAYS,
    FILTER_BY_MARKET_CAP, MARKET_CAP_MIN_CRORES, MARKET_CAP_MAX_CRORES
)

# Get logger (will use root logger configured in script)
logger = logging.getLogger()


def check_reversal_already_crossed(
    ha_df: pd.DataFrame,
    candle1_date: datetime,
    candle3_high: float
) -> bool:
    """
    Check if reversal signal has already been crossed.
    
    Args:
        ha_df: Heiken Ashi DataFrame
        candle1_date: Date of Candle 1 (newest candle in trend)
        candle3_high: High value of Candle 3 (oldest candle in trend)
    
    Returns:
        True if reversal already crossed, False otherwise
    """
    # Find the index of Candle 1 in the dataframe
    candle1_idx = None
    for idx in ha_df.index:
        idx_date = idx.date() if isinstance(idx, datetime) else pd.Timestamp(idx).date()
        candle1_date_obj = candle1_date.date() if isinstance(candle1_date, datetime) else pd.Timestamp(candle1_date).date()
        if idx_date == candle1_date_obj:
            candle1_idx = ha_df.index.get_loc(idx)
            break
    
    # Check if reversal already happened after Candle 1
    if candle1_idx is not None and candle1_idx < len(ha_df) - 1:
        # Check all days after Candle 1
        for idx in range(candle1_idx + 1, len(ha_df)):
            day_ha_close = ha_df.iloc[idx]['Close']
            if day_ha_close > candle3_high:
                return True
    
    return False


def create_pool(output_file: str = "data/pool.csv", prefer_alpha_vantage: bool = False) -> pd.DataFrame:
    """
    Create pool of stocks that satisfy the trend criteria.
    
    Only includes stocks where:
    1. A 3-candle downward trend pattern is detected (all RED candles)
    2. The reversal signal has NOT been crossed yet (no day after Candle 1 
       where HA close > Candle 3 high)
    3. (Optional) Market cap is within specified range if FILTER_BY_MARKET_CAP is enabled
    
    This ensures we only track stocks with active trends that haven't 
    already reversed.
    
    Args:
        output_file: Path to output CSV file
    
    Returns:
        DataFrame with stocks that have detected trends (not yet breached)
    """
    logger.info(f"Starting pool creation job at {datetime.now()}")
    
    # Filter stocks by market cap if enabled
    stocks_to_scan = NIFTY_500_STOCKS
    if FILTER_BY_MARKET_CAP:
        logger.info(f"Market cap filtering enabled: {MARKET_CAP_MIN_CRORES} - {MARKET_CAP_MAX_CRORES} crores INR")
        logger.info("Filtering stocks by market cap...")
        filtered_stocks = []
        for symbol in NIFTY_500_STOCKS:
            market_cap = get_market_cap_crores(symbol)
            if market_cap is not None:
                if MARKET_CAP_MIN_CRORES <= market_cap <= MARKET_CAP_MAX_CRORES:
                    filtered_stocks.append(symbol)
        stocks_to_scan = filtered_stocks
        logger.info(f"Found {len(stocks_to_scan)} stocks within market cap range (out of {len(NIFTY_500_STOCKS)} total)")
    else:
        logger.info(f"Market cap filtering disabled - scanning all {len(NIFTY_500_STOCKS)} stocks")
    
    logger.info(f"Scanning {len(stocks_to_scan)} stocks...")
    
    pool_results = []
    REQUEST_DELAY = 2.0  # Delay between requests in seconds to avoid rate limiting (increased for yfinance)
    
    for i, symbol in enumerate(stocks_to_scan, 1):
        logger.info(f"[{i}/{len(stocks_to_scan)}] Processing {symbol}...")
        
        # Add delay between requests to avoid rate limiting (except for first request)
        if i > 1:
            time.sleep(REQUEST_DELAY)
        
        try:
            # Fetch stock data
            df = fetch_stock_data_by_days(symbol, days=LOOKBACK_DAYS, prefer_alpha_vantage=prefer_alpha_vantage)
            
            if df is None or df.empty:
                logger.info("No data")
                continue
            
            # Calculate Heiken Ashi candles
            ha_df = calculate_heiken_ashi(df)
            
            if ha_df is None or ha_df.empty:
                logger.info("Failed to calculate Heiken Ashi")
                continue
            
            # Detect trend
            trend = find_trends_in_stock(symbol, ha_df)
            
            if trend:
                # Check if reversal signal has already been crossed
                # We only want stocks where the trend exists but hasn't been breached yet
                candle1_date = trend['candle1_date']
                candle3_high = trend['candle3_high']
                
                reversal_already_crossed = check_reversal_already_crossed(
                    ha_df, candle1_date, candle3_high
                )
                
                if reversal_already_crossed:
                    logger.info(f"Trend found but reversal already crossed (Candle 3 high: {candle3_high:.2f})")
                else:
                    logger.info(f"Trend found! Candle 3 high: {candle3_high:.2f}")
                    pool_results.append({
                        'symbol': symbol,
                        'candle1_date': trend['candle1_date'],
                        'candle2_date': trend['candle2_date'],
                        'candle3_date': trend['candle3_date'],
                        'candle3_high': trend['candle3_high'],
                        'detection_date': trend['detection_date']
                    })
            else:
                logger.info("No trend")
        
        except Exception as e:
            logger.error(f"Error: {e}")
            continue
    
    # Create DataFrame
    if pool_results:
        pool_df = pd.DataFrame(pool_results)
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        # Save to CSV
        pool_df.to_csv(output_file, index=False)
        logger.info(f"\nPool creation completed. Found {len(pool_df)} stocks with trends.")
        logger.info(f"Results saved to {output_file}")
        
        return pool_df
    else:
        logger.info("\nPool creation completed. No stocks with trends found.")
        # Create empty CSV with headers
        empty_df = pd.DataFrame(columns=[
            'symbol', 'candle1_date', 'candle2_date', 'candle3_date',
            'candle3_high', 'detection_date'
        ])
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        empty_df.to_csv(output_file, index=False)
        return empty_df


if __name__ == "__main__":
    # For testing
    create_pool()

