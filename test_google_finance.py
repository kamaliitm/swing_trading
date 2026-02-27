#!/usr/bin/env python3
"""Test script to check if Google Finance can be used as a data source"""

import requests
from datetime import date, timedelta
import json

print("Testing Google Finance access...")
print("=" * 60)

# Test 1: Check if Google Finance website is accessible
print("\n1. Testing Google Finance website access...")
try:
    url = "https://www.google.com/finance/quote/RELIANCE:NSE"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
    }
    response = requests.get(url, headers=headers, timeout=10)
    print(f"   Status Code: {response.status_code}")
    if response.status_code == 200:
        print("   ✓ Google Finance website is accessible")
        print(f"   Content length: {len(response.text)} bytes")
    else:
        print(f"   ✗ Unexpected status code: {response.status_code}")
except Exception as e:
    print(f"   ✗ Error accessing Google Finance: {e}")

# Test 2: Check Google Finance API endpoint (if it exists)
print("\n2. Testing Google Finance API endpoint...")
try:
    # Google Finance used to have an API endpoint like this
    api_url = "https://www.google.com/finance/getprices"
    params = {
        'q': 'NSE:RELIANCE',
        'i': '86400',  # 1 day interval
        'p': '30d',    # 30 days
        'f': 'd,o,h,l,c,v'
    }
    response = requests.get(api_url, params=params, timeout=10)
    print(f"   Status Code: {response.status_code}")
    if response.status_code == 200:
        print("   ✓ Google Finance API endpoint accessible")
        print(f"   Response preview:\n{response.text[:200]}")
    else:
        print(f"   ✗ API endpoint returned: {response.status_code}")
        print(f"   Response: {response.text[:200]}")
except Exception as e:
    print(f"   ✗ Error accessing API: {e}")

# Test 3: Check if there's a JSON API
print("\n3. Testing Google Finance JSON API...")
try:
    json_url = "https://www.google.com/finance/quote/RELIANCE:NSE"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
        'Accept': 'application/json'
    }
    response = requests.get(json_url, headers=headers, timeout=10)
    print(f"   Status Code: {response.status_code}")
    if 'json' in response.headers.get('Content-Type', ''):
        print("   ✓ JSON response detected")
        try:
            data = response.json()
            print(f"   JSON keys: {list(data.keys())[:5]}")
        except:
            print("   ✗ Not valid JSON")
except Exception as e:
    print(f"   ✗ Error: {e}")

print("\n" + "=" * 60)
print("Google Finance test completed.")
print("\nNote: Google Finance doesn't have a public API anymore.")
print("It would require web scraping, which is complex and fragile.")
