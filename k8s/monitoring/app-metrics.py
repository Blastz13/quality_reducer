"""
Интеграция Prometheus метрик в Python приложение
Библиотека: prometheus_client

Установка: pip install prometheus-client
"""

from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    Summary,
    Info,
    generate_latest,
    REGISTRY,
    multiprocess,
    CollectorRegistry
)
from flask import Flask, Response
import time
import functools
import os


# ====== Инициализация метрик ======

# Счетчики запросов
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

# Продолжительность запросов (гистограмма)
http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request latency in seconds',
    ['method', 'endpoint'],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0)
)

# Summary для более детальной статистики
http_request_duration_summary = Summary(
    'http_request_duration_summary_seconds',
    'Summary of HTTP request latencies',
    ['method', 'endpoint']
)

# Текущее количество активных запросов
http_requests_inprogress = Gauge(
    'http_requests_inprogress',
    'Number of HTTP requests in progress',
    ['method', 'endpoint']
)

# ====== Бизнес-метрики ======

# Счетчик обработанных изображений
images_processed_total = Counter(
    'images_processed_total',
    'Total number of images processed',
    ['quality', 'format', 'status']
)

# Размер обработанных изображений
image_size_bytes = Histogram(
    'image_size_bytes',
    'Image size in bytes',
    ['operation'],  # 'input' или 'output'
    buckets=(1024, 10240, 102400, 1024000, 10240000, 102400000)
)

# Время обработки изображений
image_processing_duration_seconds = Histogram(
    'image_processing_duration_seconds',
    'Time spent processing images',
    ['operation'],  # 'resize', 'compress', 'convert'
    buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0)
)

# Активные задачи обработки
active_processing_tasks = Gauge(
    'active_processing_tasks',
    'Number of active image processing tasks',
    ['task_type']
)

# Размер очереди
queue_size = Gauge(
    'queue_size',
    'Current size of processing queue',
    ['queue_name']
)

# Ошибки обработки
processing_errors_total = Counter(
    'processing_errors_total',
    'Total number of processing errors',
    ['error_type', 'operation']
)

# ====== Инфраструктурные метрики ======

# Информация о приложении
app_info = Info('app_info', 'Application information')
app_info.info({
    'version': os.getenv('APP_VERSION', '1.0.0'),
    'environment': os.getenv('ENVIRONMENT', 'development'),
    'python_version': os.getenv('PYTHON_VERSION', '3.11')
})

# Подключения к БД
db_connections = Gauge(
    'db_connections',
    'Number of database connections',
    ['pool', 'state']  # state: active, idle
)

# Размер кэша
cache_size_bytes = Gauge(
    'cache_size_bytes',
    'Cache size in bytes',
    ['cache_name']
)

# Попадания в кэш
cache_hits_total = Counter(
    'cache_hits_total',
    'Total cache hits',
    ['cache_name', 'result']  # result: hit, miss
)


# ====== Декораторы для автоматического сбора метрик ======

def track_request_metrics(endpoint=None):
    """
    Декоратор для автоматического отслеживания метрик HTTP запросов
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            method = 'GET'  # Получить из request в реальном приложении
            ep = endpoint or func.__name__

            # Увеличиваем счетчик активных запросов
            http_requests_inprogress.labels(method=method, endpoint=ep).inc()

            start_time = time.time()
            status = '200'

            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                status = '500'
                raise
            finally:
                # Время выполнения
                duration = time.time() - start_time

                # Записываем метрики
                http_requests_total.labels(method=method, endpoint=ep, status=status).inc()
                http_request_duration_seconds.labels(method=method, endpoint=ep).observe(duration)
                http_request_duration_summary.labels(method=method, endpoint=ep).observe(duration)
                http_requests_inprogress.labels(method=method, endpoint=ep).dec()

        return wrapper
    return decorator


def track_image_processing(operation):
    """
    Декоратор для отслеживания метрик обработки изображений
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Увеличиваем счетчик активных задач
            active_processing_tasks.labels(task_type=operation).inc()

            start_time = time.time()
            status = 'success'

            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                status = 'error'
                # Записываем тип ошибки
                error_type = type(e).__name__
                processing_errors_total.labels(
                    error_type=error_type,
                    operation=operation
                ).inc()
                raise
            finally:
                # Время обработки
                duration = time.time() - start_time
                image_processing_duration_seconds.labels(operation=operation).observe(duration)

                # Записываем результат обработки
                images_processed_total.labels(
                    quality='auto',  # получить из kwargs
                    format='jpeg',   # получить из kwargs
                    status=status
                ).inc()

                # Уменьшаем счетчик активных задач
                active_processing_tasks.labels(task_type=operation).dec()

        return wrapper
    return decorator


# ====== Flask интеграция ======

def create_metrics_app():
    """
    Создает Flask приложение с эндпоинтом метрик
    """
    app = Flask(__name__)

    @app.route('/metrics')
    def metrics():
        """
        Эндпоинт для Prometheus
        """
        return Response(generate_latest(REGISTRY), mimetype='text/plain')

    @app.route('/health')
    def health():
        """
        Health check эндпоинт
        """
        return {'status': 'healthy'}, 200

    @app.route('/ready')
    def ready():
        """
        Readiness probe эндпоинт
        """
        # Проверить подключения к БД, очередям и т.д.
        return {'status': 'ready'}, 200

    return app


# ====== Пример использования ======

@track_request_metrics(endpoint='process_image')
def process_image_endpoint():
    """
    Пример эндпоинта с метриками
    """
    # Имитация обработки
    process_image_task('resize')
    return {'status': 'ok'}


@track_image_processing(operation='resize')
def process_image_task(operation):
    """
    Пример функции обработки изображения
    """
    # Имитация работы
    time.sleep(0.1)

    # Записываем размер входного изображения
    image_size_bytes.labels(operation='input').observe(1024 * 500)  # 500KB

    # Имитация обработки...

    # Записываем размер выходного изображения
    image_size_bytes.labels(operation='output').observe(1024 * 200)  # 200KB

    return True


# ====== Multiprocess mode (для Gunicorn/uWSGI) ======

def setup_multiprocess_metrics():
    """
    Настройка метрик для multiprocess режима
    Необходимо для Gunicorn с несколькими worker'ами
    """
    # Установить переменную окружения
    # export PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus_multiproc

    if 'PROMETHEUS_MULTIPROC_DIR' in os.environ:
        prom_dir = os.environ['PROMETHEUS_MULTIPROC_DIR']

        # Очистить директорию при старте
        if os.path.exists(prom_dir):
            for f in os.listdir(prom_dir):
                os.remove(os.path.join(prom_dir, f))
        else:
            os.makedirs(prom_dir)

        # Использовать multiprocess registry
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)

        return registry

    return REGISTRY


# ====== Утилиты для обновления метрик ======

def update_queue_metrics(queue_name, size):
    """
    Обновить метрику размера очереди
    """
    queue_size.labels(queue_name=queue_name).set(size)


def update_db_metrics(pool_name, active_count, idle_count):
    """
    Обновить метрики подключений к БД
    """
    db_connections.labels(pool=pool_name, state='active').set(active_count)
    db_connections.labels(pool=pool_name, state='idle').set(idle_count)


def update_cache_metrics(cache_name, size_bytes, hit=False):
    """
    Обновить метрики кэша
    """
    cache_size_bytes.labels(cache_name=cache_name).set(size_bytes)
    result = 'hit' if hit else 'miss'
    cache_hits_total.labels(cache_name=cache_name, result=result).inc()


# ====== Запуск metrics сервера ======

if __name__ == '__main__':
    # Создать приложение
    app = create_metrics_app()

    # Запустить на отдельном порту для метрик
    app.run(host='0.0.0.0', port=8000)
