import pytest
import pytest_asyncio
from datetime import timedelta
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException, Request

from bearer import decode_jwt, JWTBearer
from tests.utils import create_jwt_token, create_test_user


class TestDecodeJwt:
    """Tests for decode_jwt function."""

    def test_decode_jwt_valid(self):
        """Test decoding a valid JWT token."""
        token = create_jwt_token(email="test@example.com")
        payload = decode_jwt(token)

        assert payload is not None
        assert payload.get('email') == "test@example.com"
        assert 'exp' in payload

    def test_decode_jwt_invalid_signature(self):
        """Test decoding JWT with invalid signature."""
        token = create_jwt_token(email="test@example.com", secret="wrong_secret")
        payload = decode_jwt(token)

        # decode_jwt returns empty dict on error
        assert payload == {}

    def test_decode_jwt_expired(self):
        """Test decoding expired JWT token."""
        token = create_jwt_token(email="test@example.com", expires_delta=timedelta(seconds=-1))
        payload = decode_jwt(token)

        # decode_jwt returns empty dict on error
        assert payload == {}

    def test_decode_jwt_malformed(self):
        """Test decoding malformed JWT token."""
        payload = decode_jwt("not.a.valid.jwt.token")
        assert payload == {}


class TestJWTBearer:
    """Tests for JWTBearer class."""

    @pytest.mark.asyncio
    async def test_jwt_bearer_valid_token(self, test_session):
        """Test JWTBearer with valid token."""
        token = create_jwt_token(email="test@example.com")

        # Create mock request with valid Bearer token
        mock_request = AsyncMock(spec=Request)
        mock_request.headers = {"authorization": f"Bearer {token}"}

        jwt_bearer = JWTBearer()

        # Mock the parent class __call__ to return credentials
        with patch.object(jwt_bearer.__class__.__bases__[0], '__call__',
                         return_value=AsyncMock(scheme="Bearer", credentials=token)):
            with patch('bearer.async_session') as mock_session:
                # Setup mock session
                mock_session_instance = AsyncMock()
                mock_session.return_value.__aenter__.return_value = mock_session_instance
                mock_session.return_value.__aexit__.return_value = None

                # Mock get_user and create_user
                with patch('bearer.get_user', return_value=None):
                    with patch('bearer.create_user', return_value=AsyncMock()):
                        result = await jwt_bearer(mock_request)
                        assert result == token

    @pytest.mark.asyncio
    async def test_jwt_bearer_invalid_scheme(self):
        """Test JWTBearer with non-Bearer scheme."""
        token = create_jwt_token(email="test@example.com")

        mock_request = AsyncMock(spec=Request)
        mock_request.headers = {"authorization": f"Basic {token}"}

        jwt_bearer = JWTBearer()

        # Mock parent __call__ to return non-Bearer credentials
        with patch.object(jwt_bearer.__class__.__bases__[0], '__call__',
                         return_value=AsyncMock(scheme="Basic", credentials=token)):
            with pytest.raises(HTTPException) as exc_info:
                await jwt_bearer(mock_request)

            assert exc_info.value.status_code == 403
            assert "Invalid authentication scheme" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_jwt_bearer_expired_token(self):
        """Test JWTBearer with expired token."""
        token = create_jwt_token(email="test@example.com", expires_delta=timedelta(seconds=-1))

        mock_request = AsyncMock(spec=Request)
        mock_request.headers = {"authorization": f"Bearer {token}"}

        jwt_bearer = JWTBearer()

        with patch.object(jwt_bearer.__class__.__bases__[0], '__call__',
                         return_value=AsyncMock(scheme="Bearer", credentials=token)):
            with pytest.raises(HTTPException) as exc_info:
                await jwt_bearer(mock_request)

            assert exc_info.value.status_code == 403
            assert "Invalid token or expired token" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_jwt_bearer_no_credentials(self):
        """Test JWTBearer without credentials."""
        mock_request = AsyncMock(spec=Request)
        mock_request.headers = {}

        jwt_bearer = JWTBearer()

        # Mock parent __call__ to return None
        with patch.object(jwt_bearer.__class__.__bases__[0], '__call__', return_value=None):
            with pytest.raises(HTTPException) as exc_info:
                await jwt_bearer(mock_request)

            assert exc_info.value.status_code == 403
            assert "Invalid authorization code" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_jwt_bearer_create_user_new(self, test_session):
        """Test JWTBearer creates new user if not exists."""
        jwt_bearer = JWTBearer()

        with patch('bearer.async_session') as mock_session:
            # Setup mock session
            mock_session_instance = AsyncMock()
            mock_session.return_value.__aenter__.return_value = mock_session_instance
            mock_session.return_value.__aexit__.return_value = None

            # Mock get_user to return None (user doesn't exist)
            # Mock create_user to return new user
            new_user = AsyncMock()
            new_user.email = "newuser@example.com"

            with patch('bearer.get_user', return_value=None):
                with patch('bearer.create_user', return_value=new_user) as mock_create:
                    result = await jwt_bearer.create_user(email="newuser@example.com")

                    # Verify create_user was called
                    mock_create.assert_called_once()

    @pytest.mark.asyncio
    async def test_jwt_bearer_create_user_existing(self, test_session):
        """Test JWTBearer doesn't create user if already exists."""
        jwt_bearer = JWTBearer()

        existing_user = AsyncMock()
        existing_user.email = "existing@example.com"

        with patch('bearer.async_session') as mock_session:
            # Setup mock session
            mock_session_instance = AsyncMock()
            mock_session.return_value.__aenter__.return_value = mock_session_instance
            mock_session.return_value.__aexit__.return_value = None

            # Mock get_user to return existing user
            with patch('bearer.get_user', return_value=existing_user):
                with patch('bearer.create_user') as mock_create:
                    result = await jwt_bearer.create_user(email="existing@example.com")

                    # Verify create_user was NOT called
                    mock_create.assert_not_called()

    @pytest.mark.asyncio
    async def test_verify_jwt_valid(self):
        """Test verify_jwt with valid token."""
        token = create_jwt_token(email="test@example.com")
        jwt_bearer = JWTBearer()

        with patch('bearer.async_session') as mock_session:
            mock_session_instance = AsyncMock()
            mock_session.return_value.__aenter__.return_value = mock_session_instance
            mock_session.return_value.__aexit__.return_value = None

            with patch('bearer.get_user', return_value=None):
                with patch('bearer.create_user', return_value=AsyncMock()):
                    is_valid = await jwt_bearer.verify_jwt(token)
                    assert is_valid is True

    @pytest.mark.asyncio
    async def test_verify_jwt_invalid(self):
        """Test verify_jwt with invalid token."""
        jwt_bearer = JWTBearer()

        is_valid = await jwt_bearer.verify_jwt("invalid.token.here")
        assert is_valid is False
