import io
import os
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import timedelta
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from httpx import AsyncClient

# Set environment variables BEFORE importing the app modules
os.environ['POSTGRES_USER'] = 'test_user'
os.environ['POSTGRES_PASS'] = 'test_pass'
os.environ['POSTGRES_HOST'] = 'localhost'
os.environ['POSTGRES_PORT'] = '5432'
os.environ['POSTGRES_DB'] = 'test_db'
os.environ['JWT_SECRET_KEY'] = 'your-secret-key-change-in-production'
os.environ['JWT_ALGORITHM'] = 'HS256'
os.environ['KAFKA_BROKER_URL'] = 'localhost'
os.environ['KAFKA_BROKER_PORT'] = '9092'
os.environ['MINIO_ENDPOINT'] = 'localhost'
os.environ['MINIO_PORT'] = '9000'
os.environ['MINIO_ACCESS_KEY'] = 'test_access_key'
os.environ['MINIO_SECRET_KEY'] = 'test_secret_key'

from main import app
from db import Base, get_session
from tables import Users
from tests.utils import create_jwt_token, create_test_user


# Database fixtures
@pytest_asyncio.fixture
async def test_db_engine():
    """Create an in-memory SQLite database engine for testing."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        future=True
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()


@pytest_asyncio.fixture
async def test_session(test_db_engine):
    """Create a test database session."""
    async_session_maker = sessionmaker(
        test_db_engine, class_=AsyncSession, expire_on_commit=False
    )

    async with async_session_maker() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def test_user(test_session):
    """Create a test user."""
    user = await create_test_user(test_session, email="test@example.com")
    return user


# Mock fixtures for external services
@pytest.fixture
def mock_kafka_producer():
    """Mock Kafka producer."""
    mock = AsyncMock()
    mock.send_and_wait = AsyncMock(return_value=None)
    mock.start = AsyncMock(return_value=None)
    mock.stop = AsyncMock(return_value=None)
    return mock


@pytest.fixture
def mock_minio_client():
    """Mock MinIO client."""
    mock = MagicMock()
    mock.get_object = MagicMock(return_value=io.BytesIO(b'fake image data'))
    mock.bucket_exists = MagicMock(return_value=True)
    mock.presigned_get_object = MagicMock(return_value="http://minio.example.com/images/test-image.jpg")
    return mock


# JWT token fixtures
@pytest.fixture
def valid_jwt_token():
    """Generate a valid JWT token for testing."""
    return create_jwt_token(email="test@example.com", expires_delta=timedelta(hours=1))


@pytest.fixture
def expired_jwt_token():
    """Generate an expired JWT token for testing."""
    return create_jwt_token(email="test@example.com", expires_delta=timedelta(seconds=-1))


@pytest.fixture
def invalid_jwt_token():
    """Generate an invalid JWT token (wrong secret)."""
    return create_jwt_token(email="test@example.com", secret="wrong_secret")


# FastAPI app fixtures
@pytest_asyncio.fixture
async def test_app(test_session, mock_kafka_producer, mock_minio_client, test_user):
    """Create a test FastAPI app with mocked dependencies."""
    from bearer import JWTBearer
    from main import get_current_user

    # Override dependencies
    async def override_get_session():
        yield test_session

    async def override_get_current_user():
        return test_user

    # Mock the verify_jwt method to always return True
    async def mock_verify_jwt(self, jwtoken: str) -> bool:
        return True

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_current_user] = override_get_current_user

    # Patch the JWTBearer.verify_jwt method to bypass authentication
    with patch.object(JWTBearer, 'verify_jwt', mock_verify_jwt):
        # Patch external services
        with patch('main.producer', mock_kafka_producer), \
             patch('main.minio_client', mock_minio_client):
            yield app

    # Clean up
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def async_client(test_app):
    """Create an async HTTP client for testing API endpoints."""
    async with AsyncClient(app=test_app, base_url="http://test") as client:
        yield client


@pytest_asyncio.fixture
async def authenticated_client(async_client, valid_jwt_token):
    """Create an authenticated async HTTP client with valid JWT token."""
    async_client.headers = {"Authorization": f"Bearer {valid_jwt_token}"}
    return async_client
