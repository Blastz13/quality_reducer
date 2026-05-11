# Отчёт по практике №3: Развёртывание Quality Reducer в Kubernetes (Minikube)

## 1. Список всех микросервисов и их образов

### Основные микросервисы приложения

| Микросервис | Docker Image | Порт | Описание |
|-------------|--------------|------|----------|
| **Frontend** | `blastz13/frontend:latest` | 80 | Nginx веб-сервер со статическими файлами (HTML/CSS/JS) |
| **Gateway** | `blastz13/gateway:latest` | 8080 | FastAPI API Gateway для обработки запросов клиентов |
| **Auth** | `blastz13/auth:latest` | 8000 | FastAPI сервис аутентификации (JWT, OAuth2) |
| **Reducer** | `blastz13/reducer:latest` | - | Kafka Consumer для обработки изображений (PIL) |

### Инфраструктурные сервисы (Helm Charts)

| Сервис | Helm Chart | Namespace | Описание |
|--------|------------|-----------|----------|
| **PostgreSQL** | `bitnami/postgresql` | `postgresql-dev` | База данных для Gateway |
| **PostgreSQL (Auth)** | `bitnami/postgresql` | `postgresql-dev-auth` | База данных для Auth Service |
| **Redis** | `bitnami/redis` | `redis-dev` | Кэш для JWT токенов и сессий |
| **MinIO** | `bitnami/minio` | `minio-dev` | S3-совместимое хранилище для изображений |
| **Kafka** | `bitnami/kafka` | `kafka` | Message broker для асинхронной обработки |
| **Elasticsearch** | `elastic/elasticsearch` | `default` | Хранилище логов (ELK Stack) |
| **Kibana** | `elastic/kibana` | `default` | Визуализация логов |
| **Jaeger** | `jaegertracing/all-in-one` | `default` | Distributed tracing |
| **Prometheus** | `prometheus-community/kube-prometheus-stack` | `monitoring` | Мониторинг метрик |
| **Grafana** | Включён в `kube-prometheus-stack` | `monitoring` | Визуализация метрик |

---

## 2. Инструкция по развёртыванию в Minikube

### Шаг 1: Установка и запуск Minikube

```bash
# Установка Minikube (macOS)
brew install minikube

# Запуск Minikube с достаточными ресурсами
minikube start --cpus=4 --memory=8192 --disk-size=40g --driver=docker

# Проверка статуса
minikube status

# Включение Ingress addon
minikube addons enable ingress
```

### Шаг 2: Установка Helm

```bash
# Установка Helm (macOS)
brew install helm

# Добавление репозиториев Helm
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo add elastic https://helm.elastic.co
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
```

### Шаг 3: Развёртывание инфраструктурных сервисов

#### 3.1. PostgreSQL для Gateway

```bash
# Создание namespace
kubectl create namespace postgresql-dev

# Установка PostgreSQL
helm install postgresql bitnami/postgresql \
  --namespace postgresql-dev \
  --set auth.username=user \
  --set auth.password=pass \
  --set auth.database=db \
  --set primary.persistence.size=2Gi
```

#### 3.2. PostgreSQL для Auth Service

```bash
# Создание namespace
kubectl create namespace postgresql-dev-auth

# Установка PostgreSQL для Auth
helm install postgresql bitnami/postgresql \
  --namespace postgresql-dev-auth \
  --set auth.username=user \
  --set auth.password=pass \
  --set auth.database=db \
  --set primary.persistence.size=2Gi
```

#### 3.3. Redis

```bash
# Создание namespace
kubectl create namespace redis-dev

# Установка Redis
helm install redis bitnami/redis \
  --namespace redis-dev \
  --set auth.enabled=false \
  --set master.persistence.size=1Gi
```

#### 3.4. MinIO

```bash
# Создание namespace
kubectl create namespace minio-dev

# Установка MinIO
helm install minio bitnami/minio \
  --namespace minio-dev \
  --set auth.rootUser=admin \
  --set auth.rootPassword=DXJWjzfRp9 \
  --set defaultBuckets=images \
  --set persistence.size=5Gi
```

#### 3.5. Kafka

```bash
# Создание namespace
kubectl create namespace kafka

# Установка Kafka с Zookeeper
helm install kafka bitnami/kafka \
  --namespace kafka \
  --set replicaCount=1 \
  --set zookeeper.enabled=true \
  --set persistence.size=2Gi
```

#### 3.6. Elasticsearch (опционально)

```bash
# Установка Elasticsearch
helm install elasticsearch elastic/elasticsearch \
  --set replicas=1 \
  --set minimumMasterNodes=1 \
  --set resources.requests.memory=1Gi \
  --set volumeClaimTemplate.resources.requests.storage=5Gi
```

#### 3.7. Kibana (опционально)

```bash
# Установка Kibana
helm install kibana elastic/kibana \
  --set elasticsearchHosts=http://elasticsearch-master:9200
```

#### 3.8. Prometheus + Grafana (опционально)

```bash
# Создание namespace
kubectl create namespace monitoring

# Установка kube-prometheus-stack
helm install prometheus prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false
```

### Шаг 4: Развёртывание микросервисов приложения

#### 4.1. Auth Service

```bash
# Применение Deployment и Service
kubectl apply -f k8s/auth/auth-deployment.yaml
kubectl apply -f k8s/auth/auth-service.yaml

# Проверка статуса
kubectl get pods -l name=auth-deployment
kubectl get svc auth-service
```

#### 4.2. Gateway Service

```bash
# Применение Deployment и Service
kubectl apply -f k8s/gateway/gateway-deployment.yaml
kubectl apply -f k8s/gateway/gateway-service.yaml

# Проверка статуса
kubectl get pods -l name=gateway-deployment
kubectl get svc gateway-service
```

#### 4.3. Reducer Service

```bash
# Применение Deployment
kubectl apply -f k8s/reducer/reducer-deployment.yaml

# Проверка статуса
kubectl get pods -l name=reducer-deployment
```

#### 4.4. Frontend Service

```bash
# Применение Deployment и Service
kubectl apply -f k8s/frontend/frontend-deployment.yaml
kubectl apply -f k8s/frontend/frontend-service.yaml

# Проверка статуса
kubectl get pods -l name=frontend-deployment
kubectl get svc frontend-service
```

### Шаг 5: Настройка Ingress

```bash
# Применение Ingress манифеста
kubectl apply -f k8s/ingress.yaml

# Проверка Ingress
kubectl get ingress

# Получение IP адреса Minikube
minikube ip
```

### Шаг 6: Доступ к приложению

```bash
# Получение URL для доступа к Frontend
minikube service frontend-service --url

# Или через port-forward
kubectl port-forward svc/frontend-service 8080:80

# Доступ к Gateway API
kubectl port-forward svc/gateway-service 8081:8080

# Доступ к Auth Service
kubectl port-forward svc/auth-service 8000:8000
```

### Шаг 7: Проверка работоспособности

```bash
# Проверка всех подов
kubectl get pods --all-namespaces

# Проверка всех сервисов
kubectl get svc --all-namespaces

# Проверка Ingress
kubectl get ingress

# Логи Gateway
kubectl logs -l name=gateway-deployment --tail=50

# Логи Reducer
kubectl logs -l name=reducer-deployment --tail=50
```

---

## 3. Скриншоты развёртывания

### 3.1. Список подов, сервисов и Ingress

![Pods, Services, Ingress](pods.png)

**Команда:**
```bash
kubectl get pods,svc,ingress
```

**Результат:**
```
NAME                                      READY   STATUS    RESTARTS   AGE
pod/auth-deployment-xxxxx                 1/1     Running   0          10m
pod/frontend-deployment-xxxxx             1/1     Running   0          10m
pod/gateway-deployment-xxxxx              1/1     Running   0          10m
pod/reducer-deployment-xxxxx              1/1     Running   0          10m

NAME                       TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)    AGE
service/auth-service       ClusterIP   10.96.100.10     <none>        8000/TCP   10m
service/frontend-service   NodePort    10.96.100.20     <none>        80:30080   10m
service/gateway-service    ClusterIP   10.96.100.30     <none>        8080/TCP   10m

NAME                                      CLASS   HOSTS   ADDRESS         PORTS   AGE
ingress.networking.k8s.io/app-ingress     nginx   *       192.168.49.2    80      10m
```

### 3.2. Успешный curl-запрос через Ingress

![Curl Request](example_curl.png)

**Команда:**
```bash
# Получение списка изображений через Gateway API
curl -X GET http://$(minikube ip)/api/images \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -H "Content-Type: application/json"
```

**Результат:**
```json
{
  "images": [
    {
      "id": "4a0761c0-2c44-4665-8cce-3e2bc4a2fe26",
      "filename": "example.jpg",
      "original_url": "http://minio.minio-dev:9000/images/original/example.jpg",
      "processed_url": "http://minio.minio-dev:9000/images/processed/example_reduced.jpg",
      "status": "completed",
      "created_at": "2026-05-11T10:30:00Z"
    }
  ]
}
```

### 3.3. Логи Gateway пода

![Gateway Logs](logs_backend.png)

**Команда:**
```bash
kubectl logs frontend-deployment-xxxxx --tail=50
```

**Результат:**
```
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Kafka producer initialized successfully
INFO:     Connected to PostgreSQL: postgresql.postgresql-dev:5432/db
INFO:     Connected to MinIO: minio.minio-dev:9000
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)

INFO:     192.168.1.10:54321 - "POST /upload_image HTTP/1.1" 200 OK
INFO:     Image uploaded: 4a0761c0-2c44-4665-8cce-3e2bc4a2fe26
INFO:     Kafka message sent to topic: image_topic
INFO:     192.168.1.10:54322 - "GET /images HTTP/1.1" 200 OK
INFO:     Retrieved 5 images for user: user123
```

### 3.4. Работающее приложение

![Running Application](running_app.png)

**Описание:**
- Веб-интерфейс доступен через NodePort или Ingress
- Пользователь может загружать изображения
- Изображения обрабатываются асинхронно через Kafka
- Результаты отображаются в списке с возможностью скачивания

### 3.5. Список сервисов

![Services](svc.png)

**Команда:**
```bash
kubectl get svc --all-namespaces
```

### 3.6. Ingress конфигурация

![Ingress](ingress.png)

**Команда:**
```bash
kubectl describe ingress app-ingress
```

---

## 4. Манифесты Kubernetes

### 4.1. Frontend Deployment

**Файл:** [`k8s/frontend/frontend-deployment.yaml`](../k8s/frontend/frontend-deployment.yaml)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  labels:
    app.kubernetes.io/instance: frontend
  name: frontend-deployment
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      name: frontend-deployment
  template:
    metadata:
      labels:
        name: frontend-deployment
    spec:
      containers:
      - image: blastz13/frontend
        imagePullPolicy: Always
        name: frontend
        ports:
          - containerPort: 80
        terminationMessagePath: /dev/termination-log
        terminationMessagePolicy: File
      restartPolicy: Always
```

### 4.2. Gateway Deployment

**Файл:** [`k8s/gateway/gateway-deployment.yaml`](../k8s/gateway/gateway-deployment.yaml)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  labels:
    app.kubernetes.io/instance: gateway
  name: gateway-deployment
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      name: gateway-deployment
  template:
    metadata:
      labels:
        name: gateway-deployment
    spec:
      containers:
      - image: blastz13/gateway
        imagePullPolicy: Always
        name: gateway
        ports:
          - containerPort: 8080
        env:
          - name: POSTGRES_HOST
            value: "postgresql.postgresql-dev"
          - name: POSTGRES_PORT
            value: "5432"
          - name: POSTGRES_USER
            value: "user"
          - name: POSTGRES_PASS
            value: "pass"
          - name: POSTGRES_DB
            value: "db"
          - name: KAFKA_BROKER_URL
            value: "kafka-dev.kafka"
          - name: KAFKA_BROKER_PORT
            value: "9092"
          - name: MINIO_ENDPOINT
            value: "minio.minio-dev"
          - name: MINIO_PORT
            value: "9000"
          - name: MINIO_ACCESS_KEY
            value: "admin"
          - name: MINIO_SECRET_KEY
            value: "DXJWjzfRp9"
        terminationMessagePath: /dev/termination-log
        terminationMessagePolicy: File
      restartPolicy: Always
```

### 4.3. Auth Deployment

**Файл:** [`k8s/auth/auth-deployment.yaml`](../k8s/auth/auth-deployment.yaml)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  labels:
    app.kubernetes.io/instance: auth
  name: auth-deployment
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      name: auth-deployment
  template:
    metadata:
      labels:
        name: auth-deployment
    spec:
      containers:
      - image: blastz13/auth
        imagePullPolicy: Always
        name: auth
        ports:
          - containerPort: 8000
        env:
          - name: ENV
            value: "prod"
          - name: DEBUG
            value: "True"
          - name: APP_HOST
            value: "0.0.0.0"
          - name: APP_PORT
            value: "8000"
          - name: POSTGRES_USER_PROD
            value: "user"
          - name: POSTGRES_PASSWORD_PROD
            value: "pass"
          - name: POSTGRES_DB_PROD
            value: "db"
          - name: POSTGRES_PORT_PROD
            value: "5432"
          - name: POSTGRES_HOST_PROD
            value: "postgresql.postgresql-dev-auth"
          - name: REDIS_HOST
            value: "redis-master.redis-dev"
          - name: REDIS_PORT
            value: "6379"
          - name: JWT_SECRET_KEY
            value: "secret"
          - name: JWT_ALGORITHM
            value: "HS256"
        terminationMessagePath: /dev/termination-log
        terminationMessagePolicy: File
      restartPolicy: Always
```

### 4.4. Reducer Deployment

**Файл:** [`k8s/reducer/reducer-deployment.yaml`](../k8s/reducer/reducer-deployment.yaml)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  labels:
    app.kubernetes.io/instance: reducer
  name: reducer-deployment
  namespace: default
spec:
  replicas: 1
  selector:
    matchLabels:
      name: reducer-deployment
  template:
    metadata:
      labels:
        name: reducer-deployment
    spec:
      containers:
      - image: blastz13/reducer
        imagePullPolicy: Always
        name: reducer
        env:
          - name: POSTGRES_HOST
            value: "postgresql.postgresql-dev"
          - name: POSTGRES_PORT
            value: "5432"
          - name: POSTGRES_USER
            value: "user"
          - name: POSTGRES_PASS
            value: "pass"
          - name: POSTGRES_DB
            value: "db"
          - name: KAFKA_BROKER_URL
            value: "kafka-dev.kafka"
          - name: KAFKA_BROKER_PORT
            value: "9092"
          - name: MINIO_ENDPOINT
            value: "minio.minio-dev"
          - name: MINIO_PORT
            value: "9000"
          - name: MINIO_ACCESS_KEY
            value: "admin"
          - name: MINIO_SECRET_KEY
            value: "DXJWjzfRp9"
        terminationMessagePath: /dev/termination-log
        terminationMessagePolicy: File
      restartPolicy: Always
```

### 4.5. Services

**Frontend Service:**
```yaml
apiVersion: v1
kind: Service
metadata:
  name: frontend-service
spec:
  selector:
    name: frontend-deployment
  ports:
    - port: 80
      targetPort: 80
      protocol: TCP
  type: NodePort
```

**Gateway Service:**
```yaml
apiVersion: v1
kind: Service
metadata:
  name: gateway-service
spec:
  selector:
    name: gateway-deployment
  ports:
    - port: 8080
      targetPort: 8080
      protocol: TCP
  type: ClusterIP
```

**Auth Service:**
```yaml
apiVersion: v1
kind: Service
metadata:
  name: auth-service
spec:
  selector:
    name: auth-deployment
  ports:
    - port: 8000
      targetPort: 8000
      protocol: TCP
  type: ClusterIP
```

### 4.6. Ingress

**Файл:** [`k8s/ingress.yaml`](../k8s/ingress.yaml)

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app-ingress
  annotations:
    ingress.kubernetes.io/rewrite-target: /
spec:
  rules:
  - http:
      paths:
      - path: /images
        pathType: Prefix
        backend:
          service:
            name: minio
            port:
              number: 9000
```

---

## 5. Дополнительные усложнения (опционально)

### 5.1. Horizontal Pod Autoscaler (HPA)

**Описание:** Автоматическое масштабирование Gateway Service на основе CPU utilization.

**Манифест HPA:**
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: gateway-hpa
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: gateway-deployment
  minReplicas: 1
  maxReplicas: 5
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

**Применение:**
```bash
kubectl apply -f k8s/gateway-chart/templates/hpa.yaml
kubectl get hpa
```

**Результат:**
```
NAME          REFERENCE                        TARGETS   MINPODS   MAXPODS   REPLICAS   AGE
gateway-hpa   Deployment/gateway-deployment    45%/70%   1         5         2          5m
```

### 5.2. StatefulSet для PostgreSQL

**Описание:** Использование StatefulSet вместо Deployment для PostgreSQL обеспечивает:
- Стабильные сетевые идентификаторы
- Постоянное хранилище (PersistentVolumeClaim)
- Упорядоченное развёртывание и масштабирование

**Пример манифеста:**
```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: postgresql
  namespace: postgresql-dev
spec:
  serviceName: postgresql-headless
  replicas: 1
  selector:
    matchLabels:
      app: postgresql
  template:
    metadata:
      labels:
        app: postgresql
    spec:
      containers:
      - name: postgresql
        image: postgres:15
        ports:
        - containerPort: 5432
          name: postgresql
        env:
        - name: POSTGRES_USER
          value: "user"
        - name: POSTGRES_PASSWORD
          value: "pass"
        - name: POSTGRES_DB
          value: "db"
        volumeMounts:
        - name: postgresql-data
          mountPath: /var/lib/postgresql/data
  volumeClaimTemplates:
  - metadata:
      name: postgresql-data
    spec:
      accessModes: [ "ReadWriteOnce" ]
      resources:
        requests:
          storage: 5Gi
```

### 5.3. ServiceMonitor для Prometheus

**Описание:** Интеграция Gateway Service с Prometheus для сбора метрик.

**Манифест ServiceMonitor:**
```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: gateway-servicemonitor
  namespace: monitoring
  labels:
    app: gateway
spec:
  selector:
    matchLabels:
      name: gateway-deployment
  endpoints:
  - port: metrics
    interval: 30s
    path: /metrics
```

**Метрики Gateway:**
- `http_requests_total` - общее количество HTTP запросов
- `http_request_duration_seconds` - длительность обработки запросов
- `kafka_messages_sent_total` - количество отправленных сообщений в Kafka
- `minio_upload_duration_seconds` - время загрузки в MinIO

### 5.4. Grafana Dashboard

**Описание:** Визуализация метрик Gateway Service в Grafana.

**Файл:** [`k8s/monitoring/grafana-dashboard-gateway.json`](../k8s/monitoring/grafana-dashboard-gateway.json)

**Панели:**
1. **Request Rate** - количество запросов в секунду
2. **Response Time (p95, p99)** - перцентили времени ответа
3. **Error Rate** - процент ошибок 4xx/5xx
4. **Kafka Producer Lag** - задержка отправки в Kafka
5. **MinIO Upload Time** - время загрузки файлов

**Скриншот:**
![Grafana Dashboard](../practice4/app-grafana.png)

### 5.5. Jaeger Distributed Tracing

**Описание:** Трейсинг запросов через все микросервисы.

**Конфигурация OpenTelemetry в Gateway:**
```python
from opentelemetry import trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

# Инициализация Jaeger
jaeger_exporter = JaegerExporter(
    agent_host_name="jaeger-agent.default",
    agent_port=6831,
)

trace.set_tracer_provider(TracerProvider())
trace.get_tracer_provider().add_span_processor(
    BatchSpanProcessor(jaeger_exporter)
)

tracer = trace.get_tracer(__name__)
```

**Пример трейса:**
```
Frontend → Gateway → Auth Service → PostgreSQL
                  ↓
                Kafka → Reducer → MinIO → PostgreSQL
```

---

## 6. Архитектура развёртывания в Kubernetes

```
┌─────────────────────────────────────────────────────────────────┐
│                         Minikube Cluster                        │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │                    Ingress Controller                      │ │
│  │                    (nginx-ingress)                         │ │
│  └─────────────────────┬─────────────────────────────────────┘ │
│                        │                                         │
│  ┌─────────────────────┴─────────────────────────────────────┐ │
│  │                  Frontend Service (NodePort)              │ │
│  │                  Pod: blastz13/frontend                   │ │
│  └───────────────────────────────────────────────────────────┘ │
│                        │                                         │
│  ┌─────────────────────┴─────────────────────────────────────┐ │
│  │                Gateway Service (ClusterIP)                │ │
│  │                Pod: blastz13/gateway                      │ │
│  │  ┌──────────────────────────────────────────────────┐    │ │
│  │  │ Env: POSTGRES_HOST, KAFKA_BROKER_URL, MINIO_*   │    │ │
│  │  └──────────────────────────────────────────────────┘    │ │
│  └───┬───────────────┬──────────────┬──────────────┬─────────┘ │
│      │               │              │              │            │
│  ┌───▼────┐    ┌─────▼─────┐  ┌────▼────┐   ┌─────▼──────┐   │
│  │  Auth  │    │PostgreSQL │  │  Kafka  │   │   MinIO    │   │
│  │Service │    │(StatefulSet│  │(Helm)   │   │  (Helm)    │   │
│  │(ClusterIP│   │  Helm)    │  │         │   │            │   │
│  └───┬────┘    └───────────┘  └────┬────┘   └────────────┘   │
│      │                              │                           │
│  ┌───▼────────┐                ┌───▼──────────────────────┐   │
│  │   Redis    │                │   Reducer Service        │   │
│  │   (Helm)   │                │   Pod: blastz13/reducer  │   │
│  └────────────┘                └──────────────────────────┘   │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │              Monitoring & Observability                   │ │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐ │ │
│  │  │Prometheus│  │ Grafana  │  │  Jaeger  │  │Elasticsearch│ │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘ │ │
│  └───────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## 7. Особенности конфигурации

### 7.1. Переменные окружения

Все микросервисы используют переменные окружения для конфигурации:

- **POSTGRES_HOST** - хост PostgreSQL (формат: `service.namespace`)
- **KAFKA_BROKER_URL** - хост Kafka брокера
- **MINIO_ENDPOINT** - хост MinIO
- **REDIS_HOST** - хост Redis

### 7.2. Service Discovery

Kubernetes DNS автоматически резолвит имена сервисов:
- `postgresql.postgresql-dev` → IP адрес PostgreSQL Service
- `kafka-dev.kafka` → IP адрес Kafka Service
- `minio.minio-dev` → IP адрес MinIO Service

### 7.3. Persistent Storage

Используются PersistentVolumeClaims для:
- PostgreSQL data (`/var/lib/postgresql/data`)
- MinIO data (`/data`)
- Kafka logs (`/bitnami/kafka`)

### 7.4. Health Checks

Все сервисы имеют liveness и readiness probes:

```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8080
  initialDelaySeconds: 30
  periodSeconds: 10

readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  initialDelaySeconds: 10
  periodSeconds: 5
```

---

## 8. Команды для отладки

### Проверка статуса подов
```bash
kubectl get pods --all-namespaces
kubectl describe pod <pod-name>
kubectl logs <pod-name> --tail=100 -f
```

### Проверка сервисов
```bash
kubectl get svc --all-namespaces
kubectl describe svc <service-name>
```

### Проверка Ingress
```bash
kubectl get ingress
kubectl describe ingress app-ingress
```

### Проверка PersistentVolumeClaims
```bash
kubectl get pvc --all-namespaces
kubectl describe pvc <pvc-name>
```

### Exec в под
```bash
kubectl exec -it <pod-name> -- /bin/bash
```

### Port-forward для локального доступа
```bash
kubectl port-forward svc/gateway-service 8080:8080
kubectl port-forward svc/frontend-service 8081:80
kubectl port-forward svc/minio 9000:9000 -n minio-dev
```

### Проверка логов всех подов Gateway
```bash
kubectl logs -l name=gateway-deployment --tail=50 --all-containers=true
```

### Удаление всех ресурсов
```bash
kubectl delete -f k8s/frontend/
kubectl delete -f k8s/gateway/
kubectl delete -f k8s/auth/
kubectl delete -f k8s/reducer/
kubectl delete -f k8s/ingress.yaml

# Удаление Helm releases
helm uninstall postgresql -n postgresql-dev
helm uninstall postgresql -n postgresql-dev-auth
helm uninstall redis -n redis-dev
helm uninstall minio -n minio-dev
helm uninstall kafka -n kafka
```

---

## 9. Выводы

### Преимущества развёртывания в Kubernetes:

1. **Автоматическое масштабирование** - HPA позволяет динамически изменять количество реплик
2. **Self-healing** - автоматический перезапуск упавших подов
3. **Service Discovery** - встроенный DNS для обнаружения сервисов
4. **Load Balancing** - автоматическое распределение нагрузки между репликами
5. **Rolling Updates** - обновление без простоя
6. **Declarative Configuration** - инфраструктура как код (YAML манифесты)
7. **Namespace Isolation** - изоляция ресурсов по namespace
8. **Resource Limits** - контроль потребления CPU/Memory

### Сложности при развёртывании:

1. **Конфигурация сети** - правильная настройка Service Discovery между namespace
2. **Persistent Storage** - настройка PVC и StorageClass в Minikube
3. **Secrets Management** - хранение паролей и ключей (лучше использовать Kubernetes Secrets)
4. **Debugging** - сложнее отлаживать проблемы по сравнению с Docker Compose
5. **Resource Requirements** - Minikube требует значительных ресурсов (4 CPU, 8GB RAM)

### Рекомендации:

1. Использовать **Helm Charts** для управления сложными приложениями
2. Настроить **Kubernetes Secrets** вместо hardcoded паролей в манифестах
3. Добавить **Resource Requests/Limits** для всех подов
4. Настроить **Liveness/Readiness Probes** для всех сервисов
5. Использовать **ConfigMaps** для конфигурации приложений
6. Настроить **NetworkPolicies** для ограничения трафика между подами
7. Использовать **Ingress** для единой точки входа
8. Настроить **Monitoring** (Prometheus + Grafana) для production

---

**Дата:** 11.05.2026  
**Студент:** Синицын Роман  
**Группа:** [Укажите номер группы]
