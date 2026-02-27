# Python DNS Resolution Error Details

## Error Messages for Google Search

### Primary Error (socket.gaierror)

**Error Type:** `socket.gaierror`

**Error Code:** `8`

**Error Message:**
```
[Errno 8] nodename nor servname provided, or not known
```

**Full Error String:**
```
socket.gaierror: [Errno 8] nodename nor servname provided, or not known
```

**Error Args:**
```
(8, 'nodename nor servname provided, or not known')
```

### Secondary Error (requests/urllib3)

**Error Type:** `requests.exceptions.ConnectionError`

**Underlying Error:** `urllib3.exceptions.NameResolutionError`

**Full Error Message:**
```
HTTPSConnectionPool(host='www.alphavantage.co', port=443): Max retries exceeded with url: / (Caused by NameResolutionError("HTTPSConnection(host='www.alphavantage.co', port=443): Failed to resolve 'www.alphavantage.co' ([Errno 8] nodename nor servname provided, or not known)"))
```

**Shorter Version:**
```
Failed to resolve 'www.alphavantage.co' ([Errno 8] nodename nor servname provided, or not known)
```

## System Information

- **OS:** macOS 14.5 (Darwin 23.5.0)
- **Architecture:** arm64
- **Python Version:** 3.13.2
- **DNS Servers Configured:** 8.8.8.8, 8.8.4.4 (Google DNS)
- **Localhost DNS:** ✓ Working (resolves to 127.0.0.1)

## Key Observation

- **curl works:** Can access `https://www.alphavantage.co` successfully
- **Python fails:** Cannot resolve DNS for the same domains
- **This suggests:** curl uses a different DNS resolution path than Python

## Google Search Terms

Try these search queries:

1. **`python socket.gaierror errno 8 nodename nor servname provided`**
2. **`macOS python DNS resolution failed errno 8`**
3. **`python cannot resolve hostname but curl works macOS`**
4. **`macOS command line DNS not working python socket`**
5. **`python requests NameResolutionError errno 8 macOS`**
6. **`urllib3 NameResolutionError macOS DNS`**
7. **`python DNS resolution VPN macOS command line`**
8. **`macOS python socket DNS resolution VPN proxy`**

## Common Causes & Solutions

Based on the error pattern (curl works, Python doesn't):

### 1. VPN/Proxy Issue
- **Symptom:** curl works, Python doesn't
- **Cause:** VPN/proxy only routes browser/curl traffic, not Python socket calls
- **Solution:** Configure VPN to route all traffic, or disable VPN for testing

### 2. macOS Network Permissions
- **Symptom:** DNS configured but Python can't use it
- **Cause:** macOS network restrictions for command-line tools
- **Solution:** Check System Settings → Network → Firewall, or grant network permissions

### 3. DNS Cache Issue
- **Symptom:** DNS servers configured but resolution fails
- **Cause:** Stale DNS cache
- **Solution:** 
  ```bash
  sudo dscacheutil -flushcache
  sudo killall -HUP mDNSResponder
  ```

### 4. Python Socket Library Issue
- **Symptom:** Python's socket module can't resolve DNS
- **Cause:** Python using different DNS resolver than system
- **Solution:** May need to configure Python to use system DNS resolver

## Test Commands

To verify DNS is working:
```bash
# Test DNS resolution
python3 -c "import socket; print(socket.gethostbyname('www.google.com'))"

# Test with requests
python3 -c "import requests; print(requests.get('https://www.google.com', timeout=5).status_code)"
```

## Error Context

- **When it occurs:** When Python tries to resolve any external hostname
- **What works:** curl, browsers (suggesting VPN/proxy routing)
- **What doesn't work:** Python's socket.gethostbyname(), requests library
- **DNS servers:** Configured correctly (8.8.8.8, 8.8.4.4)
- **Network:** Basic connectivity works (localhost resolves)
