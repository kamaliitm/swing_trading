#!/bin/bash
# Script to fix DNS resolution for command-line tools
# Run with: bash fix_dns.sh

echo "=== DNS Fix Script ==="
echo ""
echo "This script will help you configure DNS servers."
echo "You may need to enter your password for admin access."
echo ""

# Detect active network interface
INTERFACE=$(route get default | grep interface | awk '{print $2}')
INTERFACE_NAME=$(networksetup -listallhardwareports | grep -A 1 "$INTERFACE" | grep "Hardware Port" | cut -d ":" -f 2 | xargs)

if [ -z "$INTERFACE_NAME" ]; then
    INTERFACE_NAME="Wi-Fi"  # Default fallback
fi

echo "Detected network interface: $INTERFACE_NAME"
echo ""

# Option 1: Set Google DNS
echo "Option 1: Set Google DNS (8.8.8.8, 8.8.4.4)"
echo "Run this command:"
echo "sudo networksetup -setdnsservers \"$INTERFACE_NAME\" 8.8.8.8 8.8.4.4"
echo ""

# Option 2: Set Cloudflare DNS
echo "Option 2: Set Cloudflare DNS (1.1.1.1, 1.0.0.1)"
echo "Run this command:"
echo "sudo networksetup -setdnsservers \"$INTERFACE_NAME\" 1.1.1.1 1.0.0.1"
echo ""

# Option 3: Use DHCP (automatic)
echo "Option 3: Use automatic DNS from router"
echo "Run this command:"
echo "sudo networksetup -setdnsservers \"$INTERFACE_NAME\" Empty"
echo ""

echo "After setting DNS, flush the cache:"
echo "sudo dscacheutil -flushcache"
echo "sudo killall -HUP mDNSResponder"
echo ""

echo "Then test with:"
echo "python3 -c \"import socket; print(socket.gethostbyname('www.google.com'))\""
