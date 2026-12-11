# FridgeCast

> Beyaz eşya fiyat tahmincisi: bugün mü alsam, beklesem mi?

Makine öğrenmesi dersi projesi. Buzdolabı, çamaşır makinesi, bulaşık makinesi ve televizyon için:

1. Ürün özelliklerinden **bugünkü fiyatı** tahmin eder (Model 1).
2. Fiyatın **1, 3 ve 6 ay sonraki** değerini tahmin eder (Model 2).
3. Beklenen fiyat artışını mevduat getirisiyle karşılaştırıp **"Şimdi al" / "Bekle"** önerisi verir.
4. Ürünün kendi kategorisinde hangi fiyat/boyut grubunda olduğunu gösterir (K-Means).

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

## Sunumda demoyu açmak (yerel)

Site internete konmadı; sunumda bilgisayarda açılır. İnternet bağlantısı gerekmez (modeller ve veriler klasörde hazır).

1. VS Code'da proje klasörünü açın.
2. Üst menüden **Terminal → New Terminal** seçin.
3. Şu iki satırı sırayla yazıp Enter'a basın:
   ```
   .venv\Scripts\activate
   streamlit run app/streamlit_app.py
   ```
4. Tarayıcıda site kendiliğinden açılır (açılmazsa adres: `http://localhost:8501`).
5. Kapatmak için terminalde **Ctrl + C**.

İlk kez kuran biri için önce yukarıdaki **Kurulum** adımları yapılır.

**Demo önerisi (2 dakika):**
1. Buzdolabı → Arçelik, 500 L, No Frost: bugünkü fiyat ve 1/3/6 ay tahmini, "Ürün grubu" satırı.
2. Öneri kısmı: neden "bekle" dediğini faizle açıklayın.
3. "Pakete ekle" → çamaşır makinesi ve TV'yi de ekleyip paket toplamını gösterin.

## Modelleri baştan üretmek

Sırayla (proje kökünden):

```
python src/veri_indir.py        # FRED, EVDS, TÜİK verileri (.env'de EVDS anahtarı gerekir)
python src/temizle.py           # ham ürün verisi → data/processed/urunler_temiz.csv
python src/fiyat_modeli.py      # Model 1 + grafikler
python src/zaman_modeli.py      # Model 2 + grafik
python src/segment.py           # K-Means ürün grupları
python src/sunum_grafikleri.py  # sunum grafikleri
```

## Sunum için dosyalar

| Ne | Dosya |
| --- | --- |
| Slayt sırası, konuşma notları, olası sorular | `reports/sunum_plani.md` |
| Projenin tamamını anlatan Word raporu (hocaya sunum için) | `reports/FridgeCast_Proje_Raporu.docx` |
| Model kartı (amaç, veri, metrikler, sınırlar) | `reports/model_karti.md` |
| Toplanan veri | `reports/figures/sunum_veri_ozeti.png`, `sunum_fiyat_dagilimi.png` |
| Fiyat modeli karşılaştırması | `reports/figures/sunum_model_karsilastirma.png`, `reports/fiyat_modeli_sonuclar.csv` |
| Gerçek – tahmin, ağaç derinliği, özellik önemi | `reports/figures/fiyat_gercek_tahmin.png`, `fiyat_agac_derinlik.png`, `fiyat_ozellik_onemi.png` |
| Zaman modeli testi (2025–2026) | `reports/figures/zaman_modeli_test_3ay.png`, `reports/zaman_modeli_sonuclar.csv` |
| Karar kuralının mantığı (fiyat artışı ve faiz) | `reports/figures/sunum_fiyat_ve_faiz.png` |
| K-Means ürün grupları | `reports/figures/segment_k_secimi.png`, `segment_dagilim.png`, `segment_dendrogram.png` |
| Veri toplama ve robots.txt | `reports/robots_ozeti.md` |
