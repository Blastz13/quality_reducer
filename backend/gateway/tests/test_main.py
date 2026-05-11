import io
import pytest
import pytest_asyncio
from unittest.mock import patch, AsyncMock, MagicMock

from tests.utils import create_test_image


class TestUploadImageEndpoint:
    """Tests for POST /upload_image endpoint."""

    @pytest.mark.asyncio
    async def test_upload_image_success(self, async_client, test_session, test_user):
        """Test successful image upload."""
        with patch('main.producer.send_and_wait', new_callable=AsyncMock) as mock_send:
            mock_send.return_value = None

            file_content = b"fake image content"
            files = {"file": ("test.jpg", file_content, "image/jpeg")}

            # Add Bearer token header
            headers = {"Authorization": "Bearer test_token"}
            response = await async_client.post("/upload_image", files=files, headers=headers)

            assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
            assert "filename" in response.json()
            assert len(response.json()["filename"]) > 0

            # Verify Kafka was called
            mock_send.assert_called_once()

    @pytest.mark.asyncio
    async def test_upload_image_no_file(self, async_client):
        """Test upload without file."""
        headers = {"Authorization": "Bearer test_token"}
        response = await async_client.post("/upload_image", headers=headers)
        assert response.status_code == 422  # Unprocessable Entity


class TestGetImageEndpoint:
    """Tests for GET /images/{file_name} endpoint."""

    @pytest.mark.asyncio
    async def test_get_image_success(self, async_client):
        """Test successfully retrieving an image."""
        with patch('main.minio_client.get_object') as mock_get:
            mock_get.return_value = io.BytesIO(b"fake image data")

            headers = {"Authorization": "Bearer test_token"}
            response = await async_client.get("/images/test-image.jpg", headers=headers)

            assert response.status_code == 200
            assert response.headers["content-type"] == "image/jpeg"
            mock_get.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_image_not_found(self, async_client):
        """Test retrieving non-existent image."""
        with patch('main.minio_client.get_object') as mock_get:
            # Simulate MinIO error for not found
            mock_get.side_effect = Exception("Object not found")

            headers = {"Authorization": "Bearer test_token"}
            response = await async_client.get("/images/nonexistent.jpg", headers=headers)

            assert response.status_code == 404
            assert "Image not found" in response.json()["detail"]


class TestGetImagesEndpoint:
    """Tests for GET /images endpoint."""

    @pytest.mark.asyncio
    async def test_get_images_success(self, async_client, test_session, test_user):
        """Test successfully retrieving list of images."""
        # Create test images
        await create_test_image(test_session, test_user.id, "image-1", "http://example.com/1.jpg")
        await create_test_image(test_session, test_user.id, "image-2", "http://example.com/2.jpg")

        headers = {"Authorization": "Bearer test_token"}
        response = await async_client.get("/images", headers=headers)

        assert response.status_code == 200
        assert isinstance(response.json(), list)
        assert len(response.json()) == 2

        # Verify response structure
        for image in response.json():
            assert "id" in image
            assert "unique_code" in image
            assert "url" in image

    @pytest.mark.asyncio
    async def test_get_images_empty(self, async_client):
        """Test retrieving images when none exist."""
        headers = {"Authorization": "Bearer test_token"}
        response = await async_client.get("/images", headers=headers)

        assert response.status_code == 200
        assert isinstance(response.json(), list)
        assert len(response.json()) == 0


class TestStartupShutdown:
    """Tests for app lifecycle events."""

    @pytest.mark.asyncio
    async def test_startup_event(self):
        """Test startup event initializes Kafka producer."""
        with patch('main.producer.start', new_callable=AsyncMock) as mock_start:
            from main import startup_event
            await startup_event()
            mock_start.assert_called_once()

    @pytest.mark.asyncio
    async def test_shutdown_event(self):
        """Test shutdown event stops Kafka producer."""
        with patch('main.producer.stop', new_callable=AsyncMock) as mock_stop:
            from main import shutdown_event
            await shutdown_event()
            mock_stop.assert_called_once()


class TestGetToken:
    """Tests for get_token function."""

    @pytest.mark.asyncio
    async def test_get_token_valid(self):
        """Test extracting token from Authorization header."""
        from main import get_token
        from unittest.mock import Mock

        mock_request = Mock()
        mock_request.headers.get.return_value = "Bearer test_token_123"

        token = get_token(mock_request)
        assert token == "test_token_123"
