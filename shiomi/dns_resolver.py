"""DNS resolution helpers for Windows + AdGuard/VPN compatibility."""
import socket
from typing import Optional

# Known IP fallbacks for Shiomi services
# These are updated manually - if a service changes IPs, update here
IP_FALLBACKS = {
    "haveibeenpwned.com": ["104.16.123.33", "104.16.124.33"],
    "ahmia.fi": ["46.19.38.63"],
    # holehe.cloud and psbdmp.ws use dynamic/cloudflare IPs
    # We can't hardcode them - DNS must work or they fail gracefully
}


def resolve_host(hostname: str) -> Optional[str]:
    """Resolve hostname using standard library socket.
    
    This works around aiohttp DNS issues on Windows when AdGuard,
    VPN, or other DNS filters block asyncio's getaddrinfo.
    """
    # First try standard resolution
    try:
        return socket.gethostbyname(hostname)
    except socket.gaierror:
        pass
    
    # Fall back to known IPs
    if hostname in IP_FALLBACKS:
        return IP_FALLBACKS[hostname][0]
    
    return None


def get_fallback_url(url: str) -> tuple[str, str, bool]:
    """Convert a URL to use IP-based access if DNS fails.
    
    Returns: (new_url, host_header, skip_ssl)
    """
    for hostname, ips in IP_FALLBACKS.items():
        if hostname in url:
            ip = ips[0]
            new_url = url.replace(f"https://{hostname}", f"https://{ip}")
            return new_url, hostname, True
    
    return url, None, False
