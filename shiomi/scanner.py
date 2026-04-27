import asyncio
import os
import signal
from typing import Any

from .modules import DISCOVERED_MODULES
from .modules.base import Module, ModuleResult


class Scanner:
    def __init__(self):
        self.results: dict[str, Any] = {}
        self.profile: dict = {}
        self._queue: asyncio.Queue[tuple[str, dict]] = asyncio.Queue()
        self._completed_events: list[tuple[str, dict]] = []
        self._tasks: set[asyncio.Task[ModuleResult]] = set()
        self._subprocess_pids: set[int] = set()
        self._running = False

    def _emit(self, event_type: str, data: dict):
        self._queue.put_nowait((event_type, data))

    async def run(self, profile: dict) -> dict[str, Any]:
        self._running = True
        self.results = {}
        self.profile = profile
        self._completed_events = []
        
        # Start scan
        self._emit("scan_start", {"profile": profile})
        
        active_modules = [
            (cls_, self._build_identifier_lists(cls_, profile))
            for cls_ in DISCOVERED_MODULES
            if self._module_accepts_profile(cls_, profile)
        ]
        
        # Emit module_update for each starting module
        for cls, _ in active_modules:
            self._emit("module_update", {
                "module": cls.name,
                "status": "running",
            })

        results_dict = {}
        
        async def run_module(cls: type[Module], identifiers: dict[str, list[str]]) -> ModuleResult:
            instance = cls()
            try:
                result = await asyncio.wait_for(
                    instance.run(dict(identifiers, **profile)),
                    timeout=instance.timeout,
                )
            except asyncio.TimeoutError:
                result = ModuleResult(
                    module=cls.name,
                    status="failed",
                    findings=[],
                    error=f"Timed out after {instance.timeout}s",
                )
            except Exception as e:
                result = ModuleResult(
                    module=cls.name,
                    status="failed",
                    findings=[],
                    error=str(e),
                )
            finally:
                await instance.cleanup()
            
            # Store result
            results_dict[cls.name] = result
            self.results[cls.name] = result  # Update incremental results
            
            # Emit findings
            for finding in result.findings:
                self._emit("finding", {
                    "module": cls.name,
                    "severity": finding.severity,
                    "title": finding.title,
                    "detail": finding.detail,
                    "source": finding.source,
                    "entity_type": finding.entity_type,
                    "entity_value": finding.entity_value,
                })
            
            # Emit module completion ("ok" → "done" for the frontend)
            self._emit("module_update", {
                "module": cls.name,
                "status": "done" if result.status == "ok" else result.status,
                "error": result.error,
                "findings_count": len(result.findings),
            })
            
            # Emit scan_stats
            stats = {"high": 0, "medium": 0, "low": 0, "info": 0}
            for res in results_dict.values():
                for f in res.findings:
                    stats[f.severity] = stats.get(f.severity, 0) + 1
            self._emit("scan_stats", {"data": stats})
            
            return result

        async with asyncio.TaskGroup() as tg:
            for cls, identifiers in active_modules:
                if identifiers:
                    task = tg.create_task(run_module(cls, identifiers))
                    self._tasks.add(task)
                    task.add_done_callback(self._tasks.discard)
        
        self.results = results_dict
        
        # Scan complete
        self._emit("scan_complete", {
            "summary": {
                "total_modules": len(active_modules),
                "total_findings": sum(len(r.findings) for r in results_dict.values()),
            }
        })
        
        self._running = False
        return self.results

    def _build_identifier_lists(self, cls: type[Module], profile: dict) -> dict[str, list[str]]:
        identifiers = {}
        field_map = {
            "email": "emails",
            "username": "usernames",
            "phone": "phones",
        }
        for field in cls.accepts:
            profile_key = field_map.get(field, field)
            values = profile.get(profile_key, [])
            if isinstance(values, str):
                values = [values]
            if values:
                identifiers[profile_key] = values
        return identifiers

    def _module_accepts_profile(self, cls: type[Module], profile: dict) -> bool:
        # Map singular field names to plural profile keys
        field_map = {
            "email": "emails",
            "username": "usernames", 
            "phone": "phones",
        }
        for field in cls.accepts:
            profile_key = field_map.get(field, field)
            if profile.get(profile_key):
                return True
        return False

    async def cleanup(self):
        for task in asyncio.all_tasks():
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)

        for pid in self._subprocess_pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

        await asyncio.sleep(3)

        for pid in self._subprocess_pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass