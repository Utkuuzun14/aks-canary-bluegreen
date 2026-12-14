#!/usr/bin/env bash
# 3. adım: GitHub Actions'ın ACR'ye imaj itmesi için en az yetkili kimlik bilgisi.
# ACR token'ı YALNIZCA demo-api deposuna okuma/yazma izni verir (admin hesabı kapalı kalır).
# gh (GitHub CLI) kuruluysa değerleri doğrudan GitHub'a kaydeder; değilse ekrana yazar.
source "$(dirname "$0")/lib.sh"
need az

ACR_LOGIN_SERVER="$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)"
GH_REPO="$(sed -E 's#https://github.com/##; s#\.git$##' <<<"$REPO_URL")"

step "ACR token: github-actions (repository: demo-api, content/write + content/read)"
az acr token create --name github-actions --registry "$ACR_NAME" \
  --repository demo-api content/write content/read -o none 2>/dev/null \
  || echo "(token zaten var, yeni şifre üretilecek)"

# Şifre 90 gün geçerli; süresi dolunca bu betik yeniden çalıştırılır (anahtar döndürme).
ACR_PASSWORD="$(az acr token credential generate --name github-actions --registry "$ACR_NAME" \
  --password1 --expiration-in-days 90 --query 'passwords[0].value' -o tsv)"

if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
  step "GitHub'a kaydediliyor (gh CLI, depo: $GH_REPO)"
  gh variable set ACR_LOGIN_SERVER --repo "$GH_REPO" --body "$ACR_LOGIN_SERVER"
  gh secret set ACR_USERNAME --repo "$GH_REPO" --body "github-actions"
  printf '%s' "$ACR_PASSWORD" | gh secret set ACR_PASSWORD --repo "$GH_REPO"
  echo "Kaydedildi: variable ACR_LOGIN_SERVER, secret ACR_USERNAME, secret ACR_PASSWORD"
else
  step "GitHub > Settings > Secrets and variables > Actions altına elle ekleyin"
  echo "  Variables -> ACR_LOGIN_SERVER = $ACR_LOGIN_SERVER"
  echo "  Secrets   -> ACR_USERNAME     = github-actions"
  echo "  Secrets   -> ACR_PASSWORD     = (aşağıdaki değer; bir daha gösterilmez)"
  echo "$ACR_PASSWORD"
fi

echo
echo "Sıradaki adım: ./scripts/init-repo.sh"
