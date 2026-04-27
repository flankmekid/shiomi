"""
Network diagnostic tool for Shiomi.
Run this to check if your DNS/network allows reaching Shiomi's data sources.

If you see DNS failures, your AdGuard/Pi-hole/VPN may be blocking these domains.
"""
import socket
import sys


DOMAINS = {
    "haveibeenpwned.com": "HIBP (requires paid API key)",
    "holehe.cloud": "Holehe (email-to-service)",
    "psbdmp.ws": "Pastebin Dumps (paste sites)",
    "ahmia.fi": "Ahmia (dark web search)",
    "check.torproject.org": "Tor check",
}


def test_dns(domain, description):
    try:
        ip = socket.gethostbyname(domain)
        print(f"  [OK]   {domain:<30} -> {ip:<15} {description}")
        return True
    except socket.gaierror as e:
        print(f"  [FAIL] {domain:<30} -> DNS FAILED        {description}")
        return False


def main():
    print("=" * 70)
    print("Shiomi Network Diagnostics")
    print("=" * 70)
    print()
    print("Testing DNS resolution for Shiomi data sources...")
    print()

    all_ok = True
    failed = []
    for domain, desc in DOMAINS.items():
        if not test_dns(domain, desc):
            all_ok = False
            failed.append(domain)

    print()
    print("=" * 70)
    
    if all_ok:
        print("All domains resolve correctly!")
        print()
        print("NOTE: HIBP requires a paid API key. Get one at:")
        print("  https://haveibeenpwned.com/API/Key")
        print("Then set it: set HIBP_API_KEY=your_key_here")
    else:
        print("DNS RESOLUTION FAILURES DETECTED")
        print()
        print("Blocked domains:")
        for domain in failed:
            print(f"  - {domain}")
        print()
        print("LIKELY CAUSE: AdGuard, VPN, or custom DNS is blocking these.")
        print()
        print("SOLUTIONS (try in order):")
        print()
        print("1. AdGuard Home:")
        print("   Go to: Filters > Custom filtering rules")
        print("   Add these lines EXACTLY:")
        for domain in failed:
            print(f"     @@||{domain}^")
        print("   Then click 'Check updates' and wait 30 seconds")
        print()
        print("2. Mullvad VPN (if active):")
        print("   Mullvad overrides DNS. Either:")
        print("   a) Disconnect VPN temporarily for scan")
        print("   b) Use 'Custom DNS' in Mullvad app")
        print("   c) Add domains to AdGuard AFTER Mullvad DNS")
        print()
        print("3. Windows DNS cache:")
        print("   ipconfig /flushdns")
        print()
        print("4. Temporary workaround:")
        print("   Disconnect VPN, use ISP DNS, flush cache, run scan")
        print("   Reconnect VPN after scan")
        print()
        print("5. Shiomi modules will still work with partial failures.")
        print("   If one module fails, others continue.")
    
    print("=" * 70)


if __name__ == "__main__":
    main()
