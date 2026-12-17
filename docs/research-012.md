# V1.0.012 — Ürün araştırması ve korumalı Windows önizlemesi

**Durum (17 Aralık 2026):** kod ve Linux testleri. Canlı satıcı API, gerçek Ollama çıkarımı ve Windows Server 2022 çekirdek/iş yükü testleri NOT_RUN. Üretim veya 7/24 otomasyon dağıtımı değildir.

## Veri kapsamı
- CSV: tam başlık sırası `market,seller,product_code,title,customer_price_try,observed_at,source,stock`. Piyasalar TRENDYOL, HEPSIBURADA, N11. Türk lirası, nokta ondalık ayırıcı, ISO 8601 saat dilimli gözlem zamanı, kaynak zorunlu; stok boş olabilir. 512 KB ve 1000 satır sınırı. Hatalı dosya kısmen yazılmaz. Tekrarlar içerik özetiyle ayıklanır. Doğrulanmamış operatör gözlemi olarak işaretlenir.
- Tam GTIN doğrulaması ve market/satıcı bazında son gözlem. 48 saatten eski, sıfır stoklu veya aynı anda çelişen kayıtları en düşük fiyat hesabına alma. Bilinmeyen stok doğrulanmış stok değildir. GTIN olmayan mağaza kodu saklanır, çapraz market eşleştirmesine girmez. Sonuçlar tüm pazarın temsili değildir; talep, satış hacmi, komisyon ve gerçek kâr bilinmiyorsa uydurulmaz.
- Trendyol resmi V2 **kendi mağazasına ait** onaylı ürünler, tek sayfa GET, 10 sn istek arası, 2 MB cevap sınırı; müşteri tarafından görülen fiyat ve kaynak. Varsayılan kapalı. Anahtarlar yalnızca kullanıcı tarafından yerel süreç ortamına verilir; Git veya panel formuna yazılmaz. `ALODBE_TRENDYOL_READ_ENABLED=1`, `ALODBE_TRENDYOL_SELLER_ID`, `ALODBE_TRENDYOL_API_KEY`, `ALODBE_TRENDYOL_API_SECRET`. Prod hesap bilgileri gerekir. Stage erişim veya rakip verisi vaat edilmez. Kimlik doğrulaması ya da ağ hatasında otomatik tekrar yok. Hepsiburada/N11 canlı API henüz yok.
- Resmi kaynaklar:
  - https://developers.trendyol.com/docs/ürün-filtreleme-onaylı-ürün-v2
  - https://developers.trendyol.com/docs/2-authorization
- Maliyet hesaplayıcısı tüm yedi gider tutarını açıkça ister; sonuç katkı tahmini, kesin vergi sonrası net kâr değil.
- Commerce Agent'a GTIN karşılaştırma kanıtlarını kuyruğa gönderme; model otomatik olarak internete erişmez, harici eylem veya sipariş oluşturmaz.

## Finans ve sosyal medya
Kişisel, ticari ve paper kayıtları ayrı sorgulanır; tutarlar sabit kuruş hassasiyetiyle ayrı para birimlerinde saklanır. Nakit akışı özetleri yalnızca operatör girdisi, banka mutabakatı ve tam çift taraflı muhasebe değildir. Sosyal medya taslağı ve izinli RSS dosyası gözlemleri kalıcıdır; gerçek trend doğrulaması, paylaşım, hesap bağlantıları ve reklam harcaması kapalı. Kayıtların silme/şifreleme/yedekleme ve kullanıcı ayrımı politikası henüz tamamlanmadı.

## Windows kaynak koruması
`scripts/start-guarded.ps1` (yalnızca panel) veya açıkça `-OllamaExe 'C:\...\ollama.exe'` (ayrı model süreci) ile foreground yerel önizleme. Başlatıcı **kendi sürecini** özel Windows Job Object içine alır, 8 GiB job-wide **commit** sınırı ve kill-on-close ayarını doğrular. Önceden çalışan model süreçlerini bağlamaz. Alt süreçler job üyeliğini devralır; model dinleyicisi ve panel aynı job içinde doğrulanmadan worker çalışmaz. 85% RSS tahmini eşiği, 1 GiB host rezervi, 4 GiB model tahmini korunur. Job commit sınırı fiziksel çalışma seti/RSS sınırı ile birebir aynı değildir; dosya eşlemeli bellek ve kullanıcı sunucusundaki gerçek yük ayrıca ölçülmeli. Windows'ta doğrulama başarısız olursa yeni süreçler başlatılmamalı. 10 GiB açık operatör onayı olmadan kullanılmaz.
Model yalnızca ayrı `var/ollama-models` altında önceden kurulmuş qwen3:4b ile çalışır; model indirme otomatik yapılmaz. 9130 ve 11435 loopback dışında açık port yok; port çakışmasında durur. Mevcut Bebot, ALODBEBTC, Tailscale, firewall, görevler ve servisler değişmez. HTTPS ve uzak erişim hâlâ yok.
Microsoft docs: https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information

## Test
`python -m pytest -q` — Linux Python 3.12: 43 başarılı, 1 Windows çekirdek testi atlandı, 2 bağımlılık deprecation uyarısı. Trendyol ve Ollama testleri kontrollü sahte HTTP yanıtlarıdır (canlı bağlantı değildir). Node JS syntax ve Python compile kontrolü. Windows'ta aynı test komutu gerçek job üyeliği/çocuk süreç testini çalıştırır; bu tur Windows sonucu yoktur.

## Kalan kapılar
Gerçek Windows ve Qwen3 testi, model hazırlama, gerçek satıcı bağlantısı doğrulaması, HB/N11 API ve izinli ürün keşif kaynakları, PWA/HTTPS, tekrarlanan iş planlama, REVIEW çözüm ekranı, veri yedekleme/saklama, gerçek yük ölçümü. Harici işlem yetkileri kapalı.
