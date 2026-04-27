import os

import aiohttp
from aiohttp_socks import ProxyConnector

from .base import Finding, Module, ModuleResult

TOR_PROXY = os.environ.get("TOR_SOCKS_PROXY", "socks5://127.0.0.1:9050")


async def _tor_available() -> bool:
    try:
        connector = ProxyConnector.from_url(TOR_PROXY)
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.get(
                "https://check.torproject.org/",
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                return resp.status == 200
    except Exception:
        return False


class AhmiaModule(Module):
    name = "Ahmia"
    description = "Dark web search via Tor"
    accepts = ["email", "username"]
    timeout = 30

    async def run(self, profile: dict) -> ModuleResult:
        tor_available = await _tor_available()
        if not tor_available:
            return ModuleResult(
                module=self.name,
                status="skipped",
                findings=[],
                error="Tor is not running or not reachable at 127.0.0.1:9050. Install Tor and start it to enable dark web scanning.",
            )

        connector = ProxyConnector.from_url(TOR_PROXY)
        async with aiohttp.ClientSession(connector=connector) as session:
            return await self._scan(session, profile)

    async def _scan(self, session: aiohttp.ClientSession, profile: dict) -> ModuleResult:
        findings = []
        query_parts = []
        query_parts.extend(profile.get("emails", []))
        query_parts.extend(profile.get("usernames", []))

        for query in query_parts:
            url = f"https://ahmia.fi/search/?q={query}"
            try:
                async with session.get(
                    url, timeout=aiohttp.ClientTimeout(total=25)
                ) as resp:
                    if resp.status == 200:
                        text = await resp.text()
                        if query in text:
                            findings.append(Finding(
                                severity="medium",
                                title=f"Dark web mention: {query}",
                                detail="Found on dark web via Ahmia/Tor",
                                source="Ahmia (Tor)",
                                entity_type="darkweb",
                                entity_value="ahmia.fi",
                            ))
            except Exception as e:
                return ModuleResult(
                    module=self.name,
                    status="failed",
                    findings=findings,
                    error=str(e),
                )

        return ModuleResult(
            module=self.name,
            status="ok",
            findings=findings,
        )
