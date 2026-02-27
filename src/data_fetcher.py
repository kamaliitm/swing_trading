"""Stock data fetching module with multi-source support (yfinance, alpha_vantage, nsepy)"""

import yfinance as yf
import pandas as pd
from typing import Optional
from datetime import datetime, timedelta, date
import time
import logging
import requests
import subprocess
import json
import os

logger = logging.getLogger(__name__)

# Alpha Vantage API configuration
ALPHA_VANTAGE_API_KEY = "TGMBZEION8ROLKY5"
ALPHA_VANTAGE_BASE_URL = "https://www.alphavantage.co/query"
ALPHA_VANTAGE_RATE_LIMIT = 5  # 5 calls per minute for free tier
ALPHA_VANTAGE_DAILY_LIMIT = 500  # 500 calls per day for free tier
ALPHA_VANTAGE_MIN_DELAY = 12.0  # Minimum delay between calls (60s / 5 calls = 12s)

# Rate limiting tracking for Alpha Vantage
_alpha_vantage_last_call_time = 0.0
_alpha_vantage_call_count_today = 0
_alpha_vantage_last_reset_date = date.today()

# Try to import alpha_vantage library (optional)
try:
    from alpha_vantage.timeseries import TimeSeries
    ALPHA_VANTAGE_LIB_AVAILABLE = True
except ImportError:
    ALPHA_VANTAGE_LIB_AVAILABLE = False
    logger.info("alpha_vantage library not available. Will use direct API calls.")

# Try to import nsepy (optional fallback)
try:
    import nsepy.history as nsepy_history
    import inspect
    
    # Patch for Python 3.13 compatibility
    # nsepy tries to delete from FrameLocalsProxy which is not allowed in Python 3.13
    original_get_history = nsepy_history.get_history
    
    def patched_get_history(*args, **kwargs):
        """Patched get_history that works with Python 3.13."""
        # Create a copy of kwargs to avoid FrameLocalsProxy deletion issue
        frame = inspect.currentframe()
        if frame:
            args_list, _, _, values = inspect.getargvalues(frame)
            # Convert to regular dict to avoid FrameLocalsProxy issues
            kwargs_clean = {k: v for k, v in values.items() if k not in ['frame', 'args_list']}
            # Merge with explicit kwargs
            kwargs_clean.update(kwargs)
            kwargs = kwargs_clean
        
        # Remove 'frame' if present
        kwargs.pop('frame', None)
        
        # Call original function
        return original_get_history(*args, **kwargs)
    
    # Apply patch
    nsepy_history.get_history = patched_get_history
    from nsepy import get_history
    NSEPY_AVAILABLE = True
except ImportError:
    NSEPY_AVAILABLE = False
    logger.warning("nsepy not available. Install with: pip install nsepy")
except Exception as e:
    NSEPY_AVAILABLE = False
    logger.warning(f"nsepy available but patch failed: {e}. Will use yfinance only.")


def _convert_symbol_for_nse(symbol: str) -> str:
    """
    Convert yfinance symbol format to NSE format.
    
    Args:
        symbol: Symbol in yfinance format (e.g., "RELIANCE.NS")
    
    Returns:
        Symbol in NSE format (e.g., "RELIANCE")
    """
    if symbol.endswith('.NS'):
        return symbol[:-3]  # Remove .NS suffix
    return symbol


def _is_nse_symbol(symbol: str) -> bool:
    """Check if symbol is an NSE symbol."""
    return symbol.endswith('.NS') or not '.' in symbol


def _convert_symbol_for_alpha_vantage(symbol: str) -> str:
    """
    Convert yfinance symbol format to Alpha Vantage format.
    
    For NSE stocks, Alpha Vantage uses just the symbol without suffix.
    Some NSE stocks may not be available in Alpha Vantage.
    
    Args:
        symbol: Symbol in yfinance format (e.g., "RELIANCE.NS")
    
    Returns:
        Symbol in Alpha Vantage format (e.g., "RELIANCE")
    """
    if symbol.endswith('.NS'):
        return symbol[:-3]  # Remove .NS suffix
    elif symbol.endswith('.BO'):  # BSE
        return symbol[:-3]  # Remove .BO suffix
    return symbol


def _fetch_with_alpha_vantage(symbol: str, start_date: date, end_date: date) -> Optional[pd.DataFrame]:
    """
    Fetch stock data using Alpha Vantage API with rate limiting.
    
    Args:
        symbol: Stock symbol (e.g., "RELIANCE.NS")
        start_date: Start date
        end_date: End date
    
    Returns:
        DataFrame with OHLC data, or None if fetch fails
    """
    global _alpha_vantage_last_call_time, _alpha_vantage_call_count_today, _alpha_vantage_last_reset_date
    
    # Reset daily counter if it's a new day
    today = date.today()
    if today != _alpha_vantage_last_reset_date:
        _alpha_vantage_call_count_today = 0
        _alpha_vantage_last_reset_date = today
    
    # Check daily limit
    if _alpha_vantage_call_count_today >= ALPHA_VANTAGE_DAILY_LIMIT:
        logger.warning(f"Alpha Vantage daily limit ({ALPHA_VANTAGE_DAILY_LIMIT}) reached. Skipping.")
        return None
    
    # Rate limiting: ensure minimum delay between calls
    current_time = time.time()
    time_since_last_call = current_time - _alpha_vantage_last_call_time
    if time_since_last_call < ALPHA_VANTAGE_MIN_DELAY:
        wait_time = ALPHA_VANTAGE_MIN_DELAY - time_since_last_call
        logger.debug(f"Alpha Vantage rate limit: waiting {wait_time:.1f}s...")
        time.sleep(wait_time)
    
    try:
        av_symbol = _convert_symbol_for_alpha_vantage(symbol)
        
        # Alpha Vantage API call for daily data
        params = {
            'function': 'TIME_SERIES_DAILY',
            'symbol': av_symbol,
            'apikey': ALPHA_VANTAGE_API_KEY,
            'outputsize': 'full',  # Get full history, we'll filter by date
            'datatype': 'json'
        }
        
        logger.debug(f"Fetching from Alpha Vantage: {av_symbol}")
        _alpha_vantage_last_call_time = time.time()
        _alpha_vantage_call_count_today += 1
        
        # Try requests first, fallback to curl if DNS fails
        try:
            # Force IPv4 by using socket.AF_INET
            import socket as py_socket
            original_getaddrinfo = py_socket.getaddrinfo
            
            def getaddrinfo_ipv4(*args, **kwargs):
                """Force IPv4 resolution"""
                responses = original_getaddrinfo(*args, **kwargs)
                # Filter to IPv4 only
                return [r for r in responses if r[0] == py_socket.AF_INET]
            
            # Temporarily patch getaddrinfo to force IPv4
            py_socket.getaddrinfo = getaddrinfo_ipv4
            
            try:
                response = requests.get(ALPHA_VANTAGE_BASE_URL, params=params, timeout=10)
            finally:
                # Restore original getaddrinfo
                py_socket.getaddrinfo = original_getaddrinfo
            
            if response.status_code != 200:
                logger.debug(f"Alpha Vantage API returned status {response.status_code}")
                return None
            
            data = response.json()
        except (requests.exceptions.ConnectionError, requests.exceptions.NameResolutionError) as e:
            # DNS resolution failed, try using curl as fallback
            logger.info(f"requests failed with DNS error, trying curl fallback: {e}")
            try:
                # Build URL with query parameters
                url = f"{ALPHA_VANTAGE_BASE_URL}?function={params['function']}&symbol={params['symbol']}&apikey={params['apikey']}&outputsize={params['outputsize']}&datatype={params['datatype']}"
                
                # Use curl via subprocess with IPv4 flag and proper environment
                env = dict(os.environ) if 'os' in dir() else None
                result = subprocess.run(
                    ['curl', '-4', '-s', '--max-time', '15', url],
                    capture_output=True,
                    text=True,
                    timeout=20,
                    env=env
                )
                
                if result.returncode != 0:
                    logger.debug(f"curl failed with return code {result.returncode}, stderr: {result.stderr[:100]}")
                    return None
                
                if not result.stdout:
                    logger.debug("curl returned empty output")
                    return None
                
                data = json.loads(result.stdout)
            except (subprocess.TimeoutExpired, json.JSONDecodeError, Exception) as curl_error:
                logger.debug(f"curl fallback also failed: {curl_error}")
                return None
        
        # Check for API errors
        if 'Error Message' in data:
            logger.debug(f"Alpha Vantage error: {data['Error Message']}")
            return None
        
        if 'Note' in data:
            # Rate limit message
            logger.warning(f"Alpha Vantage rate limit: {data['Note']}")
            # Wait longer before next call
            time.sleep(60)  # Wait 1 minute if rate limited
            return None
        
        if 'Time Series (Daily)' not in data:
            logger.debug(f"Alpha Vantage: No time series data for {av_symbol}")
            return None
        
        # Convert to DataFrame
        time_series = data['Time Series (Daily)']
        df_data = []
        
        for date_str, values in time_series.items():
            ts_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            if start_date <= ts_date <= end_date:
                df_data.append({
                    'Date': ts_date,
                    'Open': float(values['1. open']),
                    'High': float(values['2. high']),
                    'Low': float(values['3. low']),
                    'Close': float(values['4. close'])
                })
        
        if not df_data:
            return None
        
        df = pd.DataFrame(df_data)
        df.set_index('Date', inplace=True)
        df.sort_index(inplace=True)
        
        # Return only OHLC columns
        return df[['Open', 'High', 'Low', 'Close']].copy()
    
    except Exception as e:
        logger.debug(f"Alpha Vantage fetch failed for {symbol}: {e}")
        return None


def _fetch_with_nsepy(symbol: str, start_date: date, end_date: date) -> Optional[pd.DataFrame]:
    """
    Fetch stock data using nsepy library.
    
    Args:
        symbol: Stock symbol (NSE format, e.g., "RELIANCE")
        start_date: Start date
        end_date: End date
    
    Returns:
        DataFrame with OHLC data, or None if fetch fails
    """
    if not NSEPY_AVAILABLE:
        return None
    
    try:
        nse_symbol = _convert_symbol_for_nse(symbol)
        df = get_history(symbol=nse_symbol, start=start_date, end=end_date)
        
        if df.empty:
            return None
        
        # Ensure we have the required columns
        required_cols = ['Open', 'High', 'Low', 'Close']
        if not all(col in df.columns for col in required_cols):
            return None
        
        # Return only OHLC columns, sorted by date (oldest first)
        return df[required_cols].copy().sort_index()
    
    except Exception as e:
        logger.debug(f"nsepy fetch failed for {symbol}: {e}")
        return None


def fetch_stock_data(
    symbol: str,
    period: str = "1mo",
    interval: str = "1d",
    max_retries: int = 3,
    retry_delay: float = 2.0
) -> Optional[pd.DataFrame]:
    """
    Fetch OHLC data for a stock symbol with retry logic.
    
    Args:
        symbol: Stock symbol (e.g., "RELIANCE.NS")
        period: Period to fetch (default: "1mo" for 1 month)
        interval: Data interval (default: "1d" for daily)
        max_retries: Maximum number of retry attempts
        retry_delay: Initial delay between retries in seconds
    
    Returns:
        DataFrame with OHLC data, or None if fetch fails
    """
    for attempt in range(max_retries):
        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period, interval=interval)
            
            if df.empty:
                return None
            
            # Ensure we have the required columns
            required_cols = ['Open', 'High', 'Low', 'Close']
            if not all(col in df.columns for col in required_cols):
                return None
            
            # Return only OHLC columns
            return df[required_cols].copy()
        
        except Exception as e:
            error_str = str(e).lower()
            # Check if it's a rate limiting error
            if 'too many requests' in error_str or 'rate limit' in error_str or attempt < max_retries - 1:
                wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                logger.warning(f"Rate limited or error fetching {symbol} (attempt {attempt + 1}/{max_retries}). Retrying in {wait_time:.1f}s...")
                time.sleep(wait_time)
                continue
            else:
                logger.error(f"Error fetching data for {symbol}: {e}")
                return None
    
    return None


def fetch_stock_data_by_days(
    symbol: str,
    days: int = 30,
    max_retries: int = 3,
    retry_delay: float = 2.0,
    use_fallback: bool = True,
    prefer_alpha_vantage: bool = False  # Default to yfinance. Set True to prefer Alpha Vantage
) -> Optional[pd.DataFrame]:
    """
    Fetch stock data for a specific number of days with retry logic and fallback support.
    
    Data source priority:
    1. Alpha Vantage (if prefer_alpha_vantage=True) - avoids yfinance rate limits
    2. yfinance (primary/fallback)
    3. nsepy (fallback only, currently disabled as it's not working)
    
    Args:
        symbol: Stock symbol (e.g., "RELIANCE.NS")
        days: Number of days to fetch
        max_retries: Maximum number of retry attempts per source
        retry_delay: Initial delay between retries in seconds
        use_fallback: Whether to use fallback between sources
        prefer_alpha_vantage: If True, try Alpha Vantage first (avoids yfinance rate limits)
    
    Returns:
        DataFrame with OHLC data, or None if fetch fails
    """
    # Calculate start date
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days + 10)  # Add buffer for weekends/holidays
    start_date_obj = start_date.date()
    end_date_obj = end_date.date()
    
    is_nse = _is_nse_symbol(symbol)
    
    # Try Alpha Vantage first if preferred (avoids yfinance rate limits)
    if prefer_alpha_vantage:
        logger.debug(f"Trying Alpha Vantage first for {symbol}...")
        df = _fetch_with_alpha_vantage(symbol, start_date_obj, end_date_obj)
        if df is not None and not df.empty:
            logger.debug(f"Successfully fetched {symbol} using Alpha Vantage")
            return df
        elif use_fallback:
            logger.info(f"Alpha Vantage failed for {symbol}, trying yfinance fallback...")
        else:
            return None
    
    # Try yfinance (primary or fallback)
    for attempt in range(max_retries):
        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(start=start_date, end=end_date, interval="1d")
            
            if df.empty:
                # If empty, try Alpha Vantage fallback
                if use_fallback and not prefer_alpha_vantage:
                    logger.info(f"yfinance returned empty data for {symbol}, trying Alpha Vantage fallback...")
                    df_av = _fetch_with_alpha_vantage(symbol, start_date_obj, end_date_obj)
                    if df_av is not None and not df_av.empty:
                        return df_av
                return None
            
            # Ensure we have the required columns
            required_cols = ['Open', 'High', 'Low', 'Close']
            if not all(col in df.columns for col in required_cols):
                # Try Alpha Vantage fallback if columns missing
                if use_fallback and not prefer_alpha_vantage:
                    logger.info(f"yfinance missing columns for {symbol}, trying Alpha Vantage fallback...")
                    df_av = _fetch_with_alpha_vantage(symbol, start_date_obj, end_date_obj)
                    if df_av is not None and not df_av.empty:
                        return df_av
                return None
            
            # Return only OHLC columns, sorted by date (oldest first)
            return df[required_cols].copy().sort_index()
        
        except Exception as e:
            error_str = str(e).lower()
            is_rate_limit = 'too many requests' in error_str or 'rate limit' in error_str
            
            # If rate limited or last attempt, try Alpha Vantage fallback
            if (is_rate_limit or attempt == max_retries - 1) and use_fallback and not prefer_alpha_vantage:
                logger.warning(f"yfinance rate limited/failed for {symbol}, trying Alpha Vantage fallback...")
                df_av = _fetch_with_alpha_vantage(symbol, start_date_obj, end_date_obj)
                if df_av is not None and not df_av.empty:
                    return df_av
            
            # Retry with exponential backoff (only for non-rate-limit errors)
            if not is_rate_limit and attempt < max_retries - 1:
                wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                logger.warning(f"Error fetching {symbol} (attempt {attempt + 1}/{max_retries}). Retrying in {wait_time:.1f}s...")
                time.sleep(wait_time)
                continue
            elif is_rate_limit:
                # For rate limits, try Alpha Vantage immediately if available
                if use_fallback and not prefer_alpha_vantage:
                    logger.warning(f"yfinance rate limited for {symbol}, trying Alpha Vantage fallback...")
                    df_av = _fetch_with_alpha_vantage(symbol, start_date_obj, end_date_obj)
                    if df_av is not None and not df_av.empty:
                        return df_av
                logger.error(f"Rate limited for {symbol} and no fallback available")
                return None
            else:
                logger.error(f"Error fetching data for {symbol}: {e}")
                return None
    
    return None


def get_current_price(symbol: str, max_retries: int = 3, retry_delay: float = 2.0) -> Optional[float]:
    """
    Get the current/latest price for a stock with retry logic.
    
    Args:
        symbol: Stock symbol (e.g., "RELIANCE.NS")
        max_retries: Maximum number of retry attempts
        retry_delay: Initial delay between retries in seconds
    
    Returns:
        Current price as float, or None if fetch fails
    """
    for attempt in range(max_retries):
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            
            # Try to get current price from info
            if 'currentPrice' in info:
                return float(info['currentPrice'])
            elif 'regularMarketPrice' in info:
                return float(info['regularMarketPrice'])
            elif 'previousClose' in info:
                return float(info['previousClose'])
            
            # Fallback: get latest close from history
            hist = ticker.history(period="1d", interval="1d")
            if not hist.empty:
                return float(hist['Close'].iloc[-1])
            
            return None
        
        except Exception as e:
            error_str = str(e).lower()
            # Check if it's a rate limiting error
            if 'too many requests' in error_str or 'rate limit' in error_str or attempt < max_retries - 1:
                wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                logger.warning(f"Rate limited or error fetching price for {symbol} (attempt {attempt + 1}/{max_retries}). Retrying in {wait_time:.1f}s...")
                time.sleep(wait_time)
                continue
            else:
                logger.error(f"Error fetching current price for {symbol}: {e}")
                return None
    
    return None


def get_market_cap_crores(symbol: str, max_retries: int = 3, retry_delay: float = 2.0) -> Optional[float]:
    """
    Get market capitalization in crores INR for a stock with retry logic.
    
    Args:
        symbol: Stock symbol (e.g., "RELIANCE.NS")
        max_retries: Maximum number of retry attempts
        retry_delay: Initial delay between retries in seconds
    
    Returns:
        Market cap in crores INR as float, or None if fetch fails
    """
    for attempt in range(max_retries):
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            
            # Try to get market cap from info
            # yfinance returns market cap in base currency (INR for .NS stocks)
            # Market cap is typically in rupees, so divide by 10^7 to get crores
            if 'marketCap' in info and info['marketCap'] is not None:
                market_cap_rupees = float(info['marketCap'])
                # Convert to crores (1 crore = 10^7 rupees)
                market_cap_crores = market_cap_rupees / 10_000_000
                return market_cap_crores
            
            # Fallback: calculate from shares outstanding and current price
            if 'sharesOutstanding' in info and 'currentPrice' in info:
                shares = float(info['sharesOutstanding'])
                price = float(info['currentPrice'])
                market_cap_rupees = shares * price
                market_cap_crores = market_cap_rupees / 10_000_000
                return market_cap_crores
            
            return None
        
        except Exception as e:
            error_str = str(e).lower()
            # Check if it's a rate limiting error
            if 'too many requests' in error_str or 'rate limit' in error_str or attempt < max_retries - 1:
                wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                logger.warning(f"Rate limited or error fetching market cap for {symbol} (attempt {attempt + 1}/{max_retries}). Retrying in {wait_time:.1f}s...")
                time.sleep(wait_time)
                continue
            else:
                logger.error(f"Error fetching market cap for {symbol}: {e}")
                return None
    
    return None

