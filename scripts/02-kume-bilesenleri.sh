#!/usr/bin/env bash
# 2. adım: Küme içi bileşenler -> Traefik (giriş + Azure LB), Prometheus (izleme),
#          Argo Rollouts (canary / blue-green), Argo CD (GitOps).
# Sürümler scripts/lib.sh içinde sabitlenmiştir (tekrarlanabilir kurulum).
source "$(dirname "$0")/lib.sh"
need kubectl helm

step "Helm depoları"
helm repo add traefik https://traefik.github.io/charts >/dev/null
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null
helm repo update >/dev/null

step "Traefik $TRAEFIK_CHART_VERSION (Azure Load Balancer + genel IP oluşturur)"
helm upgrade --install traefik traefik/traefik --version "$TRAEFIK_CHART_VERSION" \
  --namespace traefik --create-namespace \
  -f "$ROOT_DIR/platform/traefik-values.yaml" --wait

step "Prometheus $PROMETHEUS_CHART_VERSION"
helm upgrade --install prometheus prometheus-community/prometheus --version "$PROMETHEUS_CHART_VERSION" \
  --namespace monitoring --create-namespace \
  -f "$ROOT_DIR/platform/prometheus-values.yaml" --wait

step "Argo Rollouts $ROLLOUTS_VERSION"
kubectl create namespace argo-rollouts --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argo-rollouts --server-side --force-conflicts \
  -f "https://github.com/argoproj/argo-rollouts/releases/download/${ROLLOUTS_VERSION}/install.yaml"
kubectl -n argo-rollouts rollout status deployment/argo-rollouts --timeout=180s

step "Argo CD $ARGOCD_VERSION"
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argocd --server-side --force-conflicts \
  -f "https://raw.githubusercontent.com/argoproj/argo-cd/${ARGOCD_VERSION}/manifests/install.yaml"
# Git'i varsayılan ~3 dk yerine 60 sn'de bir kontrol et (demo süresini kısaltır).
kubectl -n argocd patch configmap argocd-cm --type merge -p '{"data":{"timeout.reconciliation":"60s"}}'
kubectl -n argocd rollout restart statefulset/argocd-application-controller
kubectl -n argocd rollout restart deployment/argocd-repo-server
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=300s
kubectl -n argocd rollout status deployment/argocd-server --timeout=300s

step "Genel IP adresi bekleniyor (Azure Load Balancer)"
IP=""
for _ in $(seq 1 60); do
  IP="$(kubectl -n traefik get svc traefik -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || true)"
  [[ -n "$IP" ]] && break
  sleep 5
done
echo "Genel IP: ${IP:-henüz atanmadı}"
echo "  Canary:     http://${IP:-<IP>}/canary/"
echo "  Blue-green: http://${IP:-<IP>}/bluegreen/"

echo
echo "Argo CD arayüzü (yalnızca kendi bilgisayarınızdan, internete açık değil):"
echo "  kubectl -n argocd port-forward svc/argocd-server 8080:443   ->  https://localhost:8080"
echo "  kullanıcı: admin  şifre:"
echo "  kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d"
echo
echo "Sıradaki adım: ./scripts/03-acr-token-github.sh"
