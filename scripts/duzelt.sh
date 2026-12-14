#!/usr/bin/env bash
# DEMO sonrası: Hata/gecikme enjeksiyonunu kapatıp Git'i sağlıklı duruma döndürür.
# Rollback kümede zaten otomatik yapıldı; bu adım "Git = tek doğru kaynak" ilkesini korur.
# Kullanım: ./scripts/duzelt.sh canary|bluegreen
set -euo pipefail
cd "$(dirname "$0")/.."

TARGET="${1:?Kullanım: $0 canary|bluegreen}"
FILE="deploy/$TARGET/rollout.yaml"
git pull --rebase --quiet
sed -i '/name: ERROR_RATE/{n;s/value: "[^"]*"/value: "0"/}' "$FILE"
sed -i '/name: EXTRA_LATENCY_MS/{n;s/value: "[^"]*"/value: "0"/}' "$FILE"

if git diff --quiet -- "$FILE"; then
  echo "Değişiklik yok, $FILE zaten sağlıklı."
  exit 0
fi
git add "$FILE"
git commit -m "fix($TARGET): hata enjeksiyonunu kapat"
git push
