# Yönetilen Kubernetes'te Blue-Green ve Canary Dağıtım

**Bulut Bilişim Dersi – Proje 9** · Utku Uzun (231118062)

[![ci-cd](https://github.com/Utkuuzun14/aks-canary-bluegreen/actions/workflows/ci-cd.yaml/badge.svg)](https://github.com/Utkuuzun14/aks-canary-bluegreen/actions/workflows/ci-cd.yaml) [![kalite](https://github.com/Utkuuzun14/aks-canary-bluegreen/actions/workflows/kalite.yaml/badge.svg)](https://github.com/Utkuuzun14/aks-canary-bluegreen/actions/workflows/kalite.yaml)

Bir REST API'nin yeni sürümleri, Azure Kubernetes Service (AKS) üzerinde **kesintisiz** yayına alınır. Git'e atılan tek bir commit; test, imaj derleme, GitOps senkronizasyonu ve kademeli dağıtımı başlatır. Yeni sürüm, Prometheus metrikleriyle otomatik olarak değerlendirilir; hata oranı veya gecikme eşiği aşılırsa sistem **insan müdahalesi olmadan geri döner (rollback)**. Aynı uygulama iki stratejiyle (canary ve blue-green) çalıştırılıp hız, risk ve maliyet açısından ölçülerek karşılaştırılır.

| | Bağlantı |
|---|---|
| GitHub deposu | **[github.com/Utkuuzun14/aks-canary-bluegreen](https://github.com/Utkuuzun14/aks-canary-bluegreen)** |
| Demo videosu | **[youtu.be/wJYQeebNmGg](https://youtu.be/wJYQeebNmGg)** (≈12 dk; yönergedeki 8–10 dk sınırının aşılması dersin öğretim üyesine sorulup onaylandı) |
| Canlı adres | Kapalı. Demo videosu çekildikten sonra maliyet nedeniyle tüm kaynaklar 18 Aralık 2026'da silindi (bkz. 11). Canlı link hocanın yönergesinde isteğe bağlı. |

> **Sonuç özeti** (AKS üzerinde ölçüldü, 14 Aralık 2026)
> - **Kesintisiz dağıtım:** Sağlıklı sürüm geçişlerinde iki stratejide de **0 adet 5xx**. Görülen %0,13–0,17'lik bağlantı zaman aşımı, sürüm değiştirilmeyen **taban ölçümünde de** aynı oranda var. Yani dağıtıma bağlı kayıp sıfır.
> - **Otomatik rollback:** Kasıtlı hatalı sürümü canary analizi 60 sn içinde yakaladı (kullanıcı trafiğinin %2,4'ü etkilendi). Blue-green duman testi ise sürümü kullanıcılar hiç görmeden reddetti.
> - **Hız / maliyet:** Blue-green geçişi **1 sn**, canary **248 sn** sürdü. Blue-green geçiş boyunca 2 kat kapasite ve canary'nin ~1,6 katı ek kaynak kullandı.
> - **Maliyet:** ≈ 0,15 $/saat (Load Balancer hariç). En büyük sürpriz AKS'in varsayılan Premium düğüm diskleri oldu.

---

## 1. Amaç

Klasik "eski sürümü kapat, yenisini aç" yaklaşımı hem kesinti yaratır hem de hatalı bir sürümün tüm kullanıcılara aynı anda ulaşmasına yol açar. Bu projenin hedefleri:

1. **Kesintisiz dağıtım:** Sürüm geçişi sırasında kullanıcı isteği kaybetmemek ve bunu ölçerek göstermek.
2. **Otomatik dağıtım hattı:** `git push` ile başlayan, insan müdahalesi gerektirmeyen bir CI/CD + GitOps zinciri.
3. **Otomatik geri dönüş:** Hatalı sürümün metriklerle yakalanıp kendiliğinden geri alınması.
4. **Karşılaştırma:** Canary ve blue-green stratejilerinin hız, risk ve maliyet açısından ölçülmesi.

## 2. Mimari

![Mimari diyagram](docs/mimari.png)

*(Diyagramın kaynağı: [`docs/mimari.mmd`](docs/mimari.mmd))*

**Bir sürümün yolculuğu (diyagramdaki numaralar):**

1. Geliştirici `app/` altında bir değişikliği `main` dalına gönderir.
2. GitHub Actions testleri (`pytest`) çalıştırır. Test başarısızsa zincir burada durur.
3. Docker imajı derlenir ve commit SHA'sı etiketiyle Azure Container Registry'ye (ACR) itilir.
4. Hat, `deploy/*/kustomization.yaml` içindeki imaj etiketini güncelleyip depoya geri commit'ler.
5. Argo CD, depoyu 60 saniyede bir kontrol eder ve değişikliği görür.
6. Argo CD kümeyi Git'e eşitler ve `Rollout` nesnesi yeni imajı alır.
7. Argo Rollouts yeni sürümü seçilen stratejiyle yayına alır (canary'de Traefik ağırlıkları, blue-green'de servis seçicisi).
8. Her adımda Prometheus'tan **yalnızca yeni sürümün** hata oranı ve p95 gecikmesi okunur (AnalysisRun).
9. Eşik aşılırsa rollout iptal edilir ve trafik eski sürüme döner.

### 2.1 Bileşenler ve seçim gerekçeleri

| Bileşen | Görev | Neden bu seçim? |
|---|---|---|
| **Azure Kubernetes Service** (Free tier) | Yönetilen Kubernetes kümesi | Kontrol katmanı ücretsiz, yalnızca düğümler ücretli. Azure for Students kredisiyle kullanılabiliyor. |
| **Azure Container Registry** (Basic) | Sürümlü imaj deposu | AKS'e `--attach-acr` ile bağlanınca küme imajları **yönetilen kimlikle** çeker, kümede şifre tutulmaz. |
| **Azure Load Balancer** + genel IP | Dış trafiğin kümeye girişi | Traefik servisi `LoadBalancer` tipinde olduğu için AKS bunu otomatik oluşturuyor. |
| **Traefik v3** | Giriş denetleyicisi ve ağırlıklı trafik bölme | Argo Rollouts'un doğrudan desteklediği bir trafik yönlendiricisi. Yaygın alternatif ingress-nginx, Mart 2026'da emekliye ayrıldı ve artık güvenlik yaması almıyor [1]. |
| **Argo Rollouts** | Canary / blue-green, analiz, rollback | Kubernetes `Deployment`'ın yapamadığı kademeli trafik ve metrik tabanlı otomatik karar. |
| **Argo CD** | GitOps sürekli dağıtım | Kümenin durumu Git'te tanımlı: değişiklikler izlenebilir, geri alınabilir, elle `kubectl apply` gerekmez. |
| **Prometheus** | Metrik toplama | Argo Rollouts analizlerinin veri kaynağı. Pod etiketleriyle sürüm bazında sorgu yapılabiliyor. |
| **GitHub Actions** | `ci-cd`: test, imaj, etiket güncelleme · `kalite`: ruff, testler, shellcheck, kubeconform, actionlint | Depoyla entegre ve ücretsiz. Her push'ta kod, betik ve manifest kalitesi otomatik denetlenir. |

### 2.2 Uygulama

`app/main.py`: FastAPI ile yazılmış küçük bir ürün listeleme API'si.

- `GET /<önek>/api/products`, `GET /<önek>/api/version`: Her yanıtta `X-App-Version` ve `X-Pod-Name` başlıkları var. Ölçüm aracı, hangi sürümün yanıt verdiğini bu başlıklardan anlar.
- `GET /<önek>/`: Sürüme göre renk değiştiren bir sayfa. Videoda geçişin gözle görülmesi için eklendi.
- `/metrics`: Prometheus metrikleri. `http_requests_total{route,status}` ve `http_request_duration_seconds` histogramı.
- `/healthz`, `/readyz`: Kubernetes canlılık ve hazırlık kontrolleri.
- **Hata enjeksiyonu:** `ERROR_RATE` (ör. `0.3` → isteklerin %30'u 500 döner) ve `EXTRA_LATENCY_MS` ortam değişkenleri. Hatalı sürüm demosu, bu değerlerin **Git'te** değiştirilmesiyle yapılır.

## 3. Dağıtım stratejileri

### 3.1 Canary (`deploy/canary/`)

```
setWeight 10 → 2 dk bekle → setWeight 50 → 2 dk bekle → setWeight 100 → 1 dk bekle → tamam
               └──────────── arka planda analiz: 30 sn'de bir ölçüm ─────────────┘
```

- Trafik, `TraefikService` nesnesindeki iki servis (`demo-api-stable`, `demo-api-canary`) arasında ağırlıklı bölünür. Ağırlıkları Argo Rollouts yönetir.
- **Analiz** (`analysis.yaml`): Yalnızca yeni sürümün pod'larına bakar (`rollouts_pod_template_hash` etiketi).
  - Hata oranı = 5xx / tüm istekler, eşik **≤ %5**
  - p95 gecikme, eşik **≤ 0,5 sn**
  - İki başarısız ölçümde (`failureLimit: 1`) rollout iptal edilir ve trafiğin tamamı eski sürüme döner.
- Eski sürüm (`stable`) rollout boyunca tam kapasitede çalışmaya devam eder, bu yüzden geri dönüş anlıktır.

### 3.2 Blue-Green (`deploy/bluegreen/`)

```
green (yeni) tam kapasiteyle ayağa kalkar ──► prePromotionAnalysis: duman testi (önizleme servisine 100 istek)
   └─ başarılı ─► aktif servis tek seferde green'e çevrilir ──► postPromotionAnalysis: 2 dk hata oranı izlenir
   └─ başarısız ─► green silinir, kullanıcılar hiç etkilenmez
```

- `demo-api-active` kullanıcı trafiğini, `demo-api-preview` ise yeni sürümü (yalnızca küme içinden) gösterir.
- Geçişten sonra eski sürüm (blue) `scaleDownDelaySeconds: 180` boyunca (terfi sonrası analiz süresinden uzun) hazır tutulur. Terfi sonrası analiz başarısız olursa aktif servis anında blue'ya geri çevrilir.

### 3.3 Kesintisiz geçiş için alınan önlemler

| Önlem | Nerede | Etkisi |
|---|---|---|
| `readinessProbe` (2 sn) | Rollout pod şablonu | Hazır olmayan pod'a trafik gönderilmez. |
| `preStop: sleep 10` | Rollout pod şablonu | Kapanan pod önce endpoint listesinden çıkar, Traefik ona yeni istek göndermeyi bırakır. |
| `--timeout-graceful-shutdown 20` | Dockerfile (uvicorn) | SIGTERM gelince açık istekler tamamlanır. |
| `terminationGracePeriodSeconds: 40` | Rollout pod şablonu | Yukarıdaki iki sürenin toplamından uzun. |
| Eski sürüm tam kapasitede | Her iki strateji | Geçiş sırasında kapasite düşmez. |

## 4. Kurulum

**Gereksinimler:** Azure for Students aboneliği, GitHub hesabı. Komutlar **Azure Cloud Shell**'de (Bash) çalıştırıldı: `az`, `kubectl`, `helm`, `git`, `gh` ve `python3` orada hazır kurulu.

> ⚠️ Öğrenci aboneliğinde bölge başına **4 vCPU** kotası ve izin verilen bölge kısıtı var. Bu projede `swedencentral` bölgesinde 2 × `Standard_B2als_v2` (toplam 4 vCPU) kullanıldı. 15 Aralık'ta bölgede bu tipte kapasite kalmadığı için düğüm havuzu 2 × `Standard_B2s_v2` (32 GB disk) ile değiştirildi (bkz. 10.1). Kapasite hatası alınırsa `config.env` içindeki `NODE_SIZE` değiştirilmeli. İzin verilen bölgeler: `az policy assignment list --query "[].parameters.listOfAllowedLocations.value" -o tsv`

```bash
git clone https://github.com/<kullanici>/aks-canary-bluegreen.git && cd aks-canary-bluegreen
cp config.env.example config.env        # bölge, ACR adı, e-posta, depo adresi
gh auth login                           # GitHub secret'larını betikle kaydetmek için

./scripts/01-azure-altyapi.sh           # kaynak grubu, bütçe uyarısı, ACR, AKS (~10 dk)
./scripts/02-kume-bilesenleri.sh        # Traefik, Prometheus, Argo Rollouts, Argo CD
./scripts/03-acr-token-github.sh        # GitHub Actions için yalnızca demo-api'ye yazabilen ACR token'ı
./scripts/init-repo.sh                  # manifestlere ACR ve depo adresini yazar
git add deploy/ && git commit -m "ACR ve depo adreslerini ayarla" && git push
gh workflow run ci-cd                   # ilk imaj derlenir, etiket güncellenir
git pull
./scripts/04-argocd-uygulamalari.sh     # Argo CD uygulamaları; bundan sonrası tamamen GitOps
./scripts/kubectl-argo-rollouts-kur.sh  # rollout'ları izlemek için kubectl eklentisi
```

Kullanılan sürümler `scripts/lib.sh` içinde sabitlenmiştir: Argo CD v3.6.1, Argo Rollouts v1.10.2, Traefik chart 42.4.1 (Traefik v3.7.19), Prometheus chart 29.47.2.

## 5. Demo senaryoları

| Senaryo | Komut | Beklenen sonuç |
|---|---|---|
| Sağlıklı sürüm | `./scripts/yeni-surum.sh "Sürüm 2"` | CI → Argo CD → canary %10/%50/%100 ve blue-green geçişi tamamlanır. |
| Hatalı sürüm (canary) | `./scripts/hatali-surum.sh canary` | %10 adımında analiz hatayı yakalar, trafik eski sürüme döner. |
| Hatalı sürüm (blue-green) | `./scripts/hatali-surum.sh bluegreen` | Duman testi başarısız olur, yeni sürüm hiç trafik almaz. |
| Yavaş sürüm | `./scripts/hatali-surum.sh canary yavas` | p95 gecikme eşiği aşılır, rollback olur. |
| Git'i düzeltme | `./scripts/duzelt.sh canary` | Git yeniden sağlıklı sürümü tanımlar (Git = tek doğru kaynak). |

İzleme: `kubectl argo rollouts get rollout demo-api -n demo-canary --watch` veya `kubectl argo rollouts dashboard`.

## 6. Ölçüm yöntemi

Ölçümler 14 Aralık 2026'da, AKS kümesi üzerinde `scripts/olcum-hepsi.sh` betiğiyle insan müdahalesi olmadan alındı (ayrıntılar: [`docs/OLCUM.md`](docs/OLCUM.md)). Yük, Azure Cloud Shell'den (aynı bölge) genel IP'ye gönderildi.

- `tools/loadgen.py`: Her ortama saniyede **30 istek** sabit hızda gönderir. Her isteğin zamanını, durum kodunu, gecikmesini ve yanıt veren pod'u CSV'ye yazar. Her istek yeni bir TCP bağlantısıyla gider, böylece endpoint değişiklikleri doğrudan yakalanır.
- `tools/pod_sampler.py`: 5 saniyede bir pod sayısını, rollout durumunu ve canary ağırlığını kaydeder.
- `tools/analyze.py` / `tools/compare.py`: Grafikleri ve tabloyu üretir. Sürümler, yanıt veren pod'un **ReplicaSet hash'ine** göre ayrılır. Böylece imajı aynı olup yalnızca ayarı değişen hatalı sürüm de ayrı sayılır.

**Senaryolar:** sağlıklı sürüm (`*-iyi`, iki ortam eş zamanlı), kasıtlı hatalı sürüm (`*-kotu`, `ERROR_RATE=0.3`, iki ortam eş zamanlı) ve **taban ölçümü** (`taban-*`). Taban ölçümünde 5 dakika boyunca hiçbir sürüm değişikliği yapılmadı. Bu bir kontrol grubudur: dağıtım olmadan da oluşan kayıpları gösterir.

**Tanımlar:**
- **Başarısız istek:** Hiç yanıt alınamayan istek (bağlantı hatası veya 5 sn zaman aşımı) ya da 5xx.
- **Geçiş süresi:** Yeni sürümün verdiği ilk yanıttan, trafiğin kalıcı olarak ≥ %99'unun yeni sürümde olduğu ana kadar geçen süre.
- **Ek pod-dakika:** Başlangıçtaki 4 pod'un üzerinde çalışan pod'ların süreyle çarpımı. Ek kaynak, dolayısıyla maliyet göstergesi.

## 7. Sonuçlar

### 7.1 Karşılaştırma tablosu

Ham veriler `results/`, özetler ve grafikler `docs/results/` altındadır. Tablo `python tools/compare.py docs/results/*.json` çıktısıdır.

| Senaryo | Sonuç | Toplam istek | Geçiş süresi | Başarısız istek | — bunların 5xx | — bağlantı/zaman aşımı | Yeni sürüme giden istek | Yeni sürümde hata | En yüksek pod | Ek pod-dakika |
|---|---|---|---|---|---|---|---|---|---|---|
| canary-iyi | tamamlandı | 14.153 | 248 sn | 24 (%0,17) | 0 | 24 | 5.180 | 0 | 8 | 12,57 |
| bluegreen-iyi | tamamlandı | 14.274 | **1 sn** | 18 (%0,13) | 0 | 18 | 10.148 | 0 | 8 | 20,29 |
| canary-kotu | **otomatik rollback** | 7.545 | – | 39 (%0,52) | 39 | 0 | 180 | 39 | 5 | 1,54 |
| bluegreen-kotu | **duman testi reddetti** | 7.656 | – | **0** | 0 | 0 | **0** | 0 | 8 | 3,26 |
| taban-canary (kontrol) | sürüm değişmedi | 9.000 | – | 4 (%0,04) | 0 | 4 | – | – | 4 | 0 |
| taban-bluegreen (kontrol) | sürüm değişmedi | 9.000 | – | 14 (%0,16) | 0 | 14 | – | – | 4 | 0 |

Tüm senaryolarda gecikme medyanı ~58 ms, p95 ~69 ms.

### 7.2 Grafikler

Her grafikte yukarıdan aşağıya: yeni sürümün trafik payı, saniyedeki başarısız istek, p95 gecikme (5 sn pencere) ve çalışan pod sayısı.

| Canary – sağlıklı sürüm | Blue-green – sağlıklı sürüm |
|---|---|
| ![canary-iyi](docs/results/canary-iyi.png) | ![bluegreen-iyi](docs/results/bluegreen-iyi.png) |
| **Canary – hatalı sürüm (rollback)** | **Blue-green – hatalı sürüm (reddedildi)** |
| ![canary-kotu](docs/results/canary-kotu.png) | ![bluegreen-kotu](docs/results/bluegreen-kotu.png) |

### 7.3 Bulgular

**1. Dağıtımın kendisi istek kaybettirmedi.** Sağlıklı sürüm geçişlerinde **hiç 5xx oluşmadı**. Ölçülen 24 ve 18 başarısız isteğin tamamı 5 saniyelik bağlantı zaman aşımı. Bunların dağıtımdan kaynaklanmadığını üç gözlem gösteriyor:
- Zaman aşımları iki ortamda da **aynı saniyelerde** oluştu (ölçümün 65., 195., 355. ve 465. saniyeleri). İki ortamın ortak noktası istemci, Azure Load Balancer ve tek Traefik pod'u.
- İlk küme 65. saniyede, yani yeni sürümün hiçbir pod'u henüz yokken oluştu (yeni pod'lar 120. saniyede geldi).
- **Taban ölçümünde**, hiç sürüm değişmeden, aynı türde %0,04–0,16 oranında zaman aşımı görüldü. Bu, dağıtım sırasındaki oranla (%0,13–0,17) aynı büyüklükte.

Sonuç olarak `readinessProbe` + `preStop` + graceful shutdown önlemleriyle her iki stratejide de **dağıtıma bağlı kayıp sıfır** oldu. Ölçülen kayıplar ağ yolundaki kısa kesintilerden kaynaklanıyor (bkz. 10. bölüm).

**2. Hatalı sürüm insan müdahalesi olmadan yakalandı.**
- **Canary:** Hatalı sürüm, trafiğin %10'unu 60 saniye boyunca aldı (ölçümün 49.–109. saniyeleri). Bu sürede 180 istek ona gitti, 39'u 500 döndü. Analiz iki başarısız ölçümden sonra rollout'u iptal etti (`Metric "error-rate" assessed Failed due to failed (2) > failureLimit (1)`) ve trafiğin tamamı eski sürüme döndü. **Kullanıcı trafiğinin %2,4'ü hatalı sürümü gördü, toplam isteklerin %0,52'si hata aldı.**
- **Blue-green:** Yeni pod'lar önizleme servisinde ayağa kalktı. Duman testi 100 istekte 25 hata buldu (`istek=100 hata=25`) ve terfi öncesi analiz başarısız oldu. Yeni pod'ların gelişinden reddedilmeye kadar ~17 saniye geçti. **Hiçbir kullanıcı isteği hatalı sürüme gitmedi.**

**3. Hız:** Blue-green'de trafik tek seferde, **1 saniye** içinde yeni sürüme geçti. Canary'de geçiş tasarım gereği **248 saniye** sürdü (%10 ve %50 adımlarında 2'şer dakika bekleme).

**4. Kaynak / maliyet:** Blue-green geçiş boyunca pod sayısını 4'ten 8'e çıkardı ve eski sürümü terfi sonrası analiz ve `scaleDownDelaySeconds` süresince tuttu: **20,29 ek pod-dakika**. Canary kademeli arttı (5 → 6 → 8): **12,57 ek pod-dakika**. Bu yapılandırmada blue-green, canary'nin yaklaşık **1,6 katı** ek kaynak kullandı.

### 7.4 Değerlendirme: hız, risk, maliyet

| Ölçüt | Canary | Blue-green |
|---|---|---|
| **Hız** | 248 sn (adımlar ve beklemeler gereği) | **1 sn** (tek seferde geçiş) |
| **Risk (hatalı sürüm)** | Trafiğin %2,4'ü hatalı sürüme gitti, isteklerin %0,52'si hata aldı. Hata **gerçek trafikle** yakalandı. | **0 kullanıcı etkilendi**, duman testi yakaladı. Ancak yalnızca duman testinin görebildiği hataları yakalar. Gerçek yükte ortaya çıkan bir hata terfiden sonra **tüm** kullanıcıları etkiler (terfi sonrası analiz bunu 2 dk izler). |
| **Ek kaynak** | 12,57 pod-dakika, en fazla +4 pod | 20,29 pod-dakika, geçiş süresince **2 kat** kapasite |
| **Geri dönüş** | Anlık (stable hiç kapanmaz) | Anlık (eski sürüm 180 sn hazır bekler) |
| **Kesinti (dağıtıma bağlı kayıp)** | 0 | 0 |

**Hangisini ne zaman seçerdim?** Hata türü önceden test edilebiliyorsa ve hızlı, atomik geçiş gerekiyorsa (ör. API sözleşmesi değişikliği, karışık sürüm çalıştırılamayan durumlar) **blue-green**. Hatalar yalnızca gerçek kullanıcı davranışında ortaya çıkıyorsa veya iki kat kapasite pahalıysa **canary**. İkisi birleştirilebilir de: canary adımlarına bir duman testi eklemek, blue-green'in "sıfır etki" avantajını canary'nin gerçek trafikle doğrulamasına ekler.

## 8. Maliyet analizi

### 8.1 Kaynaklar ve birim fiyatlar

Fiyatlar Azure Retail Prices API'sinden (`prices.azure.com`) İsveç Orta bölgesi için 14 Aralık 2026'da alındı (USD, kullandıkça öde).

| Kaynak | Adet | Birim fiyat | Saatlik |
|---|---|---|---|
| AKS kontrol katmanı (Free tier) | 1 | ücretsiz | 0,000 $ |
| VM `Standard_B2als_v2` (Linux) | 2 | 0,0389 $/saat | 0,078 $ |
| Düğüm işletim diski Premium SSD P10 (128 GB) | 2 | 21,68 $/ay | 0,059 $ |
| Standart genel IP (Traefik + küme çıkışı) | 2 | 0,005 $/saat | 0,010 $ |
| Azure Container Registry Basic | 1 | 0,1666 $/gün | 0,007 $ |
| Standard Load Balancer | 1 | kural/veri bazlı | Cost Management'ta |
| GitHub Actions (genel depo) | – | ücretsiz | 0,000 $ |
| **Toplam (Load Balancer hariç)** | | | **≈ 0,154 $/saat ≈ 3,7 $/gün** |

**15 Aralık sonrası (yeni düğüm havuzu):** VM `Standard_B2s_v2` 2 × 0,0864 $/saat = 0,173 $, işletim diski Premium SSD P4 (32 GB) 2 × 5,81 $/ay = 0,016 $/saat. Diğer kalemler aynı. **Toplam ≈ 0,206 $/saat ≈ 4,9 $/gün.** Fiyatlar aynı API'den 15 Aralık'ta alındı. Küçük disk, 8.2'deki disk önerisinin uygulanmış hâli: disk kalemi 0,059 $'dan 0,016 $'a indi. Intel tabanlı B2s_v2 ise AMD tabanlı B2als_v2'den 2,2 kat pahalı (ikisi de 2 vCPU, bellek 4 GB yerine 8 GB). Ölçümlerin tamamı 14 Aralık'ta eski havuzda (B2als_v2) yapıldı.

**Gerçekleşen harcama (15 Aralık 2026, 19:46 TSİ itibarıyla):** **≈ 0,31 $**. Kalemlerin dökümü Ek B'de. Cost Management verisi 24 saate kadar gecikmeli işlendiği için son saatlerin kullanımı bu tutara henüz yansımamış olabilir.

**Toplam harcama (tahmini): ≈ 15–17 $.** Küme 15 Aralık 19:46'dan 18 Aralık 16:47'deki silmeye kadar yaklaşık 69 saat açık kaldı (video hazırlığı ve çekimi). 69 saat × 0,206 $/saat ≈ 14,2 $. Buna 15 Aralık'taki 0,31 $ ve o tarihte gecikmeli işlendiği için tutara yansımamış 14–15 Aralık kullanımı (≈ 1–2 $) eklenince toplam 15–17 $ civarında. Silmeden sonra Cost Management Query API'si art arda `429 Too Many Requests` döndürdüğü için kesin tutar sorgulanamadı. Harcama aylık 20 $ bütçenin altında kaldı ve öğrenci kredisinden düşüldü.

### 8.2 Değerlendirme

- **Disk maliyeti beklenmedik derecede yüksek.** AKS varsayılan olarak her düğüme 128 GB Premium SSD veriyor. Bu, VM ücretinin yaklaşık %76'sı kadar tutuyor. Bir sonraki kurulumda `--node-osdisk-size 32 --node-osdisk-type Managed` veya Standard SSD ile bu kalem büyük ölçüde düşürülebilir. Bu öneri 15 Aralık'taki havuz değişikliğinde uygulandı (8.1); kurulum betiği artık varsayılan olarak 32 GB disk kullanıyor.
- **Stratejinin maliyete etkisi:** Bu kümede düğüm sayısı sabit, bu yüzden blue-green'in ek pod'ları faturayı doğrudan artırmadı, boş kapasiteyi kullandı. Otomatik ölçeklenen bir kümede ise ek pod-dakika, ek düğüm saatine dönüşür. Ölçülen değerlerle blue-green her sürümde canary'nin ~1,6 katı ek kaynak ister ve en kötü anda kapasitenin iki katını gerektirir.
- **Alınan önlemler:** Aylık 20 $ bütçe ve e-posta uyarısı (%50 / %80 gerçekleşen, %100 tahmini), Free tier AKS, sabit 2 küçük düğüm, kalıcı diski olmayan Prometheus, kullanılmadığında `az aks stop` (ölçüm gecesi uygulandı), teslimden sonra `./scripts/99-sil.sh` ile tüm kaynakların silinmesi.

## 9. Güvenlik

- **En az yetki ile CI:** GitHub Actions, ACR'ye yalnızca `demo-api` deposuna yazabilen, 90 günlük bir **repository-scoped token** ile erişiyor. ACR admin hesabı kapalı. Token GitHub Secrets'ta duruyor, kodda veya Git geçmişinde yok.
- **Şifresiz imaj çekme:** AKS, ACR'den imajları yönetilen kimlikle (AcrPull) çekiyor. Kümede kayıt defteri şifresi tutulmuyor.
- **Pod güvenliği:** Uygulama ad alanları `pod-security.kubernetes.io/enforce: restricted` etiketli. Pod'lar root olmayan kullanıcıyla (UID 10001), salt okunur kök dosya sistemiyle, tüm Linux yetenekleri kaldırılmış ve `seccomp: RuntimeDefault` ile çalışıyor.
- **Yönetim arayüzleri internete kapalı:** Argo CD, Argo Rollouts paneli ve Prometheus'a yalnızca `kubectl port-forward` ile erişiliyor. İnternete yalnızca uygulamanın kendisi açık.
- **Tedarik zinciri:** İmajlar commit SHA'sıyla etiketleniyor (değişmez etiket, `latest` kullanılmıyor). Araç ve chart sürümleri sabitlenmiş.
- **Bakımı süren bileşenler:** Emekliye ayrılan ingress-nginx yerine Traefik kullanıldı.

## 10. Karşılaşılan sorunlar, sınırlılıklar ve geliştirme fikirleri

### 10.1 Karşılaşılan sorunlar ve çözümleri

| Sorun | Çözüm |
|---|---|
| Öğrenci aboneliği yalnızca 5 bölgeye izin veriyor (`spaincentral`, `denmarkeast`, `austriaeast`, `belgiumcentral`, `swedencentral`). İlk seçilen `westeurope` reddedilecekti. | Bölge kısıtı Azure Policy'den sorgulandı (`az policy assignment list`), `swedencentral` seçildi. |
| Öğrenci aboneliğinde bölge başına 4 vCPU kotası var. | 2 × `Standard_B2als_v2` (2 vCPU) ile kotaya tam sığıldı. Bileşenlerin CPU istekleri küçük tutuldu. |
| Yaygın giriş denetleyicisi ingress-nginx Mart 2026'da emekliye ayrıldı [1]. | Argo Rollouts'un doğrudan desteklediği Traefik v3 kullanıldı. |
| Hatalı sürüm yalnızca bir ortam değişkenini değiştirdiği için imaj etiketi (ve `X-App-Version` başlığı) aynı kaldı. Analiz aracı eski ve yeni sürümü ayırt edemedi. | Sürümler, yanıt veren pod'un ReplicaSet hash'ine göre ayrılacak şekilde araç düzeltildi (Argo Rollouts da sürümleri bu hash ile ayırır). |
| 15 Aralık'ta durdurulan küme `az aks start` ile açılırken `AllocationFailed` hatası verdi: `swedencentral` bölgesinde `Standard_B2als_v2` kapasitesi kalmamıştı. Küme `provisioningState: Failed` durumunda kaldı. | Kümeyi silmeden düğüm havuzu değiştirildi: `Standard_B2s_v2` tipinde, 32 GB diskli yeni bir sistem havuzu (`pool2`) eklendi, eski havuz silindi, yeni havuz 2 düğüme ölçeklendi. Argo CD uygulamaları kendiliğinden yeniden kurdu; GitOps sayesinde elle hiçbir manifest uygulanmadı. Not: durdurulan kümede düğüm kapasitesi ayrılmış olarak tutulmuyor, `stop/start` kapasite garantisi vermiyor. |
| CI hattı, ACR şifreleri tanımlanmadan çalışırsa başarısız olacaktı. | İş akışı dosyası `[skip ci]` ile eklendi, ilk çalıştırma secret'lar kaydedildikten sonra elle başlatıldı. |

### 10.2 Sınırlılıklar

- **Ağ kaynaklı zaman aşımları:** Ölçümlerin tamamında, dağıtımdan bağımsız olarak %0,04–0,17 oranında 5 sn'lik bağlantı zaman aşımı görüldü (7.3). Olası nedenler: tek kopya Traefik, `externalTrafficPolicy: Local` ile Load Balancer sağlık denetimleri ve her istekte yeni TCP bağlantısı açan istemci. Kök nedeni ayırmak için istemci kümenin içinden de çalıştırılarak ölçüm tekrarlanmalı.
- **Tek Traefik kopyası:** 4 vCPU kotası nedeniyle giriş denetleyicisi tek pod. Çökerse tüm trafik durur. Üretimde en az 2 kopya ve PodDisruptionBudget gerekir.
- **HTTPS yok:** Alan adı olmadığı için uygulama genel IP üzerinden HTTP ile sunuluyor. Gerçek ortamda alan adı + Traefik'in Let's Encrypt entegrasyonu ile TLS eklenmeli.
- **Argo CD yoklama gecikmesi:** Argo CD Git'i 60 sn'de bir kontrol ediyor. Ölçümde bir ortam değişikliği diğerinden ~60 sn sonra aldı. GitHub webhook'u ile bu gecikme sıfıra yakın indirilebilir (Argo CD sunucusunun dışarı açılmasını gerektirir).
- **Prometheus kalıcı değil:** Pod yeniden başlarsa metrik geçmişi sıfırlanır. Analiz için yeterli, uzun dönem izleme için uygun değil.
- **Trafik olmadan analiz:** Yeni sürüm hiç trafik almazsa analiz sonucu boş olur ve "başarılı" sayılır. Düşük trafikli saatler için en az örnek sayısı koşulu eklenmeli.
- **Ölçüm tekrarı:** Her senaryo bir kez ölçüldü. İstatistiksel güven için her senaryo birkaç kez tekrarlanmalı.
- **Tek bölge, tek küme:** Bölge çapında bir arızaya karşı koruma yok.

## 11. Kaynakların silinmesi

```bash
./scripts/99-sil.sh     # kaynak grubu (AKS, düğümler, LB, IP, ACR) ve bütçe silinir
```

Demo videosu çekildikten sonra, **18 Aralık 2026, 16:47 TSİ**'de Azure Cloud Shell'de çalıştırıldı. Çıktı:

```
$ ./scripts/99-sil.sh
'rg-proje9' kaynak grubu ve içindeki HER ŞEY silinecek. Emin misiniz? (evet/hayir) evet
Kalan kaynak grupları (proje9 / MC_ ile başlayan bir şey kalmamalı):
NetworkWatcherRG
```

`rg-proje9` (AKS, ACR, düğümler, Load Balancer, genel IP'ler, diskler) ve AKS'in otomatik oluşturduğu `MC_` grubu silindi, bütçe kaydı kaldırıldı. Geriye yalnızca Azure'un sanal ağ oluşturulunca kendiliğinden açtığı, içinde ücretli kaynak bulunmayan `NetworkWatcherRG` kaldı.

Silmeden sonra GitHub Actions'taki ACR token'ı geçersiz kaldı. `app/` altında yeni bir değişiklik yapılırsa `ci-cd` hattının imaj gönderme adımı hata verir. Sistemi yeniden kurmak için 4. bölümdeki adımlar baştan uygulanmalı.

## 12. Depo yapısı

```
app/                    FastAPI uygulaması, testler, Dockerfile
deploy/canary/          Canary Rollout, servisler, TraefikService, IngressRoute, AnalysisTemplate
deploy/bluegreen/       Blue-green Rollout, servisler, IngressRoute, duman testi + analiz
deploy/argocd/          Argo CD Application tanımları
platform/               Traefik ve Prometheus Helm değerleri
scripts/                Kurulum, demo, ölçüm ve silme betikleri
tools/                  Yük üretici, pod örnekleyici, analiz ve karşılaştırma araçları (+ birim testleri)
docs/                   Mimari diyagram, ölçüm rehberi, sonuçlar, konsol çıktıları
results/                Ham ölçüm verileri (CSV)
.github/workflows/      CI/CD hattı (ci-cd.yaml) ve kalite denetimi (kalite.yaml)
pyproject.toml          Ruff ve pytest ayarları
```

## Ekler

**Ek A – Bulut konsolu kanıtları**
- Komut çıktıları (kaynak grubu, AKS, düğüm havuzu, ACR imaj etiketleri, en az yetkili ACR token'ı, bütçe, Argo CD uygulamaları, rollout geçmişi, başarısız AnalysisRun'lar, Pod Security etiketleri): [`docs/konsol-ciktilari.md`](docs/konsol-ciktilari.md)
- Azure Portal ekran görüntüleri (15 Aralık 2026; hesap adı bulanıklaştırıldı):

| Kaynak grubu `rg-proje9` (AKS + ACR) | AKS düğüm havuzu (`pool2`, 2 düğüm, çalışıyor) | ACR depoları (`demo-api`) |
|---|---|---|
| ![Kaynak grubu](docs/ekran/01-kaynak-grubu.png) | ![AKS düğüm havuzu](docs/ekran/02-aks-dugum-havuzu.png) | ![ACR depoları](docs/ekran/03-acr-depolar.png) |

- Silme sonrası kalan kaynak grupları: 11. bölümdeki komut çıktısı (`rg-proje9` ve `MC_` grubu yok).

**Ek B – Harcama özeti**

Azure Cost Management Query API ile alındı (`ActualCost`, ay başından bugüne, servise göre gruplu; 15 Aralık 2026, 19:46 TSİ):

```bash
az rest --method post \
  --url "https://management.azure.com/subscriptions/$S/providers/Microsoft.CostManagement/query?api-version=2023-11-01" \
  --body '{"type":"ActualCost","timeframe":"MonthToDate","dataset":{"granularity":"None",
           "aggregation":{"c":{"name":"Cost","function":"Sum"}},
           "grouping":[{"type":"Dimension","name":"ServiceName"}]}}'
```

| Servis | Harcama (USD) |
|---|---|
| Virtual Network (genel IP adresleri) | 0,137 |
| Container Registry | 0,095 |
| Virtual Machines | 0,047 |
| Storage (düğüm diskleri) | 0,035 |
| Bandwidth | 0,001 |
| Load Balancer | 0,000 |
| **Toplam** | **≈ 0,31** |

Not: Kümenin ilk açılışından (14 Aralık) bu yana geçen süreye göre VM kalemi düşük görünüyor. Bunun nedeni Cost Management verisinin gecikmeli işlenmesi ve kümenin geceyi durdurulmuş geçirmesi. Bu tablo 15 Aralık itibarıyla. Küme video çekimi için 18 Aralık'a kadar açık kaldı; toplam harcama tahmini ≈ 15–17 $ (hesabı 8. bölümde). Kaynaklar silindikten sonra API sorgu sınırı nedeniyle kesin toplam alınamadı. Harcama aylık 20 $ bütçenin altında kaldı.

## Kaynaklar

1. Kubernetes Steering and Security Response Committees, *Ingress NGINX: Statement*, 29 Ocak 2026. https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/
2. Argo Rollouts belgeleri: Traefik trafik yönetimi. https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/traefik/
3. Argo Rollouts belgeleri: Analysis & Progressive Delivery. https://argo-rollouts.readthedocs.io/en/stable/features/analysis/
4. Argo CD belgeleri. https://argo-cd.readthedocs.io/
5. Microsoft Learn: ACR repository-scoped token'ları. https://learn.microsoft.com/azure/container-registry/container-registry-repository-scoped-permissions

## Yapay zekâ kullanım beyanı

Bu projede Anthropic'in **Claude** yapay zekâ asistanı kapsamlı biçimde kullanılmıştır:

- **Kod ve yapılandırma:** Uygulama kodu (`app/`), testler, Dockerfile, Kubernetes ve Argo manifestleri (`deploy/`), Helm değerleri (`platform/`), GitHub Actions hattı, kurulum, demo ve ölçüm betikleri (`scripts/`) ile ölçüm araçları (`tools/`) Claude tarafından yazılmıştır.
- **Kurulum ve ölçümler:** Azure kaynaklarının kurulumu, demo senaryolarının çalıştırılması ve ölçümler, benim Azure ve GitHub hesaplarımda, benim iznim ve gözetimimle Claude tarafından yürütülmüştür.
- **Araştırma ve rapor:** Araç sürümlerinin güncelliği, ingress-nginx'in emekliye ayrılması ve Azure for Students kısıtları hakkında araştırma ile bu README'nin metni Claude tarafından hazırlanmıştır.

- **Video:** Demo videosunun senaryosu ve konuşma notları (`docs/VIDEO_SENARYOSU.md`) Claude tarafından hazırlanmıştır.

Proje konusunun seçimi, hesapların (Azure, GitHub) sağlanması ve sonuçların incelenmesi bana aittir. Demo videosunu ben çektim ve kendi sesimle anlattım; videodaki sağlıklı ve hatalı sürüm commit'lerini GitHub üzerinden ben yaptım. Videonun kurgusunu da ben yaptım. Sistemin nasıl çalıştığını, bileşenlerin neden seçildiğini ve kodun önemli kısımlarını inceledim ve açıklayabilirim.
