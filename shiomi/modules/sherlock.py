import asyncio
import re
import sys

from .base import Finding, Module, ModuleResult

_ANSI = re.compile(r'\x1b\[[0-9;]*m')


class SherlockModule(Module):
    name = "Sherlock"
    description = "Find username registrations across 300+ platforms"
    accepts = ["username"]
    timeout = 90

    async def run(self, profile: dict) -> ModuleResult:
        usernames = profile.get("usernames", [])
        findings = []

        # Check if sherlock_project is available
        try:
            import sherlock_project
            sherlock_available = True
        except ImportError:
            sherlock_available = False

        if not sherlock_available:
            return ModuleResult(
                module=self.name,
                status="failed",
                findings=[],
                error="Sherlock not installed. Install via: pip install sherlock-project",
            )

        for username in usernames:
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m", "sherlock_project",
                username,
                "--no-color",
                "--timeout", "60",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.timeout,
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                return ModuleResult(
                    module=self.name,
                    status="failed",
                    findings=findings,
                    error=f"Timed out after {self.timeout}s",
                )

            raw = stdout.decode('utf-8', errors='replace')
            # Parse text output: lines like "[+] Twitter: https://twitter.com/username"
            for line in raw.splitlines():
                line = line.strip()
                if line.startswith('[+]'):
                    line = _ANSI.sub('', line)
                    # Format: "[+] SiteName: https://..."
                    rest = line[3:].strip()
                    colon = rest.find(':')
                    if colon == -1:
                        continue
                    site = rest[:colon].strip()
                    url = rest[colon + 1:].strip()
                    if url.startswith('http'):
                        findings.append(Finding(
                            severity="low",
                            title=f"@{username} on {site}",
                            detail=f"URL: {url}",
                            source=url,
                            entity_type="platform",
                            entity_value=site,
                        ))

        return ModuleResult(
            module=self.name,
            status="ok",
            findings=findings,
        )
