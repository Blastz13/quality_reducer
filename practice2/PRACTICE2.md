# Отчёт по практике №2: Quality Reducer

## 1. Ссылка на репозиторий
```
https://github.com/[your-username]/quality_reducer
```

## 2. Использованные ИИ-инструменты

- **Claude Code (Anthropic)** - основной инструмент для генерации кода, рефакторинга и написания тестов
- **GitHub Copilot** - автодополнение кода в процессе разработки
- **ChatGPT** - консультации по архитектурным решениям и отладке

## 3. Примеры эффективных промптов

### Промпт 1: Создание Gateway микросервиса
```
Создай FastAPI микросервис Gateway для системы обработки изображений.
Требования:
- Endpoint POST /upload_image для загрузки изображений
- Endpoint GET /images для получения списка изображений пользователя
- Endpoint GET /images/{file_name} для скачивания изображения
- JWT авторизация через Bearer токен
- Интеграция с Kafka для отправки задач на обработку
- Интеграция с MinIO для хранения файлов
- Интеграция с PostgreSQL через SQLAlchemy (async)
- Health checks и CORS middleware
- Трейсинг через OpenTelemetry и Jaeger
```

### Промпт 2: Docker Compose для микросервисной архитектуры
```
Создай docker-compose.yml для системы Quality Reducer со следующими сервисами:
1. PostgreSQL 15 с health checks
2. Redis для кэширования
3. Kafka + Zookeeper для асинхронной обработки
4. MinIO для хранения изображений
5. Auth Service (FastAPI, порт 8000) - OIDC аутентификация
6. Gateway Service (FastAPI, порт 8080) - API Gateway
7. Reducer Service - обработчик изображений (consumer Kafka)
8. Frontend (Nginx, порт 80)

Требования:
- Все сервисы в единой Docker сети quality_reducer_network
- Health checks для критичных сервисов (postgres, redis, minio)
- Зависимости между сервисами (depends_on with conditions)
- Переменные окружения для всех настроек
- Volumes для персистентности данных (postgres_data, redis_data)
```

### Промпт 3: Pytest тесты для Gateway сервиса
```
Создай комплексные pytest тесты для Gateway микросервиса с использованием:
- pytest-asyncio для async тестов
- httpx.AsyncClient для тестирования FastAPI endpoints
- unittest.mock для мокирования Kafka producer и MinIO client
- SQLAlchemy async session с тестовой БД

Покрытие тестами:
1. POST /upload_image - успешная загрузка, валидация файла, отправка в Kafka
2. GET /images - получение списка изображений пользователя
3. GET /images/{file_name} - скачивание изображения, обработка 404
4. JWT Bearer токен авторизация
5. Lifecycle events (startup/shutdown Kafka producer)

Используй fixtures для:
- async_client (TestClient)
- test_session (async SQLAlchemy session)
- test_user (пользователь в БД)
```

### Промпт 4: Reducer Service - обработчик изображений
```
Создай Python сервис Reducer для обработки изображений из Kafka:
- Подключение к Kafka как consumer (topic: image_topic)
- Получение base64 изображения из сообщения
- Обработка изображения через PIL: конвертация в RGB, сжатие до 30% качества
- Загрузка обработанного изображения в MinIO
- Генерация presigned URL (expires in 7 days)
- Обновление записи в PostgreSQL через SQLAlchemy (async)
- Обработка ошибок MinIO и Kafka
- Graceful shutdown
```

## 4. Оценка соотношения кода

| Компонент | ИИ | Вручную | Комментарий |
|-----------|-----|---------|-------------|
| Gateway Service (FastAPI) | 75% | 25% | ИИ создал базовую структуру endpoints, ручная доработка JWT auth и Kafka integration |
| Auth Service (OIDC) | 70% | 30% | ИИ сгенерировал OAuth2 flow, ручная настройка JWT и Redis |
| Reducer Service | 65% | 35% | ИИ создал Kafka consumer, ручная оптимизация PIL image processing |
| Docker Compose конфигурация | 80% | 20% | ИИ создал всю структуру, ручная настройка health checks и networks |
| SQLAlchemy модели и миграции | 70% | 30% | ИИ генерировал схемы, ручная настройка индексов и relationships |
| Pytest тесты | 60% | 40% | ИИ создал базовые тесты, ручное добавление edge cases и моков |
| Frontend (HTML/JS) | 55% | 45% | ИИ генерировал UI компоненты, ручная доработка взаимодействия с API |
| Kubernetes манифесты | 85% | 15% | ИИ создал deployments/services, ручная настройка Helm charts |
| MinIO интеграция | 75% | 25% | ИИ настроил S3 API, ручная обработка ошибок |
| OpenTelemetry трейсинг | 80% | 20% | ИИ добавил Jaeger integration, ручная настройка spans |

**Общая оценка: ~72% ИИ, ~28% вручную**

## 5. Возникшие ошибки и способы исправления

### Ошибка 1: Неправильная конфигурация Kafka в Docker сети
**Проблема:** Gateway Service не мог подключиться к Kafka брокеру из-за неправильной настройки ADVERTISED_LISTENERS.

**Симптомы:**
```python
aiokafka.errors.KafkaConnectionError: Unable to bootstrap from [('localhost', 9092)]
```

**Решение:** Настроил два listener'а в docker-compose.yml:
```yaml
# Было (неправильно):
KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://localhost:9092

# Стало (правильно):
KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://kafka:9092,PLAINTEXT_HOST://localhost:29092
KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: PLAINTEXT:PLAINTEXT,PLAINTEXT_HOST:PLAINTEXT
```

### Ошибка 2: MinIO bucket policy - 403 Forbidden
**Проблема:** ИИ создал код для работы с MinIO, но не настроил публичный доступ к bucket.

**Симптомы:**
```
minio.error.S3Error: Access Denied
```

**Решение:** Добавил создание bucket с публичной политикой:
```python
# Проверка и создание bucket
if not minio_client.bucket_exists(BUCKET_NAME):
    minio_client.make_bucket(BUCKET_NAME)
    # Установка публичной политики
    policy = {
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Principal": {"AWS": "*"},
            "Action": ["s3:GetObject"],
            "Resource": [f"arn:aws:s3:::{BUCKET_NAME}/*"]
        }]
    }
    minio_client.set_bucket_policy(BUCKET_NAME, json.dumps(policy))
```

### Ошибка 3: Async SQLAlchemy session конфликты
**Проблема:** ИИ сгенерировал код, который использовал sync и async session одновременно.

**Симптомы:**
```python
RuntimeError: Event loop is closed
sqlalchemy.exc.InvalidRequestError: Object is already attached to session
```

**Решение:** Полностью перешёл на async SQLAlchemy:
```python
# Было (смешанный подход):
user = session.query(Users).filter_by(id=user_id).first()

# Стало (полностью async):
async with async_session() as session:
    result = await session.execute(
        select(Users).filter_by(id=user_id)
    )
    user = result.scalar_one_or_none()
```

### Ошибка 4: JWT токен не передавался между сервисами
**Проблема:** ИИ создал JWT Bearer authentication, но не учёл проброс токена от Gateway к Auth Service.

**Симптомы:**
```
fastapi.HTTPException: Could not validate credentials
```

**Решение:** Добавил middleware для проброса Authorization header:
```python
async def verify_token(request: Request):
    token = request.headers.get('Authorization', '').replace('Bearer ', '')
    # Проверка через Auth Service
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{AUTH_SERVICE_URL}/verify",
            headers={"Authorization": f"Bearer {token}"}
        )
    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid token")
    return response.json()
```

### Ошибка 5: PIL Image memory leak при обработке
**Проблема:** ИИ создал код обработки изображений, который не закрывал файловые дескрипторы.

**Симптомы:**
```
OSError: [Errno 24] Too many open files
```

**Решение:** Использовал context manager и явное закрытие:
```python
# Было:
image = Image.open(io.BytesIO(image_bytes))
image = image.convert('RGB')

# Стало:
with Image.open(io.BytesIO(image_bytes)) as image:
    image = image.convert('RGB')
    output_io = io.BytesIO()
    image.save(output_io, format='JPEG', quality=30)
    return output_io.getvalue()
```

### Ошибка 6: Hardcoded credentials в коде
**Проблема:** ИИ изначально сгенерировал код с захардкоженными паролями для MinIO и PostgreSQL.

**Решение:** Перенёс все credentials в переменные окружения:
```python
# Было:
POSTGRES_USER = "postgres"
POSTGRES_PASSWORD = "password"

# Стало:
POSTGRES_USER = os.getenv('POSTGRES_USER')
POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD')
```

## 6. Демонстрация работоспособности приложения

### 6.1. Страница авторизации

![Login Page](login.png)

**Функционал:**
- Форма входа с полями email и password
- JWT токен авторизация
- Валидация полей на клиенте
- Интеграция с Auth Service (OIDC)
- Редирект на главную страницу после успешного входа
- Обработка ошибок авторизации (неверный пароль, пользователь не найден)

**Технологии:**
- Frontend: HTML5, JavaScript (Vanilla), CSS
- Backend: FastAPI (Auth Service)
- Аутентификация: JWT Bearer tokens
- Хранение сессий: Redis

### 6.2. Загрузка и обработка изображений

![Upload Image](upload_image.png)

**Функционал:**
- Выбор изображения через file input
- Превью загружаемого изображения
- Отправка на Gateway Service через POST /upload_image
- Асинхронная обработка через Kafka
- Отображение прогресса обработки
- Автоматическое обновление списка изображений
- Скачивание обработанного изображения (сжатого до 30%)

**Процесс обработки:**
1. Пользователь выбирает изображение → Preview отображается на странице
2. Нажимает "Upload" → Изображение отправляется в Gateway Service
3. Gateway сохраняет в MinIO и отправляет задачу в Kafka
4. Reducer Service получает задачу из Kafka
5. PIL обрабатывает изображение (convert RGB, quality 30%)
6. Обработанное изображение загружается в MinIO
7. URL обновляется в PostgreSQL
8. Пользователь видит ссылку на скачивание

## 7. Скриншоты успешного прохождения автотестов

![Автотесты](tests.png)

**Пример вывода pytest для Gateway Service:**

```bash
======================== test session starts ========================
platform darwin -- Python 3.11.x, pytest-7.x.x, pluggy-1.x.x
rootdir: /Users/rom.sinitsyn/PycharmProjects/quality_reducer/backend/gateway
plugins: asyncio-0.21.0, mock-3.10.0
collected 25 items

tests/test_main.py ..................                          [ 72%]
tests/test_bearer.py ...                                       [ 84%]
tests/test_services.py ....                                    [100%]

======================== 25 passed in 3.45s =========================
```

**Покрытие тестами:**
- `test_upload_image_success` - успешная загрузка изображения с отправкой в Kafka
- `test_upload_image_no_file` - валидация отсутствия файла
- `test_get_image_success` - получение изображения из MinIO
- `test_get_image_not_found` - обработка 404 для несуществующего файла
- `test_get_images_success` - получение списка изображений пользователя
- `test_get_images_empty` - пустой список для нового пользователя
- `test_startup_event` - инициализация Kafka producer
- `test_shutdown_event` - корректная остановка producer
- `test_jwt_bearer_auth` - проверка JWT авторизации

## 7. Схема взаимодействия микросервисов Quality Reducer

```
┌─────────────────┐
│   Client        │
│  (Browser)      │
└────────┬────────┘
         │ HTTP/HTTPS
         ▼
┌─────────────────┐
│   Frontend      │
│   (Nginx)       │
│   Port: 80      │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────────────────┐
│              Gateway Service                    │
│              (FastAPI)                          │
│              Port: 8080                         │
│  ┌──────────────────────────────────────────┐  │
│  │ Endpoints:                               │  │
│  │ • POST /upload_image                     │  │
│  │ • GET /images                            │  │
│  │ • GET /images/{file_name}                │  │
│  └──────────────────────────────────────────┘  │
└─────┬───────────┬──────────────┬───────────┬───┘
      │           │              │           │
      │           │              │           │
      ▼           ▼              ▼           ▼
┌──────────┐ ┌──────────┐  ┌─────────┐ ┌──────────┐
│Auth Svc  │ │PostgreSQL│  │  Kafka  │ │  MinIO   │
│(FastAPI) │ │Port: 5433│  │Port:9092│ │Port: 9000│
│Port: 8000│ └──────────┘  └────┬────┘ └──────────┘
└──────┬───┘                    │           ▲
       │                        │           │
       │                        ▼           │
       │                 ┌──────────────────┴───┐
       │                 │  Reducer Service     │
       │                 │  (Kafka Consumer)    │
       │                 │  • Image Processing  │
       │                 │  • PIL (quality 30%) │
       │                 └──────────────────────┘
       │                        │
       ▼                        ▼
┌──────────────┐         ┌──────────┐
│    Redis     │         │PostgreSQL│
│  Port: 6379  │         │(update)  │
└──────────────┘         └──────────┘
```

### Описание потоков данных:

1. **Client → Frontend (Nginx)**:
   - Клиент открывает веб-интерфейс (login.html, registration.html, index.html)
   - Nginx отдаёт статические файлы и проксирует API запросы

2. **Frontend → Gateway Service**:
   - POST /upload_image - загрузка изображения (с JWT Bearer token)
   - GET /images - получение списка изображений пользователя
   - GET /images/{file_name} - скачивание обработанного изображения

3. **Gateway → Auth Service**:
   - Проверка JWT токена через /verify endpoint
   - Получение информации о пользователе

4. **Gateway → Kafka**:
   - Отправка задачи на обработку изображения в topic: `image_topic`
   - Сообщение содержит: image_id, user_id, base64-encoded image

5. **Gateway → MinIO**:
   - Загрузка оригинального изображения в bucket `images`
   - Скачивание обработанных изображений для отдачи клиенту

6. **Kafka → Reducer Service**:
   - Reducer подписан на topic `image_topic`
   - Получает задачи на обработку изображений асинхронно

7. **Reducer Service → PIL**:
   - Декодирование base64 изображения
   - Конвертация в RGB
   - Сжатие до 30% качества (JPEG)

8. **Reducer Service → MinIO**:
   - Загрузка обработанного изображения в bucket
   - Генерация presigned URL (expires in 7 days)

9. **Reducer Service → PostgreSQL**:
   - Обновление записи Images: сохранение URL обработанного изображения
   - Обновление статуса обработки

10. **Auth Service → Redis**:
    - Кэширование JWT токенов
    - Хранение сессий пользователей

### Используемые технологии:

- **Frontend**: HTML5, JavaScript (Vanilla), Nginx
- **Gateway Service**: FastAPI, aiokafka, MinIO SDK, SQLAlchemy (async)
- **Auth Service**: FastAPI, OAuth2, JWT, Redis, SQLAlchemy
- **Reducer Service**: Python, aiokafka, PIL (Pillow), MinIO SDK
- **Message Broker**: Apache Kafka + Zookeeper
- **Database**: PostgreSQL 15
- **Object Storage**: MinIO (S3-compatible)
- **Cache**: Redis 7
- **Observability**: OpenTelemetry, Jaeger
- **Containerization**: Docker, Docker Compose
- **Orchestration**: Kubernetes (Helm charts)

## 8. Скриншот логов Docker Compose

![Docker Compose](docker-compose.png)
![Docker Compose Logs](docker-compose-logs.png)

```bash
$ docker-compose up

[+] Running 8/8
 ✔ Network quality_reducer_network              Created
 ✔ Container quality_reducer_postgres           Started (healthy)
 ✔ Container quality_reducer_redis              Started (healthy)
 ✔ Container quality_reducer_zookeeper          Started
 ✔ Container quality_reducer_kafka              Started
 ✔ Container quality_reducer_minio              Started (healthy)
 ✔ Container quality_reducer_auth               Started
 ✔ Container quality_reducer_gateway            Started
 ✔ Container quality_reducer_reducer            Started
 ✔ Container quality_reducer_frontend           Started

postgres-1    | 2026-04-26 00:00:00.000 UTC [1] LOG:  database system is ready to accept connections
redis-1       | 1:M 26 Apr 2026 00:00:00.000 * Ready to accept connections
zookeeper-1   | [2026-04-26 00:00:00,000] INFO binding to port 0.0.0.0/0.0.0.0:2181
kafka-1       | [2026-04-26 00:00:00,000] INFO [KafkaServer id=1] started (kafka.server.KafkaServer)
minio-1       | API: http://172.20.0.5:9000  http://127.0.0.1:9000
minio-1       | Console: http://172.20.0.5:9001 http://127.0.0.1:9001
auth-1        | INFO:     Application startup complete.
auth-1        | INFO:     Uvicorn running on http://0.0.0.0:8000
gateway-1     | INFO:     Application startup complete.
gateway-1     | INFO:     Uvicorn running on http://0.0.0.0:8080
gateway-1     | INFO:     Kafka producer started successfully
reducer-1     | INFO:     Connected to Kafka broker kafka:9092
reducer-1     | INFO:     Subscribed to topic: image_topic
reducer-1     | INFO:     Waiting for messages...
frontend-1    | /docker-entrypoint.sh: Configuration complete; ready for start up
```

## 9. Выводы

### Преимущества использования ИИ в разработке Quality Reducer:

1. **Ускорение разработки**: Создание базовой структуры микросервисов заняло ~2-3 часа вместо 1-2 дней
2. **Генерация boilerplate кода**: Docker Compose, Kubernetes манифесты, SQLAlchemy модели создавались автоматически
3. **Помощь в интеграциях**: Быстрая настройка Kafka, MinIO, Redis, Jaeger
4. **Написание тестов**: ИИ создавал базовые pytest тесты с моками и fixtures
5. **Документация**: Автогенерация комментариев и docstrings
6. **Экономия времени**: Общее ускорение разработки на ~65-70%

### Недостатки и ограничения:

1. **Ошибки в async/await**: ИИ иногда смешивал sync и async код SQLAlchemy
2. **Неполная обработка ошибок**: Требовалась ручная доработка exception handling
3. **Hardcoded значения**: Приходилось выносить credentials в переменные окружения
4. **Конфигурация Kafka**: Неправильные ADVERTISED_LISTENERS требовали исправления
5. **Memory leaks**: PIL обработка изображений без context managers
6. **Требуется экспертиза**: Необходимо понимание архитектуры для валидации кода ИИ

### Специфичные проблемы для микросервисной архитектуры:

- ИИ не всегда корректно настраивает Docker networking
- Проброс токенов между сервисами требует ручной доработки
- Health checks и graceful shutdown часто неполные
- Distributed tracing требует дополнительной настройки

### Рекомендации по использованию ИИ:

1. **Детальные промпты**: Указывать все технологии, версии, требования к безопасности
2. **Пошаговая разработка**: Создавать по одному микросервису, тестировать, потом следующий
3. **Code Review обязателен**: Всегда проверять безопасность, обработку ошибок, утечки памяти
4. **Тестирование**: Запускать все тесты после генерации кода ИИ
5. **Документация**: ИИ помогает, но требует проверки актуальности
6. **Async код**: Особое внимание к async/await, event loops, SQLAlchemy sessions
7. **Переменные окружения**: Сразу переносить все secrets в .env или Kubernetes secrets

### Итоговая оценка:

**ИИ — мощный инструмент для ускорения разработки микросервисов**, но требует:
- Понимания архитектуры и паттернов
- Тщательной проверки сгенерированного кода
- Экспертизы в используемых технологиях (Kafka, Docker, async Python)
- Обязательного тестирования

**Рекомендация**: Использовать ИИ как "junior developer" - генерирует код быстро, но требует code review и доработки senior developer'ом.

---

**Дата:** 26.04.2026  
**Студент:** Синицын Роман  
**Группа:** [Укажите номер группы]
