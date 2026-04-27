import asyncio
import json
from unittest.mock import patch

import pytest

from shiomi.scanner import Scanner
from shiomi.modules.base import Module, ModuleResult, Finding


class FastTestModule(Module):
    name = "FastTest"
    description = "Fast test"
    accepts = ["email"]
    timeout = 0.1
    
    async def run(self, profile):
        await asyncio.sleep(0.01)
        return ModuleResult(
            module=self.name,
            status="ok",
            findings=[
                Finding(
                    severity="low",
                    title="Test",
                    detail="Detail",
                    source="Test",
                )
            ],
        )


@pytest.mark.asyncio
async def test_scanner_sse_integration():
    with patch("shiomi.scanner.DISCOVERED_MODULES", [FastTestModule]):
        scanner = Scanner()
        
        # Start collecting events in background
        events = []
        async def collect_events():
            while True:
                try:
                    event = await asyncio.wait_for(scanner._queue.get(), timeout=0.5)
                    events.append(event)
                except asyncio.TimeoutError:
                    break
        
        collector = asyncio.create_task(collect_events())
        
        # Run scan
        profile = {"emails": ["test@example.com"]}
        result = await scanner.run(profile)
        
        # Wait for event collector
        await collector
        
        # Verify events
        assert len(events) >= 4  # scan_start, module_update (running), finding, module_update (done), scan_complete
        
        event_types = [e[0] for e in events]
        assert "scan_start" in event_types
        assert "module_update" in event_types
        assert "finding" in event_types  
        assert "scan_complete" in event_types
        
        # Check module_update events
        module_updates = [e[1] for e in events if e[0] == "module_update"]
        assert len(module_updates) >= 2
        assert any(m["module"] == "FastTest" for m in module_updates)
        
        # Check result
        assert "FastTest" in result
        assert result["FastTest"].status == "ok"
        assert len(result["FastTest"].findings) == 1