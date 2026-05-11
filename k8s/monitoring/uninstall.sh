#!/bin/bash

# Скрипт для удаления Prometheus + Grafana из Kubernetes кластера
# Использование: ./uninstall.sh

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

# Подтверждение удаления
confirm_uninstall() {
    warn "=========================================="
    warn "ВНИМАНИЕ: Удаление Prometheus + Grafana"
    warn "=========================================="
    echo ""
    warn "Это действие удалит:"
    echo "  - kube-prometheus-stack (Helm release)"
    echo "  - ServiceMonitors и PrometheusRules"
    echo "  - Grafana dashboards"
    echo "  - Все данные мониторинга"
    echo ""

    read -p "Вы уверены? (yes/no): " confirmation

    if [ "$confirmation" != "yes" ]; then
        info "Удаление отменено"
        exit 0
    fi
}

# Удаление Grafana dashboards
remove_dashboards() {
    info "Удаление Grafana dashboards..."

    kubectl delete -f grafana-dashboards-configmap.yaml --ignore-not-found=true

    info "Grafana dashboards удалены ✓"
}

# Удаление ServiceMonitor и PrometheusRule
remove_monitoring_resources() {
    info "Удаление ServiceMonitor и PrometheusRule..."

    kubectl delete -f servicemonitor.yaml --ignore-not-found=true

    info "Monitoring ресурсы удалены ✓"
}

# Удаление kube-prometheus-stack
uninstall_prometheus_stack() {
    info "Удаление kube-prometheus-stack..."

    if helm list -n monitoring | grep -q "^prometheus"; then
        helm uninstall prometheus -n monitoring
        info "kube-prometheus-stack удален ✓"
    else
        warn "kube-prometheus-stack не установлен"
    fi
}

# Удаление CRDs (опционально)
remove_crds() {
    read -p "Удалить CRDs (Custom Resource Definitions)? (yes/no): " remove_crds_confirmation

    if [ "$remove_crds_confirmation" == "yes" ]; then
        info "Удаление CRDs..."

        kubectl delete crd prometheuses.monitoring.coreos.com --ignore-not-found=true
        kubectl delete crd prometheusrules.monitoring.coreos.com --ignore-not-found=true
        kubectl delete crd servicemonitors.monitoring.coreos.com --ignore-not-found=true
        kubectl delete crd podmonitors.monitoring.coreos.com --ignore-not-found=true
        kubectl delete crd alertmanagers.monitoring.coreos.com --ignore-not-found=true
        kubectl delete crd alertmanagerconfigs.monitoring.coreos.com --ignore-not-found=true
        kubectl delete crd probes.monitoring.coreos.com --ignore-not-found=true
        kubectl delete crd thanosrulers.monitoring.coreos.com --ignore-not-found=true

        info "CRDs удалены ✓"
    else
        info "CRDs оставлены"
    fi
}

# Удаление namespace (опционально)
remove_namespace() {
    read -p "Удалить namespace 'monitoring'? (yes/no): " remove_ns_confirmation

    if [ "$remove_ns_confirmation" == "yes" ]; then
        info "Удаление namespace 'monitoring'..."

        kubectl delete namespace monitoring --ignore-not-found=true

        info "Namespace 'monitoring' удален ✓"
    else
        info "Namespace 'monitoring' оставлен"
    fi
}

# Проверка статуса удаления
check_cleanup() {
    info "Проверка статуса удаления..."
    echo ""

    if kubectl get namespace monitoring &> /dev/null; then
        info "Оставшиеся ресурсы в namespace monitoring:"
        kubectl get all -n monitoring
        echo ""
    else
        info "Namespace 'monitoring' удален"
    fi
}

# Главная функция
main() {
    info "=========================================="
    info "Удаление Prometheus + Grafana"
    info "=========================================="
    echo ""

    confirm_uninstall
    remove_dashboards
    remove_monitoring_resources
    uninstall_prometheus_stack
    remove_crds
    remove_namespace
    check_cleanup

    info "=========================================="
    info "Удаление завершено! 🗑️"
    info "=========================================="
}

# Запуск
main
