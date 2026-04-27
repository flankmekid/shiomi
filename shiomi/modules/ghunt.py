import asyncio
import json
import os
import sys

from .base import Finding, Module, ModuleResult


class GHuntModule(Module):
    name = "GHunt"
    description = "Google account OSINT from an email address"
    accepts = ["email"]
    timeout = 60

    async def run(self, profile: dict) -> ModuleResult:
        findings = []
        
        # Check for credentials
        # GHunt stores credentials in ~/.config/ghunt/cookies.json
        home = os.path.expanduser("~")
        cookies_file = os.path.join(home, ".config", "ghunt", "cookies.json")
        
        # GHunt requires cookies.json file to work
        if not os.path.exists(cookies_file):
            return ModuleResult(
                module=self.name,
                status="skipped",
                findings=[],
                error="Run `ghunt login` first (credentials not found)",
            )

        emails = profile.get("emails", [])
        for email in emails:
            cmd = [sys.executable, "-m", "ghunt", "email", email, "--json"]
            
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
                    raw = stdout.decode('utf-8', errors='replace')
                    # GHunt output is JSON object
                    data = json.loads(raw)
                    
                    # Example keys: "profile", "services" (youtube, maps, etc)
                    # We iterate services and find linked accounts
                    
                    if isinstance(data, dict):
                        # Check for basic profile info
                        if "profile" in data:
                            profile_data = data["profile"]
                            name = profile_data.get("name", "Unknown")
                            findings.append(Finding(
                                severity="medium",
                                title=f"Google Profile: {name}",
                                detail=f"Account found for {email}",
                                source="GHunt",
                                entity_type="google_service",
                                entity_value="profile",
                            ))
                        
                        # Check services
                        services = data.get("services", {})
                        for service_name, service_data in services.items():
                            if service_data: # If data exists for this service
                                findings.append(Finding(
                                    severity="medium",
                                    title=f"Google Service: {service_name}",
                                    detail=f"Linked to {email}",
                                    source="GHunt",
                                    entity_type="google_service",
                                    entity_value=service_name,
                                ))
                                
                except (json.JSONDecodeError, Exception):
                    pass

        return ModuleResult(
            module=self.name,
            status="ok",
            findings=findings,
        )
