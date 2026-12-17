# ALODBE Business AI
V1.0.012 — yerel geliştirme önizlemesi. Bağımsız bot ağırlıklı e-ticaret, finans ve sosyal medya asistanı. Beş ajan, paylaşılan yerel Qwen3:4b, Windows Server 2022 / Python 3.12. 8 GiB bütçe (10 GiB yalnızca açık operatör onayıyla).

## Kullanılabilir önizleme
- Token korumalı yerel panel, kalıcı ajan görev kuyruğu.
- Üç pazaryeri için operatör CSV gözlemleri, kaynak ve tarih, GTIN fiyat karşılaştırma, katkı tahmini.
- Trendyol resmi V2 salt okunur kendi mağaza adaptörü (varsayılan kapalı, canlı test yok).
- Ayrı kişisel/ticari/paper finans kayıtları ve nakit akışı; RSS dosyaları ve sosyal medya taslak kayıtları.
- Windows özel Job Object üzerinde 8 GiB commit sınırı, ayrı model ve panel portları, fail-closed başlangıç.

## Yerel test
```powershell
.\scripts\install.ps1
.\scripts\start-guarded.ps1
```
Yerel adres http://127.0.0.1:9130. Erişim anahtarı terminalde üretilir. Ayrı modelin hazırlanması ve opsiyonel başlatılması için [V1.0.012 notları](docs/research-012.md). Windows betikleri ve çekirdek testi Linux ortamında çalıştırılmadı; gerçek Ollama/satıcı bağlantısı doğrulanmadı. Commit cap fiziksel RSS ile aynı değildir.

## Güvenlik
Henüz üretim/uzak erişim dağıtımı değil. Harici satın alma, fiyat değiştirme, reklam harcaması ve yayınlama kapalı. Rakiplerin gerçek satış adedi bilinmiyor. Gizli bilgileri ve kişisel verileri Git'e koyma. Bebot ve ALODBEBTC bağımsız kalır.
