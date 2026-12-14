#!/usr/bin/env bash
# 5. adım: Argo CD uygulamalarını oluşturur. Bundan sonra kümede elle değişiklik yapılmaz;
# her şey Git üzerinden yönetilir (GitOps).
source "$(dirname "$0")/lib.sh"
need kubectl

cd "$ROOT_DIR"
if grep -q "__REPO_URL__" deploy/argocd/applications.yaml; then
  echo "HATA: Önce ./scripts/init-repo.sh çalıştırın." >&2
  exit 1
fi
if grep -q 'newTag: "latest"' deploy/canary/kustomization.yaml; then
  echo "UYARI: İmaj etiketi hâlâ 'latest'. CI henüz çalışmamış olabilir (git pull ile kontrol edin)."
fi

kubectl apply -f deploy/argocd/applications.yaml

step "Senkronizasyon bekleniyor"
for app in demo-canary demo-bluegreen; do
  status=""
  for _ in $(seq 1 60); do
    status="$(kubectl -n argocd get application "$app" -o jsonpath='{.status.sync.status}/{.status.health.status}' 2>/dev/null || true)"
    [[ "$status" == "Synced/Healthy" ]] && break
    sleep 5
  done
  echo "$app: ${status:-bilinmiyor}"
done

IP="$(kubectl -n traefik get svc traefik -o jsonpath='{.status.loadBalancer.ingress[0].ip}')"
echo
echo "Canary:     http://$IP/canary/      API: http://$IP/canary/api/products"
echo "Blue-green: http://$IP/bluegreen/   API: http://$IP/bluegreen/api/products"
echo
echo "Rollout'ları canlı izlemek için (kubectl argo rollouts eklentisi):"
echo "  kubectl argo rollouts get rollout demo-api -n demo-canary --watch"
echo "  kubectl argo rollouts dashboard   ->  http://localhost:3100"
