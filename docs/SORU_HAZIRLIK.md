# Zoom görüşmesi hazırlığı

Hoca öğrenci başına yaklaşık 5 dakikalık görüşmede 1–2 soru soracak, örneğin "Bu servisi neden seçtin?", "Şu bileşen çökerse ne olur?". Aşağıdaki cevapları **ezberleme, anla**. Her birini kendi cümlelerinle yüksek sesle anlatmayı dene.

## "Neden ... seçtin?"

**Neden Argo Rollouts, normal Deployment değil?**
Kubernetes `Deployment` yalnızca RollingUpdate yapar. Trafiği yüzde olarak bölemez, metriklere bakıp kendiliğinden geri dönemez. Argo Rollouts canary adımlarını, blue-green'i ve Prometheus tabanlı otomatik analizi sağlıyor.

**Neden Traefik?**
Trafiği %10/%50 gibi ağırlıklarla bölebilen ve Argo Rollouts'un doğrudan desteklediği bir giriş denetleyicisi gerekiyordu. En yaygın seçenek ingress-nginx Mart 2026'da emekliye ayrıldı ve artık güvenlik yaması almıyor. Traefik aktif olarak bakımı süren bir proje.

**Neden Argo CD (GitOps)?**
Kümenin olması gereken durumu Git'te tanımlı. Her değişiklik bir commit, yani kim neyi ne zaman değiştirdi belli ve `git revert` ile geri alınabilir. Kümeye elle `kubectl apply` yapılmadığı için "kümede ne çalışıyor?" sorusunun cevabı her zaman Git'te.

**Neden AKS?**
Kontrol katmanı Free tier'da ücretsiz, Azure for Students kredisiyle kullanılabiliyor. ACR ile yönetilen kimlik üzerinden şifresiz entegrasyonu var.

**Neden Prometheus, Azure Monitor değil?**
Argo Rollouts'un Prometheus sağlayıcısı yerleşik. Küme içinden kimlik doğrulaması gerekmeden sorgulanabiliyor. Pod etiketleri metriklere geldiği için yalnızca yeni sürümü ayırmak kolay.

**İmaj etiketi neden commit SHA'sı, neden `latest` değil?**
`latest` değişken bir etiket: hangi kodun çalıştığı belli olmaz, ayrıca Kubernetes aynı etiketi gördüğünde yeni sürüm algılamaz. SHA değişmez ve izlenebilir, her sürüm tek bir commit'e karşılık geliyor.

## "Şu bileşen çökerse ne olur?"

| Bileşen | Ne olur? |
|---|---|
| **Prometheus** | Çalışan uygulama etkilenmez. Rollout sırasında analiz ölçüm yapamaz; ölçümler üst üste hata verince analiz başarısız sayılır, rollout iptal edilip eski sürüme dönülür. Yani sistem güvenli tarafta kalır: emin olamadığı sürümü yayına almaz. |
| **Argo CD** | Çalışan uygulamalar etkilenmez. Sadece Git'teki yeni değişiklikler kümeye uygulanmaz; Argo CD geri gelince eşitler. |
| **Argo Rollouts controller** | Pod'lar ve trafik ağırlıkları olduğu yerde kalır, kullanıcı etkilenmez. Devam eden rollout ilerlemez; controller geri gelince kaldığı yerden devam eder. |
| **Traefik** | Tek kopya olduğu için dış trafik tamamen kesilir. Bu, raporda yazdığım bir sınırlılık. Çözümü en az 2 kopya ve PodDisruptionBudget. |
| **Bir düğüm (VM)** | Üzerindeki pod'lar diğer düğüme taşınır. Kapasite yarıya iner, 4 vCPU kotası yüzünden yeni düğüm eklenemez. |
| **ACR** | Çalışan pod'lar etkilenmez. Yeni pod açılamaz (imaj çekilemez), CI imaj itemez. |
| **GitHub Actions** | Yeni sürüm üretilemez, çalışan sistem etkilenmez. |
| **Yeni sürüm hatalıysa** | Canary: %10 adımında analiz yakalar, trafik eski sürüme döner. Blue-green: duman testi yakalar, kullanıcılar hiç etkilenmez. |

## Ölçüm soruları

**Kaç istek kaybettin?**
Sağlıklı geçişlerde hiç 5xx yok. Canary'de 24, blue-green'de 18 bağlantı zaman aşımı oldu (%0,13–0,17). Bunların dağıtımdan olmadığını şöyle gösterdim: iki ortamda aynı saniyelerde oldular, ilki yeni sürüm daha başlamamışken oldu, ve hiç sürüm değiştirmediğim 5 dakikalık **taban ölçümünde** de aynı oranda görüldüler. Yani dağıtıma bağlı kayıp sıfır.

**Hatalı sürümü ne kadar sürede yakaladın?**
Canary: hatalı sürüm 60 saniye boyunca trafiğin %10'unu aldı, analiz iki başarısız ölçümden sonra geri döndü. Kullanıcı trafiğinin %2,4'ü etkilendi. Blue-green: duman testi yeni pod'lar geldikten ~17 saniye sonra reddetti, hiçbir kullanıcı etkilenmedi.

**Taban ölçümünü neden yaptın?**
Kayıp istekleri gördüğümde bunların dağıtımdan mı ağdan mı geldiğini ayırmak için bir kontrol grubu gerekiyordu. Aynı yükü sürüm değiştirmeden uyguladım ve aynı oranda zaman aşımı gördüm.

**Maliyette seni ne şaşırttı?**
AKS'in varsayılan 128 GB Premium SSD düğüm diskleri neredeyse VM'ler kadar tutuyor (VM'lerin ~%76'sı). Daha küçük veya Standard SSD diskle ciddi tasarruf yapılabilir.

## Kavram soruları

**Canary ile blue-green farkı?**
Canary trafiği kademeli kaydırır: az kullanıcıyla dener, güven arttıkça artırır. Yavaş ama riski küçük ve az ek kaynak ister. Blue-green yeni sürümü tam kapasiteyle hazırlayıp tek seferde geçer: hızlı ve atomik, ama geçiş süresince iki katı kaynak gerekir ve gerçek yükte çıkan bir hata tüm kullanıcıları birden etkiler.

**Analiz yalnızca yeni sürümü nasıl ölçüyor?**
Argo Rollouts her sürümün pod'larına farklı bir `rollouts-pod-template-hash` etiketi koyuyor. Prometheus pod etiketlerini metriklere ekliyor. Analiz sorgusu bu hash ile filtreliyor.

**"Kesintisiz" geçişi nasıl sağladın?**
`readinessProbe` sayesinde hazır olmayan pod'a trafik gitmiyor. `preStop: sleep 10` ile kapanan pod önce trafikten çıkarılıyor. Uvicorn açık istekleri bitirip kapanıyor. Eski sürüm geçiş boyunca tam kapasitede kalıyor. Bunu yük üreticiyle ölçtüm (README 7. bölüm).

**Hatalı sürümü nasıl ürettin?**
Git'te `rollout.yaml` içindeki `ERROR_RATE` değerini 0.3 yaptım. Bu yeni bir sürüm demek. Uygulama isteklerin %30'una 500 dönüyor, analiz bunu yakalıyor.

**Maliyeti nasıl kontrol ettin?**
Bütçe uyarısı, sabit 2 küçük düğüm, Free tier AKS, kalıcı diski olmayan Prometheus, kullanılmadığında `az aks stop`, bitince `99-sil.sh` ile tüm kaynak grubunun silinmesi.

**Güvenlik için ne yaptın?**
CI yalnızca tek ACR deposuna yazabilen token kullanıyor (admin hesabı kapalı). Küme imajları yönetilen kimlikle çekiyor. Pod'lar root olmayan kullanıcıyla ve salt okunur dosya sistemiyle çalışıyor (restricted Pod Security). Yönetim panelleri internete açık değil.

**Yapay zekâyı nerede kullandın?**
Raporun sonundaki beyanda yazdığı gibi dürüstçe anlat: kodu ve kurulumu Claude yaptı, sen hesapları sağladın, süreci yönettin, sonuçları inceledin ve sistemi anlatabiliyorsun. Bunu kanıtlamanın yolu, sorulara kendi cümlelerinle cevap verebilmen.
