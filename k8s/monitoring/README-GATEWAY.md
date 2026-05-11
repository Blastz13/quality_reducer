# Gateway Service - Мониторинг с Prometheus + Grafana

Полная интеграция метрик Prometheus для Gateway сервиса.

## 📊 Что было добавлено

### 1️⃣ **Модуль метрик** (`metrics.py`)

Полноценный модуль сбора метрик с:

#### HTTP метрики:
- `gateway_http_requests_total` - Счетчик всех HTTP запросов (по методу, endpoint, статусу)
- `gateway_http_request_duration_seconds` - Histogram времени ответа
- `gateway_http_requests_inprogress` - Gauge активных запросов

#### Бизнес-метрики:
- `gateway_images_uploaded_total` - Счетчик загруженных изображений
- `gateway_image_upload_size_bytes` - Histogram размера загружаемых файлов
- `gateway_image_upload_duration_seconds` - Histogram времени загрузки
- `gateway_images_downloaded_total` - Счетчик скачанных изображений
- `gateway_image_download_duration_seconds` - Histogram времени скачивания

#### Kafka метрики:
- `gateway_kafka_messages_sent_total` - Счетчик отправленных сообщений
- `gateway_kafka_send_duration_seconds` - Histogram времени отправки
- `gateway_kafka_message_size_bytes` - Histogram размера сообщений

#### MinIO метрики:
- `gateway_minio_operations_total` - Счетчик операций с MinIO
- `gateway_minio_operation_duration_seconds` - Histogram времени операций

#### База данных:
- `gateway_db_queries_total` - Счетчик запросов к БД
- `gateway_db_query_duration_seconds` - Histogram времени запросов

#### Аутентификация:
- `gateway_jwt_validation_total` - Счетчик валидации JWT токенов
- `gateway_active_users` - Gauge активных пользователей
- `gateway_requests_by_user_total` - Счетчик запросов по пользователям

### 2️⃣ **Интеграция в main.py**

✅ **PrometheusMiddleware** - автоматический сбор HTTP метрик  
✅ **Декораторы** для бизнес-логики:
- `@track_image_upload` - отслеживание загрузки
- `@track_image_download` - отслеживание скачивания
- `@track_kafka_send` - отправка в Kafka
- `@track_minio_operation` - операции с MinIO
- `@track_db_query` - запросы к БД

✅ **Новые эндпоинты**:
- `GET /metrics` - эндпоинт для Prometheus
- `GET /health` - health check
- `GET /ready` - readiness probe

### 3️⃣ **Kubernetes конфигурация**

#### Обновлен Helm Chart (`gateway-chart`):

**values.yaml:**
```yaml
podAnnotations:
  prometheus.io/scrape: "true"
  prometheus.io/port: "8080"
  prometheus.io/path: "/metrics"
podLabels:
  app: gateway
```

**deployment.yaml:**
- Добавлен порт `metrics`
- Настроены `livenessProbe` и `readinessProbe` на `/health` и `/ready`

**service.yaml:**
- Добавлен именованный порт `metrics`

### 4️⃣ **ServiceMonitor и алерты**

**`servicemonitor-gateway.yaml`** включает:

#### ServiceMonitor:
- Автоматическое обнаружение Gateway подов
- Сбор метрик каждые 30 секунд
- Добавление labels (pod, namespace, service)

#### 8 готовых алертов:
1. **GatewayHighErrorRate** - высокий процент ошибок (>5%)
2. **GatewayHighResponseTime** - высокое время ответа (p95 > 2s)
3. **GatewayPodDown** - под недоступен
4. **GatewayHighUploadFailures** - много ошибок загрузки (>10%)
5. **GatewayKafkaSendFailures** - ошибки отправки в Kafka
6. **GatewayMinIOFailures** - ошибки операций с MinIO
7. **GatewayHighJWTFailures** - много неудачных попыток валидации JWT (>20%)
8. **GatewayDBQueryFailures** - ошибки запросов к БД

#### Recording rules:
- `gateway:http_requests:rate5m` - RPS по endpoint и статусу
- `gateway:http_errors:rate5m` - Error rate
- `gateway:images_uploaded:rate5m` - Upload rate

### 5️⃣ **Grafana Dashboard**

**11 панелей мониторинга:**

1. **HTTP Request Rate by Status** - RPS по статусам (200, 400, 500)
2. **Error Rate** - Gauge процента ошибок
3. **Active Requests** - Текущие активные запросы
4. **Response Time Percentiles** - p50, p95, p99 latency
5. **Image Operations Rate** - Загрузка/скачивание изображений
6. **Image Operation Duration** - Время загрузки/скачивания (p95)
7. **Kafka Messages Sent** - Отправка сообщений в Kafka
8. **MinIO Operations** - Операции get/put
9. **Database Queries** - Запросы к БД
10. **JWT Validation** - Валидация токенов (success/invalid/expired)
11. **Active Users** - Количество активных пользователей

---

## 🚀 Установка и деплой

### Шаг 1: Убедитесь, что prometheus-client установлен

Библиотека `prometheus-client==0.20.0` уже есть в `requirements.txt` Gateway.

### Шаг 2: Скопируйте файл метрик

```bash
# Файл metrics.py уже создан в:
# /Users/rom.sinitsyn/PycharmProjects/quality_reducer/backend/gateway/metrics.py
```

### Шаг 3: Пересоберите Docker образ Gateway

```bash
cd /Users/rom.sinitsyn/PycharmProjects/quality_reducer/backend/gateway

# Пересобрать образ
docker build -t blastz13/gateway:latest .

# Запушить в registry (если нужно)
docker push blastz13/gateway:latest
```

### Шаг 4: Обновите Helm chart

```bash
cd /Users/rom.sinitsyn/PycharmProjects/quality_reducer/k8s

# Обновить Gateway приложение
helm upgrade gateway-app gateway-chart/
```

### Шаг 5: Применить ServiceMonitor и алерты

```bash
# Уже применено!
kubectl get servicemonitors -n monitoring | grep gateway
# gateway-monitor   1m

kubectl get prometheusrules -n monitoring | grep gateway
# gateway-alerts    1m
```

### Шаг 6: Проверить дашборд в Grafana

```bash
# Port-forward к Grafana
kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80

# Открыть http://localhost:3000
# Логин: admin
# Пароль: admin123

# Найти дашборд "Gateway Service Metrics"
```

---

## 🔍 Проверка метрик

### Проверить эндпоинт метрик напрямую:

```bash
# Получить имя пода Gateway
GATEWAY_POD=$(kubectl get pods -l app.kubernetes.io/name=gateway-chart -o jsonpath='{.items[0].metadata.name}')

# Port-forward к Gateway
kubectl port-forward $GATEWAY_POD 8080:8080

# Получить метрики
curl http://localhost:8080/metrics
```

Вы должны увидеть метрики вида:
```
# HELP gateway_http_requests_total Total HTTP requests in Gateway
# TYPE gateway_http_requests_total counter
gateway_http_requests_total{endpoint="/metrics",method="GET",status="200"} 1.0

# HELP gateway_http_request_duration_seconds HTTP request latency in seconds
# TYPE gateway_http_request_duration_seconds histogram
gateway_http_request_duration_seconds_bucket{endpoint="/metrics",method="GET",le="0.005"} 1.0
...
```

### Проверить в Prometheus:

```bash
# Port-forward к Prometheus
kubectl port-forward -n monitoring svc/prometheus-prometheus 9090:9090

# Открыть http://localhost:9090
# Выполнить запрос: gateway_http_requests_total
```

---

## 📈 Полезные PromQL запросы

### HTTP метрики

```promql
# Total RPS
sum(rate(gateway_http_requests_total[5m]))

# RPS by endpoint
sum(rate(gateway_http_requests_total[5m])) by (endpoint)

# Error rate
sum(rate(gateway_http_requests_total{status=~"5.."}[5m])) 
/ 
sum(rate(gateway_http_requests_total[5m])) * 100

# p95 latency
histogram_quantile(0.95, 
  sum(rate(gateway_http_request_duration_seconds_bucket[5m])) by (le, endpoint)
)
```

### Бизнес-метрики

```promql
# Image upload rate
sum(rate(gateway_images_uploaded_total[5m])) by (status)

# Upload success rate
sum(rate(gateway_images_uploaded_total{status="success"}[5m])) 
/ 
sum(rate(gateway_images_uploaded_total[5m])) * 100

# Average image upload time
rate(gateway_image_upload_duration_seconds_sum[5m]) 
/ 
rate(gateway_image_upload_duration_seconds_count[5m])

# Kafka message rate
sum(rate(gateway_kafka_messages_sent_total[5m])) by (topic, status)

# MinIO operation errors
sum(rate(gateway_minio_operations_total{status="error"}[5m])) by (operation)
```

### Аутентификация

```promql
# JWT validation rate
sum(rate(gateway_jwt_validation_total[5m])) by (status)

# JWT validation success rate
sum(rate(gateway_jwt_validation_total{status="success"}[5m])) 
/ 
sum(rate(gateway_jwt_validation_total[5m])) * 100

# Active users
gateway_active_users

# Top users by request count
topk(10, sum(rate(gateway_requests_by_user_total[5m])) by (user_id))
```

---

## 🔔 Настройка алертов

Все алерты уже настроены в `servicemonitor-gateway.yaml`.

### Проверить активные алерты:

```bash
# Port-forward к Prometheus
kubectl port-forward -n monitoring svc/prometheus-prometheus 9090:9090

# Открыть http://localhost:9090/alerts
# Найти алерты начинающиеся с "Gateway"
```

### Пример настройки Alertmanager для Gateway алертов:

```yaml
route:
  routes:
    - match:
        component: gateway
      receiver: 'gateway-alerts'
      continue: true

receivers:
  - name: 'gateway-alerts'
    slack_configs:
      - api_url: 'YOUR_SLACK_WEBHOOK'
        channel: '#gateway-alerts'
        title: '{{ .GroupLabels.alertname }}'
        text: '{{ range .Alerts }}{{ .Annotations.description }}{{ end }}'
```

---

## 🎯 Что дальше?

### Рекомендации:

1. **Настроить Alertmanager** - добавить уведомления в Slack/Email
2. **Добавить SLO/SLI** - определить уровни сервиса
3. **Расширить метрики** - добавить:
   - Размер очереди Kafka
   - Метрики подключений к БД
   - Метрики использования памяти/CPU приложения
4. **Создать runbook** - инструкции по реагированию на алерты
5. **Настроить дашборды по командам** - для разных ролей (DevOps, Backend, Business)

### Дополнительные метрики для будущего:

```python
# Очередь Kafka
kafka_queue_size = Gauge('gateway_kafka_queue_size', 'Size of Kafka queue')

# Соединения с БД
db_pool_connections = Gauge(
    'gateway_db_pool_connections',
    'Database connection pool',
    ['state']  # active, idle, waiting
)

# Кэш (если добавите)
cache_hits = Counter(
    'gateway_cache_hits_total',
    'Cache hits',
    ['cache_name', 'result']  # hit, miss
)
```

---

## 📝 Структура файлов

```
backend/gateway/
├── metrics.py                           # ✅ Модуль метрик
├── main.py                              # ✅ Обновлен (интеграция метрик)
└── requirements.txt                     # ✅ prometheus-client уже есть

k8s/gateway-chart/
├── values.yaml                          # ✅ Обновлен (аннотации Prometheus)
├── templates/
│   ├── deployment.yaml                  # ✅ Обновлен (health/ready probes, metrics port)
│   └── service.yaml                     # ✅ Обновлен (metrics port)

k8s/monitoring/
├── servicemonitor-gateway.yaml          # ✅ ServiceMonitor + PrometheusRule
├── grafana-dashboard-gateway.json       # ✅ Полный дашборд (JSON)
├── grafana-dashboard-gateway-configmap.yaml  # ✅ ConfigMap для K8s
└── README-GATEWAY.md                    # ✅ Эта документация
```

---

## 🎉 Готово!

Gateway сервис теперь полностью интегрирован с Prometheus + Grafana! 

Все метрики собираются автоматически, алерты настроены, дашборд создан.

**Следующий шаг:** Пересобрать Docker образ Gateway и задеплоить обновленную версию.
