"""Finalization job - checks pool stocks and generates buy signals"""

import pandas as pd
import os
import logging
from typing import List, Optional
from datetime import datetime
import pytz
import time

from .data_fetcher import fetch_stock_data_by_days, get_current_price
from .heiken_ashi import calculate_heiken_ashi
import yfinance as yf

# Get logger (will use root logger configured in script)
logger = logging.getLogger()


def get_today_heiken_ashi(symbol: str, candle1_date: Optional[datetime] = None, prefer_alpha_vantage: bool = False) -> Optional[dict]:
    """
    Get today's current Heiken Ashi data for a stock using live price.
    
    Args:
        symbol: Stock symbol
        candle1_date: Optional datetime for Candle 1 (trend detection date).
                     If provided, only closes after this date (and before today) are included in previous_closes.
    
    Returns:
        Dictionary with today's and yesterday's HA data:
        {
            'today_open': float,  # Today's HA open
            'today_close': float,  # Current HA close (calculated from current price)
            'today_high': float,   # Today's HA high (so far)
            'today_low': float,    # Today's HA low (so far)
            'yesterday_close': float or None,  # Yesterday's HA close
            'previous_closes': list  # List of previous days' closes after candle1_date (excluding today)
        }
        or None if not available
    """
    try:
        # Fetch enough days so we have all trading days from candle1_date to today
        # (needed to detect "breakout happened before today" - TIINDIA-style false positives)
        if candle1_date is not None:
            today_date = datetime.now().date()
            c1_date = candle1_date.date() if hasattr(candle1_date, 'date') else pd.to_datetime(candle1_date).date()
            days_since_c1 = (today_date - c1_date).days
            fetch_days = max(10, days_since_c1 + 10)  # buffer for weekends/holidays
        else:
            fetch_days = 10
        df = fetch_stock_data_by_days(symbol, days=fetch_days, prefer_alpha_vantage=prefer_alpha_vantage)
        
        if df is None or df.empty:
            return None
        
        # Calculate Heiken Ashi for historical data
        ha_df = calculate_heiken_ashi(df)
        
        if ha_df is None or ha_df.empty:
            return None
        
        # Get yesterday's HA close (needed to calculate today's HA open)
        # Use second-to-last row if available (in case last row is today)
        yesterday_ha_close = None
        if len(ha_df) >= 2:
            yesterday_ha_close = float(ha_df.iloc[-2]['Close'])
        elif len(ha_df) >= 1:
            yesterday_ha_close = float(ha_df.iloc[-1]['Close'])
        
        # Get yesterday's HA open (needed to calculate today's HA open)
        # Use second-to-last row if available (in case last row is today)
        yesterday_ha_open = None
        if len(ha_df) >= 2:
            yesterday_ha_open = float(ha_df.iloc[-2]['Open'])
        elif len(ha_df) >= 1:
            yesterday_ha_open = float(ha_df.iloc[-1]['Open'])
        
        # Get previous days' closes (excluding today)
        # Only include closes after candle1_date (if provided) and before today
        previous_closes = []
        today_date = datetime.now().date()
        
        for i in range(len(ha_df)):
            row_date = ha_df.index[i]
            if isinstance(row_date, datetime):
                row_date = row_date.date()
            elif hasattr(row_date, 'date'):
                row_date = row_date.date()
            else:
                try:
                    row_date = pd.to_datetime(row_date).date()
                except Exception:
                    continue
            
            # Skip if this is today (so we don't double-count with live today_close)
            if row_date >= today_date:
                continue
            
            # If candle1_date is provided, only include dates after candle1_date
            if candle1_date is not None:
                candle1_date_only = candle1_date
                if isinstance(candle1_date, datetime):
                    candle1_date_only = candle1_date.date()
                elif hasattr(candle1_date, 'date'):
                    candle1_date_only = candle1_date.date()
                else:
                    try:
                        candle1_date_only = pd.to_datetime(candle1_date).date()
                    except Exception:
                        candle1_date_only = None
                
                if candle1_date_only is not None and row_date <= candle1_date_only:
                    continue  # Skip dates on or before candle1_date
            
            previous_closes.append(float(ha_df.iloc[i]['Close']))
        
        # Fetch today's intraday data to get today's Open, High, Low
        try:
            ticker = yf.Ticker(symbol)
            # Fetch today's intraday data (1 minute interval, last 1 day)
            today_df = ticker.history(period="1d", interval="1m")
            
            if today_df is None or today_df.empty:
                # Fallback: use daily data if intraday not available
                today_df = ticker.history(period="1d", interval="1d")
                if today_df is None or today_df.empty:
                    return None
            
            # Get today's regular OHLC (from intraday data)
            today_open = float(today_df['Open'].iloc[0]) if len(today_df) > 0 else None
            today_high = float(today_df['High'].max()) if len(today_df) > 0 else None
            today_low = float(today_df['Low'].min()) if len(today_df) > 0 else None
            
            if today_open is None or today_high is None or today_low is None:
                return None
            
            # Get current price (live price)
            current_price = get_current_price(symbol)
            if current_price is None:
                # Fallback: use latest close from intraday data
                if len(today_df) > 0:
                    current_price = float(today_df['Close'].iloc[-1])
                else:
                    return None
            
            # Calculate today's HA Open
            if yesterday_ha_open is not None and yesterday_ha_close is not None:
                today_ha_open = (yesterday_ha_open + yesterday_ha_close) / 2.0
            else:
                # Fallback: use regular open and current price
                today_ha_open = (today_open + current_price) / 2.0
            
            # Calculate current HA Close using current price
            today_ha_close = (today_ha_open + today_high + today_low + current_price) / 4.0
            
            # Calculate HA High and HA Low
            today_ha_high = max(today_high, today_ha_open, today_ha_close)
            today_ha_low = min(today_low, today_ha_open, today_ha_close)
            
            return {
                'today_open': today_ha_open,
                'today_close': today_ha_close,
                'today_high': today_ha_high,
                'today_low': today_ha_low,
                'yesterday_close': yesterday_ha_close,
                'previous_closes': previous_closes
            }
        
        except Exception as e:
            # Fallback: if intraday fetch fails, use daily data
            logger.warning(f"Could not fetch intraday data for {symbol}, using daily data: {e}")
            today_candle = ha_df.iloc[-1]
            return {
                'today_open': float(today_candle['Open']),
                'today_close': float(today_candle['Close']),
                'today_high': float(today_candle['High']),
                'today_low': float(today_candle['Low']),
                'yesterday_close': yesterday_ha_close,
                'previous_closes': previous_closes
            }
    
    except Exception as e:
        logger.error(f"Error getting today's HA for {symbol}: {e}")
        return None


def finalize_stocks(
    pool_file: str = "data/pool.csv",
    output_file: str = "data/final_stocks.csv",
    prefer_alpha_vantage: bool = False
) -> pd.DataFrame:
    """
    Finalize stocks from pool that meet buy signal criteria.
    
    Criteria:
    1. Today's Heiken Ashi open < Candle 3's high (breakout hasn't happened at open)
    2. Current Heiken Ashi close > Candle 3's high (breakout happened today)
    
    Args:
        pool_file: Path to pool CSV file
        output_file: Path to output CSV file
        prefer_alpha_vantage: If True, prefer Alpha Vantage over yfinance for data fetching
    
    Returns:
        DataFrame with final stocks ready for investment
    """
    logger.info(f"Starting finalization job at {datetime.now()}")
    
    # Read pool file
    if not os.path.exists(pool_file):
        logger.warning(f"Pool file not found: {pool_file}")
        logger.warning("Please run pool creation job first.")
        # Create empty CSV
        empty_df = pd.DataFrame(columns=[
            'symbol', 'candle3_high', 'ha_open', 'ha_close', 'signal_date'
        ])
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        empty_df.to_csv(output_file, index=False)
        return empty_df
    
    pool_df = pd.read_csv(pool_file)
    
    if pool_df.empty:
        logger.info("Pool is empty. No stocks to finalize.")
        # Create empty CSV
        empty_df = pd.DataFrame(columns=[
            'symbol', 'candle3_high', 'ha_open', 'ha_close', 'signal_date'
        ])
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        empty_df.to_csv(output_file, index=False)
        return empty_df
    
    logger.info(f"Checking {len(pool_df)} stocks from pool...")
    
    final_stocks = []
    REQUEST_DELAY = 2.0  # Delay between requests in seconds to avoid rate limiting (increased for yfinance)
    
    for idx, row in pool_df.iterrows():
        symbol = row['symbol']
        candle3_high = float(row['candle3_high'])
        
        # Parse candle1_date from pool
        candle1_date = None
        if 'candle1_date' in row and pd.notna(row['candle1_date']):
            try:
                candle1_date = pd.to_datetime(row['candle1_date'])
            except:
                candle1_date = None
        
        logger.info(f"Checking {symbol}...")
        
        # Add delay between requests to avoid rate limiting (except for first request)
        if idx > 0:
            time.sleep(REQUEST_DELAY)
        
        try:
            # Get today's Heiken Ashi data (pass candle1_date to filter previous_closes)
            today_ha = get_today_heiken_ashi(symbol, candle1_date=candle1_date, prefer_alpha_vantage=prefer_alpha_vantage)
            
            if today_ha is None:
                logger.warning("Failed to get today's Heiken Ashi data")
                continue
            
            ha_open = today_ha['today_open']
            ha_close = today_ha['today_close']
            previous_closes = today_ha.get('previous_closes', [])
            
            logger.info(f"HA Open: {ha_open:.2f}, HA Close (current): {ha_close:.2f}, Candle 3 High: {candle3_high:.2f}")
            
            # Check criteria:
            # 1. Today's open < Candle 3 high (breakout hasn't happened at open)
            # 2. Current close > Candle 3 high (breakout happened)
            # 3. No previous day's CLOSE crossed above Candle 3 high (breakout didn't happen earlier)
            breakout_today = False
            
            # Check if any previous day's close crossed above Candle 3 high
            previous_breakout = False
            if previous_closes:
                for prev_close in previous_closes:
                    if prev_close > candle3_high:
                        previous_breakout = True
                        break
            
            if previous_breakout:
                logger.info("✗ Breakout happened earlier (previous day's close >= Candle 3 high)")
            elif ha_open < candle3_high and ha_close > candle3_high:
                # All criteria met: no previous breakout, today's open below, today's close above
                breakout_today = True
            
            if breakout_today:
                logger.info("✓ BUY SIGNAL (breakout today)")
                final_stocks.append({
                    'symbol': symbol,
                    'candle3_high': candle3_high,
                    'ha_open': ha_open,
                    'ha_close': ha_close,
                    'signal_date': datetime.now()
                })
            elif ha_close <= candle3_high:
                logger.info("✗ No breakout (HA close <= Candle 3 high)")
            elif ha_open >= candle3_high:
                logger.info("✗ Breakout already happened (HA open >= Candle 3 high)")
            else:
                logger.info("✗ No signal")
        
        except Exception as e:
            logger.error(f"Error: {e}")
            import traceback
            logger.error(traceback.format_exc())
            continue
    
    # Create DataFrame
    if final_stocks:
        final_df = pd.DataFrame(final_stocks)
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        # Save to CSV
        final_df.to_csv(output_file, index=False)
        logger.info(f"\nFinalization completed. Found {len(final_df)} stocks with buy signals.")
        logger.info(f"Results saved to {output_file}")
        
        return final_df
    else:
        logger.info("\nFinalization completed. No stocks with buy signals found.")
        # Create empty CSV with headers
        empty_df = pd.DataFrame(columns=[
            'symbol', 'candle3_high', 'ha_open', 'ha_close', 'signal_date'
        ])
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        empty_df.to_csv(output_file, index=False)
        return empty_df


if __name__ == "__main__":
    # For testing
    finalize_stocks()

