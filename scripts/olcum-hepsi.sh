#!/usr/bin/env bash
# Dört ölçüm senaryosunu sırayla ve insan müdahalesi olmadan çalıştırır:
#   1) canary-iyi + bluegreen-iyi  : sağlıklı yeni sürüm (iki ortam aynı anda ölçülür)
#   2) canary-kotu + bluegreen-kotu: kasıtlı hatalı sürüm (ERROR_RATE=0.3) -> otomatik rollback
# Her senaryoda yük üretici ve pod örnekleyici arka planda çalışır; rollout bitince
# (Healthy ya da iptal) 40 sn daha ölçülür, sonra grafik ve özet üretilir.
# Sonunda karşılaştırma tablosu oluşturulur ve sonuçlar Git'e gönderilir.
# Kullanım (Cloud Shell): nohup ./scripts/olcum-hepsi.sh > results/olcum-hepsi.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/.."

log() { printf '\n[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

pod_hash() { kubectl get rollout demo-api -n "demo-$1" -o jsonpath='{.status.currentPodHash}'; }

# Git'teki değişiklik CI + Argo CD üzerinden kümeye ulaşıp yeni bir sürüm başlayana kadar bekler.
wait_new_revision() {
  local strategy="$1" old="$2"
  for _ in $(seq 1 60); do
    [[ "$(pod_hash "$strategy")" != "$old" ]] && return 0
    sleep 10
  done
  echo "HATA: demo-$strategy için 10 dk içinde yeni sürüm başlamadı" >&2
  return 1
}

# Rollout Healthy olana veya iptal edilene kadar bekler (iptalde hata vermez).
wait_finished() {
  kubectl argo rollouts status demo-api -n "demo-$1" --timeout 900s || true
  kubectl argo rollouts get rollout demo-api -n "demo-$1" | sed -n '1,8p'
}

python3 -m pip install --user -q -r tools/requirements.txt

# --- 1) Sağlıklı sürüm ---------------------------------------------------------
log "Senaryo 1: sağlıklı sürüm (canary-iyi + bluegreen-iyi)"
c0="$(pod_hash canary)"; b0="$(pod_hash bluegreen)"
./scripts/olcum-baslat.sh canary-iyi canary 1500
./scripts/olcum-baslat.sh bluegreen-iyi bluegreen 1500
sleep 40
./scripts/yeni-surum.sh "Sürüm 2: ürün listesi önbellek başlığıyla döner"
wait_new_revision canary "$c0" &
wait_new_revision bluegreen "$b0"
wait
log "Yeni sürüm kümede, rollout'lar izleniyor"
wait_finished bluegreen
wait_finished canary
sleep 40
./scripts/olcum-bitir.sh canary-iyi
./scripts/olcum-bitir.sh bluegreen-iyi

# --- 2) Hatalı sürüm -----------------------------------------------------------
log "Senaryo 2: kasıtlı hatalı sürüm (canary-kotu + bluegreen-kotu)"
c0="$(pod_hash canary)"; b0="$(pod_hash bluegreen)"
./scripts/olcum-baslat.sh canary-kotu canary 1500
./scripts/olcum-baslat.sh bluegreen-kotu bluegreen 1500
sleep 40
./scripts/hatali-surum.sh canary
./scripts/hatali-surum.sh bluegreen
wait_new_revision canary "$c0" &
wait_new_revision bluegreen "$b0"
wait
log "Hatalı sürüm kümede, analizlerin yakalaması bekleniyor"
wait_finished bluegreen
wait_finished canary
sleep 40
./scripts/olcum-bitir.sh canary-kotu
./scripts/olcum-bitir.sh bluegreen-kotu

log "Git sağlıklı duruma döndürülüyor"
./scripts/duzelt.sh canary
./scripts/duzelt.sh bluegreen

# --- Sonuçlar ------------------------------------------------------------------
python3 tools/compare.py docs/results/*.json > docs/results/karsilastirma.md
cat docs/results/karsilastirma.md
git pull --rebase --quiet
git add results/*.csv docs/results/
git commit -q -m "AKS ölçüm sonuçları: 4 senaryo, grafikler ve karşılaştırma tablosu" \
  -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git push -q
log "TAMAMLANDI"
