import asyncio
import json
import urllib.request

import aiohttp

from .base import Finding, Module, ModuleResult

WMN_DATA_URL = "https://raw.githubusercontent.com/WebBreacher/WhatsMyName/main/wmn-data.json"
_wmn_cache: list | None = None


def _fetch_wmn_sites_sync() -> list:
    """Fetch WMN dataset using stdlib urllib (uses system DNS, avoids aiohttp DNS issues on Windows)."""
    with urllib.request.urlopen(WMN_DATA_URL, timeout=20) as resp:
        raw = json.loads(resp.read())
        return raw.get("sites", [])


async def _fetch_wmn_sites() -> list:
    global _wmn_cache
    if _wmn_cache is not None:
        return _wmn_cache
    _wmn_cache = await asyncio.to_thread(_fetch_wmn_sites_sync)
    return _wmn_cache


async def _check_site(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    site: dict,
    username: str,
) -> tuple[str, str] | None:
    uri = site.get("uri_check", "").replace("{account}", username)
    if not uri:
        return None

    exist_code = str(site.get("account_existence_code", "200"))
    exist_string = site.get("account_existence_string", "")
    missing_string = site.get("account_missing_string", "")

    async with sem:
        try:
            async with session.get(
                uri,
                timeout=aiohttp.ClientTimeout(total=10),
                allow_redirects=True,
                ssl=False,
            ) as resp:
                code = str(resp.status)
                body = await resp.text(errors="replace")

                # Account exists if code matches AND (no exist_string required OR string found)
                code_ok = code == exist_code
                string_ok = (not exist_string) or (exist_string in body)
                not_missing = (not missing_string) or (missing_string not in body)

                if code_ok and string_ok and not_missing:
                    return site.get("name", uri), uri
        except Exception:
            pass
    return None


class WhatsmynameModule(Module):
    name = "whatsmyname"
    description = "Username enumeration across 600+ sites (WhatsMyName dataset, no install needed)"
    accepts = ["username"]
    timeout = 90

    async def run(self, profile: dict) -> ModuleResult:
        findings = []
        usernames = profile.get("usernames", [])
        if not usernames:
            return ModuleResult(module=self.name, status="ok", findings=[])

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

        # ThreadedResolver uses socket.getaddrinfo() instead of aiodns,
        # which works correctly on Windows with AdGuard/VPN DNS filtering.
        resolver = aiohttp.resolver.ThreadedResolver()
        connector = aiohttp.TCPConnector(limit=30, ssl=False, resolver=resolver)
        async with aiohttp.ClientSession(headers=headers, connector=connector) as session:
            try:
                sites = await _fetch_wmn_sites()
            except Exception as e:
                return ModuleResult(
                    module=self.name,
                    status="failed",
                    findings=[],
                    error=f"Failed to fetch WhatsMyName dataset: {e}",
                )

            sem = asyncio.Semaphore(25)

            for username in usernames:
                valid_sites = [s for s in sites if s.get("uri_check")]
                tasks = [_check_site(session, sem, s, username) for s in valid_sites]
                results = await asyncio.gather(*tasks, return_exceptions=True)

                for result in results:
                    if not isinstance(result, tuple):
                        continue
                    site_name, url = result
                    findings.append(Finding(
                        severity="low",
                        title=site_name,
                        detail=f"Account found: {url}",
                        source=url,
                        entity_type="platform",
                        entity_value=site_name,
                    ))

        return ModuleResult(module=self.name, status="ok", findings=findings)
