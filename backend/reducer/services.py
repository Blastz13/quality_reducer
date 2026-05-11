from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from tables import Images


async def update_image_url(
        session: AsyncSession,
        unique_code: str,
        url: str,
):
    await session.execute(
        update(Images).where(
            Images.unique_code == unique_code
        ).values(url=url)
    )
    await session.commit()
    return 'ok'
