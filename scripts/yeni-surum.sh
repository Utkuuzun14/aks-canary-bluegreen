#!/usr/bin/env bash
# DEMO: Sağlıklı yeni sürüm. Sürüm notunu değiştirip commit'ler ve gönderir.
# Zincir: git push -> GitHub Actions (test + imaj + etiket) -> Argo CD -> Argo Rollouts.
# Kullanım: ./scripts/yeni-surum.sh "Sürüm notu"
set -euo pipefail
cd "$(dirname "$0")/.."

NOTE="${1:?Kullanım: $0 \"sürüm notu\"}"
git pull --rebase --quiet
printf '%s\n' "$NOTE" > app/release_note.txt
git add app/release_note.txt
git commit -m "feat: $NOTE"
git push
echo "Gönderildi. GitHub > Actions sekmesinden hattı izleyin."
