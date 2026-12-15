#!/usr/bin/env bash
# 1. adım: Azure altyapısı -> kaynak grubu, bütçe uyarısı, ACR ve AKS kümesi.
# Çalıştırma: ./scripts/01-azure-altyapi.sh   (önce: az login; Cloud Shell'de gerekmez)
source "$(dirname "$0")/lib.sh"
need az

step "Abonelik bilgisi"
SUBSCRIPTION_ID="$(az account show --query id -o tsv)"
az account show --query "{abonelik:name, id:id}" -o table

step "Gerekli kaynak sağlayıcıları kaydediliyor"
for ns in Microsoft.ContainerService Microsoft.ContainerRegistry Microsoft.Network Microsoft.Compute; do
  az provider register --namespace "$ns" --wait -o none
done

step "Kaynak grubu: $RESOURCE_GROUP ($LOCATION)"
az group create --name "$RESOURCE_GROUP" --location "$LOCATION" -o none

step "Aylık bütçe uyarısı: $BUDGET_AMOUNT USD (%50 ve %80 gerçekleşen, %100 tahmini)"
START_DATE="$(date -u +%Y-%m-01)T00:00:00Z"
END_DATE="$(date -u -d "$(date -u +%Y-%m-01) +1 year" +%Y-%m-01)T00:00:00Z"
BUDGET_BODY=$(cat <<JSON
{
  "properties": {
    "category": "Cost",
    "amount": $BUDGET_AMOUNT,
    "timeGrain": "Monthly",
    "timePeriod": { "startDate": "$START_DATE", "endDate": "$END_DATE" },
    "notifications": {
      "gercek50":  { "enabled": true, "operator": "GreaterThan", "threshold": 50,  "thresholdType": "Actual",     "contactEmails": ["$ALERT_EMAIL"] },
      "gercek80":  { "enabled": true, "operator": "GreaterThan", "threshold": 80,  "thresholdType": "Actual",     "contactEmails": ["$ALERT_EMAIL"] },
      "tahmin100": { "enabled": true, "operator": "GreaterThan", "threshold": 100, "thresholdType": "Forecasted", "contactEmails": ["$ALERT_EMAIL"] }
    }
  }
}
JSON
)
if ! az rest --method put \
    --url "https://management.azure.com/subscriptions/$SUBSCRIPTION_ID/providers/Microsoft.Consumption/budgets/proje9-butce?api-version=2023-05-01" \
    --body "$BUDGET_BODY" -o none; then
  echo "UYARI: Bütçe CLI ile oluşturulamadı. Portal > Cost Management > Budgets üzerinden"
  echo "       elle oluşturun ve ekran görüntüsünü rapora ekleyin."
fi

step "Azure Container Registry: $ACR_NAME (Basic)"
az acr create --resource-group "$RESOURCE_GROUP" --name "$ACR_NAME" --sku Basic \
  --admin-enabled false -o none

step "AKS kümesi: $AKS_NAME ($NODE_COUNT x $NODE_SIZE, Free tier) - 5-10 dk sürebilir"
# --attach-acr: kümenin yönetilen kimliğine ACR'den imaj çekme (AcrPull) yetkisi verir;
#               kümede şifre/secret saklamaya gerek kalmaz.
az aks create \
  --resource-group "$RESOURCE_GROUP" \
  --name "$AKS_NAME" \
  --location "$LOCATION" \
  --tier free \
  --node-count "$NODE_COUNT" \
  --node-vm-size "$NODE_SIZE" \
  --node-osdisk-size "${NODE_DISK_GB:-32}" \
  --attach-acr "$ACR_NAME" \
  --generate-ssh-keys \
  -o none

step "kubectl bağlantısı"
az aks get-credentials --resource-group "$RESOURCE_GROUP" --name "$AKS_NAME" --overwrite-existing
kubectl get nodes -o wide

echo
echo "Tamam. Sıradaki adım: ./scripts/02-kume-bilesenleri.sh"
