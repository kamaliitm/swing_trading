#!/usr/bin/env python3
"""Test script to verify Alpha Vantage integration"""

import sys
from datetime import date, timedelta

print("Testing Alpha Vantage integration...")
print("=" * 60)

# Test 1: Check if we can import the module
try:
    from src.data_fetcher import fetch_stock_data_by_days, _fetch_with_alpha_vantage
    print("✓ Successfully imported data_fetcher module")
except ImportError as e:
    print(f"✗ Import error: {e}")
    sys.exit(1)

# Test 2: Test Alpha Vantage directly
print("\n2. Testing Alpha Vantage API directly...")
try:
    end_date = date.today()
    start_date = end_date - timedelta(days=10)
    
    print(f"   Fetching RELIANCE.NS from {start_date} to {end_date}...")
    df = _fetch_with_alpha_vantage('RELIANCE.NS', start_date, end_date)
    
    if df is not None and not df.empty:
        print(f"   ✓ Success! Got {len(df)} rows")
        print(f"   Columns: {list(df.columns)}")
        print(f"   Date range: {df.index.min()} to {df.index.max()}")
        print(f"\n   Sample OHLC data:")
        print(df.head())
    else:
        print("   ✗ No data returned (stock might not be available in Alpha Vantage)")
except Exception as e:
    print(f"   ✗ Error: {e}")
    import traceback
    traceback.print_exc()

# Test 3: Test with fallback mechanism
print("\n3. Testing fetch_stock_data_by_days with Alpha Vantage preference...")
try:
    print("   Fetching RELIANCE.NS (prefer Alpha Vantage)...")
    df = fetch_stock_data_by_days('RELIANCE.NS', days=10, prefer_alpha_vantage=True)
    
    if df is not None and not df.empty:
        print(f"   ✓ Success! Got {len(df)} rows")
        print(f"   Source: Alpha Vantage (preferred)")
    else:
        print("   ✗ No data returned")
except Exception as e:
    print(f"   ✗ Error: {e}")

print("\n" + "=" * 60)
print("Alpha Vantage test completed!")
