# Demo videosu senaryosu (8–10 dakika)

Hocanın şartları: ekran kaydı + **kendi sesinle** anlatım. Videoda mimari, çalışan uygulama, bulut konsolundaki kaynaklar ve ölçüm sonuçları gösterilecek. **Kodun en az bir kısmını sen açıklayacaksın.** Sesi olmayan veya kodunu açıklayamayan teslim eksik sayılıyor.

Metni ezberden okuma. Aşağıdakiler konuşma notları, kendi cümlelerinle anlat. Çekimden önce bir kez prova et.

**Hazırlık:** Rollout'lar `Healthy`. Açık sekmeler: Azure Portal, GitHub (Actions), Azure Cloud Shell, tarayıcıda `http://<IP>/canary/`, GitHub'da kod dosyaları.

| Süre | Ekran | Anlatılacaklar |
|---|---|---|
| 0:00–0:40 | README başı | Kendini ve projeyi tanıt. Problem: yeni sürümü kesintisiz ve güvenli yayına almak. İki strateji karşılaştırılıyor. |
| 0:40–2:00 | `docs/mimari.png` | Numaralı akışı anlat: push → Actions → ACR → etiket commit'i → Argo CD → Rollouts → Traefik → Prometheus analizi → rollback. Neden Traefik (ingress-nginx emekli). |
| 2:00–3:00 | Azure Portal | Kaynak grubu: AKS (2 düğüm, Free tier), ACR'deki SHA etiketli imajlar, Load Balancer ve genel IP, bütçe uyarısı. |
| 3:00–4:30 | GitHub'da kod: **kod açıklaması** | `app/main.py` middleware: metrikler nasıl sayılıyor, `ERROR_RATE` ile hata nasıl enjekte ediliyor. `deploy/canary/rollout.yaml` adımları. `analysis.yaml` sorgusu: neden yalnızca yeni sürümün pod'larına bakılıyor (`rollouts_pod_template_hash`). |
| 4:30–6:00 | Cloud Shell + tarayıcı | **Sağlıklı sürüm:** `./scripts/yeni-surum.sh "..."`, Actions'ta hattın çalışması, `kubectl argo rollouts get rollout demo-api -n demo-canary --watch` ile %10 → %50 → %100. Tarayıcıda sayfa renginin değişmesi. (Bekleme sürelerini videoda kırpabilirsin.) |
| 6:00–7:30 | Aynı ekranlar | **Hatalı sürüm:** `./scripts/hatali-surum.sh canary`. Git diff'te `ERROR_RATE: "0.3"`, %10'da analizin başarısız olup **Degraded/Aborted** olması, trafiğin eski sürüme dönmesi. Ardından `./scripts/duzelt.sh canary`: Git tek doğru kaynak. |
| 7:30–9:00 | README 7. bölüm, grafikler | Ölçüm sonuçları: kaybedilen istek sayıları, canary ve blue-green'in hız, risk ve maliyet farkı (pod grafiği). Hangi durumda hangisini seçerdin? |
| 9:00–9:40 | README 9–10 | Güvenlik önlemleri (en az yetkili ACR token'ı, root olmayan pod'lar, kapalı paneller) ve sınırlılıklar (HTTPS yok, tek Traefik kopyası). |
| 9:40–10:00 | – | Kaynakların silineceğini söyle, kapanış. |

**Yükleme:** YouTube'a *liste dışı* (unlisted) veya Google Drive/OneDrive'a yükleyip bağlantıyı README'nin başına ekle.
