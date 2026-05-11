import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from db import init_models, get_session


class TestDatabase:
    """Tests for database utilities."""

    @pytest.mark.asyncio
    async def test_get_session_yields_session(self):
        """Test that get_session yields a valid AsyncSession."""
        # This test validates the session generator works
        async for session in get_session():
            assert isinstance(session, AsyncSession)
            break  # Only test first yield
