# Ölçüm rehberi

README'deki **Sonuçlar** bölümünü dolduran dört ölçüm bu adımlarla alınır. Her senaryo yaklaşık 10–15 dakika sürer. Komutlar Azure Cloud Shell'de, depo klasöründe çalıştırılır.

## Hazırlık (bir kez)

```bash
python3 -m pip install --user -r tools/requirements.txt   # matplotlib (yalnızca analiz için)
kubectl argo rollouts get rollout demo-api -n demo-canary     # Healthy olmalı
kubectl argo rollouts get rollout demo-api -n demo-bluegreen  # Healthy olmalı
```

## Her senaryo için aynı düzen

1. Ölçümü arka planda başlat (yük üretici + pod örnekleyici):
   `./scripts/olcum-baslat.sh <senaryo> <canary|bluegreen>`
2. **30 saniye bekle.** Analiz aracı ilk 30 saniyede yanıt veren sürümü "eski sürüm" kabul ediyor.
3. Sürümü tetikle (aşağıdaki tablo) ve izle: `kubectl argo rollouts get rollout demo-api -n demo-<strateji> --watch`
4. Rollout bitince (tamamlandı veya iptal edildi) **30 saniye daha** bekle.
5. Ölçümü durdur ve analiz et: `./scripts/olcum-bitir.sh <senaryo>`

| Senaryo | Strateji | Tetik | Sonra |
|---|---|---|---|
| `canary-iyi` | canary | `./scripts/yeni-surum.sh "Sürüm 2"` | – |
| `bluegreen-iyi` | bluegreen | `./scripts/yeni-surum.sh "Sürüm 3"` | – |
| `canary-kotu` | canary | `./scripts/hatali-surum.sh canary` | `./scripts/duzelt.sh canary` |
| `bluegreen-kotu` | bluegreen | `./scripts/hatali-surum.sh bluegreen` | `./scripts/duzelt.sh bluegreen` |

> `yeni-surum.sh` yeni bir imaj ürettiği için iki ortamı da günceller. Her senaryoda yalnızca ilgili ortamın yükü kaydedilir; diğer ortamın geçişi ölçümü etkilemez.
>
> Hatalı sürüm sonrası `duzelt.sh` ile Git düzeltilince Argo CD sağlıklı tanımı yeniden uygular. Bir sonraki ölçüme rollout tekrar `Healthy` olduktan sonra geçilir.

## Tablo ve grafikler

```bash
python3 tools/compare.py docs/results/*.json > docs/results/karsilastirma.md
```

Ham CSV'ler `results/`, grafikler ve özetler `docs/results/` altındadır ve depoya eklenir (ölçümün kanıtı).

## Grafik nasıl okunur?

1. **Yeni sürüm payı (%)**: Canary'de basamaklar (%10 → %50 → %100), blue-green'de tek seferde sıçrama. Rollback'te pay sıfıra düşer.
2. **Başarısız istek / sn**: Kesintisiz geçişte sıfır olmalı. Hatalı sürümde yalnızca yeni sürüme giden isteklerde hata görülür.
3. **p95 gecikme**: Geçiş anlarında sıçrama olup olmadığını gösterir.
4. **Çalışan pod sayısı**: Blue-green'de iki katına çıkış, canary'de kademeli artış. Maliyet karşılaştırmasının dayanağı.
