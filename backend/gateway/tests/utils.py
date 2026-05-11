from datetime import datetime, timedelta, timezone
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from tables import Users, Images


def create_jwt_token(email: str, secret: str = 'your-secret-key-change-in-production', expires_delta: timedelta = None) -> str:
    """Generate a JWT token for testing purposes."""
    if expires_delta is None:
        expires_delta = timedelta(hours=1)

    payload = {
        'email': email,
        'exp': datetime.now(timezone.utc) + expires_delta
    }
    return jwt.encode(payload, secret, algorithm='HS256')


async def create_test_user(session: AsyncSession, email: str) -> Users:
    """Create a test user in the database."""
    user = Users(email=email)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def create_test_image(session: AsyncSession, user_id: int, unique_code: str, url: str = None) -> Images:
    """Create a test image in the database."""
    image = Images(unique_code=unique_code, url=url, user_id=user_id)
    session.add(image)
    await session.commit()
    await session.refresh(image)
    return image
