# ALODBE Business AI

V1.0.011 — yerel entegrasyon önizlemesi.

Bağımsız bot ağırlıklı hibrit kişisel ve ticari otomasyon. Windows Server 2022 / Python 3.12. 8 GiB RAM bütçesi; 10 GiB yalnızca ileride açık operatör onayıyla. Fiziksel sınır henüz uygulanmadı.

## Mevcut çalışan akış (test ortamı)
- Türkçe, token korumalı yerel Agent Office paneli.
- Beş uzman rol: Director, Commerce, Finance, Social, Growth.
- SQLite kalıcı görev kuyruğu, durum/sonuç gösterimi, bekleyen görevi iptal etme.
- Yerel Ollama HTTP adaptörü (Qwen3:4b, ayrı port 11435, varsayılan worker kapalı); mock HTTP ile test edildi.
- Ürün fiyat eşleştirme, maliyet hesaplaması, kişisel/ticari finans ve RSS işleme prototipleri.

## Önizleme
```powershell
.\scripts\install.ps1
.\scripts\start-preview.ps1
```
Yerel adres: http://127.0.0.1:9130. Üretilen erişim anahtarını terminalden panele gir. Windows betikleri henüz Windows üzerinde yürütülmedi. Model worker yalnızca ayrı, yerel model servisiyle ve açık operatör seçimiyle başlatılabilir; ayrıntılar [entegrasyon önizlemesi](docs/integration-preview.md).

## Güvenlik ve kapsam
Harici işlemler kapalı. Canlı Trendyol, Hepsiburada, N11, sosyal medya ve banka bağlantıları yok. API izinleri ve lisanslar doğrulanmadan entegrasyon yok. Gizli bilgiler ve kişisel veriler Git'e eklenmez. Bebot ve ALODBEBTC bağımsız kalır. Windows fiziksel RAM sınırı, HTTPS, uzak erişim, canlı model ve yük testi, zamanlayıcı, kurulabilir PWA ve departman ekranları üretim öncesi tamamlanmalıdır.
