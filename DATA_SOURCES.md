# Data Sources and Fallback Strategy

This document explains the data sources used by the swing trading system and how fallback mechanisms work.

## Supported Data Sources

### 1. Alpha Vantage (Preferred) - via Direct API ✅
- **API**: Alpha Vantage REST API
- **Status**: ✅ **Implemented and Preferred**
- **API Key**: Configured in `src/data_fetcher.py` (TGMBZEION8ROLKY5)
- **Pros**: 
  - Official API (more reliable than scraping)
  - Free tier: 500 calls/day, 5 calls/minute
  - Good data quality
  - Rate limiting built-in (12 second delays between calls)
- **Cons**: 
  - Rate limited (5 calls/minute, 500/day)
  - Some NSE stocks may not be available
  - Requires API key (free registration)

### 2. Yahoo Finance (Fallback) - via `yfinance` ✅
- **Library**: `yfinance`
- **Status**: ✅ Active (Fallback)
- **Pros**: 
  - Comprehensive data (OHLC, market cap, current price)
  - Supports multiple markets (NSE, NYSE, etc.)
  - Well-maintained library
- **Cons**: 
  - Rate limiting ("Too Many Requests" errors)
  - Unofficial API (can break if Yahoo changes interface)

### 3. NSE India (Fallback) - via `nsepy` ❌
- **Library**: `nsepy`
- **Status**: ❌ **Not Working** (Disabled)
- **Reason**: NSE India discontinued their old website in April 2023, and `nsepy` hasn't been updated. The library tries to access `www1.nseindia.com` which no longer exists.

## How Fallback Works

**Current Priority Order:**
1. **Alpha Vantage** (preferred by default) - avoids yfinance rate limits
2. **yfinance** (fallback) - used when Alpha Vantage fails or is rate limited

The system automatically falls back to `yfinance` when:
1. Alpha Vantage fails (stock not available, API error)
2. Alpha Vantage is rate limited (daily limit reached)
3. Alpha Vantage returns empty data

### Symbol Conversion
- **yfinance format**: `RELIANCE.NS`
- **Alpha Vantage format**: `RELIANCE` (removes `.NS` suffix)
- Conversion is handled automatically

## Installation

Install all dependencies:
```bash
pip install -r requirements.txt
```

This installs:
- `yfinance` (required) - Fallback data source
- `requests` (required) - For Alpha Vantage API calls
- `nsepy` (optional) - Currently not working, kept for potential future use

## Configuration

The fallback mechanism is enabled by default. Alpha Vantage is preferred by default.

To change the preference, modify the `fetch_stock_data_by_days()` calls:

```python
# Prefer yfinance instead of Alpha Vantage
df = fetch_stock_data_by_days(symbol, days=30, prefer_alpha_vantage=False)

# Disable fallback entirely
df = fetch_stock_data_by_days(symbol, days=30, use_fallback=False)
```

## Rate Limiting

### Alpha Vantage Rate Limits
- **Free Tier Limits**:
  - 5 API calls per minute
  - 500 API calls per day
- **Built-in Protection**:
  - Automatic 12-second delay between calls (60s / 5 calls = 12s)
  - Daily call counter (resets at midnight)
  - Automatic fallback to yfinance when limits reached

### Yahoo Finance Rate Limits
- The system includes:
  - **Retry logic**: Up to 3 attempts with exponential backoff (2s, 4s, 8s)
  - **Request throttling**: 2 seconds delay between stock requests (configurable)
  - **Rate limit detection**: Automatically detects "Too Many Requests" errors

### Recommendations
- **Alpha Vantage**:
  - System automatically handles rate limiting (12s delays)
  - If daily limit (500) is reached, falls back to yfinance
  - For 499 stocks, you'll use ~499 Alpha Vantage calls (within daily limit)
  
- **If you encounter frequent rate limiting with yfinance**:
  1. Alpha Vantage is preferred by default (avoids yfinance rate limits)
  2. Increase `REQUEST_DELAY` in job files (currently 2.0s, try 3.0 or 4.0 seconds)
  3. Run jobs during off-peak hours (early morning or late evening IST)
  4. Wait 15-60 minutes between job runs if rate limited
  5. Process stocks in smaller batches if needed

## Alternative Data Sources (Not Currently Supported)

### Google Finance
- **Status**: ❌ Not Available
- **Reason**: Google Finance API was discontinued in 2011 and completely shut down in March 2021
- **Note**: The `googlefinance` Python library is abandoned and no longer works

### nsepy
- **Status**: ❌ Not Working
- **Reason**: NSE India discontinued their old website in April 2023, and nsepy hasn't been updated
- **Note**: The library tries to access `www1.nseindia.com` which no longer exists

### NSE India Official APIs
- **Status**: ⚠️ Unknown
- **Note**: NSE may have official APIs, but documentation and access requirements are unclear

## Troubleshooting

### Alpha Vantage API Key
- API key is configured in `src/data_fetcher.py`
- If you need to change it, modify `ALPHA_VANTAGE_API_KEY` constant

### Rate Limiting Issues
1. **Alpha Vantage**: System automatically handles (12s delays, 500/day limit)
2. **yfinance**: Increase `REQUEST_DELAY` in job files (currently 2.0s)
3. Wait for rate limit to reset (usually 15-60 minutes)
4. Run jobs during off-peak hours
5. Consider processing stocks in smaller batches

### Stock Not Available
- Some NSE stocks may not be available in Alpha Vantage
- System automatically falls back to yfinance if Alpha Vantage returns no data
- Check logs for "Alpha Vantage: No time series data" messages

### Current Status Summary
- **Alpha Vantage**: ✅ Implemented and preferred (avoids yfinance rate limits)
- **yfinance**: ✅ Active as fallback
- **nsepy**: ❌ Disabled (NSE website changed, library not updated)

### Rate Limiting Strategy
- **Alpha Vantage first**: Tries Alpha Vantage first (12s delays, handles 500/day)
- **yfinance fallback**: Falls back to yfinance if Alpha Vantage fails or is unavailable
- **Automatic switching**: System automatically switches between sources as needed
