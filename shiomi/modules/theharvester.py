import asyncio
import json
import os
import shutil
import sys
import tempfile

import aiofiles

from .base import Finding, Module, ModuleResult


class TheHarvesterModule(Module):
    name = "theHarvester"
    description = "Harvest emails, names, URLs, and subdomains"
    accepts = ["username", "email"]
    timeout = 60

    async def run(self, profile: dict) -> ModuleResult:
        findings = []
        
        # Check if theHarvester is available
        if not shutil.which("theHarvester"):
             return ModuleResult(
                 module=self.name,
                 status="skipped",
                 findings=[],
                 error="theHarvester not found in PATH",
             )

        # Input mapping: email domain for emails, username for usernames
        targets = []
        if "emails" in profile:
            for email in profile["emails"]:
                if "@" in email:
                    domain = email.split("@")[1]
                    targets.append((domain, "email"))
        
        if "usernames" in profile:
            for username in profile["usernames"]:
                targets.append((username, "username"))

        for target, input_type in targets:
            # Command: theHarvester -d {target} -b google,bing,duckduckgo -f /tmp/harvester_{target}.json
            # Design doc says output to file, then read file.
            # But we can also capture stdout if json format is supported.
            # theHarvester -f json writes to file. stdout is text logs.
            # Let's use a temp file.
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as tmp:
                tmp_path = tmp.name

            cmd = [
                sys.executable, "-m", "theHarvester",
                "-d", target,
                "-b", "google,bing,duckduckgo",
                "-f", tmp_path
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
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

            if process.returncode == 0:
                try:
                    # Read the output file
                    async with aiofiles.open(tmp_path, 'r') as f:
                        content = await f.read()
                    
                    # theHarvester JSON output structure varies by version.
                    # Usually: {"emails": [...], "hosts": [...], "ips": [...]}
                    data = json.loads(content)
                    
                    if isinstance(data, dict):
                        # Emails
                        if "emails" in data:
                            for email in data["emails"]:
                                findings.append(Finding(
                                    severity="medium",
                                    title=f"Email Found: {email}",
                                    detail=f"Discovered via {target}",
                                    source="theHarvester",
                                    entity_type="email",
                                    entity_value=email,
                                ))
                        
                        # Hosts/Subdomains
                        if "hosts" in data:
                            for host in data["hosts"]:
                                findings.append(Finding(
                                    severity="info",
                                    title=f"Host: {host}",
                                    detail=f"Discovered via {target}",
                                    source="theHarvester",
                                    entity_type="platform", # or subdomain?
                                    entity_value=host,
                                ))
                                
                        # IPs
                        if "ips" in data:
                            for ip in data["ips"]:
                                findings.append(Finding(
                                    severity="info",
                                    title=f"IP: {ip}",
                                    detail=f"Discovered via {target}",
                                    source="theHarvester",
                                    entity_type="platform",
                                    entity_value=ip,
                                ))

                except (json.JSONDecodeError, Exception):
                    pass
                finally:
                    # Clean up temp file
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

        return ModuleResult(
            module=self.name,
            status="ok",
            findings=findings,
        )
