#!/usr/bin/env python3
"""analyze.py'nin ürettiği özetleri (docs/results/*.json) tek bir karşılaştırma tablosuna çevirir.

Örnek:
  python tools/compare.py docs/results/*.json > docs/results/karsilastirma.md
Çıktı Markdown tablosudur; README'deki "Sonuçlar" bölümüne yapıştırılır.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

COLUMNS = [
    ("senaryo", "Senaryo"),
    ("sonuc", "Sonuç"),
    ("gecis_suresi_sn", "Geçiş süresi (sn)"),
    ("basarisiz_istek", "Kaybedilen/başarısız istek"),
    ("basarisiz_oran_yuzde", "Başarısız oran (%)"),
    ("baglanti_veya_zaman_asimi", "Bağlantı/zaman aşımı"),
    ("yeni_surume_giden_istek", "Yeni sürüme giden istek"),
    ("yeni_surumde_hata", "Yeni sürümde hata"),
    ("gecikme_p95_ms", "p95 gecikme (ms)"),
    ("pod_en_yuksek", "En yüksek pod"),
    ("ek_pod_dakika", "Ek pod-dakika"),
]


def main() -> None:
    files = [Path(p) for p in sys.argv[1:]]
    if not files:
        raise SystemExit(__doc__)
    data = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(files)]
    print("| " + " | ".join(title for _, title in COLUMNS) + " |")
    print("|" + "---|" * len(COLUMNS))
    for d in data:
        cells = []
        for key, _ in COLUMNS:
            v = d.get(key)
            cells.append("-" if v is None else (f"{v:.0f}" if isinstance(v, float) and key.endswith("_ms") else str(v)))
        print("| " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
