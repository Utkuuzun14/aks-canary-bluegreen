| Senaryo | Sonuç | Geçiş süresi (sn) | Kaybedilen/başarısız istek | Başarısız oran (%) | Bağlantı/zaman aşımı | Yeni sürüme giden istek | Yeni sürümde hata | p95 gecikme (ms) | En yüksek pod | Ek pod-dakika |
|---|---|---|---|---|---|---|---|---|---|---|
| bluegreen-iyi | tamamlandı | 1 | 18 | 0.126 | 18 | 10148 | 0 | 69 | 8 | 20.29 |
| bluegreen-kotu | yeni sürüm kullanıcı trafiği almadı | - | 0 | 0.0 | 0 | 0 | 0 | 68 | 8 | 3.26 |
| canary-iyi | tamamlandı | 248 | 24 | 0.17 | 24 | 5180 | 0 | 69 | 8 | 12.57 |
| canary-kotu | geri dönüldü (rollback) | - | 39 | 0.517 | 0 | 180 | 39 | 69 | 5 | 1.54 |
| taban-bluegreen | yeni sürüm kullanıcı trafiği almadı | - | 14 | 0.156 | 14 | 0 | 0 | 69 | 4 | 0.0 |
| taban-canary | yeni sürüm kullanıcı trafiği almadı | - | 4 | 0.044 | 4 | 0 | 0 | 69 | 4 | 0.0 |
