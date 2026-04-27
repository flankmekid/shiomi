import asyncio
from unittest.mock import patch

import pytest

from shiomi.scanner import Scanner
from shiomi.modules.base import Module, ModuleResult


def test_module_accepts_profile():
    class DummyModule(Module):
        name = "dummy"
        description = ""
        accepts = ["email", "username"]
    
    profile_with_email = {"emails": ["test@example.com"]}
    profile_with_username = {"usernames": ["test"]}
    profile_with_neither = {"phones": ["+123"]}
    
    scanner = Scanner()
    
    assert scanner._module_accepts_profile(DummyModule, profile_with_email) is True
    assert scanner._module_accepts_profile(DummyModule, profile_with_username) is True
    assert scanner._module_accepts_profile(DummyModule, profile_with_neither) is False


@pytest.mark.asyncio
async def test_scanner_with_mock_modules():
    class MockModule(Module):
        name = "mock"
        description = ""
        accepts = ["email"]
        
        async def run(self, profile):
            return ModuleResult(
                module=self.name,
                status="ok",
                findings=[],
            )
    
    with patch("shiomi.scanner.DISCOVERED_MODULES", [MockModule]):
        scanner = Scanner()
        profile = {"emails": ["test@example.com"]}
        
        results = await scanner.run(profile)
        assert isinstance(results, dict)
        assert scanner._running is False  # Scan completed


@pytest.mark.asyncio
async def test_scanner_timeout_handling():
    class SlowModule(Module):
        name = "slow"
        description = ""
        accepts = ["email"]
        timeout = 0.1
        
        async def run(self, profile):
            await asyncio.sleep(1)
            return ModuleResult(
                module=self.name,
                status="ok",
                findings=[],
            )
    
    with patch("shiomi.scanner.DISCOVERED_MODULES", [SlowModule]):
        scanner = Scanner()
        profile = {"emails": ["test@example.com"]}
        
        results = await scanner.run(profile)
        assert scanner._running is False  # Scan completed (or timed out)
        assert len(scanner._tasks) == 0


@pytest.mark.asyncio
async def test_scanner_multi_identifier():
    class MultiModule(Module):
        name = "multi"
        description = ""
        accepts = ["email"]
        
        async def run(self, profile):
            emails = profile.get("emails", [])
            return ModuleResult(
                module=self.name,
                status="ok",
                findings=[],
            )
    
    with patch("shiomi.scanner.DISCOVERED_MODULES", [MultiModule]):
        scanner = Scanner()
        profile = {"emails": ["a@x.com", "b@y.com"]}
        
        results = await scanner.run(profile)
        assert scanner._running is False  # Scan completed