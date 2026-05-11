"""
Prometheus метрики для Gateway сервиса
"""

from prometheus_client import Counter, Histogram, Gauge, Info, generate_latest, REGISTRY
import time
import functools
import os
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware


# ====== HTTP метрики ======

# Счетчик HTTP запросов
http_requests_total = Counter(
    'gateway_http_requests_total',
    'Total HTTP requests in Gateway',
    ['method', 'endpoint', 'status']
)

# Продолжительность HTTP запросов
http_request_duration_seconds = Histogram(
    'gateway_http_request_duration_seconds',
    'HTTP request latency in seconds',
    ['method', 'endpoint'],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 10.0)
)

# Активные запросы
http_requests_inprogress = Gauge(
    'gateway_http_requests_inprogress',
    'Number of HTTP requests in progress',
    ['method', 'endpoint']
)

# ====== Бизнес-метрики ======

# Загруженные изображения
images_uploaded_total = Counter(
    'gateway_images_uploaded_total',
    'Total number of images uploaded',
    ['user_id', 'status']  # status: success, error
)

# Размер загруженных изображений
image_upload_size_bytes = Histogram(
    'gateway_image_upload_size_bytes',
    'Size of uploaded images in bytes',
    buckets=(1024, 10240, 102400, 512000, 1024000, 5120000, 10240000, 52428800)  # 1KB to 50MB
)

# Время загрузки изображения
image_upload_duration_seconds = Histogram(
    'gateway_image_upload_duration_seconds',
    'Time spent uploading images',
    buckets=(0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0)
)

# Скачанные изображения
images_downloaded_total = Counter(
    'gateway_images_downloaded_total',
    'Total number of images downloaded',
    ['status']  # success, not_found, error
)

# Время скачивания изображения из MinIO
image_download_duration_seconds = Histogram(
    'gateway_image_download_duration_seconds',
    'Time spent downloading images from MinIO',
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)
)

# ====== Kafka метрики ======

# Отправленные сообщения в Kafka
kafka_messages_sent_total = Counter(
    'gateway_kafka_messages_sent_total',
    'Total messages sent to Kafka',
    ['topic', 'status']  # status: success, error
)

# Время отправки в Kafka
kafka_send_duration_seconds = Histogram(
    'gateway_kafka_send_duration_seconds',
    'Time spent sending messages to Kafka',
    ['topic'],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0)
)

# Размер сообщений Kafka
kafka_message_size_bytes = Histogram(
    'gateway_kafka_message_size_bytes',
    'Size of Kafka messages in bytes',
    ['topic'],
    buckets=(1024, 10240, 102400, 512000, 1024000, 5120000, 10240000)
)

# ====== MinIO метрики ======

# Операции с MinIO
minio_operations_total = Counter(
    'gateway_minio_operations_total',
    'Total MinIO operations',
    ['operation', 'status']  # operation: get, put; status: success, error
)

# Время операций MinIO
minio_operation_duration_seconds = Histogram(
    'gateway_minio_operation_duration_seconds',
    'Time spent on MinIO operations',
    ['operation'],  # get, put
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
)

# ====== База данных метрики ======

# Запросы к БД
db_queries_total = Counter(
    'gateway_db_queries_total',
    'Total database queries',
    ['operation', 'status']  # operation: create_image, get_images, get_user
)

# Время запросов к БД
db_query_duration_seconds = Histogram(
    'gateway_db_query_duration_seconds',
    'Database query duration',
    ['operation'],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0)
)

# ====== Аутентификация метрики ======

# JWT валидация
jwt_validation_total = Counter(
    'gateway_jwt_validation_total',
    'Total JWT validation attempts',
    ['status']  # success, invalid, expired
)

# Активные пользователи
active_users = Gauge(
    'gateway_active_users',
    'Number of currently active users'
)

# Запросы по пользователям
requests_by_user = Counter(
    'gateway_requests_by_user_total',
    'Total requests by user',
    ['user_id']
)

# ====== Информация о сервисе ======

app_info = Info('gateway_app_info', 'Gateway application information')
app_info.info({
    'version': os.getenv('APP_VERSION', '1.0.0'),
    'environment': os.getenv('ENVIRONMENT', 'development'),
    'python_version': os.getenv('PYTHON_VERSION', '3.11')
})


# ====== Middleware для автоматического сбора метрик ======

class PrometheusMiddleware(BaseHTTPMiddleware):
    """
    Middleware для автоматического сбора HTTP метрик
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        method = request.method
        # Получаем endpoint без параметров пути
        endpoint = request.url.path

        # Нормализуем endpoint (заменяем UUID и другие параметры)
        if '/images/' in endpoint and len(endpoint.split('/')) > 2:
            endpoint = '/images/{file_name}'

        # Увеличиваем счетчик активных запросов
        http_requests_inprogress.labels(method=method, endpoint=endpoint).inc()

        start_time = time.time()
        status_code = 500

        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception as e:
            status_code = 500
            raise
        finally:
            # Время выполнения
            duration = time.time() - start_time

            # Записываем метрики
            http_requests_total.labels(
                method=method,
                endpoint=endpoint,
                status=str(status_code)
            ).inc()

            http_request_duration_seconds.labels(
                method=method,
                endpoint=endpoint
            ).observe(duration)

            # Уменьшаем счетчик активных запросов
            http_requests_inprogress.labels(method=method, endpoint=endpoint).dec()


# ====== Декораторы для бизнес-метрик ======

def track_image_upload(func):
    """
    Декоратор для отслеживания загрузки изображений
    """
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        start_time = time.time()
        status = 'success'
        user_id = 'unknown'

        try:
            # Получаем user из kwargs если есть
            user = kwargs.get('user')
            if user:
                user_id = str(user.id)
                requests_by_user.labels(user_id=user_id).inc()

            result = await func(*args, **kwargs)
            return result
        except Exception as e:
            status = 'error'
            raise
        finally:
            duration = time.time() - start_time
            images_uploaded_total.labels(user_id=user_id, status=status).inc()
            image_upload_duration_seconds.observe(duration)

    return wrapper


def track_image_download(func):
    """
    Декоратор для отслеживания скачивания изображений
    """
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        start_time = time.time()
        status = 'success'

        try:
            result = await func(*args, **kwargs)
            return result
        except Exception as e:
            if 'not found' in str(e).lower():
                status = 'not_found'
            else:
                status = 'error'
            raise
        finally:
            duration = time.time() - start_time
            images_downloaded_total.labels(status=status).inc()
            image_download_duration_seconds.observe(duration)

    return wrapper


def track_kafka_send(topic: str):
    """
    Декоратор для отслеживания отправки в Kafka
    """
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            status = 'success'

            try:
                result = await func(*args, **kwargs)

                # Попытаемся получить размер сообщения
                if 'file' in kwargs:
                    import sys
                    message_size = sys.getsizeof(kwargs['file'])
                    kafka_message_size_bytes.labels(topic=topic).observe(message_size)

                return result
            except Exception as e:
                status = 'error'
                raise
            finally:
                duration = time.time() - start_time
                kafka_messages_sent_total.labels(topic=topic, status=status).inc()
                kafka_send_duration_seconds.labels(topic=topic).observe(duration)

        return wrapper
    return decorator


def track_minio_operation(operation: str):
    """
    Декоратор для отслеживания операций с MinIO
    """
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            status = 'success'

            try:
                result = await func(*args, **kwargs)
                return result
            except Exception as e:
                status = 'error'
                raise
            finally:
                duration = time.time() - start_time
                minio_operations_total.labels(operation=operation, status=status).inc()
                minio_operation_duration_seconds.labels(operation=operation).observe(duration)

        return wrapper
    return decorator


def track_db_query(operation: str):
    """
    Декоратор для отслеживания запросов к БД
    """
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            status = 'success'

            try:
                result = await func(*args, **kwargs)
                return result
            except Exception as e:
                status = 'error'
                raise
            finally:
                duration = time.time() - start_time
                db_queries_total.labels(operation=operation, status=status).inc()
                db_query_duration_seconds.labels(operation=operation).observe(duration)

        return wrapper
    return decorator


# ====== Утилиты ======

def track_jwt_validation(status: str):
    """
    Отследить попытку валидации JWT
    status: success, invalid, expired
    """
    jwt_validation_total.labels(status=status).inc()


def update_active_users(count: int):
    """
    Обновить количество активных пользователей
    """
    active_users.set(count)


def get_metrics():
    """
    Получить метрики в формате Prometheus
    """
    return generate_latest(REGISTRY)
