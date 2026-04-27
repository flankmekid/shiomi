import aiohttp

from .base import Finding, Module, ModuleResult
from ..http_helpers import fetch_with_fallback


class PastebinModule(Module):
    name = "Pastebin Dumps"
    description = "Search paste sites for exposed data"
    accepts = ["email", "username"]
    timeout = 30

    async def run(self, profile: dict) -> ModuleResult:
        findings = []
        query_parts = []
        query_parts.extend(profile.get("emails", []))
        query_parts.extend(profile.get("usernames", []))

        async with aiohttp.ClientSession() as session:
            for query in query_parts:
                url = f"https://psbdmp.ws/api/v3/dump/search/{query}"
                try:
                    resp = await fetch_with_fallback(
                        session, url, timeout=aiohttp.ClientTimeout(total=25)
                    )
                    if resp.status == 200:
                        data = await resp.json()
                        dumps = data.get("data", [])
                        for dump in dumps:
                            findings.append(Finding(
                                severity="medium",
                                title=f"Paste found: {dump.get('id', 'unknown')}",
                                detail=f"Matched on query: {query}",
                                source="psbdmp.ws",
                                entity_type="paste",
                                entity_value=dump.get('id', 'unknown'),
                            ))
                    elif resp.status == 429:
                        return ModuleResult(
                            module=self.name,
                            status="failed",
                            findings=findings,
                            error="Rate limited by psbdmp.ws",
                        )
                    await resp.release()
                except Exception as e:
                    error_msg = str(e)
                    if "DNS" in error_msg or "getaddrinfo" in error_msg:
                        error_msg = f"DNS resolution failed for psbdmp.ws. Check if AdGuard or VPN is blocking this domain. ({error_msg})"
                    return ModuleResult(
                        module=self.name,
                        status="failed",
                        findings=findings,
                        error=error_msg,
                    )

        return ModuleResult(
            module=self.name,
            status="ok",
            findings=findings,
        )
