#!/usr/bin/env python3
"""Dağıtım sırasında pod sayısını ve rollout durumunu düzenli aralıklarla kaydeder.

Maliyet karşılaştırması için kullanılır: blue-green geçiş sırasında pod sayısını ikiye
katlar, canary ise kademeli olarak ek pod açar. Bu fark "ek pod-dakika" olarak ölçülür.

Örnek:
  python tools/pod_sampler.py --namespace demo-canary --out results/canary-iyi-pods.csv
(Ctrl+C veya kill ile durdurulur.) kubectl'in kümeye bağlı olması gerekir.
"""

from __future__ import annotations

import argparse
import csv
import json
import signal
import subprocess
import time
from pathlib import Path

FIELDS = ["ts", "pods", "ready", "phase", "canary_weight", "hashes"]


def _stop(*_):
    raise KeyboardInterrupt


def kubectl_json(*args: str) -> dict:
    out = subprocess.run(["kubectl", *args, "-o", "json"], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def sample(namespace: str) -> dict:
    pods = kubectl_json("get", "pods", "-n", namespace, "-l", "app=demo-api")["items"]
    running = [p for p in pods if p["status"].get("phase") == "Running" and not p["metadata"].get("deletionTimestamp")]
    ready = [
        p
        for p in running
        if any(c["type"] == "Ready" and c["status"] == "True" for c in p["status"].get("conditions", []))
    ]
    hashes: dict[str, int] = {}
    for p in running:
        h = p["metadata"]["labels"].get("rollouts-pod-template-hash", "?")
        hashes[h] = hashes.get(h, 0) + 1
    status = kubectl_json("get", "rollout", "demo-api", "-n", namespace).get("status", {})
    weight = status.get("canary", {}).get("weights", {}).get("canary", {}).get("weight", "")
    return {
        "ts": round(time.time(), 3),
        "pods": len(running),
        "ready": len(ready),
        "phase": status.get("phase", ""),
        "canary_weight": weight,
        "hashes": ";".join(f"{h}={n}" for h, n in sorted(hashes.items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--interval", type=float, default=5)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        print(f"{args.namespace} izleniyor, Ctrl+C ile durdurun -> {out}", flush=True)
        try:
            while True:
                try:
                    row = sample(args.namespace)
                    writer.writerow(row)
                    fh.flush()
                    print(
                        f"[{time.strftime('%H:%M:%S')}] pod={row['pods']} hazır={row['ready']} "
                        f"durum={row['phase']} canary%={row['canary_weight']} {row['hashes']}",
                        flush=True,
                    )
                except subprocess.CalledProcessError as exc:
                    print("kubectl hatası:", exc.stderr.strip(), flush=True)
                time.sleep(args.interval)
        except KeyboardInterrupt:
            print("\nKaydedildi:", out, flush=True)


if __name__ == "__main__":
    main()
