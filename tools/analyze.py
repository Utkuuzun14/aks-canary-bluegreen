#!/usr/bin/env python3
"""loadgen.py (ve isteğe bağlı pod_sampler.py) çıktısını analiz eder; grafik + özet üretir.

Hesaplananlar:
  - Toplam / başarısız istek; başarısızlar türüne göre (bağlantı-zaman aşımı, 5xx)
  - Yeni sürüme giden istek sayısı ve bunların kaçının hata aldığı (kullanıcıya etki)
  - Geçiş süresi: yeni sürümün ilk yanıtından trafiğin >= %99'unun yeni sürümde olduğu ana kadar
  - Sonuç: tamamlandı / geri dönüldü (rollback) / yeni sürüm hiç trafik almadı
  - Gecikme p50 / p95 / p99
  - (pod CSV verilirse) en yüksek pod sayısı ve ek pod-dakika (maliyet göstergesi)

Örnek:
  python tools/analyze.py results/canary-iyi.csv --pods results/canary-iyi-pods.csv \
      --name canary-iyi --out-dir docs/results
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def load_requests(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["ts"] = float(r["ts"])
        r["status"] = int(r["status"])
        r["latency_ms"] = float(r["latency_ms"])
        r["failed"] = r["status"] == 0 or r["status"] >= 500
    if not rows:
        raise SystemExit(f"{path} boş")
    return sorted(rows, key=lambda r: r["ts"])


def load_pods(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["ts"] = float(r["ts"])
        r["pods"] = int(r["pods"])
    return rows


def percentile(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    values = sorted(values)
    idx = min(len(values) - 1, max(0, round(q / 100 * len(values)) - 1))
    return values[idx]


def analyze(rows: list[dict], pods: list[dict] | None) -> tuple[dict, dict]:
    t0 = rows[0]["ts"]
    for r in rows:
        r["sec"] = int(r["ts"] - t0)

    # Sürümler pod'un ReplicaSet hash'ine göre ayrılır (demo-api-<hash>-<id>). Yalnızca ayar
    # değişen (imajı aynı) bir sürüm de böylece ayrı sayılır. Pod adı yoksa sürüm başlığı kullanılır.
    for r in rows:
        r["rev"] = r["pod"].rsplit("-", 2)[-2] if r.get("pod", "").count("-") >= 2 else r["version"]
    labels = {r["rev"]: f"{r['version']}/{r['rev']}" for r in rows if r["rev"]}

    # Eski sürüm = ilk 30 saniyede en çok yanıt veren sürüm.
    early = Counter(r["rev"] for r in rows if r["rev"] and r["sec"] < 30)
    if not early:
        early = Counter(r["rev"] for r in rows if r["rev"])
    old = early.most_common(1)[0][0] if early else ""
    new_rows = [r for r in rows if r["rev"] and r["rev"] != old]
    new_versions = sorted({labels[r["rev"]] for r in new_rows})

    per_sec: dict[int, dict] = defaultdict(lambda: {"n": 0, "fail": 0, "new": 0, "versioned": 0, "lat": []})
    for r in rows:
        b = per_sec[r["sec"]]
        b["n"] += 1
        b["fail"] += r["failed"]
        b["lat"].append(r["latency_ms"])
        if r["rev"]:
            b["versioned"] += 1
            b["new"] += r["rev"] != old
    secs = sorted(per_sec)
    share = {s: (100 * per_sec[s]["new"] / per_sec[s]["versioned"]) if per_sec[s]["versioned"] else None for s in secs}

    first_new = min((r["sec"] for r in new_rows), default=None)
    last_new = max((r["sec"] for r in new_rows), default=None)
    # Rollout'un nasıl bittiğini ölçümün son 5 saniyesi gösterir.
    tail = [share[s] for s in secs[-5:] if share[s] is not None]
    ended_new = bool(tail) and min(tail) >= 99
    ended_old = bool(tail) and max(tail) <= 1
    full_new = None
    if first_new is not None and ended_new:
        for s in secs:
            if s >= first_new and all(share[x] is None or share[x] >= 99 for x in secs if x >= s):
                full_new = s
                break

    if first_new is None:
        outcome = "yeni sürüm kullanıcı trafiği almadı"
    elif full_new is not None:
        outcome = "tamamlandı"
    elif ended_old:
        outcome = "geri dönüldü (rollback)"
    else:
        outcome = "ölçüm bitti, geçiş sürüyordu"

    failed = [r for r in rows if r["failed"]]
    ok_lat = [r["latency_ms"] for r in rows if not r["failed"]]
    summary = {
        "toplam_istek": len(rows),
        "sure_sn": secs[-1] + 1,
        "basarisiz_istek": len(failed),
        "basarisiz_oran_yuzde": round(100 * len(failed) / len(rows), 3),
        "baglanti_veya_zaman_asimi": sum(1 for r in failed if r["status"] == 0),
        "http_5xx": sum(1 for r in failed if r["status"] >= 500),
        "eski_surum": labels.get(old, old),
        "yeni_surum": ",".join(new_versions) or "-",
        "yeni_surume_giden_istek": len(new_rows),
        "yeni_surumde_hata": sum(1 for r in new_rows if r["failed"]),
        "sonuc": outcome,
        "yeni_surum_ilk_yanit_sn": first_new,
        "yeni_surum_son_yanit_sn": last_new,
        "gecis_suresi_sn": (full_new - first_new) if full_new is not None else None,
        "gecikme_p50_ms": percentile(ok_lat, 50),
        "gecikme_p95_ms": percentile(ok_lat, 95),
        "gecikme_p99_ms": percentile(ok_lat, 99),
    }

    pod_series = None
    if pods:
        base = statistics.median(p["pods"] for p in pods[:3])
        extra = 0.0
        for a, b in pairwise(pods):
            extra += max(0, a["pods"] - base) * (b["ts"] - a["ts"])
        summary.update(
            pod_baslangic=base,
            pod_en_yuksek=max(p["pods"] for p in pods),
            ek_pod_dakika=round(extra / 60, 2),
            ek_cpu_istegi_mcpu_dakika=round(extra / 60 * 50, 1),
        )  # pod başına 50m CPU isteği
        pod_series = ([p["ts"] - t0 for p in pods], [p["pods"] for p in pods])

    series = {"secs": secs, "share": share, "per_sec": per_sec, "pods": pod_series}
    return summary, series


def plot(name: str, summary: dict, series: dict, out: Path) -> None:
    secs, share, per_sec = series["secs"], series["share"], series["per_sec"]
    rows = 4 if series["pods"] else 3
    fig, axes = plt.subplots(rows, 1, figsize=(10, 2.4 * rows), sharex=True, constrained_layout=True)
    fig.suptitle(
        f"{name}: {summary['sonuc']}  |  başarısız istek: {summary['basarisiz_istek']} "
        f"(%{summary['basarisiz_oran_yuzde']})",
        fontsize=11,
    )

    xs = [s for s in secs if share[s] is not None]
    axes[0].fill_between(xs, [share[s] for s in xs], step="mid", alpha=0.35, color="#2a7ab9")
    axes[0].plot(xs, [share[s] for s in xs], drawstyle="steps-mid", color="#2a7ab9", lw=1.2)
    axes[0].set_ylabel("Yeni sürüm\npayı (%)")
    axes[0].set_ylim(-5, 105)

    axes[1].bar(secs, [per_sec[s]["fail"] for s in secs], width=1.0, color="#c0392b")
    axes[1].set_ylabel("Başarısız\nistek / sn")

    windows = sorted({s // 5 * 5 for s in secs})
    p95 = [percentile([x for s in range(w, w + 5) if s in per_sec for x in per_sec[s]["lat"]], 95) for w in windows]
    axes[2].plot(windows, p95, color="#7d3c98", lw=1.2)
    axes[2].set_ylabel("p95 gecikme\n(ms, 5 sn)")

    if series["pods"]:
        px, py = series["pods"]
        axes[3].step(px, py, where="post", color="#16a085", lw=1.4)
        axes[3].set_ylabel("Çalışan\npod sayısı")
        axes[3].set_ylim(0, max(py) + 1)
    axes[-1].set_xlabel("Ölçüm başlangıcından itibaren saniye")
    for ax in axes:
        ax.grid(alpha=0.3)
    fig.savefig(out, dpi=130)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("requests_csv")
    parser.add_argument("--pods", help="pod_sampler.py çıktısı (isteğe bağlı)")
    parser.add_argument("--name", required=True, help="senaryo adı, ör. canary-iyi")
    parser.add_argument("--out-dir", default="docs/results")
    args = parser.parse_args()

    rows = load_requests(Path(args.requests_csv))
    pods = load_pods(Path(args.pods)) if args.pods and Path(args.pods).exists() else None
    summary, series = analyze(rows, pods)
    summary["senaryo"] = args.name

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    plot(args.name, summary, series, out_dir / f"{args.name}.png")
    (out_dir / f"{args.name}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    width = max(len(k) for k in summary)
    for k, v in summary.items():
        print(f"{k:<{width}}  {v}")
    print(f"\nGrafik: {out_dir / (args.name + '.png')}\nÖzet:   {out_dir / (args.name + '.json')}")


if __name__ == "__main__":
    main()
