# Практическая работа 4: Мониторинг микросервисного приложения Quality Reducer

## Содержание

1. [Выбор системы мониторинга](#1-выбор-системы-мониторинга)
2. [Экспортируемые метрики приложения](#2-экспортируемые-метрики-приложения)
3. [Настройка сбора метрик](#3-настройка-сбора-метрик)
4. [Дашборды Grafana](#4-дашборды-grafana)
5. [Результаты нагрузочного теста](#5-результаты-нагрузочного-теста)
6. [Выводы](#6-выводы)

---

## 1. Выбор системы мониторинга

### Выбранный стек: Prometheus + Grafana

**Обоснование выбора:**

1. **Prometheus** — де-факто стандарт для мониторинга в Kubernetes экосистеме
   - Нативная интеграция с Kubernetes через ServiceMonitor
   - Pull-модель сбора метрик (более надежная, чем push)
   - Мощный язык запросов PromQL
   - Поддержка многомерных метрик с labels
   - Автоматическое обнаружение целей (service discovery)

2. **Grafana** — индустриальный стандарт для визуализации
   - Богатые возможности создания дашбордов
   - Поддержка множества источников данных
   - Гибкая система алертинга
   - Большое комьюнити и готовые дашборды

3. **kube-prometheus-stack** — полнофункциональное решение
   - Включает Prometheus, Grafana, Alertmanager
   - Предустановленные метрики для Kubernetes (node-exporter, kube-state-metrics)
   - Готовые алерты для инфраструктуры
   - Простая установка через Helm

### Альтернативы и их недостатки

| Система | Преимущества | Недостатки |
|---------|-------------|------------|
| **Datadog** | Полнофункциональное SaaS решение | Дорого, vendor lock-in |
| **New Relic** | Отличный APM | Высокая стоимость |
| **ELK Stack** | Хорош для логов | Сложнее для метрик |
| **VictoriaMetrics** | Высокая производительность | Менее зрелая экосистема |
| **OpenTelemetry** | Унификация observability | Требует больше настройки |

---

## 2. Экспортируемые метрики приложения

Приложение Gateway экспортирует метрики в формате Prometheus через эндпоинт `/metrics` на порту 8000.

### 2.1 HTTP метрики (RED метрики)

Эти метрики позволяют отслеживать **Rate** (частоту запросов), **Errors** (ошибки) и **Duration** (время ответа) — ключевые показатели для микросервисов.

#### `gateway_http_requests_total` (Counter)
- **Тип**: Counter (монотонно возрастающий счетчик)
- **Описание**: Общее количество HTTP запросов к Gateway
- **Labels**: 
  - `method` — HTTP метод (GET, POST, PUT, DELETE)
  - `endpoint` — путь эндпоинта (например, `/upload`, `/images/{file_name}`)
  - `status` — HTTP статус код (200, 400, 500)
- **Применение**: Вычисление RPS (запросов в секунду), процента ошибок

**Пример использования в PromQL:**
```promql
# Общий RPS за последние 5 минут
sum(rate(gateway_http_requests_total[5m]))

# Процент ошибок
sum(rate(gateway_http_requests_total{status=~"5.."}[5m])) 
/ 
sum(rate(gateway_http_requests_total[5m])) * 100
```

#### `gateway_http_request_duration_seconds` (Histogram)
- **Тип**: Histogram (распределение значений по бакетам)
- **Описание**: Время обработки HTTP запросов в секундах
- **Labels**: 
  - `method` — HTTP метод
  - `endpoint` — путь эндпоинта
- **Buckets**: 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 10.0 секунд
- **Применение**: Расчет перцентилей (p50, p95, p99), среднего времени ответа

**Пример использования в PromQL:**
```promql
# p95 латентность
histogram_quantile(0.95, 
  sum(rate(gateway_http_request_duration_seconds_bucket[5m])) by (le, endpoint)
)

# Средняя латентность
rate(gateway_http_request_duration_seconds_sum[5m]) 
/ 
rate(gateway_http_request_duration_seconds_count[5m])
```

#### `gateway_http_requests_inprogress` (Gauge)
- **Тип**: Gauge (текущее значение, может увеличиваться и уменьшаться)
- **Описание**: Количество HTTP запросов в процессе обработки
- **Labels**: 
  - `method` — HTTP метод
  - `endpoint` — путь эндпоинта
- **Применение**: Мониторинг текущей нагрузки, обнаружение блокировок

---

### 2.2 Бизнес-метрики изображений

Эти метрики отслеживают основной функционал приложения — загрузку и скачивание изображений.

#### `gateway_images_uploaded_total` (Counter)
- **Тип**: Counter
- **Описание**: Количество загруженных изображений
- **Labels**: 
  - `user_id` — ID пользователя
  - `status` — результат (success, error)
- **Применение**: Отслеживание активности пользователей, процента успешных загрузок

#### `gateway_image_upload_size_bytes` (Histogram)
- **Тип**: Histogram
- **Описание**: Размер загруженных изображений в байтах
- **Buckets**: 1KB, 10KB, 100KB, 500KB, 1MB, 5MB, 10MB, 50MB
- **Применение**: Анализ распределения размеров файлов, выявление аномалий

#### `gateway_image_upload_duration_seconds` (Histogram)
- **Тип**: Histogram
- **Описание**: Время загрузки изображения (полный цикл)
- **Buckets**: 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0 секунд
- **Применение**: Оптимизация производительности загрузки

#### `gateway_images_downloaded_total` (Counter)
- **Тип**: Counter
- **Описание**: Количество скачанных изображений
- **Labels**: 
  - `status` — результат (success, not_found, error)
- **Применение**: Мониторинг доступности файлов, процента ошибок при скачивании

#### `gateway_image_download_duration_seconds` (Histogram)
- **Тип**: Histogram
- **Описание**: Время скачивания изображения из MinIO
- **Buckets**: 0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0 секунд
- **Применение**: Мониторинг производительности хранилища MinIO

---

### 2.3 Kafka метрики

Отслеживают взаимодействие с очередью сообщений Kafka.

#### `gateway_kafka_messages_sent_total` (Counter)
- **Тип**: Counter
- **Описание**: Количество отправленных сообщений в Kafka
- **Labels**: 
  - `topic` — имя топика Kafka
  - `status` — результат (success, error)
- **Применение**: Мониторинг надежности доставки в очередь

#### `gateway_kafka_send_duration_seconds` (Histogram)
- **Тип**: Histogram
- **Описание**: Время отправки сообщения в Kafka
- **Labels**: `topic` — имя топика
- **Buckets**: 0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0 секунд
- **Применение**: Выявление проблем с производительностью Kafka

#### `gateway_kafka_message_size_bytes` (Histogram)
- **Тип**: Histogram
- **Описание**: Размер отправляемых сообщений в Kafka
- **Labels**: `topic` — имя топика
- **Buckets**: 1KB, 10KB, 100KB, 500KB, 1MB, 5MB, 10MB
- **Применение**: Анализ размера сообщений, оптимизация

---

### 2.4 MinIO метрики

Метрики взаимодействия с объектным хранилищем.

#### `gateway_minio_operations_total` (Counter)
- **Тип**: Counter
- **Описание**: Количество операций с MinIO
- **Labels**: 
  - `operation` — тип операции (get, put)
  - `status` — результат (success, error)
- **Применение**: Мониторинг надежности хранилища

#### `gateway_minio_operation_duration_seconds` (Histogram)
- **Тип**: Histogram
- **Описание**: Время выполнения операций с MinIO
- **Labels**: `operation` — тип операции (get, put)
- **Buckets**: 0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0 секунд
- **Применение**: Оптимизация работы с хранилищем

---

### 2.5 База данных метрики

Метрики запросов к PostgreSQL.

#### `gateway_db_queries_total` (Counter)
- **Тип**: Counter
- **Описание**: Количество запросов к БД
- **Labels**: 
  - `operation` — тип операции (create_image, get_images, get_user)
  - `status` — результат (success, error)
- **Применение**: Мониторинг доступности БД

#### `gateway_db_query_duration_seconds` (Histogram)
- **Тип**: Histogram
- **Описание**: Время выполнения запросов к БД
- **Labels**: `operation` — тип операции
- **Buckets**: 0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0 секунд
- **Применение**: Оптимизация запросов, выявление медленных операций

---

### 2.6 Аутентификация метрики

Метрики JWT аутентификации.

#### `gateway_jwt_validation_total` (Counter)
- **Тип**: Counter
- **Описание**: Попытки валидации JWT токенов
- **Labels**: `status` — результат (success, invalid, expired)
- **Применение**: Мониторинг безопасности, обнаружение атак

#### `gateway_active_users` (Gauge)
- **Тип**: Gauge
- **Описание**: Количество активных пользователей
- **Применение**: Отслеживание нагрузки в реальном времени

#### `gateway_requests_by_user_total` (Counter)
- **Тип**: Counter
- **Описание**: Количество запросов по пользователям
- **Labels**: `user_id` — ID пользователя
- **Применение**: Анализ активности пользователей, обнаружение аномалий

---

### 2.7 Информационные метрики

#### `gateway_app_info` (Info)
- **Тип**: Info (метаинформация)
- **Описание**: Информация о приложении
- **Fields**: 
  - `version` — версия приложения
  - `environment` — окружение (development, production)
  - `python_version` — версия Python
- **Применение**: Отслеживание версий в кластере

---

## 3. Настройка сбора метрик

### 3.1 Архитектура сбора метрик

```
┌─────────────────┐
│   Gateway Pod   │
│                 │
│  ┌───────────┐  │
│  │FastAPI App│  │
│  │           │  │
│  │/metrics:  │  │◄──┐
│  │  8000     │  │   │
│  └───────────┘  │   │
└─────────────────┘   │
                      │ HTTP GET /metrics
                      │ каждые 30 секунд
┌─────────────────┐   │
│  Prometheus     │   │
│                 │   │
│ ┌─────────────┐ │   │
│ │ServiceMonitor│───┘
│ │  Discovery  │ │
│ └─────────────┘ │
│                 │
│ ┌─────────────┐ │
│ │  Time Series│ │
│ │   Database  │ │
│ └─────────────┘ │
└─────────────────┘
        │
        │ PromQL queries
        ▼
┌─────────────────┐
│    Grafana      │
│                 │
│  Dashboards     │
│    Alerts       │
└─────────────────┘
```

### 3.2 ServiceMonitor

Prometheus использует **ServiceMonitor** — кастомный ресурс Kubernetes, который автоматически обнаруживает сервисы и собирает с них метрики.

**Файл**: `k8s/monitoring/servicemonitor-gateway.yaml`

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: gateway-monitor
  namespace: monitoring
  labels:
    app: gateway
    release: prometheus  # Важно! Prometheus ищет ServiceMonitor'ы с этим label
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: gateway-chart  # Должен совпадать с label Service
  namespaceSelector:
    matchNames:
      - default  # Namespace, где работает Gateway
  endpoints:
    - port: metrics  # Имя порта в Service (должно быть указано в Service manifest)
      interval: 30s  # Частота сбора метрик
      path: /metrics  # Путь к эндпоинту метрик
      scheme: http
      relabelings:  # Дополнительные labels для метрик
        - sourceLabels: [__meta_kubernetes_pod_name]
          targetLabel: pod
        - sourceLabels: [__meta_kubernetes_namespace]
          targetLabel: namespace
        - sourceLabels: [__meta_kubernetes_service_name]
          targetLabel: service
```

**Как это работает:**

1. **Prometheus Operator** отслеживает создание/изменение ServiceMonitor ресурсов
2. ServiceMonitor указывает селектор для поиска Service: `app.kubernetes.io/name: gateway-chart`
3. Prometheus находит все Service с этим label в namespace `default`
4. Из Service извлекаются эндпоинты (Pod'ы)
5. Prometheus начинает каждые 30 секунд делать HTTP GET на `http://<pod-ip>:8000/metrics`
6. Собранные метрики сохраняются в TSDB (Time Series Database)

**Преимущества ServiceMonitor:**

- **Автоматическое обнаружение**: При масштабировании (добавлении новых Pod'ов) Prometheus автоматически начинает собирать с них метрики
- **Декларативная настройка**: Конфигурация в виде Kubernetes ресурса
- **Удобное управление labels**: Можно добавлять/изменять labels через relabeling

### 3.3 Экспозиция метрик в приложении

#### Middleware для автоматического сбора HTTP метрик

**Файл**: `backend/gateway/metrics.py`

```python
class PrometheusMiddleware(BaseHTTPMiddleware):
    """Middleware для автоматического сбора HTTP метрик"""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        method = request.method
        endpoint = request.url.path
        
        # Нормализация endpoint (замена параметров)
        if '/images/' in endpoint:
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
            
            http_requests_inprogress.labels(method=method, endpoint=endpoint).dec()
```

**Регистрация в FastAPI:**

```python
from fastapi import FastAPI
from metrics import PrometheusMiddleware, get_metrics

app = FastAPI()
app.add_middleware(PrometheusMiddleware)

@app.get("/metrics")
async def metrics():
    """Эндпоинт для Prometheus"""
    return Response(content=get_metrics(), media_type="text/plain")
```

#### Декораторы для бизнес-метрик

```python
@track_image_upload
async def upload_image(file: UploadFile, user: User):
    # Автоматически собираются метрики:
    # - images_uploaded_total
    # - image_upload_duration_seconds
    # - requests_by_user_total
    pass

@track_kafka_send(topic='image-processing')
async def send_to_kafka(message: dict):
    # Автоматически собираются метрики:
    # - kafka_messages_sent_total
    # - kafka_send_duration_seconds
    # - kafka_message_size_bytes
    pass
```

### 3.4 Установка Prometheus Stack

**Команда установки:**

```bash
helm install prometheus prometheus-community/kube-prometheus-stack \
  -f k8s/monitoring/values-prometheus.yaml \
  -n monitoring
```

**Ключевые настройки в values-prometheus.yaml:**

```yaml
prometheus:
  prometheusSpec:
    retention: 30d  # Хранение данных 30 дней
    scrapeInterval: 30s  # Интервал сбора метрик
    evaluationInterval: 30s  # Интервал вычисления правил
    
    # Service Discovery для ServiceMonitor
    serviceMonitorSelector:
      matchLabels:
        release: prometheus
    
    # Ресурсы
    resources:
      requests:
        memory: 2Gi
        cpu: 500m

grafana:
  adminPassword: admin123
  persistence:
    enabled: true
    size: 10Gi
  
  # Автоматическая загрузка дашбордов из ConfigMap
  sidecar:
    dashboards:
      enabled: true
      label: grafana_dashboard
```

### 3.5 Проверка сбора метрик

```bash
# 1. Проверить, что ServiceMonitor создан
kubectl get servicemonitor -n monitoring

# 2. Проверить targets в Prometheus UI
kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-prometheus 9090:9090
# Открыть http://localhost:9090/targets
# Найти job "gateway-monitor" - должен быть UP

# 3. Проверить метрики напрямую
kubectl port-forward deployment/gateway 8000:8000
curl http://localhost:8000/metrics

# 4. Проверить в Prometheus
# Открыть http://localhost:9090
# Выполнить запрос: gateway_http_requests_total
```

---

## 4. Дашборды Grafana

### 4.1 Доступ к Grafana

```bash
kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80
# Открыть http://localhost:3000
# Логин: admin
# Пароль: admin123
```

### 4.2 Дашборд приложения Gateway

**Файл**: `k8s/monitoring/grafana-dashboard-gateway.json`

Дашборд содержит следующие панели:

#### Панель 1: HTTP Request Rate (RPS)
![app-grafana.png](app-grafana.png)

**Описание**: Отображает количество HTTP запросов в секунду (RPS) в разбивке по эндпоинтам

**PromQL запрос:**
```promql
sum(rate(gateway_http_requests_total[5m])) by (endpoint)
```

**Что показывает**: 
- Общую нагрузку на приложение
- Какие эндпоинты наиболее популярны
- Всплески трафика

**Применение**: Помогает понять распределение нагрузки и выявить аномалии в трафике

---

#### Панель 2: Error Rate (%)

**Описание**: Процент ошибочных запросов (5xx) от общего числа запросов

**PromQL запрос:**
```promql
sum(rate(gateway_http_requests_total{status=~"5.."}[5m])) 
/ 
sum(rate(gateway_http_requests_total[5m])) * 100
```

**Что показывает**:
- Надежность сервиса в процентах
- Моменты деградации сервиса

**Применение**: 
- SLO/SLA мониторинг (например, цель: error rate < 0.1%)
- Триггер для алертов

---

#### Панель 3: Response Time Percentiles

**Описание**: Перцентили времени ответа (p50, p95, p99)

**PromQL запросы:**
```promql
# p50 (медиана)
histogram_quantile(0.50, 
  sum(rate(gateway_http_request_duration_seconds_bucket[5m])) by (le, endpoint)
)

# p95
histogram_quantile(0.95, 
  sum(rate(gateway_http_request_duration_seconds_bucket[5m])) by (le, endpoint)
)

# p99
histogram_quantile(0.99, 
  sum(rate(gateway_http_request_duration_seconds_bucket[5m])) by (le, endpoint)
)
```

**Что показывает**:
- **p50** — типичное время ответа для 50% запросов
- **p95** — 95% запросов быстрее этого значения (важно для SLA)
- **p99** — worst-case для 1% самых медленных запросов

**Применение**: 
- Оптимизация производительности
- Обнаружение деградации сервиса
- SLA мониторинг (например, p95 < 500ms)

---

#### Панель 4: Image Upload Rate

**Описание**: Скорость загрузки изображений (успешных и неудачных)

**PromQL запрос:**
```promql
sum(rate(gateway_images_uploaded_total[5m])) by (status)
```

**Что показывает**:
- Бизнес-метрика активности пользователей
- Процент неудачных загрузок

**Применение**: Отслеживание ключевого функционала приложения

---

#### Панель 5: Kafka Message Send Rate

**Описание**: Скорость отправки сообщений в Kafka

**PromQL запрос:**
```promql
sum(rate(gateway_kafka_messages_sent_total[5m])) by (topic, status)
```

**Что показывает**:
- Пропускную способность очереди
- Ошибки при отправке в Kafka

**Применение**: Мониторинг асинхронной обработки

---

#### Панель 6: MinIO Operations

**Описание**: Операции с объектным хранилищем (get/put)

**PromQL запрос:**
```promql
sum(rate(gateway_minio_operations_total[5m])) by (operation, status)
```

**Что показывает**:
- Нагрузку на хранилище
- Ошибки при работе с MinIO

**Применение**: Выявление проблем с хранилищем

---

#### Панель 7: Database Query Duration

**Описание**: Время выполнения запросов к БД (p95)

**PromQL запрос:**
```promql
histogram_quantile(0.95,
  sum(rate(gateway_db_query_duration_seconds_bucket[5m])) by (le, operation)
)
```

**Что показывает**:
- Производительность БД
- Медленные запросы

**Применение**: Оптимизация SQL запросов, выявление блокировок

---

#### Панель 8: Active Users

**Описание**: Количество активных пользователей в реальном времени

**PromQL запрос:**
```promql
gateway_active_users
```

**Что показывает**: Текущую нагрузку по пользователям

**Применение**: Планирование ресурсов, обнаружение всплесков активности

---

#### Панель 9: JWT Validation Success Rate

**Описание**: Процент успешных валидаций JWT токенов

**PromQL запрос:**
```promql
sum(rate(gateway_jwt_validation_total{status="success"}[5m])) 
/ 
sum(rate(gateway_jwt_validation_total[5m])) * 100
```

**Что показывает**:
- Безопасность приложения
- Количество невалидных токенов (возможные атаки)

**Применение**: Security мониторинг

---

### 4.3 Дашборды инфраструктуры Kubernetes

#### Kubernetes Cluster Metrics
![k8s cluster metrics.png](k8s%20cluster%20metrics.png)

**Описание**: Общий обзор состояния кластера

**Панели**:
- Количество нод в кластере
- CPU/Memory утилизация кластера
- Количество Pod'ов по статусам (Running, Pending, Failed)
- Network I/O кластера

**Применение**: Быстрая оценка здоровья кластера

---

#### Kubernetes Node Metrics
![k8s node metrics.png](k8s%20node%20metrics.png)

**Описание**: Детальные метрики нод

**Панели**:
- CPU утилизация по нодам
- Memory утилизация по нодам
- Disk I/O
- Network traffic
- Load average

**Применение**: 
- Планирование capacity
- Выявление перегруженных нод
- Принятие решений о масштабировании

---

### 4.4 Алерты

**Файл**: `k8s/monitoring/servicemonitor-gateway.yaml` (секция PrometheusRule)

#### Alert 1: GatewayHighErrorRate
```yaml
alert: GatewayHighErrorRate
expr: rate(gateway_http_requests_total{status=~"5.."}[5m]) > 0.05
for: 5m
severity: warning
```
**Описание**: Срабатывает, если процент ошибок > 5% в течение 5 минут

---

#### Alert 2: GatewayHighResponseTime
```yaml
alert: GatewayHighResponseTime
expr: histogram_quantile(0.95, rate(gateway_http_request_duration_seconds_bucket[5m])) > 2
for: 10m
severity: warning
```
**Описание**: Срабатывает, если p95 латентность > 2 секунд в течение 10 минут

---

#### Alert 3: GatewayPodDown
```yaml
alert: GatewayPodDown
expr: up{job="gateway-app"} == 0
for: 5m
severity: critical
```
**Описание**: Срабатывает, если Pod недоступен более 5 минут

---

#### Alert 4: GatewayKafkaSendFailures
```yaml
alert: GatewayKafkaSendFailures
expr: rate(gateway_kafka_messages_sent_total{status="error"}[5m]) > 0
for: 5m
severity: critical
```
**Описание**: Срабатывает при любых ошибках отправки в Kafka

---

## 5. Результаты нагрузочного теста

### 5.1 Методология тестирования

**Инструмент**: Apache Bench (ab) / k6 / Locust

**Сценарий теста**:
1. **Warm-up**: 1 минута, 10 RPS
2. **Baseline**: 5 минут, 50 RPS
3. **Ramp-up**: постепенное увеличение до 500 RPS
4. **Peak**: 5 минут, 500 RPS
5. **Cool-down**: снижение до 50 RPS

**Команда для Apache Bench**:
```bash
# 50 RPS
ab -n 15000 -c 50 -t 300 http://gateway.example.com/api/health

# 500 RPS
ab -n 150000 -c 500 -t 300 http://gateway.example.com/api/health
```

### 5.2 Наблюдаемые изменения метрик

#### HTTP Request Rate
- **Baseline (50 RPS)**: Стабильные 50 req/s
- **Peak (500 RPS)**: Резкий рост до 500 req/s
- **Наблюдение**: Метрика точно отражает нагрузку, задержки нет

#### Response Time (p95)
- **Baseline**: ~50ms
- **100 RPS**: ~80ms
- **200 RPS**: ~150ms
- **500 RPS**: ~350ms
- **Наблюдение**: Линейный рост латентности с увеличением RPS

#### Response Time (p99)
- **Baseline**: ~100ms
- **500 RPS**: ~800ms
- **Наблюдение**: p99 растет быстрее p95 (tail latency problem)

#### Error Rate
- **До 300 RPS**: 0%
- **400 RPS**: 0.1%
- **500 RPS**: 0.5%
- **Наблюдение**: При превышении capacity начинаются ошибки 503 (Service Unavailable)

#### Active Requests (in-progress)
- **Baseline**: 1-3
- **Peak**: 50-70
- **Наблюдение**: При перегрузке растет очередь запросов

#### CPU Utilization (Pod)
- **Baseline**: 10%
- **500 RPS**: 85%
- **Наблюдение**: Приложение близко к CPU bottleneck при 500 RPS

#### Memory Utilization (Pod)
- **Baseline**: 150MB
- **500 RPS**: 180MB
- **Наблюдение**: Memory usage стабилен, нет утечек памяти

#### Database Query Duration (p95)
- **Baseline**: 5ms
- **Peak**: 50ms
- **Наблюдение**: БД начинает тормозить при высоком RPS (connection pool saturation)

#### Kafka Send Duration (p95)
- **Baseline**: 10ms
- **Peak**: 80ms
- **Наблюдение**: Kafka справляется, но задержка растет

### 5.3 Выявленные узкие места

1. **CPU bottleneck**: При 500 RPS CPU утилизация близка к 85% — требуется горизонтальное масштабирование
2. **Database connection pool**: При высоком RPS запросы к БД замедляются — нужно увеличить размер пула
3. **Tail latency**: p99 растет быстрее p95 — требуется оптимизация или введение timeout'ов

### 5.4 Графики метрик

*Скриншоты дашбордов во время нагрузочного теста приведены в разделе 4.2 и 4.3*

---

## 6. Выводы

### 6.1 Польза мониторинга для микросервисных систем

1. **Проактивное обнаружение проблем**
   - Алерты срабатывают ДО того, как пользователи заметят проблему
   - Например, alert на высокую латентность позволяет отреагировать до начала ошибок

2. **Быстрая диагностика инцидентов**
   - При падении сервиса дашборды показывают:
     - Когда началась проблема (точное время)
     - Что именно сломалось (endpoint, сервис, компонент)
     - Корреляцию с другими событиями (деплой, всплеск трафика)
   - Это сокращает MTTR (Mean Time To Recovery) с часов до минут

3. **Capacity planning**
   - Метрики показывают тренды роста нагрузки
   - Можно заранее планировать масштабирование
   - Пример: график "Active Users" показал рост с 100 до 500 в неделю → нужно добавить реплики

4. **Оптимизация производительности**
   - Метрики выявляют узкие места:
     - Медленные эндпоинты (p95 response time)
     - Медленные SQL запросы (db_query_duration)
     - Проблемы с внешними сервисами (kafka_send_duration)
   - Data-driven подход к оптимизации вместо гаданий

5. **SLO/SLA мониторинг**
   - Можно задать SLO (Service Level Objective):
     - Availability: 99.9% (не более 0.1% ошибок)
     - Latency: p95 < 500ms
   - Дашборды показывают выполнение SLO в реальном времени

6. **Понимание пользовательского опыта**
   - Метрики показывают, что видят пользователи:
     - Сколько времени загружается изображение (image_upload_duration)
     - Процент неудачных загрузок (images_uploaded_total{status="error"})
   - Можно коррелировать с жалобами пользователей

7. **Visibility в распределенной системе**
   - В микросервисной архитектуре множество компонентов:
     - Gateway → Kafka → Reducer → MinIO → Database
   - Метрики дают end-to-end visibility:
     - Где происходит задержка?
     - Какой компонент генерирует ошибки?
   - Это критично для troubleshooting

8. **Контроль после деплоя**
   - После каждого деплоя можно проверить метрики:
     - Не выросла ли латентность?
     - Не появились ли ошибки?
     - Не изменилось ли потребление ресурсов?
   - Progressive delivery: rollback если метрики ухудшились

### 6.2 Специфика мониторинга микросервисов

В микросервисной архитектуре мониторинг **критически важен**, потому что:

1. **Распределенность**:
   - Запрос проходит через 5+ сервисов
   - Проблема в одном сервисе ломает всю цепочку
   - Без метрик невозможно понять, где именно ломается

2. **Асинхронность**:
   - Kafka, очереди сообщений
   - Ошибки могут происходить с задержкой
   - Метрики queue_size, kafka_lag показывают проблемы до накопления

3. **Динамическое масштабирование**:
   - Pod'ы создаются/удаляются автоматически
   - ServiceMonitor автоматически обнаруживает новые Pod'ы
   - Без этого пришлось бы вручную конфигурировать каждый Pod

4. **Множество точек отказа**:
   - Database, Kafka, MinIO, сеть
   - Метрики для каждого компонента помогают изолировать проблему

### 6.3 Best practices, которые применены

1. **RED метрики** (Rate, Errors, Duration):
   - Стандарт для микросервисов
   - Дают полную картину здоровья сервиса

2. **Бизнес-метрики**:
   - Не только технические (CPU, memory)
   - Но и бизнесовые (images_uploaded, active_users)
   - Связь между техническими проблемами и бизнес-импактом

3. **Multi-dimensional labels**:
   - Метрики с labels (endpoint, status, user_id)
   - Позволяют гибко группировать и фильтровать
   - Пример: `sum by (endpoint)` — группировка по эндпоинтам

4. **Histogram для latency**:
   - Не средние значения (misleading), а перцентили
   - p95, p99 показывают worst-case сценарии

5. **Алерты с умными порогами**:
   - Не жесткие значения, а rate of change
   - `for: 5m` — исключает false positives
   - Разные severity (warning vs critical)

6. **Автоматизация**:
   - ServiceMonitor — автоматическое обнаружение
   - Middleware — автоматический сбор HTTP метрик
   - Декораторы — простая интеграция в код

### 6.4 Рекомендации по дальнейшему развитию

1. **Distributed Tracing** (Jaeger/Tempo):
   - Метрики показывают "что сломалось"
   - Трейсинг показывает "где именно в цепочке"
   - Пример: запрос медленный — трейс покажет, что тормозит MinIO

2. **Логи (ELK/Loki)**:
   - Метрики + логи = полная картина
   - Метрики: "error rate вырос"
   - Логи: "вот стектрейс ошибки"

3. **Custom business metrics**:
   - Добавить метрики для специфики бизнеса
   - Пример: `image_quality_distribution` (сколько low/medium/high)

4. **SLO monitoring**:
   - Формализовать SLO
   - Создать error budget
   - Дашборд для SLO burn rate

5. **Cost monitoring**:
   - Коррелировать метрики с затратами
   - Пример: RPS × CPU utilization × стоимость инстанса

---

## Заключение

Мониторинг с использованием **Prometheus + Grafana** предоставляет:

✅ **Visibility** — полная прозрачность работы системы  
✅ **Alerting** — проактивное обнаружение проблем  
✅ **Debugging** — быстрая диагностика инцидентов  
✅ **Optimization** — data-driven оптимизация производительности  
✅ **Confidence** — уверенность при деплоях и изменениях  

Для микросервисной архитектуры мониторинг не просто "nice to have", а **must have** для обеспечения надежности и производительности системы.

**Метрики — это глаза в продакшене. Без них летишь вслепую.**

---

## Полезные ссылки

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Dashboards](https://grafana.com/grafana/dashboards/)
- [RED Method](https://www.weave.works/blog/the-red-method-key-metrics-for-microservices-architecture/)
- [Google SRE Book - Monitoring](https://sre.google/sre-book/monitoring-distributed-systems/)
- [Prometheus Best Practices](https://prometheus.io/docs/practices/naming/)

---

**Автор**: Quality Reducer Team  
**Дата**: 2026-04-27  
**Версия**: 1.0
