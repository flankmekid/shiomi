"""HTTP request helpers with DNS fallback for AdGuard/VPN compatibility."""
import aiohttp
from typing import Any

from .dns_resolver import get_fallback_url


async def fetch_with_fallback(
    session: aiohttp.ClientSession,
    url: str,
    **kwargs
) -> aiohttp.ClientResponse:
    """Make HTTP request with automatic DNS fallback.
    
    If DNS resolution fails (common with AdGuard/VPN on Windows),
    falls back to direct IP access with proper Host header.
    """
    try:
        return await session.get(url, **kwargs)
    except aiohttp.ClientConnectorDNSError:
        # Try IP-based fallback
        new_url, host_header, skip_ssl = get_fallback_url(url)
        
        if new_url != url and host_header:
            # Update headers with Host
            headers = dict(kwargs.get('headers', {}))
            headers['Host'] = host_header
            kwargs['headers'] = headers
            
            if skip_ssl:
                kwargs['ssl'] = False
            
            return await session.get(new_url, **kwargs)
        
        raise


async def safe_json_request(
    session: aiohttp.ClientSession,
    url: str,
    **kwargs
) -> tuple[int, Any]:
    """Make request with fallback and return (status, json_or_text).
    
    Returns safe error if all methods fail.
    """
    try:
        resp = await fetch_with_fallback(session, url, **kwargs)
        status = resp.status
        try:
            data = await resp.json()
        except Exception:
            data = await resp.text()
        return status, data
    except aiohttp.ClientConnectorDNSError:
        return -1, "DNS resolution failed - check AdGuard/VPN settings"
    except Exception as e:
        return -1, str(e)
