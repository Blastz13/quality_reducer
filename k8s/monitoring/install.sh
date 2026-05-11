#!/bin/bash

# Скрипт для установки Prometheus + Grafana в Kubernetes кластер
# Использование: ./install.sh

set -e

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Функция для вывода информации
info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

# Функция для вывода предупреждений
warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

# Функция для вывода ошибок
error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Проверка наличия необходимых утилит
check_requirements() {
    info "Проверка необходимых утилит..."

    if ! command -v kubectl &> /dev/null; then
        error "kubectl не установлен. Установите kubectl и повторите попытку."
        exit 1
    fi

    if ! command -v helm &> /dev/null; then
        error "helm не установлен. Установите helm и повторите попытку."
        exit 1
    fi

    info "Все необходимые утилиты установлены ✓"
}

# Проверка доступности кластера
check_cluster() {
    info "Проверка доступности Kubernetes кластера..."

    if ! kubectl cluster-info &> /dev/null; then
        error "Kubernetes кластер недоступен. Проверьте подключение."
        exit 1
    fi

    info "Kubernetes кластер доступен ✓"
}

# Добавление Helm репозиториев
add_helm_repos() {
    info "Добавление Helm репозиториев..."

    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
    helm repo update

    info "Helm репозитории добавлены ✓"
}

# Создание namespace
create_namespace() {
    info "Создание namespace 'monitoring'..."

    if kubectl get namespace monitoring &> /dev/null; then
        warn "Namespace 'monitoring' уже существует"
    else
        kubectl create namespace monitoring
        info "Namespace 'monitoring' создан ✓"
    fi
}

# Установка kube-prometheus-stack
install_prometheus_stack() {
    info "Установка kube-prometheus-stack..."

    if helm list -n monitoring | grep -q "^prometheus"; then
        warn "kube-prometheus-stack уже установлен. Выполняю обновление..."
        helm upgrade prometheus prometheus-community/kube-prometheus-stack \
            -f values-prometheus.yaml \
            -n monitoring
    else
        helm install prometheus prometheus-community/kube-prometheus-stack \
            -f values-prometheus.yaml \
            -n monitoring
    fi

    info "kube-prometheus-stack установлен ✓"
}

# Ожидание готовности подов
wait_for_pods() {
    info "Ожидание готовности подов..."

    kubectl wait --for=condition=ready pod \
        -l "app.kubernetes.io/name=prometheus" \
        -n monitoring \
        --timeout=300s || warn "Prometheus pods не готовы за 5 минут"

    kubectl wait --for=condition=ready pod \
        -l "app.kubernetes.io/name=grafana" \
        -n monitoring \
        --timeout=300s || warn "Grafana pods не готовы за 5 минут"

    info "Поды готовы ✓"
}

# Применение ServiceMonitor и PrometheusRule
apply_monitoring_resources() {
    info "Применение ServiceMonitor и PrometheusRule..."

    kubectl apply -f servicemonitor.yaml

    info "Monitoring ресурсы применены ✓"
}

# Применение дашбордов Grafana
apply_grafana_dashboards() {
    info "Применение дашбордов Grafana..."

    kubectl apply -f grafana-dashboards-configmap.yaml

    # Перезапуск Grafana для загрузки дашбордов
    info "Перезапуск Grafana..."
    kubectl rollout restart deployment prometheus-grafana -n monitoring
    kubectl rollout status deployment prometheus-grafana -n monitoring --timeout=300s

    info "Дашборды Grafana применены ✓"
}

# Получение информации о доступе
get_access_info() {
    info "============================================"
    info "Установка завершена успешно!"
    info "============================================"
    echo ""

    info "Доступ к Grafana:"
    echo "  1. Port-forward:"
    echo "     kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80"
    echo "     URL: http://localhost:3000"
    echo ""
    echo "  2. Логин: admin"
    echo "  3. Пароль: admin123 (ИЗМЕНИТЬ В PRODUCTION!)"
    echo ""

    info "Доступ к Prometheus:"
    echo "  1. Port-forward:"
    echo "     kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-prometheus 9090:9090"
    echo "     URL: http://localhost:9090"
    echo ""

    info "Доступ к Alertmanager:"
    echo "  1. Port-forward:"
    echo "     kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-alertmanager 9093:9093"
    echo "     URL: http://localhost:9093"
    echo ""

    info "Проверка установки:"
    echo "  kubectl get pods -n monitoring"
    echo "  kubectl get servicemonitors -n monitoring"
    echo "  kubectl get prometheusrules -n monitoring"
    echo ""
}

# Проверка статуса установки
check_installation() {
    info "Проверка статуса установки..."
    echo ""

    info "Поды в namespace monitoring:"
    kubectl get pods -n monitoring
    echo ""

    info "ServiceMonitors:"
    kubectl get servicemonitors -n monitoring
    echo ""

    info "PrometheusRules:"
    kubectl get prometheusrules -n monitoring
    echo ""
}

# Главная функция
main() {
    info "=========================================="
    info "Установка Prometheus + Grafana"
    info "=========================================="
    echo ""

    check_requirements
    check_cluster
    add_helm_repos
    create_namespace
    install_prometheus_stack
    wait_for_pods
    apply_monitoring_resources
    apply_grafana_dashboards
    check_installation
    get_access_info

    info "=========================================="
    info "Установка завершена! 🎉"
    info "=========================================="
}

# Запуск
main
