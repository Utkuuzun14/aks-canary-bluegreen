#!/usr/bin/env bash
# Arka plandaki ölçümü durdurur (sonuçlar kaydedilir) ve grafik + özet üretir.
# Kullanım: ./scripts/olcum-bitir.sh <senaryo-adı>
set -euo pipefail
cd "$(dirname "$0")/.."

NAME="${1:?Kullanım: $0 <senaryo>}"
for part in loadgen pods; do
  pidfile="results/$NAME-$part.pid"
  [[ -f "$pidfile" ]] || continue
  pid="$(cat "$pidfile")"
  kill -TERM "$pid" 2>/dev/null || true
  for _ in $(seq 1 30); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
  rm -f "$pidfile"
done
tail -n 2 "results/$NAME-loadgen.log" || true

python3 tools/analyze.py "results/$NAME.csv" --pods "results/$NAME-pods.csv" --name "$NAME" --out-dir docs/results
