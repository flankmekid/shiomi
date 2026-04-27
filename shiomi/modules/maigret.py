import asyncio
import json
import os
import sys
import tempfile

from .base import Finding, Module, ModuleResult


class MaigretModule(Module):
    name = "Maigret"
    description = "Deep username OSINT across multiple sources"
    accepts = ["username"]
    timeout = 90

    async def run(self, profile: dict) -> ModuleResult:
        usernames = profile.get("usernames", [])
        findings = []

        try:
            import maigret  # noqa: F401
        except ImportError:
            return ModuleResult(
                module=self.name,
                status="skipped",
                findings=[],
                error="Maigret not installed. Run: pip install maigret",
            )

        for username in usernames:
            with tempfile.TemporaryDirectory() as tmpdir:
                cmd = [
                    sys.executable, "-m", "maigret",
                    username,
                    "--json", "simple",
                    "--folderoutput", tmpdir,
                    "--timeout", "30",
                    "--no-progressbar",
                    "--no-color",
                ]

                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )

                try:
                    await asyncio.wait_for(process.communicate(), timeout=self.timeout)
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()
                    return ModuleResult(
                        module=self.name,
                        status="failed",
                        findings=findings,
                        error=f"Timed out after {self.timeout}s",
                    )

                # Find the JSON output file maigret wrote
                json_file = None
                for fname in os.listdir(tmpdir):
                    if fname.endswith(".json"):
                        json_file = os.path.join(tmpdir, fname)
                        break

                if not json_file:
                    continue

                try:
                    with open(json_file, encoding="utf-8") as f:
                        data = json.load(f)

                    # maigret simple JSON: {"sites": {"SiteName": {"status": {...}, "url": "..."}}}
                    sites = data.get("sites", {})
                    for site_name, info in sites.items():
                        if not isinstance(info, dict):
                            continue
                        status_obj = info.get("status", {})
                        status_id = status_obj.get("id", "") if isinstance(status_obj, dict) else str(status_obj)
                        url = info.get("url", "")
                        # "Claimed" means the account exists
                        if status_id in ("Claimed", "claimed") and url:
                            findings.append(Finding(
                                severity="low",
                                title=f"@{username} on {site_name}",
                                detail=f"URL: {url}",
                                source=url,
                                entity_type="platform",
                                entity_value=site_name,
                            ))
                except (json.JSONDecodeError, OSError, Exception):
                    pass

        return ModuleResult(module=self.name, status="ok", findings=findings)
