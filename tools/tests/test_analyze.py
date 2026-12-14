"""tools/analyze.py için birim testleri: raporun sayılarını üreten mantığın doğruluğu."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analyze import analyze, percentile  # noqa: E402


def make_rows(plan, rps=10):
    """plan: [(saniye_sayısı, yeni_sürüm_oranı, hata_oranı_yeni)] -> sahte loadgen satırları.

    Eski sürüm pod'u 'demo-api-aaaa1111-x', yeni sürüm pod'u 'demo-api-bbbb2222-y'.
    Yeni sürüm payı ve hata oranı deterministik dağıtılır (rastgelelik yok).
    """
    rows, t = [], 1_000_000.0
    for seconds, new_share, new_err in plan:
        for _ in range(seconds):
            new_count = round(rps * new_share)
            err_count = round(new_count * new_err)
            for i in range(rps):
                is_new = i < new_count
                failed = is_new and i < err_count
                rows.append(
                    {
                        "ts": t + i / rps,
                        "status": 500 if failed else 200,
                        "latency_ms": 50.0,
                        "version": "v1",  # imaj aynı: sürümler yalnızca pod hash'iyle ayrılabilir
                        "pod": "demo-api-bbbb2222-y" if is_new else "demo-api-aaaa1111-x",
                        "error": "",
                        "failed": failed,
                    }
                )
            t += 1
    return rows


def test_completed_rollout_detects_switch_time():
    rows = make_rows([(40, 0.0, 0), (20, 0.1, 0), (20, 0.5, 0), (30, 1.0, 0)])
    summary, _ = analyze(rows, None)
    assert summary["sonuc"] == "tamamlandı"
    assert summary["yeni_surum_ilk_yanit_sn"] == 40
    assert summary["gecis_suresi_sn"] == 40  # 40. sn'de ilk yanıt, 80. sn'de %100
    assert summary["basarisiz_istek"] == 0
    assert summary["eski_surum"] == "v1/aaaa1111"


def test_rollback_is_detected_and_errors_attributed_to_new_revision():
    rows = make_rows([(40, 0.0, 0), (60, 0.1, 1.0), (30, 0.0, 0)])
    summary, _ = analyze(rows, None)
    assert summary["sonuc"] == "geri dönüldü (rollback)"
    assert summary["yeni_surume_giden_istek"] == 60
    assert summary["yeni_surumde_hata"] == 60
    assert summary["http_5xx"] == 60
    assert summary["gecis_suresi_sn"] is None


def test_same_image_different_pod_hash_counts_as_new_revision():
    rows = make_rows([(40, 0.0, 0), (10, 1.0, 0)])
    summary, _ = analyze(rows, None)
    assert summary["yeni_surum"] == "v1/bbbb2222"


def test_no_new_revision_means_no_user_traffic():
    rows = make_rows([(60, 0.0, 0)])
    summary, _ = analyze(rows, None)
    assert summary["sonuc"] == "yeni sürüm kullanıcı trafiği almadı"
    assert summary["yeni_surume_giden_istek"] == 0


def test_connection_failures_are_counted_separately():
    rows = make_rows([(40, 0.0, 0)])
    rows[100].update(status=0, pod="", version="", error="URLError", failed=True)
    summary, _ = analyze(rows, None)
    assert summary["basarisiz_istek"] == 1
    assert summary["baglanti_veya_zaman_asimi"] == 1
    assert summary["http_5xx"] == 0


def test_extra_pod_minutes_from_samples():
    rows = make_rows([(40, 0.0, 0)])
    t0 = rows[0]["ts"]
    pods = [{"ts": t0 + s, "pods": n} for s, n in [(0, 4), (5, 4), (10, 4), (20, 8), (80, 8), (140, 4)]]
    summary, _ = analyze(rows, pods)
    assert summary["pod_baslangic"] == 4
    assert summary["pod_en_yuksek"] == 8
    assert summary["ek_pod_dakika"] == 8.0  # 4 ek pod x 120 sn = 8 pod-dakika


def test_percentile():
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 50) == 5
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
