# FridgeCast

> Beyaz eşya fiyat tahmincisi: bugün mü alsam, beklesem mi?

Makine öğrenmesi dersi projesi. Buzdolabı, çamaşır makinesi, bulaşık makinesi ve televizyon için:

1. Ürün özelliklerinden **bugünkü fiyatı** tahmin eder (Model 1).
2. Fiyatın **1, 3 ve 6 ay sonraki** değerini tahmin eder (Model 2).
3. Beklenen fiyat artışını mevduat getirisiyle karşılaştırıp **"Şimdi al" / "Bekle"** önerisi verir.

Ayrıntılı proje rehberi: [CLAUDE.md](CLAUDE.md)

## Kurulum

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

EVDS API anahtarı proje kökündeki `.env` dosyasına yazılır (commit edilmez):

```
EVDS_API_KEY=anahtarınız
```
