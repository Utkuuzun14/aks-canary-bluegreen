#!/usr/bin/env bash
# Betiklerin ortak yardımcıları: ayarları yükler, gerekli araçları kontrol eder.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ ! -f "$ROOT_DIR/config.env" ]]; then
  echo "HATA: config.env yok. Önce: cp config.env.example config.env (ve değerleri doldurun)" >&2
  exit 1
fi
# shellcheck source=/dev/null
source "$ROOT_DIR/config.env"

# Sabitlenmiş sürümler (tekrarlanabilir kurulum); bu dosyayı source eden betikler kullanır.
# shellcheck disable=SC2034
ARGOCD_VERSION="v3.6.1"
# shellcheck disable=SC2034
ROLLOUTS_VERSION="v1.10.2"
# shellcheck disable=SC2034
TRAEFIK_CHART_VERSION="42.4.1"
# shellcheck disable=SC2034
PROMETHEUS_CHART_VERSION="29.47.2"

need() {
  for tool in "$@"; do
    command -v "$tool" >/dev/null 2>&1 || { echo "HATA: '$tool' kurulu değil." >&2; exit 1; }
  done
}

step() { printf '\n==> %s\n' "$*"; }
