import pytest
from unittest.mock import patch, AsyncMock


class TestAppLifecycle:
    """Tests for application lifecycle events."""

    @pytest.mark.asyncio
    async def test_start_producer(self):
        """Test start_producer function."""
        with patch('main.producer.start', new_callable=AsyncMock) as mock_start:
            from main import start_producer
            await start_producer()
            mock_start.assert_called_once()

    @pytest.mark.asyncio
    async def test_stop_producer(self):
        """Test stop_producer function."""
        with patch('main.producer.stop', new_callable=AsyncMock) as mock_stop:
            from main import stop_producer
            await stop_producer()
            mock_stop.assert_called_once()

    @pytest.mark.asyncio
    async def test_startup_event(self):
        """Test startup event handler."""
        with patch('main.start_producer', new_callable=AsyncMock) as mock_start:
            from main import startup_event
            await startup_event()
            mock_start.assert_called_once()

    @pytest.mark.asyncio
    async def test_shutdown_event(self):
        """Test shutdown event handler."""
        with patch('main.stop_producer', new_callable=AsyncMock) as mock_stop:
            from main import shutdown_event
            await shutdown_event()
            mock_stop.assert_called_once()
