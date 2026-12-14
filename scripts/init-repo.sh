#!/usr/bin/env bash
# 4. adım (bir kez): Manifestlerdeki yer tutucuları kendi ACR ve GitHub adresinizle doldurur.
#   __ACR_LOGIN_SERVER__ -> deploy/*/kustomization.yaml
#   __REPO_URL__         -> deploy/argocd/applications.yaml
source "$(dirname "$0")/lib.sh"

ACR_LOGIN_SERVER="${ACR_NAME}.azurecr.io"
cd "$ROOT_DIR"

sed -i "s|__ACR_LOGIN_SERVER__|${ACR_LOGIN_SERVER}|g" deploy/canary/kustomization.yaml deploy/bluegreen/kustomization.yaml
sed -i "s|__REPO_URL__|${REPO_URL}|g" deploy/argocd/applications.yaml

if grep -rq "__ACR_LOGIN_SERVER__\|__REPO_URL__" deploy/; then
  echo "HATA: Doldurulmamış yer tutucu kaldı:" >&2
  grep -rn "__ACR_LOGIN_SERVER__\|__REPO_URL__" deploy/ >&2
  exit 1
fi

echo "Yer tutucular dolduruldu. Değişiklikleri commit'leyip gönderin:"
echo "  git add deploy/ && git commit -m 'ACR ve depo adreslerini ayarla' && git push"
echo "İlk imajı derletmek için GitHub > Actions > ci-cd > Run workflow (veya app/ altında bir değişiklik)."
echo "CI imaj etiketini güncelledikten sonra: ./scripts/04-argocd-uygulamalari.sh"
