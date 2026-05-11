from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_session
from tables import Images, Users


async def create_image(session: AsyncSession, user_id: int, unique_code: str, url: str | None = None) -> Images:
    image = Images(unique_code=unique_code, url=url, user_id=user_id)
    session.add(image)
    await session.commit()
    return image


async def get_all_images(session: AsyncSession) -> Sequence[Images]:
    images = await session.execute(select(Images))
    return images.scalars().all()


async def create_user(session: AsyncSession, email: str) -> Users:
    user = Users(email=email)
    session.add(user)
    await session.commit()
    return user


async def get_user(session: AsyncSession, email: str) -> Sequence[Images]:
    user = await session.execute(select(Users).where(Users.email == email))
    return user.scalars().one_or_none()
