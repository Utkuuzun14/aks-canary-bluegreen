#!/usr/bin/env bash
# Ölçümü ARKA PLANDA başlatır: yük üretici + pod örnekleyici. Terminal kapansa da sürer.
# Kullanım: ./scripts/olcum-baslat.sh <senaryo-adı> canary|bluegreen [süre-sn=900]
# Örnek:    ./scripts/olcum-baslat.sh canary-iyi canary
# Bitirmek: ./scripts/olcum-bitir.sh canary-iyi
set -euo pipefail
cd "$(dirname "$0")/.."

NAME="${1:?Kullanım: $0 <senaryo> canary|bluegreen [süre-sn]}"
STRATEGY="${2:?Kullanım: $0 <senaryo> canary|bluegreen [süre-sn]}"
DURATION="${3:-900}"
IP="$(kubectl -n traefik get svc traefik -o jsonpath='{.status.loadBalancer.ingress[0].ip}')"
mkdir -p results

nohup python3 tools/loadgen.py "http://$IP/$STRATEGY/api/products" --rps 30 --duration "$DURATION" \
  --out "results/$NAME.csv" > "results/$NAME-loadgen.log" 2>&1 &
echo $! > "results/$NAME-loadgen.pid"
nohup python3 tools/pod_sampler.py --namespace "demo-$STRATEGY" --out "results/$NAME-pods.csv" \
  > "results/$NAME-pods.log" 2>&1 &
echo $! > "results/$NAME-pods.pid"

echo "Başladı: $NAME ($STRATEGY, en fazla $DURATION sn). Canlı izleme: tail -f results/$NAME-loadgen.log"
echo "30 sn bekleyip sürümü tetikleyin; rollout bitince 30 sn daha bekleyip: ./scripts/olcum-bitir.sh $NAME"
