#!/usr/bin/env python3
"""
Скрипт для миграции старых изображений - создает presigned URLs для изображений,
которые есть в MinIO, но не имеют URL в базе данных.
"""
import asyncio
import os
from datetime import timedelta

from minio import Minio
from minio.error import S3Error

from db import async_session
from services import get_all_images
from sqlalchemy import update
from tables import Images


MINIO_ENDPOINT = f"{os.getenv('MINIO_ENDPOINT')}:{os.getenv('MINIO_PORT')}"
MINIO_ACCESS_KEY = os.getenv('MINIO_ACCESS_KEY')
MINIO_SECRET_KEY = os.getenv('MINIO_SECRET_KEY')
BUCKET_NAME = 'images'


async def migrate_images():
    """Миграция старых изображений - создание presigned URLs"""

    # Подключаемся к MinIO
    minio_client = Minio(
        MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=False
    )

    # Получаем все файлы из MinIO
    print(f"Подключение к MinIO: {MINIO_ENDPOINT}")
    try:
        minio_objects = list(minio_client.list_objects(BUCKET_NAME))
        print(f"Найдено {len(minio_objects)} файлов в MinIO")
    except S3Error as err:
        print(f"Ошибка при подключении к MinIO: {err}")
        return

    # Создаем словарь с именами файлов в MinIO
    minio_files = {obj.object_name for obj in minio_objects}

    # Получаем все изображения из базы данных
    async with async_session() as session:
        images = await get_all_images(session)
        print(f"Найдено {len(images)} записей в базе данных")

        updated_count = 0
        not_found_count = 0
        already_has_url_count = 0

        for image in images:
            # Если уже есть URL - пропускаем
            if image.url and image.url.startswith('http'):
                already_has_url_count += 1
                continue

            # Проверяем, есть ли файл в MinIO
            if image.unique_code not in minio_files:
                print(f"❌ Файл не найден в MinIO: {image.unique_code}")
                not_found_count += 1
                continue

            # Создаем presigned URL (действителен 7 дней)
            try:
                presigned_url = minio_client.presigned_get_object(
                    BUCKET_NAME,
                    image.unique_code,
                    expires=timedelta(days=7)
                )

                # Обновляем запись в базе данных
                await session.execute(
                    update(Images)
                    .where(Images.id == image.id)
                    .values(url=presigned_url)
                )

                print(f"✅ Обновлен URL для: {image.unique_code}")
                updated_count += 1

            except Exception as ex:
                print(f"❌ Ошибка при создании URL для {image.unique_code}: {ex}")

        # Сохраняем изменения
        await session.commit()

        print("\n" + "="*60)
        print(f"Миграция завершена!")
        print(f"  ✅ Обновлено записей: {updated_count}")
        print(f"  ℹ️  Уже имели URL: {already_has_url_count}")
        print(f"  ❌ Файлы не найдены в MinIO: {not_found_count}")
        print("="*60)


if __name__ == "__main__":
    asyncio.run(migrate_images())
