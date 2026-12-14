# Demo videosu senaryosu (8–10 dakika)

Hocanın şartları: ekran kaydı + **kendi sesinle** anlatım. Videoda mimari, çalışan uygulama, bulut konsolundaki kaynaklar ve ölçüm sonuçları gösterilecek. **Kodun en az bir kısmını sen açıklayacaksın.** Sesi olmayan veya kodunu açıklayamayan teslim eksik sayılıyor.

Metni ezberden okuma. Aşağıdakiler konuşma notları, kendi cümlelerinle anlat. Çekimden önce bir kez prova et.

**Çekimden önce (5 dk):** Küme maliyet için durduruldu. Azure Cloud Shell'de (portal.azure.com, sağ üstteki `>_` simgesi, **Bash**):

```bash
az aks start -g rg-proje9 -n aks-proje9          # ~5 dk
git clone https://github.com/Utkuuzun14/aks-canary-bluegreen.git && cd aks-canary-bluegreen
cp config.env.example config.env && sed -i 's#KULLANICI_ADI#Utkuuzun14#; s#ornek@ogrenci.edu.tr#231118062@samsun.edu.tr#' config.env
az aks get-credentials -g rg-proje9 -n aks-proje9
./scripts/kubectl-argo-rollouts-kur.sh && export PATH=$HOME/bin:$PATH
gh auth login -h github.com -p https -w          # demo commit'leri için (cihaz kodu)
kubectl argo rollouts get rollout demo-api -n demo-canary   # Healthy olmalı
```

**Hazırlık:** Rollout'lar `Healthy`. Açık sekmeler: Azure Portal, GitHub (Actions), Azure Cloud Shell, tarayıcıda `http://<IP>/canary/`, GitHub'da kod dosyaları.

| Süre | Ekran | Anlatılacaklar |
|---|---|---|
| 0:00–0:40 | README başı | Kendini ve projeyi tanıt. Problem: yeni sürümü kesintisiz ve güvenli yayına almak. İki strateji karşılaştırılıyor. |
| 0:40–2:00 | `docs/mimari.png` | Numaralı akışı anlat: push → Actions → ACR → etiket commit'i → Argo CD → Rollouts → Traefik → Prometheus analizi → rollback. Neden Traefik (ingress-nginx emekli). |
| 2:00–3:00 | Azure Portal | Kaynak grubu: AKS (2 düğüm, Free tier), ACR'deki SHA etiketli imajlar, Load Balancer ve genel IP, bütçe uyarısı. |
| 3:00–4:30 | GitHub'da kod: **kod açıklaması** | `app/main.py` middleware: metrikler nasıl sayılıyor, `ERROR_RATE` ile hata nasıl enjekte ediliyor. `deploy/canary/rollout.yaml` adımları. `analysis.yaml` sorgusu: neden yalnızca yeni sürümün pod'larına bakılıyor (`rollouts_pod_template_hash`). |
| 4:30–6:00 | Cloud Shell + tarayıcı | **Sağlıklı sürüm:** `./scripts/yeni-surum.sh "..."`, Actions'ta hattın çalışması, `kubectl argo rollouts get rollout demo-api -n demo-canary --watch` ile %10 → %50 → %100. Tarayıcıda sayfa renginin değişmesi. (Bekleme sürelerini videoda kırpabilirsin.) |
| 6:00–7:30 | Aynı ekranlar | **Hatalı sürüm:** `./scripts/hatali-surum.sh canary`. Git diff'te `ERROR_RATE: "0.3"`, %10'da analizin başarısız olup **Degraded/Aborted** olması, trafiğin eski sürüme dönmesi. Ardından `./scripts/duzelt.sh canary`: Git tek doğru kaynak. |
| 7:30–9:00 | README 7. bölüm, grafikler | Ölçüm sonuçları: sağlıklı geçişlerde **0 adet 5xx**. Görülen az sayıdaki zaman aşımı **taban ölçümünde de** var, yani dağıtımdan değil ağdan. Hatalı sürümde canary'de kullanıcıların %2,4'ü 60 sn etkilendi, blue-green'de **hiç kimse** etkilenmedi. Hız: blue-green 1 sn, canary 248 sn. Kaynak: blue-green 20,3, canary 12,6 ek pod-dakika. Hangi durumda hangisini seçerdin? |
| 9:00–9:40 | README 9–10 | Güvenlik önlemleri (en az yetkili ACR token'ı, root olmayan pod'lar, kapalı paneller) ve sınırlılıklar (HTTPS yok, tek Traefik kopyası). |
| 9:40–10:00 | – | Kaynakların silineceğini söyle, kapanış. |

**Yükleme:** YouTube'a *liste dışı* (unlisted) veya Google Drive/OneDrive'a yükleyip bağlantıyı README'nin başına ekle.
