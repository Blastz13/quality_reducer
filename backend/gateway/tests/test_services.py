import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from services import create_image, get_all_images, create_user, get_user
from tables import Users, Images
from tests.utils import create_test_user, create_test_image


class TestCreateImage:
    """Tests for create_image function."""

    @pytest.mark.asyncio
    async def test_create_image_success(self, test_session, test_user):
        """Test successful image creation."""
        image = await create_image(
            session=test_session,
            user_id=test_user.id,
            unique_code="test-image-123"
        )

        assert image.id is not None
        assert image.unique_code == "test-image-123"
        assert image.url is None
        assert image.user_id == test_user.id

    @pytest.mark.asyncio
    async def test_create_image_with_url(self, test_session, test_user):
        """Test image creation with URL."""
        image = await create_image(
            session=test_session,
            user_id=test_user.id,
            unique_code="test-image-456",
            url="http://example.com/image.jpg"
        )

        assert image.unique_code == "test-image-456"
        assert image.url == "http://example.com/image.jpg"
        assert image.user_id == test_user.id

    @pytest.mark.asyncio
    async def test_create_image_duplicate_unique_code(self, test_session, test_user):
        """Test that duplicate unique_code raises an error."""
        await create_image(
            session=test_session,
            user_id=test_user.id,
            unique_code="duplicate-code"
        )

        with pytest.raises(IntegrityError):
            await create_image(
                session=test_session,
                user_id=test_user.id,
                unique_code="duplicate-code"
            )


class TestGetAllImages:
    """Tests for get_all_images function."""

    @pytest.mark.asyncio
    async def test_get_all_images_empty(self, test_session):
        """Test getting images when database is empty."""
        images = await get_all_images(test_session)
        assert len(images) == 0

    @pytest.mark.asyncio
    async def test_get_all_images_single(self, test_session, test_user):
        """Test getting a single image."""
        await create_test_image(test_session, test_user.id, "image-1")

        images = await get_all_images(test_session)
        assert len(images) == 1
        assert images[0].unique_code == "image-1"

    @pytest.mark.asyncio
    async def test_get_all_images_multiple(self, test_session, test_user):
        """Test getting multiple images."""
        await create_test_image(test_session, test_user.id, "image-1")
        await create_test_image(test_session, test_user.id, "image-2")
        await create_test_image(test_session, test_user.id, "image-3")

        images = await get_all_images(test_session)
        assert len(images) == 3

        unique_codes = [img.unique_code for img in images]
        assert "image-1" in unique_codes
        assert "image-2" in unique_codes
        assert "image-3" in unique_codes


class TestCreateUser:
    """Tests for create_user function."""

    @pytest.mark.asyncio
    async def test_create_user_success(self, test_session):
        """Test successful user creation."""
        user = await create_user(test_session, email="newuser@example.com")

        assert user.id is not None
        assert user.email == "newuser@example.com"

    @pytest.mark.asyncio
    async def test_create_user_duplicate_email(self, test_session):
        """Test that duplicate email raises an error."""
        await create_user(test_session, email="duplicate@example.com")

        with pytest.raises(IntegrityError):
            await create_user(test_session, email="duplicate@example.com")


class TestGetUser:
    """Tests for get_user function."""

    @pytest.mark.asyncio
    async def test_get_user_exists(self, test_session):
        """Test getting an existing user."""
        # Create a user first
        await create_test_user(test_session, email="existing@example.com")

        # Retrieve the user
        user = await get_user(test_session, email="existing@example.com")

        assert user is not None
        assert user.email == "existing@example.com"

    @pytest.mark.asyncio
    async def test_get_user_not_found(self, test_session):
        """Test getting a non-existent user."""
        user = await get_user(test_session, email="nonexistent@example.com")
        assert user is None

    @pytest.mark.asyncio
    async def test_get_user_different_emails(self, test_session):
        """Test getting users with different emails."""
        await create_test_user(test_session, email="user1@example.com")
        await create_test_user(test_session, email="user2@example.com")

        user1 = await get_user(test_session, email="user1@example.com")
        user2 = await get_user(test_session, email="user2@example.com")

        assert user1 is not None
        assert user2 is not None
        assert user1.email == "user1@example.com"
        assert user2.email == "user2@example.com"
        assert user1.id != user2.id
