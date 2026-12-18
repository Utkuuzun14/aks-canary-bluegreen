# Demo videosu senaryosu (8–10 dakika)

Hocanın şartları (PROJELER.pdf, "Teslim ve değerlendirme"):
- Ekran kaydı + **kendi sesinle** anlatım, 8–10 dakika.
- Videoda **mimari**, **çalışan uygulama**, **bulut konsolundaki kaynaklar** ve **ölçüm sonuçları** gösterilecek.
- **Kodun en az bir kısmını sen açıklayacaksın.** Sesi olmayan veya kodunu açıklayamayan teslim eksik sayılıyor.
- YouTube'a **liste dışı** (unlisted) ya da Google Drive/OneDrive'a yüklenip link paylaşılacak.

Metni ezberden okuma. Aşağıdakiler konuşma notları, kendi cümlelerinle anlat.

## Kayıt aracı

Windows 11'de hazır gelen **Ekran Alıntısı Aracı** yeterli: **Win+Shift+R** → alanı seç (tüm ekran) → mikrofonun açık olduğunu kontrol et → **Başlat**. Bitince dosyayı kaydet. Uzun beklemeleri kırpmak istersen Windows'taki **Clipchamp** ile kesebilirsin. Beklemelere gerek de yok: aşağıdaki sırada canary ilerlerken kodu anlatıyorsun.

## Çekimden önce (10 dk, kayıt kapalıyken)

Chrome'da şu 5 sekmeyi aç:
1. GitHub deposu: https://github.com/Utkuuzun14/aks-canary-bluegreen (README)
2. GitHub Actions: https://github.com/Utkuuzun14/aks-canary-bluegreen/actions
3. Azure Portal, `rg-proje9` kaynak grubu
4. Uygulama: http://4.225.41.192/canary/
5. Azure Cloud Shell (https://shell.azure.com, **Bash**)

Cloud Shell'de bir kere çalıştır:

```bash
az aks get-credentials -g rg-proje9 -n aks-proje9 --overwrite-existing
mkdir -p ~/bin && curl -fsSL -o ~/bin/kubectl-argo-rollouts \
  https://github.com/argoproj/argo-rollouts/releases/download/v1.10.2/kubectl-argo-rollouts-linux-amd64 \
  && chmod +x ~/bin/kubectl-argo-rollouts && export PATH=$HOME/bin:$PATH
kubectl argo rollouts get rollout demo-api -n demo-canary
```

Son komutta **Status: ✔ Healthy** görmelisin. Görmüyorsan çekime başlama, haber ver.

**Önemli – trafik üreteci:** Analiz, yeni sürüme gelen gerçek isteklerin hata oranına bakar. Hiç istek yoksa ölçülecek bir şey olmaz ve hatalı sürüm yakalanamaz (sorgu boş döner, kural "başarılı" sayar). Bu yüzden kayda başlamadan Cloud Shell'de arka planda sürekli istek gönder:

```bash
while true; do curl -s -o /dev/null -m 2 http://4.225.41.192/canary/api/products; done &
```

Çekim bitince durdur: `kill %1`

Commit'leri **GitHub'ın web düzenleyicisiyle** yapacağız (dosyayı aç → kalem simgesi → değiştir → **Commit changes**). Cloud Shell'de GitHub girişi gerekmez.

## Akış

| Süre | Ekran | Ne yapılır / ne anlatılır |
|---|---|---|
| 0:00–0:40 | README başı | Kendini ve projeyi tanıt. Problem: yeni sürümü kesintisiz ve güvenli yayına almak. Canary ve blue-green karşılaştırılıyor. |
| 0:40–1:50 | README'deki mimari diyagram | Akış: push → GitHub Actions (test + imaj) → ACR → Actions etiketi Git'e yazar → Argo CD Git'i kümeye uygular → Argo Rollouts trafiği Traefik ile kaydırır → Prometheus analizi → sorun varsa otomatik geri dönüş. Neden Traefik: ingress-nginx Mart 2026'da emekliye ayrıldı. |
| 1:50–2:30 | GitHub: `app/release_note.txt` | **Sağlıklı sürüm:** dosyayı web'de düzenle, metni ör. `Sürüm 3: video demosu` yap, **Commit changes**. Actions sekmesine geç: `ci-cd` hattı başladı. "Commit ile başlayan otomatik dağıtım hattı" bu. |
| 2:30–3:30 | Azure Portal | Hat çalışırken: kaynak grubu (AKS + ACR), AKS düğüm havuzu (2 düğüm), ACR'deki `demo-api` imajları (commit SHA'sı etiketli), bütçe uyarısı (20 $). |
| 3:30–5:30 | GitHub'da kod (**kod açıklaması**) + Cloud Shell | Cloud Shell'de `kubectl argo rollouts get rollout demo-api -n demo-canary --watch` başlat, yan tarafta %10 → %50 → %100 ilerlerken kodu anlat: `app/main.py` metrikler nasıl sayılıyor, `ERROR_RATE` ile hata nasıl enjekte ediliyor. `deploy/canary/rollout.yaml` adımları (10 → 50 → 100, araya 2'şer dk bekleme). `deploy/canary/analysis.yaml`: hata oranı ≤ %5 ve p95 ≤ 0,5 sn; neden yalnızca yeni sürümün pod'larına bakılıyor (`rollouts_pod_template_hash`). |
| 5:30–6:00 | Tarayıcı | Canary %100'e ulaşınca http://4.225.41.192/canary/ sayfasını yenile: yeni sürüm notu ve renk görünür. |
| 6:00–7:30 | GitHub + Cloud Shell | **Kasıtlı hatalı sürüm:** `deploy/canary/rollout.yaml` dosyasını web'de aç, 40. satırdaki `value: "0"` değerini `value: "0.3"` yap (isteklerin %30'u hata döner), commit et. Cloud Shell'de `--watch` açık: %10'da analiz başarısız olur, rollout **Degraded / Aborted** olur, trafik otomatik olarak eski sürüme döner. Bu 2–3 dakika sürebilir (Argo CD'nin değişikliği görmesi ~1 dk + analiz 30 sn arayla 2 başarısız ölçüm). **Degraded yazısını görmeden düzeltme commit'ini yapma.** Sonra aynı satırı `"0"` yapıp tekrar commit et: Git tek doğru kaynak. |
| 7:30–9:00 | README 7. bölüm (sonuçlar, grafikler) | Kaybedilen istek ölçümü: sağlıklı geçişlerde **0 adet 5xx**. Görülen birkaç zaman aşımı **dağıtım yokken de** (taban ölçümü) var, yani dağıtımdan değil ağdan. Hatalı sürümde canary'de kullanıcıların %2,4'ü 60 sn etkilendi, blue-green'de **hiç kimse** etkilenmedi (smoke test reddetti). Hız: blue-green geçişi 1 sn, canary 248 sn. Maliyet: blue-green 20,3, canary 12,6 ek pod-dakika. Hangi durumda hangisini seçerdin? |
| 9:00–9:40 | README 8–10 | Maliyet (gerçekleşen harcama, Ek B), güvenlik (en az yetkili ACR token'ı, root olmayan pod'lar) ve sınırlılıklar (HTTPS yok, tek Traefik kopyası). |
| 9:40–10:00 | – | Kaynakların teslimden sonra silineceğini söyle, kapanış. |

Hatalı sürüm commit'inden önce sağlıklı sürümün **Healthy (6/6)** olmasını bekle. Commit mesajlarını web düzenleyicide anlamlı yaz (ör. `test: kasıtlı hatalı sürüm (ERROR_RATE 0.3)`, `fix: hata enjeksiyonunu kapat`). Hatalı sürümün analizi bazen 1–2 dakika sürer. Beklerken `analysis.yaml` sorgusunu tekrar gösterebilirsin.

## Yükleme

YouTube → **Oluştur → Video yükle** → Görünürlük: **Liste dışı**. Linki bana gönder, README'ye ve rapora ben eklerim.
