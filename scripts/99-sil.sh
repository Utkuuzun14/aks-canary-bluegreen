#!/usr/bin/env bash
# PROJE BİTİNCE: tüm Azure kaynaklarını siler (AKS, düğümler, disk, Load Balancer, genel IP,
# ACR). AKS'in otomatik oluşturduğu MC_* kaynak grubu da kümeyle birlikte silinir.
source "$(dirname "$0")/lib.sh"
need az

read -r -p "'$RESOURCE_GROUP' kaynak grubu ve içindeki HER ŞEY silinecek. Emin misiniz? (evet/hayir) " ok
[[ "$ok" == "evet" ]] || { echo "İptal edildi."; exit 0; }

SUBSCRIPTION_ID="$(az account show --query id -o tsv)"
az group delete --name "$RESOURCE_GROUP" --yes
az rest --method delete \
  --url "https://management.azure.com/subscriptions/$SUBSCRIPTION_ID/providers/Microsoft.Consumption/budgets/proje9-butce?api-version=2023-05-01" \
  -o none 2>/dev/null || true

echo "Kalan kaynak grupları (proje9 / MC_ ile başlayan bir şey kalmamalı):"
az group list --query "[].name" -o tsv
kubectl config delete-context "$AKS_NAME" >/dev/null 2>&1 || true
