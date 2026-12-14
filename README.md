# Yönetilen Kubernetes'te Blue-Green ve Canary Dağıtım

**Bulut Bilişim Dersi – Proje 9** · Utku Uzun (231118062)

Bir REST API'nin yeni sürümleri, Azure Kubernetes Service (AKS) üzerinde **kesintisiz** yayına alınır. Git'e atılan tek bir commit; test, imaj derleme, GitOps senkronizasyonu ve kademeli dağıtımı başlatır. Yeni sürüm, Prometheus metrikleriyle otomatik olarak değerlendirilir; hata oranı veya gecikme eşiği aşılırsa sistem **insan müdahalesi olmadan geri döner (rollback)**. Aynı uygulama iki stratejiyle (canary ve blue-green) çalıştırılıp hız, risk ve maliyet açısından ölçülerek karşılaştırılır.

| | Bağlantı |
|---|---|
| Demo videosu | ⏳ *video yüklendikten sonra eklenecek* |
| Canlı adres (isteğe bağlı) | `http://<GENEL-IP>/canary/` · `http://<GENEL-IP>/bluegreen/` |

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
| **GitHub Actions** | CI: test, imaj, etiket güncelleme | Depoyla entegre ve ücretsiz. |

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

> ⚠️ Öğrenci aboneliğinde bölge başına **4 vCPU** kotası ve izin verilen bölge kısıtı var. Varsayılan ayar 2 × `Standard_B2als_v2` (toplam 4 vCPU). Bölge seçimi için: Portal > Policy > Assignments > *Allowed resource deployment regions*.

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

Her senaryo sırasında iki araç birlikte çalıştırılır (ayrıntılar: [`docs/OLCUM.md`](docs/OLCUM.md)):

- `tools/loadgen.py`: Saniyede **30 istek** sabit hızda gönderir ve her isteğin zamanını, durum kodunu, gecikmesini ve yanıt veren sürümü CSV'ye yazar. Her istek yeni bir TCP bağlantısıyla gider, böylece endpoint değişiklikleri doğrudan yakalanır.
- `tools/pod_sampler.py`: 5 saniyede bir pod sayısını, rollout durumunu ve canary ağırlığını kaydeder.
- `tools/analyze.py` / `tools/compare.py`: Grafikleri ve aşağıdaki tabloyu üretir.

**Tanımlar:**
- **Kaybedilen istek:** Hiç yanıt alınamayan istek (bağlantı reddi veya sıfırlama, 5 sn zaman aşımı) ya da 5xx.
- **Geçiş süresi:** Yeni sürümün verdiği ilk yanıttan, trafiğin kalıcı olarak ≥ %99'unun yeni sürümde olduğu ana kadar geçen süre.
- **Ek pod-dakika:** Başlangıç pod sayısının üzerinde çalışan pod'ların süreyle çarpımı. Ek kaynak, dolayısıyla maliyet göstergesi.

## 7. Sonuçlar

> ⏳ **Bu bölüm AKS üzerinde yapılan ölçümlerden sonra doldurulacak.** Tablo `python tools/compare.py docs/results/*.json` çıktısıdır, grafikler `docs/results/` altındadır.

### 7.1 Karşılaştırma tablosu

| Senaryo | Sonuç | Geçiş süresi (sn) | Kaybedilen/başarısız istek | Başarısız oran (%) | Yeni sürüme giden istek | Yeni sürümde hata | p95 gecikme (ms) | En yüksek pod | Ek pod-dakika |
|---|---|---|---|---|---|---|---|---|---|
| canary-iyi | ⏳ | | | | | | | | |
| canary-kotu | ⏳ | | | | | | | | |
| bluegreen-iyi | ⏳ | | | | | | | | |
| bluegreen-kotu | ⏳ | | | | | | | | |

### 7.2 Grafikler

| Canary – sağlıklı sürüm | Canary – hatalı sürüm (rollback) |
|---|---|
| ⏳ `docs/results/canary-iyi.png` | ⏳ `docs/results/canary-kotu.png` |
| **Blue-green – sağlıklı sürüm** | **Blue-green – hatalı sürüm** |
| ⏳ `docs/results/bluegreen-iyi.png` | ⏳ `docs/results/bluegreen-kotu.png` |

### 7.3 Değerlendirme: hız, risk, maliyet

Aşağıdaki karşılaştırma tasarımdan çıkan beklentilerdir. Ölçümden sonra tablodaki sayılarla doğrulanacak veya düzeltilecek.

| Ölçüt | Canary | Blue-green |
|---|---|---|
| **Hız** | Yavaş, tasarım gereği. Bekleme adımlarının toplamı ~5 dk + analiz süresi. | Hızlı. Yeni pod'lar hazır olup duman testi geçince tek seferde geçiş. |
| **Risk (hatalı sürüm)** | Hata, trafiğin yalnızca %10'u yeni sürümdeyken yakalanır. Etkilenen kullanıcı oranı küçük ama sıfır değil. | Duman testinin yakaladığı hatalarda kullanıcıya **sıfır** etki. Yalnızca gerçek yükte ortaya çıkan hatalar geçişten sonra fark edilir ve o anda **tüm** kullanıcılar etkilenir. |
| **Maliyet (ek kaynak)** | Adım adım artar: %10'da +1 pod, %50'de +2, %100 adımında kısa süre +4. | Geçiş boyunca kapasite **iki katı** (+4 pod), duman testi ve izleme süresince. |
| **Geri dönüş** | Anlık (stable hiç kapanmaz). | Anlık (blue `scaleDownDelaySeconds` boyunca hazır). |
| **Ne zaman seçilmeli?** | Gerçek kullanıcı trafiğinde yavaş yavaş güven kazanmak istendiğinde, ek kapasite pahalıysa. | Hızlı ve atomik geçiş gerektiğinde, sürümler karışık çalışamıyorsa (ör. şema değişikliği), iki katı kapasite karşılanabiliyorsa. |

## 8. Maliyet analizi

| Kaynak | Fiyatlandırma | Not |
|---|---|---|
| AKS kontrol katmanı (Free tier) | Ücretsiz | SLA yok, öğrenci projesi için yeterli. |
| 2 × `Standard_B2als_v2` düğüm | Saatlik (VM + işletim diski) | Toplam maliyetin en büyük kalemi. |
| Standard Load Balancer + genel IP | Saatlik + kural/veri | Traefik servisiyle otomatik oluşur. |
| Azure Container Registry (Basic) | Günlük sabit ücret | |
| GitHub Actions | Ücretsiz (genel depo) | |

⏳ **Gerçek harcama:** Azure Portal > Cost Management > Cost analysis ekran görüntüsü ve servis bazlı toplam (Ek B).

**Maliyet önlemleri:** Aylık bütçe ve e-posta uyarısı (%50 / %80 gerçekleşen, %100 tahmini; `01-azure-altyapi.sh`). Düğüm sayısı sabit (otomatik ölçekleme yok). Prometheus'ta kalıcı disk yok. Kullanılmadığında `az aks stop`. Proje bitince `./scripts/99-sil.sh` ile tüm kaynaklar silinir.

**Strateji maliyetine etkisi:** Bu kümede düğüm sayısı sabit olduğu için blue-green'in ek pod'ları faturayı doğrudan artırmıyor, mevcut boş kapasiteyi kullanıyor. Otomatik ölçeklenen gerçek bir ortamda ise "ek pod-dakika" değeri, ek düğüm saatine dönüşür.

## 9. Güvenlik

- **En az yetki ile CI:** GitHub Actions, ACR'ye yalnızca `demo-api` deposuna yazabilen, 90 günlük bir **repository-scoped token** ile erişiyor. ACR admin hesabı kapalı. Token GitHub Secrets'ta duruyor, kodda veya Git geçmişinde yok.
- **Şifresiz imaj çekme:** AKS, ACR'den imajları yönetilen kimlikle (AcrPull) çekiyor. Kümede kayıt defteri şifresi tutulmuyor.
- **Pod güvenliği:** Uygulama ad alanları `pod-security.kubernetes.io/enforce: restricted` etiketli. Pod'lar root olmayan kullanıcıyla (UID 10001), salt okunur kök dosya sistemiyle, tüm Linux yetenekleri kaldırılmış ve `seccomp: RuntimeDefault` ile çalışıyor.
- **Yönetim arayüzleri internete kapalı:** Argo CD, Argo Rollouts paneli ve Prometheus'a yalnızca `kubectl port-forward` ile erişiliyor. İnternete yalnızca uygulamanın kendisi açık.
- **Tedarik zinciri:** İmajlar commit SHA'sıyla etiketleniyor (değişmez etiket, `latest` kullanılmıyor). Araç ve chart sürümleri sabitlenmiş.
- **Bakımı süren bileşenler:** Emekliye ayrılan ingress-nginx yerine Traefik kullanıldı.

## 10. Sınırlılıklar ve geliştirme fikirleri

- **HTTPS yok:** Alan adı olmadığı için uygulama genel IP üzerinden HTTP ile sunuluyor. Gerçek ortamda alan adı + Traefik'in Let's Encrypt entegrasyonu ile TLS eklenmeli.
- **Tek Traefik kopyası:** 4 vCPU kotası nedeniyle giriş denetleyicisi tek pod. Çökerse tüm trafik durur. Üretimde en az 2 kopya ve PodDisruptionBudget gerekir.
- **Prometheus kalıcı değil:** Pod yeniden başlarsa metrik geçmişi sıfırlanır. Bu, analiz için yeterli ama uzun dönem izleme için uygun değil.
- **Trafik olmadan analiz:** Yeni sürüm hiç trafik almazsa analiz sonucu boş olur ve "başarılı" sayılır. Canlı ortamda düşük trafikli saatler için sentetik trafik veya en az örnek sayısı koşulu eklenmeli.
- **Tek bölge, tek küme:** Bölge çapında bir arızaya karşı koruma yok.

## 11. Kaynakların silinmesi

```bash
./scripts/99-sil.sh     # kaynak grubu (AKS, düğümler, LB, IP, ACR) ve bütçe silinir
```

⏳ Silme sonrası `az group list` çıktısının ekran görüntüsü (Ek A).

## 12. Depo yapısı

```
app/                    FastAPI uygulaması, testler, Dockerfile
deploy/canary/          Canary Rollout, servisler, TraefikService, IngressRoute, AnalysisTemplate
deploy/bluegreen/       Blue-green Rollout, servisler, IngressRoute, duman testi + analiz
deploy/argocd/          Argo CD Application tanımları
platform/               Traefik ve Prometheus Helm değerleri
scripts/                Kurulum, demo, ölçüm ve silme betikleri
tools/                  Yük üretici, pod örnekleyici, analiz ve karşılaştırma araçları
docs/                   Mimari diyagram, ölçüm rehberi, sonuçlar
results/                Ham ölçüm verileri (CSV)
.github/workflows/      CI/CD hattı
```

## Ekler

**Ek A – Bulut konsolu ekran görüntüleri** ⏳
AKS kümesi ve düğüm havuzu · ACR'de etiketlenmiş imajlar · Load Balancer ve genel IP · Argo CD uygulamaları (Synced/Healthy) · Argo Rollouts panelinde canary adımları ve iptal edilmiş (aborted) bir rollout · Bütçe uyarısı · Silme sonrası kaynak grubu listesi

**Ek B – Harcama özeti** ⏳
Cost Management > Cost analysis, servis bazında gruplanmış toplam harcama.

## Kaynaklar

1. Kubernetes Steering and Security Response Committees, *Ingress NGINX: Statement*, 29 Ocak 2026. https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/
2. Argo Rollouts belgeleri: Traefik trafik yönetimi. https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/traefik/
3. Argo Rollouts belgeleri: Analysis & Progressive Delivery. https://argo-rollouts.readthedocs.io/en/stable/features/analysis/
4. Argo CD belgeleri. https://argo-cd.readthedocs.io/
5. Microsoft Learn: ACR repository-scoped token'ları. https://learn.microsoft.com/azure/container-registry/container-registry-repository-scoped-permissions

## Yapay zekâ kullanım beyanı

> ✏️ *Teslimden önce bu metni oku ve gerçekte olanla birebir örtüştüğünden emin ol.*

Bu projede Anthropic'in **Claude** yapay zekâ asistanı kapsamlı biçimde kullanılmıştır:

- **Kod ve yapılandırma:** Uygulama kodu (`app/`), testler, Dockerfile, Kubernetes ve Argo manifestleri (`deploy/`), Helm değerleri (`platform/`), GitHub Actions hattı, kurulum, demo ve ölçüm betikleri (`scripts/`) ile ölçüm araçları (`tools/`) Claude tarafından yazılmıştır.
- **Kurulum ve ölçümler:** Azure kaynaklarının kurulumu, demo senaryolarının çalıştırılması ve ölçümler, benim Azure ve GitHub hesaplarımda, benim iznim ve gözetimimle Claude tarafından yürütülmüştür.
- **Araştırma ve rapor:** Araç sürümlerinin güncelliği, ingress-nginx'in emekliye ayrılması ve Azure for Students kısıtları hakkında araştırma ile bu README'nin metni Claude tarafından hazırlanmıştır.

Proje konusunun seçimi ve hesapların (Azure, GitHub) sağlanması, sonuçların incelenmesi ve demo videosundaki anlatım bana aittir. Sistemin nasıl çalıştığını, bileşenlerin neden seçildiğini ve kodun önemli kısımlarını inceledim ve açıklayabilirim.
