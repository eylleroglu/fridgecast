# FridgeCast

> Beyaz eşya fiyat tahmincisi: bugün mü alsam, beklesem mi?

BİL405 Makine Öğrenmesi dersi projesi. Buzdolabı, çamaşır makinesi, bulaşık makinesi ve televizyon için:

1. Ürün özelliklerinden **bugünkü fiyatı** tahmin eder (Model 1 – fiyat modeli).
2. Fiyatın **1, 3 ve 6 ay sonraki** değerini tahmin eder (Model 2 – zaman modeli).
3. Bugün ve 1/3/6 ay sonrası içinde tahmini fiyatın en düşük olduğu anı önerir: en ucuz bugünse **"Şimdi al"**, sonraysa **"N ay bekle"**. Her süre için beklemenin kaç TL'ye mal olacağını gösterir.
4. Ürünün kendi kategorisinde hangi fiyat/boyut grubunda olduğunu gösterir (K-Means).
5. Birden fazla ürün seçilirse paketin toplam fiyatını bugün ve ileriki aylar için gösterir.

## Veri

| Veri | Kaynak |
| --- | --- |
| Ürün fiyatı ve teknik özellikler (629 ürün) | Markaların resmi siteleri |
| Kategori fiyat endeksleri (aylık) | TÜİK TÜFE alt endeksleri, EVDS üzerinden |
| Beyaz eşya fiyat endeksi (aylık) | FRED, `CP0530TRM086NEST` |
| Dolar/TL kuru (aylık) | TCMB EVDS |

Etiketler gerçek hayattan gelir: sitede yazan liste fiyatı ve resmi endeks değeri. Her ürün satırında kaynak URL'si ve toplama tarihi vardır. Veri toplama kuralları için: `reports/robots_ozeti.md`.

## Sonuçlar

- **Fiyat modeli:** CV hatası en düşük olan rassal orman seçildi. Testte MAPE %13,4, R² 0,863. Taban modelin (ortalama) MAPE değeri %46,1.
- **Gerçek test:** veride olmayan 10 güncel üründe ortalama mutlak hata %17,8.
- **Zaman modeli:** 2024 sonuna kadar eğitildi, Ocak 2025 – Ekim 2026 döneminde test edildi.

Ayrıntılar: `reports/fiyat_modeli_sonuclar.csv`, `reports/zaman_modeli_sonuclar.csv`, `reports/gercek_test_sonuc.csv`, `reports/model_karti.md`.

## Kurulum

Python 3 gerekir. Proje klasöründe bir terminal açıp sırayla çalıştırın:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Uygulamayı çalıştırma

İnternet bağlantısı gerekmez; modeller ve veriler klasörde hazırdır.

1. VS Code'da proje klasörünü açın.
2. Üst menüden **Terminal → New Terminal** seçin.
3. Şu satırı yazıp Enter'a basın:
   ```
   .venv\Scripts\python -m streamlit run app/streamlit_app.py
   ```
4. Tarayıcıda uygulama kendiliğinden açılır. Açılmazsa adres: `http://localhost:8501`.
5. Kapatmak için terminalde **Ctrl + C** tuşlarına basın.

## Modelleri baştan üretmek

Veri indirme adımı için EVDS API anahtarı gerekir. Anahtar proje kökündeki `.env` dosyasına yazılır (bu dosya commit edilmez):

```
EVDS_API_KEY=anahtarınız
```

Sonra proje kökünden sırayla:

```
.venv\Scripts\python src/veri_indir.py        # FRED, EVDS, TÜİK verileri
.venv\Scripts\python src/temizle.py           # ham ürün verisi → data/processed/urunler_temiz.csv
.venv\Scripts\python src/fiyat_modeli.py      # Model 1 + grafikler
.venv\Scripts\python src/zaman_modeli.py      # Model 2 + grafik
.venv\Scripts\python src/segment.py           # K-Means ürün grupları
.venv\Scripts\python src/gercek_test.py       # veride olmayan ürünlerle gerçek test
.venv\Scripts\python src/sunum_grafikleri.py  # sunum grafikleri
```

## Klasör yapısı

```
fridgecast/
├── app/streamlit_app.py   # arayüz
├── data/raw/              # toplanan ham veriler
├── data/processed/        # temizlenmiş ürün verisi
├── models/                # kaydedilmiş modeller (.joblib)
├── notebooks/             # keşif defterleri
├── reports/               # sonuç tabloları, rapor ve grafikler
└── src/                   # veri indirme, temizlik, modeller, karar kuralı
```

## Sunum dosyaları

| Ne | Dosya |
| --- | --- |
| Slayt sırası, konuşma notları, olası sorular | `reports/sunum_plani.md` |
| Projenin tamamını anlatan Word raporu | `reports/FridgeCast_Proje_Raporu.docx` |
| Model kartı (amaç, veri, metrikler, sınırlar) | `reports/model_karti.md` |
| Toplanan veri | `reports/figures/sunum_veri_ozeti.png`, `sunum_fiyat_dagilimi.png` |
| Fiyat modeli karşılaştırması | `reports/figures/sunum_model_karsilastirma.png` |
| Gerçek – tahmin, ağaç derinliği, özellik önemi | `reports/figures/fiyat_gercek_tahmin.png`, `fiyat_agac_derinlik.png`, `fiyat_ozellik_onemi.png` |
| Zaman modeli testi (2025–2026) | `reports/figures/zaman_modeli_test_3ay.png` |
| K-Means ürün grupları | `reports/figures/segment_k_secimi.png`, `segment_dagilim.png`, `segment_dendrogram.png` |

**Demo önerisi (2 dakika):**
1. Buzdolabı → Arçelik, 500 L, No Frost: bugünkü fiyat, 1/3/6 ay tahmini ve "Ürün grubu" satırı.
2. Öneri kısmı: "Şimdi al" kutusu ve "Beklerseniz ne olur?" kartları (her süre için kaç TL fark).
3. "Pakete ekle" → çamaşır makinesi ve TV'yi de ekleyip paket toplamını gösterin.

## Sınırlamalar

Tahminler geçmiş eğilime dayanır; kampanyalar ve kur şokları öngörülemez. Veri marka açısından dengesizdir. Bu bir ders projesidir, yatırım tavsiyesi değildir.
