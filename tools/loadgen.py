#!/usr/bin/env python3
"""Sabit hızda HTTP yükü üretir ve HER isteğin sonucunu CSV'ye yazar.

Dağıtım (rollout) sürerken çalıştırılır; böylece
  - hangi anda hangi sürümün yanıt verdiği (X-App-Version başlığı),
  - kaybedilen istekler (bağlantı hatası, zaman aşımı, 5xx),
  - gecikme
saniye saniye ölçülür. Yalnızca Python standart kütüphanesini kullanır.

Örnek:
  python tools/loadgen.py http://<IP>/canary/api/products --rps 30 --duration 900 \
      --out results/canary-iyi.csv
Ctrl+C (veya kill) ile erken durdurulabilir; o ana kadarki sonuçlar yine kaydedilir.
"""

from __future__ import annotations

import argparse
import collections
import csv
import signal
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FIELDS = ["ts", "status", "latency_ms", "version", "pod", "error"]


def _stop(*_):
    raise KeyboardInterrupt


def send(url: str, timeout: float) -> dict:
    """Tek istek gönderir. status=0 -> yanıt hiç alınamadı (kayıp istek)."""
    started = time.time()
    t0 = time.perf_counter()
    row = {"ts": round(started, 3), "status": 0, "version": "", "pod": "", "error": ""}
    try:
        with urllib.request.urlopen(url, timeout=timeout) as res:
            res.read()
            row.update(
                status=res.status, version=res.headers.get("X-App-Version", ""), pod=res.headers.get("X-Pod-Name", "")
            )
    except urllib.error.HTTPError as exc:  # 4xx/5xx: yanıt geldi ama hatalı
        row.update(status=exc.code, version=exc.headers.get("X-App-Version", ""), pod=exc.headers.get("X-Pod-Name", ""))
    except Exception as exc:  # bağlantı reddi, sıfırlama, zaman aşımı...
        row["error"] = type(exc).__name__
    row["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url")
    parser.add_argument("--rps", type=float, default=30, help="saniyedeki istek sayısı (varsayılan 30)")
    parser.add_argument("--duration", type=float, default=600, help="süre, saniye (varsayılan 600)")
    parser.add_argument("--timeout", type=float, default=5, help="istek zaman aşımı, saniye")
    parser.add_argument("--out", required=True, help="CSV çıktı dosyası")
    args = parser.parse_args()

    # Arka planda (nohup) çalışırken de kill/Ctrl+C sonuçları kaydederek durdursun.
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    rows: list[dict] = []
    lock = threading.Lock()
    stop = threading.Event()

    def done(future):
        with lock:
            rows.append(future.result())

    def report():
        """5 saniyede bir canlı özet: hız, hata, sürüm dağılımı."""
        seen = 0
        while not stop.wait(5):
            with lock:
                window = rows[seen:]
                seen = len(rows)
            if not window:
                continue
            fails = sum(1 for r in window if r["status"] == 0 or r["status"] >= 500)
            versions = collections.Counter(r["version"] or "-" for r in window)
            share = ", ".join(f"{v}: %{100 * c / len(window):.0f}" for v, c in versions.most_common())
            print(
                f"[{time.strftime('%H:%M:%S')}] {len(window) / 5:5.1f} istek/s  hata: {fails:3d}  sürüm: {share}",
                flush=True,
            )

    threading.Thread(target=report, daemon=True).start()
    total = int(args.rps * args.duration)
    workers = max(16, int(args.rps * args.timeout))
    print(
        f"{args.url} -> {args.rps} istek/s, {args.duration:.0f} sn ({total} istek). Ctrl+C ile durdurulabilir.",
        flush=True,
    )

    start = time.perf_counter()
    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        for i in range(total):
            delay = start + i / args.rps - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            pool.submit(send, args.url, args.timeout).add_done_callback(done)
    except KeyboardInterrupt:
        print("\nDurduruldu, bekleyen istekler tamamlanıyor...", flush=True)
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        pool.shutdown(wait=True)
        stop.set()

    with lock:
        result = sorted(rows, key=lambda r: r["ts"])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(result)
    fails = sum(1 for r in result if r["status"] == 0 or r["status"] >= 500)
    print(f"Kaydedildi: {out}  ({len(result)} istek, {fails} başarısız)", flush=True)


if __name__ == "__main__":
    main()
