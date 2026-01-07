"""Finalization job - checks pool stocks and generates buy signals"""

import pandas as pd
import os
from typing import List, Optional
from datetime import datetime
import pytz

from .data_fetcher import fetch_stock_data_by_days, get_current_price
from .heiken_ashi import calculate_heiken_ashi
import yfinance as yf


def get_today_heiken_ashi(symbol: str) -> Optional[dict]:
    """
    Get today's current Heiken Ashi data for a stock using live price.
    
    Args:
        symbol: Stock symbol
    
    Returns:
        Dictionary with today's and yesterday's HA data:
        {
            'today_open': float,  # Today's HA open
            'today_close': float,  # Current HA close (calculated from current price)
            'today_high': float,   # Today's HA high (so far)
            'today_low': float,    # Today's HA low (so far)
            'yesterday_close': float or None,  # None if not available
            'previous_closes': list  # List of previous days' closes (excluding today)
        }
        or None if not available
    """
    try:
        # Fetch recent data (last 10 days to check for previous breakouts)
        df = fetch_stock_data_by_days(symbol, days=10)
        
        if df is None or df.empty:
            return None
        
        # Calculate Heiken Ashi for historical data
        ha_df = calculate_heiken_ashi(df)
        
        if ha_df is None or ha_df.empty:
            return None
        
        # Get yesterday's HA close (needed to calculate today's HA open)
        yesterday_ha_close = None
        if len(ha_df) >= 1:
            yesterday_ha_close = float(ha_df.iloc[-1]['Close'])
        
        # Get yesterday's HA open (needed to calculate today's HA open)
        yesterday_ha_open = None
        if len(ha_df) >= 1:
            yesterday_ha_open = float(ha_df.iloc[-1]['Open'])
        
        # Get previous days' closes (excluding today)
        previous_closes = []
        for i in range(len(ha_df)):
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
            print(f"Warning: Could not fetch intraday data for {symbol}, using daily data: {e}")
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
        print(f"Error getting today's HA for {symbol}: {e}")
        return None


def finalize_stocks(
    pool_file: str = "data/pool.csv",
    output_file: str = "data/final_stocks.csv"
) -> pd.DataFrame:
    """
    Finalize stocks from pool that meet buy signal criteria.
    
    Criteria:
    1. Today's Heiken Ashi open < Candle 3's high (breakout hasn't happened at open)
    2. Current Heiken Ashi close > Candle 3's high (breakout happened today)
    
    Args:
        pool_file: Path to pool CSV file
        output_file: Path to output CSV file
    
    Returns:
        DataFrame with final stocks ready for investment
    """
    print(f"Starting finalization job at {datetime.now()}")
    
    # Read pool file
    if not os.path.exists(pool_file):
        print(f"Pool file not found: {pool_file}")
        print("Please run pool creation job first.")
        # Create empty CSV
        empty_df = pd.DataFrame(columns=[
            'symbol', 'candle3_high', 'ha_open', 'ha_close', 'signal_date'
        ])
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        empty_df.to_csv(output_file, index=False)
        return empty_df
    
    pool_df = pd.read_csv(pool_file)
    
    if pool_df.empty:
        print("Pool is empty. No stocks to finalize.")
        # Create empty CSV
        empty_df = pd.DataFrame(columns=[
            'symbol', 'candle3_high', 'ha_open', 'ha_close', 'signal_date'
        ])
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        empty_df.to_csv(output_file, index=False)
        return empty_df
    
    print(f"Checking {len(pool_df)} stocks from pool...")
    
    final_stocks = []
    
    for idx, row in pool_df.iterrows():
        symbol = row['symbol']
        candle3_high = float(row['candle3_high'])
        
        print(f"Checking {symbol}...", end=" ")
        
        try:
            # Get today's Heiken Ashi data
            today_ha = get_today_heiken_ashi(symbol)
            
            if today_ha is None:
                print("Failed to get today's Heiken Ashi data")
                continue
            
            ha_open = today_ha['today_open']
            ha_close = today_ha['today_close']
            previous_closes = today_ha.get('previous_closes', [])
            
            print(f"HA Open: {ha_open:.2f}, HA Close (current): {ha_close:.2f}, Candle 3 High: {candle3_high:.2f}", end=" ")
            
            # Check criteria:
            # 1. Today's open < Candle 3 high (breakout hasn't happened at open)
            # 2. Current close > Candle 3 high (breakout happened)
            # 3. No previous day's CLOSE crossed above Candle 3 high (breakout didn't happen earlier)
            #    Note: This includes yesterday's close, so checking yesterday separately is redundant
            breakout_today = False
            
            # Check if any previous day's close crossed above Candle 3 high
            # This includes yesterday's close, so if this passes, we know yesterday was below
            previous_breakout = False
            if previous_closes:
                for prev_close in previous_closes:
                    if prev_close > candle3_high:
                        previous_breakout = True
                        break
            
            if previous_breakout:
                print("✗ Breakout happened earlier (previous day's close >= Candle 3 high)")
            elif ha_open < candle3_high and ha_close > candle3_high:
                # All criteria met: no previous breakout, today's open below, today's close above
                breakout_today = True
            
            if breakout_today:
                print("✓ BUY SIGNAL (breakout today)")
                final_stocks.append({
                    'symbol': symbol,
                    'candle3_high': candle3_high,
                    'ha_open': ha_open,
                    'ha_close': ha_close,
                    'signal_date': datetime.now()
                })
            elif ha_close <= candle3_high:
                print("✗ No breakout (HA close <= Candle 3 high)")
            elif ha_open >= candle3_high:
                print("✗ Breakout already happened (HA open >= Candle 3 high)")
            else:
                print("✗ No signal")
        
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
            continue
    
    # Create DataFrame
    if final_stocks:
        final_df = pd.DataFrame(final_stocks)
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        # Save to CSV
        final_df.to_csv(output_file, index=False)
        print(f"\nFinalization completed. Found {len(final_df)} stocks with buy signals.")
        print(f"Results saved to {output_file}")
        
        return final_df
    else:
        print("\nFinalization completed. No stocks with buy signals found.")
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

