import asyncio
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

from shiomi.modules.base import ModuleResult
import shiomi.modules.pastebin as pastebin_module


class MockResponse:
    def __init__(self, status, json_data):
        self.status = status
        self._json_data = json_data
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        pass
    
    async def json(self):
        return self._json_data
    
    async def release(self):
        pass


async def mock_awaitable_response(response):
    """Helper to make mock responses work with 'await session.get()'"""
    return response

@pytest.mark.asyncio
async def test_pastebin_module_found():
    mock_response = MockResponse(200, {
        "data": [
            {"id": "abc123", "content": "test@example.com"},
        ]
    })
    mock_session = MagicMock()
    mock_session.get = Mock()
    mock_session.get.return_value = mock_awaitable_response(mock_response)
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock()
    
    with patch("aiohttp.ClientSession", return_value=mock_session):
        module = pastebin_module.PastebinModule()
        result = await module.run({"emails": ["test@example.com"]})
        
        assert result.module == "Pastebin Dumps"
        assert result.status == "ok"
        assert len(result.findings) == 1
        assert "Paste found" in result.findings[0].title