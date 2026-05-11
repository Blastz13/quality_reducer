# Мониторинг Prometheus + Grafana для Quality Reducer

Полный стек мониторинга для приложения Quality Reducer и кластера Kubernetes с использованием Prometheus и Grafana.

## 📋 Содержание

1. [Установка и настройка](#установка-и-настройка)
2. [Структура файлов](#структура-файлов)
3. [Метрики приложения](#метрики-приложения)
4. [Дашборды Grafana](#дашборды-grafana)
5. [Алерты](#алерты)
6. [Troubleshooting](#troubleshooting)

---

## 🚀 Установка и настройка

### Шаг 1: Установка Helm (если еще не установлен)

```bash
# macOS
brew install helm

# Linux
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash
```

### Шаг 2: Добавление Helm репозиториев

```bash
# Добавить репозиторий prometheus-community
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts

# Обновить репозитории
helm repo update
```

### Шаг 3: Создание namespace для мониторинга

```bash
kubectl create namespace monitoring
```

### Шаг 4: Установка kube-prometheus-stack

```bash
# Установка с кастомными настройками
helm install prometheus prometheus-community/kube-prometheus-stack \
  -f values-prometheus.yaml \
  -n monitoring

# Проверить статус установки
kubectl get pods -n monitoring
```

### Шаг 5: Применение ServiceMonitor и PrometheusRule

```bash
# Применить ServiceMonitor, PodMonitor и правила алертов
kubectl apply -f servicemonitor.yaml

# Проверить создание ресурсов
kubectl get servicemonitors -n monitoring
kubectl get podmonitors -n monitoring
kubectl get prometheusrules -n monitoring
```

### Шаг 6: Применение дашбордов Grafana

```bash
# Применить ConfigMap с дашбордами
kubectl apply -f grafana-dashboards-configmap.yaml

# Перезапустить Grafana для загрузки дашбордов
kubectl rollout restart deployment prometheus-grafana -n monitoring
```

---

## 📁 Структура файлов

```
k8s/monitoring/
├── README.md                          # Эта документация
├── values-prometheus.yaml             # Helm values для kube-prometheus-stack
├── servicemonitor.yaml                # ServiceMonitor, PodMonitor и PrometheusRule
├── deployment-with-metrics.yaml       # Пример Deployment с метриками
├── app-metrics.py                     # Python код для сбора метрик
├── grafana-dashboard-app.json         # Полный дашборд приложения (JSON)
└── grafana-dashboards-configmap.yaml  # ConfigMap с дашбордами
```

---

## 📊 Метрики приложения

### Интеграция метрик в Python приложение

#### 1. Установка зависимостей

```bash
pip install prometheus-client
```

#### 2. Добавление метрик в код

Используйте готовый модуль `app-metrics.py`:

```python
from app_metrics import (
    track_request_metrics,
    track_image_processing,
    update_queue_metrics,
    update_db_metrics,
    create_metrics_app
)

# Пример использования декораторов
@track_request_metrics(endpoint='process_image')
def process_image_endpoint():
    # Ваш код
    pass

@track_image_processing(operation='resize')
def resize_image(image):
    # Ваш код обработки
    pass

# Обновление метрик очереди
update_queue_metrics('processing_queue', size=42)

# Обновление метрик БД
update_db_metrics('main_pool', active_count=10, idle_count=5)
```

#### 3. Запуск metrics endpoint

```python
# Вариант 1: Отдельный Flask сервер для метрик
from app_metrics import create_metrics_app

metrics_app = create_metrics_app()
metrics_app.run(host='0.0.0.0', port=8000)

# Вариант 2: Добавить в существующее Flask приложение
from prometheus_client import generate_latest, REGISTRY
from flask import Response

@app.route('/metrics')
def metrics():
    return Response(generate_latest(REGISTRY), mimetype='text/plain')
```

### Типы метрик

| Тип метрики | Назначение | Пример |
|------------|-----------|--------|
| **Counter** | Монотонно растущий счетчик | `http_requests_total` |
| **Gauge** | Текущее значение | `active_processing_tasks` |
| **Histogram** | Распределение значений | `http_request_duration_seconds` |
| **Summary** | Похож на Histogram, но квантили вычисляются на клиенте | `http_request_duration_summary_seconds` |
| **Info** | Метаинформация | `app_info` |

### Основные метрики приложения

#### HTTP метрики (RED метрики)

```
# Request rate
http_requests_total{method="GET", endpoint="/api/process", status="200"}

# Error rate
http_requests_total{method="POST", endpoint="/api/process", status="500"}

# Duration
http_request_duration_seconds_bucket{method="GET", endpoint="/api/process", le="0.1"}
```

#### Метрики обработки изображений

```
# Количество обработанных изображений
images_processed_total{quality="high", format="jpeg", status="success"}

# Размер изображений
image_size_bytes_bucket{operation="input", le="1024000"}

# Время обработки
image_processing_duration_seconds_bucket{operation="resize", le="1.0"}
```

#### Инфраструктурные метрики

```
# Размер очереди
queue_size{queue_name="processing_queue"}

# Подключения к БД
db_connections{pool="main_pool", state="active"}

# Кэш
cache_size_bytes{cache_name="image_cache"}
cache_hits_total{cache_name="image_cache", result="hit"}
```

---

## 📈 Дашборды Grafana

### Доступ к Grafana

```bash
# Вариант 1: Port-forward
kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80

# Открыть в браузере: http://localhost:3000
# Логин: admin
# Пароль: admin123 (изменить в values-prometheus.yaml)
```

```bash
# Вариант 2: Через Ingress (если настроен)
# Указать ваш домен в values-prometheus.yaml:
#   grafana.ingress.hosts: ["grafana.yourdomain.com"]

# Доступ: https://grafana.yourdomain.com
```

### Предустановленные дашборды

После установки доступны следующие дашборды:

1. **Quality Reducer Application** (`quality-reducer-app`)
   - HTTP Request Rate
   - Error Rate
   - Response Time Percentiles (p50, p95, p99)
   - Images Processed Rate
   - Image Processing Duration
   - Queue Size
   - Memory/CPU Usage

2. **Quality Reducer Infrastructure** (`quality-reducer-infra`)
   - Memory Usage by Pod
   - CPU Usage by Pod
   - Database Connections
   - Queue Size

3. **Kubernetes Cluster Monitoring** (импортирован из GrafanaLabs #7249)
   - Cluster resources overview
   - Node status
   - Pod status

4. **Node Exporter Full** (импортирован из GrafanaLabs #1860)
   - Detailed node metrics
   - CPU, Memory, Disk, Network

5. **Kubernetes Pod Resources** (импортирован из GrafanaLabs #6417)
   - Pod resource usage
   - Container metrics

### Создание кастомных дашбордов

#### Через UI:

1. Перейти в Grafana UI
2. Нажать "+" → "Dashboard"
3. Добавить панель
4. Написать PromQL запрос

#### Через ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-custom-dashboard
  namespace: monitoring
  labels:
    grafana_dashboard: "1"
data:
  my-dashboard.json: |
    { ... JSON дашборда ... }
```

### Полезные PromQL запросы

#### Request Rate (RPS)

```promql
# Total RPS
sum(rate(http_requests_total[5m]))

# RPS by endpoint
sum(rate(http_requests_total[5m])) by (endpoint)

# RPS by status
sum(rate(http_requests_total[5m])) by (status)
```

#### Error Rate

```promql
# Error percentage
sum(rate(http_requests_total{status=~"5.."}[5m])) 
/ 
sum(rate(http_requests_total[5m])) * 100

# Errors per second
sum(rate(http_requests_total{status=~"5.."}[5m]))
```

#### Latency (Response Time)

```promql
# p50 latency
histogram_quantile(0.50, 
  sum(rate(http_request_duration_seconds_bucket[5m])) by (le, endpoint)
)

# p95 latency
histogram_quantile(0.95, 
  sum(rate(http_request_duration_seconds_bucket[5m])) by (le, endpoint)
)

# p99 latency
histogram_quantile(0.99, 
  sum(rate(http_request_duration_seconds_bucket[5m])) by (le, endpoint)
)

# Average latency
rate(http_request_duration_seconds_sum[5m]) 
/ 
rate(http_request_duration_seconds_count[5m])
```

#### Resource Usage

```promql
# Memory usage by pod
sum(container_memory_usage_bytes{pod=~"quality-reducer.*"}) by (pod)

# Memory usage percentage
container_memory_usage_bytes{pod=~"quality-reducer.*"} 
/ 
container_spec_memory_limit_bytes{pod=~"quality-reducer.*"} * 100

# CPU usage by pod
sum(rate(container_cpu_usage_seconds_total{pod=~"quality-reducer.*"}[5m])) by (pod)

# CPU usage percentage
rate(container_cpu_usage_seconds_total{pod=~"quality-reducer.*"}[5m])
/ 
container_spec_cpu_quota{pod=~"quality-reducer.*"} * 100
```

#### Application-specific

```promql
# Images processed per second
sum(rate(images_processed_total[5m])) by (status)

# Processing success rate
sum(rate(images_processed_total{status="success"}[5m])) 
/ 
sum(rate(images_processed_total[5m])) * 100

# Average image processing time
histogram_quantile(0.50, 
  sum(rate(image_processing_duration_seconds_bucket[5m])) by (le, operation)
)

# Queue size
queue_size{queue_name="processing_queue"}

# Active DB connections
sum(db_connections{state="active"}) by (pool)
```

---

## 🔔 Алерты

### Настройка Alertmanager

Alertmanager уже установлен в составе kube-prometheus-stack. Для настройки:

#### 1. Создать Secret с конфигурацией Alertmanager

```yaml
# alertmanager-config.yaml
apiVersion: v1
kind: Secret
metadata:
  name: alertmanager-prometheus-kube-prometheus-alertmanager
  namespace: monitoring
stringData:
  alertmanager.yaml: |
    global:
      resolve_timeout: 5m
    
    route:
      group_by: ['alertname', 'cluster', 'service']
      group_wait: 10s
      group_interval: 10s
      repeat_interval: 12h
      receiver: 'default'
      routes:
        - match:
            severity: critical
          receiver: 'critical-alerts'
        - match:
            severity: warning
          receiver: 'warning-alerts'
    
    receivers:
      - name: 'default'
        webhook_configs:
          - url: 'http://localhost:5001/webhook'
      
      - name: 'critical-alerts'
        # Slack
        slack_configs:
          - api_url: 'YOUR_SLACK_WEBHOOK_URL'
            channel: '#alerts-critical'
            title: 'Critical Alert'
            text: '{{ range .Alerts }}{{ .Annotations.description }}{{ end }}'
        
        # Email
        email_configs:
          - to: 'oncall@example.com'
            from: 'alertmanager@example.com'
            smarthost: 'smtp.example.com:587'
            auth_username: 'alerts@example.com'
            auth_password: 'PASSWORD'
      
      - name: 'warning-alerts'
        slack_configs:
          - api_url: 'YOUR_SLACK_WEBHOOK_URL'
            channel: '#alerts-warning'
            title: 'Warning Alert'
            text: '{{ range .Alerts }}{{ .Annotations.description }}{{ end }}'
```

```bash
kubectl apply -f alertmanager-config.yaml
```

#### 2. Проверить алерты

```bash
# Список всех алертов
kubectl get prometheusrules -n monitoring

# Посмотреть детали алертов приложения
kubectl describe prometheusrule quality-reducer-alerts -n monitoring

# Проверить активные алерты в Prometheus
kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-prometheus 9090:9090
# Открыть http://localhost:9090/alerts
```

### Предустановленные алерты

| Alert | Условие | Severity | Описание |
|-------|---------|----------|----------|
| **HighErrorRate** | Error rate > 5% за 5 минут | Warning | Высокий процент ошибок |
| **HighResponseTime** | p95 latency > 1s за 10 минут | Warning | Высокое время ответа |
| **PodDown** | Pod недоступен > 5 минут | Critical | Под упал |
| **HighMemoryUsage** | Memory usage > 90% за 10 минут | Warning | Высокое использование памяти |
| **HighCPUUsage** | CPU usage > 80% за 10 минут | Warning | Высокая нагрузка CPU |
| **PodRestartingTooOften** | Рестарты > 0 за 15 минут | Warning | Частые рестарты пода |

### Создание кастомных алертов

Добавьте правила в `servicemonitor.yaml`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: my-custom-alerts
  namespace: monitoring
spec:
  groups:
    - name: my-app.rules
      interval: 30s
      rules:
        - alert: MyCustomAlert
          expr: my_metric > 100
          for: 5m
          labels:
            severity: warning
          annotations:
            summary: "My custom alert"
            description: "Value is {{ $value }}"
```

---

## 🔍 Troubleshooting

### Prometheus не собирает метрики приложения

#### 1. Проверить, что ServiceMonitor создан

```bash
kubectl get servicemonitor -n monitoring
```

#### 2. Проверить labels в ServiceMonitor и Service

```bash
# ServiceMonitor должен иметь label release: prometheus
kubectl get servicemonitor quality-reducer-monitor -n monitoring -o yaml | grep -A5 labels

# Service приложения должен иметь label app: quality-reducer
kubectl get svc quality-reducer -o yaml | grep -A5 labels
```

#### 3. Проверить targets в Prometheus

```bash
kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-prometheus 9090:9090
# Открыть http://localhost:9090/targets
# Найти job "quality-reducer-app" - должен быть в состоянии UP
```

#### 4. Проверить метрики напрямую

```bash
# Port-forward к поду приложения
kubectl port-forward deployment/quality-reducer 8000:8000

# Проверить метрики
curl http://localhost:8000/metrics
```

### Grafana не показывает данные

#### 1. Проверить datasource

- Открыть Grafana UI → Configuration → Data Sources
- Проверить URL: `http://prometheus-kube-prometheus-prometheus:9090`
- Нажать "Test" - должно быть успешно

#### 2. Проверить запрос в Prometheus

```bash
kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-prometheus 9090:9090
# Открыть http://localhost:9090
# Выполнить запрос: http_requests_total
```

#### 3. Проверить временной диапазон

- В Grafana проверить Time Range (вверху справа)
- Убедиться, что данные есть за выбранный период

### Дашборды не загружаются

#### 1. Проверить ConfigMap

```bash
kubectl get cm -n monitoring | grep grafana-dashboard
```

#### 2. Проверить labels

ConfigMap должен иметь label `grafana_dashboard: "1"`:

```bash
kubectl get cm grafana-dashboard-quality-reducer -n monitoring -o yaml | grep grafana_dashboard
```

#### 3. Перезапустить Grafana

```bash
kubectl rollout restart deployment prometheus-grafana -n monitoring
```

### Алерты не срабатывают

#### 1. Проверить правила в Prometheus

```bash
kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-prometheus 9090:9090
# Открыть http://localhost:9090/rules
# Найти ваши правила
```

#### 2. Проверить Alertmanager

```bash
kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-alertmanager 9093:9093
# Открыть http://localhost:9093
```

#### 3. Проверить логи Alertmanager

```bash
kubectl logs -n monitoring alertmanager-prometheus-kube-prometheus-alertmanager-0 -f
```

### Метрики не собираются в multiprocess режиме

Если используете Gunicorn с несколькими worker'ами:

#### 1. Установить переменную окружения

```yaml
env:
  - name: PROMETHEUS_MULTIPROC_DIR
    value: "/tmp/prometheus_multiproc"
```

#### 2. Создать volume

```yaml
volumeMounts:
  - name: prometheus-multiproc
    mountPath: /tmp/prometheus_multiproc

volumes:
  - name: prometheus-multiproc
    emptyDir: {}
```

#### 3. Использовать multiprocess collector

```python
from app_metrics import setup_multiprocess_metrics

registry = setup_multiprocess_metrics()
```

---

## 📚 Дополнительные ресурсы

### Документация

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [kube-prometheus-stack](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack)
- [prometheus_client Python](https://github.com/prometheus/client_python)

### Полезные ссылки

- [PromQL Tutorial](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Grafana Dashboard Examples](https://grafana.com/grafana/dashboards/)
- [Prometheus Best Practices](https://prometheus.io/docs/practices/)
- [RED Method](https://www.weave.works/blog/the-red-method-key-metrics-for-microservices-architecture/)

### Готовые дашборды Grafana

Импортировать из [Grafana Dashboards](https://grafana.com/grafana/dashboards/):

- **7249** - Kubernetes Cluster Monitoring
- **1860** - Node Exporter Full
- **6417** - Kubernetes Pod Resources
- **315** - Kubernetes Cluster Monitoring (Advanced)
- **747** - Kubernetes Deployment Statistics

---

## 🎯 Следующие шаги

1. ✅ Установить Prometheus и Grafana
2. ✅ Интегрировать метрики в приложение
3. ✅ Создать дашборды
4. ✅ Настроить алерты
5. 🔲 Настроить Alertmanager (Slack/Email)
6. 🔲 Добавить кастомные метрики для бизнес-логики
7. 🔲 Настроить long-term storage (Thanos/Cortex)
8. 🔲 Добавить tracing (Jaeger/Tempo)
9. 🔲 Настроить SLO/SLI мониторинг

---

## ❓ Вопросы и поддержка

Если возникли вопросы:

1. Проверьте раздел [Troubleshooting](#troubleshooting)
2. Изучите логи компонентов
3. Проверьте документацию Prometheus/Grafana
4. Откройте issue в репозитории проекта

---

**Удачного мониторинга! 📊🚀**
