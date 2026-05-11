import asyncio
import base64
import io
import json
import os
from datetime import timedelta

from PIL import Image
from aiokafka import AIOKafkaConsumer
from minio import Minio
from minio.error import S3Error

from db import async_session
from services import update_image_url

KAFKA_BROKER = f"{os.getenv('KAFKA_BROKER_URL')}:{os.getenv('KAFKA_BROKER_PORT')}"  # Замените на адрес вашего брокера Kafka
TOPIC = 'image_topic'
MINIO_ENDPOINT = f"{os.getenv('MINIO_ENDPOINT')}:{os.getenv('MINIO_PORT')}"
MINIO_ACCESS_KEY = f"{os.getenv('MINIO_ACCESS_KEY')}"
MINIO_SECRET_KEY = f"{os.getenv('MINIO_SECRET_KEY')}"
BUCKET_NAME = 'images'


async def process_image(image_bytes):
    image = Image.open(io.BytesIO(image_bytes))
    image = image.convert('RGB')
    output_io = io.BytesIO()
    image.save(output_io, format='JPEG', quality=30)  # Уменьшаем качество до 30%
    return output_io.getvalue()


async def upload_to_minio(file_name, data):
    minio_client = Minio(
        MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=False
    )

    # Проверяем, существует ли бакет
    try:
        if not minio_client.bucket_exists(BUCKET_NAME):
            minio_client.make_bucket(BUCKET_NAME)
    except S3Error as err:
        print(err)

    # Загружаем файл в MinIO
    minio_client.put_object(BUCKET_NAME, file_name, io.BytesIO(data), len(data))
    return minio_client.presigned_get_object(BUCKET_NAME, file_name, expires=timedelta(days=7))


async def consume_images():
    consumer = AIOKafkaConsumer(
        TOPIC,
        loop=asyncio.get_event_loop(),
        bootstrap_servers=KAFKA_BROKER,
        group_id='image_processor_group',
    )

    await consumer.start()

    try:
        async for msg in consumer:
            payload = json.loads(msg.value)
            file = base64.b64decode(payload['file'].encode('utf-8'))
            unique_code = payload['filename']

            processed_image = await process_image(file)
            url = await upload_to_minio(unique_code, processed_image)

            async with async_session() as session:
                await update_image_url(session=session, unique_code=unique_code, url=url)
            print(f"Image processed and uploaded: {unique_code}")
    finally:
        await consumer.stop()


if __name__ == "__main__":
    asyncio.run(consume_images())
