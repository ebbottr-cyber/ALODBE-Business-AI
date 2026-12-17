# V1.0.011 — Entegrasyon önizlemesi (17 Aralık 2026)

Bu sürüm modüller arasındaki ilk çalışan akışı bağlar: yerel panel -> kimlik kontrolü -> SQLite görevi -> tek worker -> yerel model -> kalıcı sonuç. Model cevabı doğrulanmış ticari veri değildir. Beş ajan tek Qwen3:4b modeli ile rol bazında çalışır; görev aktarımı öneridir, otomatik zincir değil.

## Kullanım sınırı
- Yalnızca yerel önizleme. 9130, 127.0.0.1, tek Uvicorn worker ve otomatik başlatma kapalı. Panelin erişim anahtarı PowerShell'de üretilir, tarayıcı belleğinde tutulur. HTTPS, uzak erişim ve üretim dağıtımı yok.
- Model worker varsayılan kapalıdır. `scripts/start-local-model.ps1 -OllamaExe <yerel ollama.exe>` ayrı 11435 portu ve proje içi model dizini kullanır; indirme yapmaz. Qwen3:4b bu ayrı model dizinine operatör tarafından kurulmalıdır. Model kurulum ve Windows yürütme testi yapılmamıştır.
- Model dinleyicisinin PID'si ve 127.0.0.1:11435 bağlaması psutil ile kontrol edilir. `scripts/start-preview.ps1 -EnableWorker -OllamaPid <PID>` sadece kontrollü yerel test içindir. 4 GiB ek tahmin, %85 admission eşiği ve 1 GiB sistem boş RAM rezervi kullanılır. RSS ölçümü ve tahmini kabul kontrolü fiziksel sınır değildir; Windows Job Object ve gerçek Windows yük testi üretim engelidir. 10 GiB onaysız açılmaz.
- Ollama native HTTP API kullanılır (httpx, proxies off, no redirects, 180 s total timeout, 128 KiB response cap, one model, 4096 context, 768 output tokens, keep_alive 0). Pydantic AI research/Office prototypes remain optional; the native adapter uses Pydantic schema validation to avoid requiring upstream agent framework in core. Official API: https://docs.ollama.com/api/chat .
- Görev sonucunun belirsiz kaldığı durumda REVIEW ve yeni görevleri engelleme. REVIEW çözüm ekranı henüz yok; modelin durduğu doğrulanmadan DB elle düzenlenmemeli.
- Kalıcı görev/sorgu/kanıt kayıtları yerel SQLite'tadır; yedekleme, veritabanı şifreleme, silme politikası, kullanıcı ayrımı üretim öncesi gereklidir. Model raporları yalnızca sağlanan kanıtlardır. Gerçek sosyal medya, mağaza, banka, pazaryeri bağlantıları yok; harcama ve paylaşım kapalı.
- Finans ve ürün hesaplama prototiplerinin testleri var, fakat özel departman API/arayüzleri, dış kaynak adaptörleri, tekrar eden zamanlayıcı, PWA kurulabilirliği, otomatik ajan yönlendirme ve gerçek model testi henüz tamamlanmadı.

## Doğrulama
Python 3.12 Linux test ortamında `python -m pytest -q` temel ve entegrasyon testleri çalıştırıldı. Model HTTP testleri MockTransport ile, gerçek çıkarım değil. Tarayıcı JS sözdizimi Node ile kontrol edildi. Windows ve canlı sağlayıcı testleri bekliyor.

Son test sonucu: 23 test geçti, iki bağımlılık deprecation uyarısı. Bu, canlı LLM veya Windows sistem yük testi değildir.
