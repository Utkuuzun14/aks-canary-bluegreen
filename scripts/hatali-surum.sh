#!/usr/bin/env bash
# DEMO: Kasıtlı hatalı sürüm. Seçilen ortamın rollout.yaml dosyasında hata/gecikme
# enjeksiyonunu açar ve Git'e gönderir. Argo CD yeni bir sürüm başlatır; analiz
# eşiği aşınca Argo Rollouts otomatik geri döner (rollback).
# Kullanım: ./scripts/hatali-surum.sh canary|bluegreen [hata|yavas]
set -euo pipefail
cd "$(dirname "$0")/.."

TARGET="${1:?Kullanım: $0 canary|bluegreen [hata|yavas]}"
MODE="${2:-hata}"
FILE="deploy/$TARGET/rollout.yaml"
[[ -f "$FILE" ]] || { echo "HATA: $FILE yok" >&2; exit 1; }
git pull --rebase --quiet

case "$MODE" in
  hata)  sed -i '/name: ERROR_RATE/{n;s/value: "[^"]*"/value: "0.3"/}' "$FILE"; MSG="isteklerin %30'u 500 döner" ;;
  yavas) sed -i '/name: EXTRA_LATENCY_MS/{n;s/value: "[^"]*"/value: "800"/}' "$FILE"; MSG="her istek +800 ms" ;;
  *) echo "HATA: mod 'hata' veya 'yavas' olmalı" >&2; exit 1 ;;
esac

git --no-pager diff -- "$FILE"
git add "$FILE"
git commit -m "test($TARGET): kasıtlı hatalı sürüm - $MSG"
git push
echo "Gönderildi. İzleyin: kubectl argo rollouts get rollout demo-api -n demo-$TARGET --watch"
echo "Bittikten sonra Git'i düzeltmek için: ./scripts/duzelt.sh $TARGET"
