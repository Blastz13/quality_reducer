import base64
import json
import os
import uuid
from datetime import datetime, timezone

import jwt
import typer
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.responses import StreamingResponse, Response
from aiokafka import AIOKafkaProducer
import asyncio
from minio import Minio
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request

from bearer import JWTBearer
from db import get_session, init_models, async_session
from schemas import ImagesSchema
from services import create_image, get_all_images, get_user
from tables import Users

# Импорт метрик
from metrics import (
    PrometheusMiddleware,
    track_image_upload,
    track_image_download,
    track_kafka_send,
    track_minio_operation,
    track_db_query,
    track_jwt_validation,
    get_metrics
)

from opentelemetry import trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

trace.set_tracer_provider(
    TracerProvider(
        resource=Resource.create({SERVICE_NAME: 'GATEWAY'})
    )
)
jaeger_exporter = JaegerExporter(
    agent_host_name='jaeger-agent.jaeger-dev',
    agent_port=6831
)
trace.get_tracer_provider().add_span_processor(
    BatchSpanProcessor(jaeger_exporter)
)
tracer = trace.get_tracer(__name__)

app = FastAPI()

# Добавляем Prometheus middleware для автоматического сбора метрик
app.add_middleware(PrometheusMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

loop = asyncio.get_event_loop()

KAFKA_BROKER = f"{os.getenv('KAFKA_BROKER_URL')}:{os.getenv('KAFKA_BROKER_PORT')}"  # Замените на адрес вашего брокера Kafka
TOPIC = 'image_topic'
MINIO_ENDPOINT = f"{os.getenv('MINIO_ENDPOINT')}:{os.getenv('MINIO_PORT')}"
MINIO_ACCESS_KEY = f"{os.getenv('MINIO_ACCESS_KEY')}"
MINIO_SECRET_KEY = f"{os.getenv('MINIO_SECRET_KEY')}"
BUCKET_NAME = 'images'

producer = AIOKafkaProducer(
    loop=loop,
    bootstrap_servers=KAFKA_BROKER,
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)
minio_client = Minio(MINIO_ENDPOINT, access_key=MINIO_ACCESS_KEY, secret_key=MINIO_SECRET_KEY, secure=False)

cli = typer.Typer()


@cli.command()
def db_init_models(_):
    asyncio.run(init_models())


async def start_producer():
    try:
        await producer.start()
    except Exception as e:
        print(f"Warning: Failed to start Kafka producer: {e}")
        print("Continuing without Kafka...")


async def stop_producer():
    try:
        await producer.stop()
    except Exception as e:
        print(f"Warning: Failed to stop Kafka producer: {e}")


@app.on_event("startup")
async def startup_event():
    await start_producer()


@app.on_event("shutdown")
async def shutdown_event():
    await stop_producer()


#

def get_token(request: Request):
    schema, token = request.headers.get("Authorization").split(' ')
    print(schema, token)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Token not found')
    return token


async def get_current_user(token: str = Depends(get_token)):
    # MOCK MODE: Если нет подключения к БД, создаем моковый объект пользователя
    MOCK_MODE = os.getenv('MOCK_AUTH', 'false').lower() == 'true'

    try:
        jwt_secret = os.getenv('JWT_SECRET_KEY', 'your-secret-key-change-in-production')
        jwt_algorithm = os.getenv('JWT_ALGORITHM', 'HS256')
        payload = jwt.decode(token, jwt_secret, algorithms=[jwt_algorithm])
    except jwt.InvalidTokenError:
        track_jwt_validation('invalid')
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Токен не валидный!')
    except Exception as ex:
        track_jwt_validation('error')
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Токен не валидный!')

    expire = payload.get('exp')
    expire_time = datetime.fromtimestamp(int(expire), tz=timezone.utc)
    if (not expire) or (expire_time < datetime.now(timezone.utc)):
        track_jwt_validation('expired')
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Токен истек')

    if MOCK_MODE:
        # Создаем моковый объект пользователя из payload
        class MockUser:
            def __init__(self, user_id, email, username, is_admin):
                self.id = user_id
                self.email = email
                self.username = username
                self.is_admin = is_admin

        user = MockUser(
            user_id=payload.get('user_id', 1),
            email=payload.get('email', 'test@example.com'),
            username=payload.get('username', 'test'),
            is_admin=payload.get('is_admin', False)
        )
        track_jwt_validation('success')
        print(f"MOCK AUTH: User {user.email} authenticated")
        return user

    try:
        async with async_session() as session:
            user = await get_user(session=session, email=payload['email'])
        track_jwt_validation('success')
        print(user)
        return user
    except Exception as e:
        print(f"Warning: Failed to get user from DB: {e}")
        # Fallback to mock if DB fails
        class MockUser:
            def __init__(self, user_id, email, username, is_admin):
                self.id = user_id
                self.email = email
                self.username = username
                self.is_admin = is_admin

        user = MockUser(
            user_id=payload.get('user_id', 1),
            email=payload.get('email', 'test@example.com'),
            username=payload.get('username', 'test'),
            is_admin=payload.get('is_admin', False)
        )
        track_jwt_validation('success')
        print(f"DB FALLBACK: Using mock user {user.email}")
        return user

@app.post("/upload_image", dependencies=[Depends(JWTBearer())])
@track_image_upload
async def upload_image(file: UploadFile = File(...), session: AsyncSession = Depends(get_session),
                       user: Users = Depends(get_current_user)):

    with tracer.start_as_current_span('RecieveImage'):
        filename = str(uuid.uuid4())
        contents = await file.read()

        # Проверка что файл не пустой
        if not contents or len(contents) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        # Трекаем размер загруженного файла
        from metrics import image_upload_size_bytes
        image_upload_size_bytes.observe(len(contents))

        # Формируем полный URL для изображения
        image_url = f"/images/{filename}"

        # Создаем запись в БД с трекингом (пропускаем если БД недоступна)
        try:
            @track_db_query('create_image')
            async def create_image_tracked():
                return await create_image(session=session, user_id=user.id, unique_code=filename, url=image_url)

            await create_image_tracked()
        except Exception as e:
            print(f"Warning: Failed to save to DB: {e}")
            print("Continuing without DB save...")

        # Отправляем в Kafka с трекингом (пропускаем если Kafka недоступна)
        with tracer.start_as_current_span('ProcessImage'):
            try:
                @track_kafka_send(TOPIC)
                async def send_to_kafka():
                    return await producer.send_and_wait(
                        TOPIC,
                        {'filename': filename, 'file': base64.b64encode(contents).decode('utf-8')})

                await send_to_kafka()
            except Exception as e:
                print(f"Warning: Failed to send to Kafka: {e}")
                print("Continuing without Kafka processing...")

            return {"filename": filename, "size": len(contents), "status": "uploaded"}


@app.get("/images/{file_name}")
@track_image_download
async def get_image(file_name: str):
    with tracer.start_as_current_span('GetImage'):
        try:
            with tracer.start_as_current_span('DownloadImage'):
                # Получаем изображение из MinIO с трекингом
                @track_minio_operation('get')
                async def get_from_minio():
                    return minio_client.get_object(BUCKET_NAME, file_name)

                response = await get_from_minio()
                return StreamingResponse(response, media_type="image/jpeg")
        except Exception as ex:
            print(ex)
            raise HTTPException(status_code=404, detail="Image not found.")


@app.get("/images", dependencies=[Depends(JWTBearer())], response_model=list[ImagesSchema])
async def get_images(session: AsyncSession = Depends(get_session), user: Users = Depends(get_current_user)):
    with tracer.start_as_current_span('GetImages'):
        # Получаем список изображений с трекингом БД
        @track_db_query('get_all_images')
        async def get_images_tracked():
            return await get_all_images(session)

        response = await get_images_tracked()
        return response


# ====== Эндпоинт для Prometheus метрик ======

@app.get("/metrics")
async def metrics():
    """
    Эндпоинт для сбора метрик Prometheus
    """
    from prometheus_client import CONTENT_TYPE_LATEST
    return Response(content=get_metrics(), media_type=CONTENT_TYPE_LATEST)


@app.get("/health")
async def health():
    """
    Health check эндпоинт
    """
    return {"status": "healthy", "service": "gateway"}


@app.get("/ready")
async def ready():
    """
    Readiness probe эндпоинт
    """
    # Проверяем подключения к зависимостям
    try:
        # Проверка Kafka
        if producer._closed:
            return {"status": "not_ready", "reason": "kafka_not_connected"}, 503

        # Можно добавить проверку БД, MinIO и т.д.
        return {"status": "ready", "service": "gateway"}
    except Exception as e:
        return {"status": "not_ready", "reason": str(e)}, 503


if __name__ == "__main__":
    cli()
