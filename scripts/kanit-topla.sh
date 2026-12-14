#!/usr/bin/env bash
# Rapor eki için bulut kaynaklarının o anki durumunu komut çıktıları olarak toplar.
# Çıktı: docs/konsol-ciktilari.md (ekran görüntülerini tamamlayan, metin olarak kanıt).
source "$(dirname "$0")/lib.sh"
need az kubectl

OUT="$ROOT_DIR/docs/konsol-ciktilari.md"
FENCE='```'
run() {
  printf '\n### %s\n\n%s\n' "$*" "$FENCE" >> "$OUT"
  "$@" >> "$OUT" 2>&1 || true
  printf '%s\n' "$FENCE" >> "$OUT"
}

{
  echo "# Konsol çıktıları"
  echo
  echo "Bu dosya \`scripts/kanit-topla.sh\` ile $(date -u '+%Y-%m-%d %H:%M UTC') tarihinde Azure Cloud Shell'de üretildi."
  echo "Renk kodları temizlenmiş, abonelik kimliği maskelenmiştir."
} > "$OUT"

echo -e "\n## Azure kaynakları" >> "$OUT"
run az group show -n "$RESOURCE_GROUP" --query "{ad:name,bolge:location,durum:properties.provisioningState}" -o table
run az resource list -g "$RESOURCE_GROUP" --query "[].{ad:name,tur:type,bolge:location}" -o table
run az aks show -g "$RESOURCE_GROUP" -n "$AKS_NAME" --query "{ad:name,bolge:location,kubernetes:kubernetesVersion,katman:sku.tier,durum:powerState.code,dugum_rg:nodeResourceGroup}" -o table
run az aks nodepool list -g "$RESOURCE_GROUP" --cluster-name "$AKS_NAME" --query "[].{havuz:name,vm:vmSize,adet:count,disk:osDiskType,mod:mode}" -o table
run az acr show -n "$ACR_NAME" --query "{ad:name,sku:sku.name,admin:adminUserEnabled,sunucu:loginServer}" -o table
run az acr repository show-tags -n "$ACR_NAME" --repository demo-api --orderby time_desc -o table
run az acr token list -r "$ACR_NAME" --query "[].{ad:name,durum:status,kapsam:scopeMapId}" -o table
run az consumption budget list --query "[].{ad:name,tutar:amount,donem:timeGrain}" -o table

echo -e "\n## Kubernetes" >> "$OUT"
run kubectl get nodes -o wide
run kubectl get svc -n traefik
run kubectl -n argocd get applications
run kubectl get pods -n demo-canary -o wide
run kubectl get pods -n demo-bluegreen -o wide
run kubectl argo rollouts get rollout demo-api -n demo-canary
run kubectl argo rollouts get rollout demo-api -n demo-bluegreen
run kubectl get analysisrun -A --sort-by=.metadata.creationTimestamp
run kubectl get ns demo-canary demo-bluegreen --show-labels

# Renk kodlarını temizle, abonelik kimliğini maskele.
sed -i -E 's/\x1b\[[0-9;]*m//g; s#/subscriptions/[0-9a-f-]+#/subscriptions/<abonelik-kimligi>#g' "$OUT"
echo "Yazıldı: $OUT"
