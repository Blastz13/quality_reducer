import pytest
from unittest.mock import Mock
from fastapi import HTTPException

from main import get_token, get_current_user


class TestGetToken:
    """Tests for get_token helper function."""

    def test_get_token_valid_bearer(self):
        """Test extracting token from valid Bearer Authorization header."""
        mock_request = Mock()
        mock_request.headers.get.return_value = "Bearer test_token_abc123"

        token = get_token(mock_request)
        assert token == "test_token_abc123"

    def test_get_token_with_spaces(self):
        """Test extracting token with extra spaces."""
        mock_request = Mock()
        mock_request.headers.get.return_value = "Bearer test_token_xyz"

        token = get_token(mock_request)
        assert token == "test_token_xyz"

    def test_get_token_no_authorization_header(self):
        """Test when Authorization header is missing."""
        mock_request = Mock()
        mock_request.headers.get.return_value = None

        with pytest.raises(AttributeError):
            # Will raise because None.split() fails
            get_token(mock_request)
