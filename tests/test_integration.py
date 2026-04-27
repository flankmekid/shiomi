import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from shiomi.server import app, scanner
from shiomi.modules.base import Module, ModuleResult, Finding


class MockModule(Module):
    name = "MockModule"
    description = "Test module"
    accepts = ["email"]
    timeout = 1
    
    async def run(self, profile):
        return ModuleResult(
            module=self.name,
            status="ok",
            findings=[
                Finding(
                    severity="low",
                    title="Test finding",
                    detail="Test detail",
                    source="MockModule",
                )
            ],
        )


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def mock_modules():
    with patch("shiomi.modules.DISCOVERED_MODULES", [MockModule]):
        yield


@pytest.mark.asyncio
async def test_full_scan_flow(client, mock_modules):
    # Start SSE connection
    with client.stream("GET", "/sse") as response:
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/event-stream"
        
        # Trigger scan
        profile = {"emails": ["test@example.com"]}
        scan_response = client.post("/api/scan", json=profile)
        assert scan_response.status_code == 200
        assert scan_response.json() == {"status": "started"}
        
        # Read SSE events
        events = []
        for line in response.iter_lines():
            if line.startswith("event:"):
                event_type = line.split(":", 1)[1].strip()
                continue
            if line.startswith("data:"):
                data = json.loads(line.split(":", 1)[1].strip())
                events.append((event_type, data))
                
                # Stop after scan_complete
                if event_type == "scan_complete":
                    break
        
        # Verify events
        assert len(events) >= 3
        event_types = [e[0] for e in events]
        assert "scan_start" in event_types
        assert "module_update" in event_types
        assert "finding" in event_types
        assert "scan_complete" in event_types
        
        # Check module_update events
        module_updates = [e[1] for e in events if e[0] == "module_update"]
        assert len(module_updates) >= 2  # At least running and completed
        assert any(m["module"] == "MockModule" for m in module_updates)
        
        # Check finding event
        findings = [e[1] for e in events if e[0] == "finding"]
        assert len(findings) == 1
        assert findings[0]["module"] == "MockModule"
        assert findings[0]["title"] == "Test finding"


def test_index_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "<title>Shiomi — What the internet knows about you</title>" in response.text


def test_scan_page_with_params(client):
    response = client.get("/scan?email=test@example.com")
    assert response.status_code == 200
    assert "profileData" in response.text
    assert '"emails": ["test@example.com"]' in response.text


def test_export_data(client, mock_modules):
    # Run a scan first
    profile = {"emails": ["test@example.com"]}
    with client.stream("GET", "/sse") as response:
        client.post("/api/scan", json=profile)
        # Consume events so scan completes
        for line in response.iter_lines():
            if "scan_complete" in line:
                break
    
    # Get export data
    export_response = client.get("/api/export-data")
    assert export_response.status_code == 200
    data = export_response.json()
    assert "MockModule" in data
    assert data["MockModule"]["status"] == "ok"


def test_static_files(client):
    response = client.get("/static/style.css")
    assert response.status_code == 200
    assert "font-family" in response.text
    
    response = client.get("/static/htmx.min.js")
    assert response.status_code == 200
    assert "htmx" in response.text