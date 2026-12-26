# FridgeCast – Beyaz Eşya Fiyat Tahmincisi – Proje Rehberi (Claude için)

Bu dosya, VS Code'da agent modunda çalışan Claude'un projeyi baştan sona anlaması için yazıldı. Her oturumda önce bu dosyayı oku ve buradaki kurallara uy.

## 1. Biz kimiz, ne yapıyoruz?

- Makine öğrenmesi dersi için proje yapan 4 kişilik bir üniversite öğrenci grubuyuz.
- Süremiz 2 hafta (10 iş günü). Hocamızın şartları:
  - Hazır veri seti kullanılmayacak, verileri kendimiz toplayacağız.
  - Etiketi biz koymayacağız, etiket gerçek hayattan gelecek (gerçek satış fiyatı, resmi fiyat endeksi).
  - Ek donanım kullanılmayacak.
  - Proje kısa sürede yapılabilir olacak.
- Projede yapay zekâ kullanmak serbest.

**Proje fikri:** Boş bir eve beyaz eşya alınacak, ama almak için daha zaman var. Sistem:
1. Kullanıcının girdiği özelliklere göre bir ürünün **bugünkü fiyatını** tahmin eder (Model 1).
2. Fiyatın **1, 3 ve 6 ay sonra** ne olacağını tahmin eder (Model 2).
3. **"Şimdi al" ya da "bekle"** önerisi verir.
4. Birden fazla ürün seçilirse (buzdolabı + çamaşır makinesi + bulaşık makinesi + televizyon) paketin toplam fiyatını bugün ve ileriki aylar için gösterir.

Kategoriler: buzdolabı, çamaşır makinesi, bulaşık makinesi, televizyon.

## 2. Benimle nasıl çalışmalısın?

- Türkçe konuş. Açıklamaları kısa ve sade tut; biz öğrenciyiz, yaptığın şeyin ne işe yaradığını 1–2 cümleyle anlat.
- Kod içindeki yorumları Türkçe yaz.
- Adım adım ilerle: her aşamada önce kısa bir plan yaz, onay al, sonra kodu yaz, çalıştır ve sonucu göster.
- Bir seferde tek bir iş yap. Büyük değişikliklerden önce sor.
- Bir aşama bitince "Bitti, sıradaki adım şu" diye özetle.
- Kod basit ve okunur olsun. Gereksiz soyutlama, sınıf hiyerarşisi ya da karmaşık yapı kurma.
- Bir şeyden emin değilsen (seri kodu, site yapısı, API davranışı) tahmin etme. Kontrol et ya da bize sor.

## 3. Kesin kurallar

- **Veri uydurma.** Fiyat, özellik ya da endeks değeri asla uydurulmaz. Kodu denemek için sahte veri üretirsen dosya adını `ornek_sahte_*.csv` yap ve modeli asla bununla eğitme.
- **Akakçe kullanılmayacak.** Kullanım sözleşmesi (madde 5.6) içeriğin kopyalanmasını yasaklıyor.
- **Hepsiburada ve Trendyol'dan otomatik veri çekilmeyecek.**
- **Web'den otomatik veri çekmeden önce:**
  1. Sitenin `/robots.txt` dosyasını oku ve bize özetle.
  2. Yasaklı yollara girme, giriş gerektiren sayfaya girme.
  3. En fazla 3 saniyede 1 istek at.
  4. Site botu engellerse zorlamaya çalışma (proxy, captcha atlatma vb. yok). Dur ve elle toplamayı öner.
- **Gizli bilgiler:** EVDS API anahtarı `.env` dosyasında durur. `.env` dosyası `.gitignore`'a eklenir ve asla commit edilmez.
- Her veri satırında kaynak URL'si ve toplama tarihi bulunur.

## 4. Veri kaynakları

| Veri | Kaynak | Not |
| --- | --- | --- |
| Ürün fiyatı ve teknik özellikler | Markaların resmi siteleri (Arçelik, Beko, Vestel, Bosch, Samsung, LG). Bosch TV satmıyor; bu modeli bozmaz (her kategori kendi verisine bakar), arayüzde TV için Bosch gizlenir. | Ana yöntem: elle Google Sheets'e girilir, CSV olarak `data/raw/urunler.csv` dosyasına kaydedilir. robots.txt izin verirse yavaş bir script yardımcı olabilir. |
| Beyaz eşya fiyat endeksi (aylık) | FRED, seri kodu `CP0530TRM086NEST` (HICP Household Appliances for Turkey) | Ocak 1996 – Ekim 2026, 2025=100. CSV, anahtar gerekmez: `https://fred.stlouisfed.org/graph/fredgraph.csv?id=CP0530TRM086NEST`. İndirme çalışmazsa sayfadan elle indirilir. |
| Kategori bazında TÜFE alt endeksleri (aylık) | TÜİK, EVDS üzerinden (`bie_tukfiy2025`, 2025=100, 2005-01'den beri) | Doğrulandı (10.12.2026). `05311` büyük mutfak eşyaları → buzdolabı + bulaşık; `05312` çamaşır/kurutma → çamaşır makinesi; `08140` ses ve görüntü ekipmanları → televizyon; `GENEL` genel TÜFE. Dosya: `data/raw/tuik_tufe_alt.csv`. |
| Dolar/TL kuru, mevduat faizi (aylık) | TCMB EVDS 3 (`evds3.tcmb.gov.tr`) | Doğrulandı: `TP.DK.USD.A.YTL` (USD alış, aylık ort.), `TP.TRY.MT01/02/03` (1/3/6 aya kadar vadeli yeni TL mevduat faizi, 2002'den beri). Dosya: `data/raw/evds_kur_faiz.csv`. |

### Ürün tablosunun sütunları (`data/raw/urunler.csv`)

Ortak sütunlar: `kategori, marka, model, fiyat_tl, indirimli_mi, liste_fiyati_tl, enerji_sinifi, renk, kaynak_url, toplama_tarihi`

Kategoriye özel sütunlar:

- Buzdolabı: `toplam_litre, tip, no_frost, ankastre, yukseklik_cm, inverter`
- Çamaşır makinesi: `kapasite_kg, devir_rpm, buhar, inverter_motor, program_sayisi, kurutmali`
- Bulaşık makinesi: `kisilik, program_sayisi, montaj, ucuncu_sepet, ses_db`
- Televizyon: `ekran_inc, cozunurluk, panel, yenileme_hz, isletim_sistemi`

Evet/hayır sütunları `1` / `0` olarak tutulur. Hedef: kategori başına 100–150 ürün, toplam 400–600 satır. Tüm fiyatlar aynı hafta içinde toplanır.

## 5. Modeller

### Model 1 – Fiyat modeli
- Hedef: `log(fiyat_tl)`. Mümkünse liste fiyatı kullanılır, indirim ayrı bir sütunda tutulur.
- Girdiler: kategori, marka, kategoriye özel özellikler.
- **Yalnızca derste (BİL405) işlenen modeller kullanılır.** Ders slaytları `ders_slaytlari/` klasöründe, git dışında.
- Denenecek modeller: ortalama (DummyRegressor, taban), doğrusal regresyon, polinom regresyon, SVR, karar ağacı, rassal orman, KNN. Ön işleme + model tek `Pipeline` içinde; ölçekleme StandardScaler.
- İki yaklaşım karşılaştırılır: tek model + kategori sütunu ile kategori başına ayrı modeller.
- Değerlendirme: %80/%20 eğitim/test (`random_state=42`, kategoriye göre stratify). Ayarlar eğitimde 5 katlı `GridSearchCV` ile seçilir; model seçimi CV hatasına göre yapılır, test yalnızca raporlama içindir. Metrikler: MAE, RMSE, R² (TL) ve MAPE. Özellik önemi, gerçek–tahmin ve ağaç derinliği grafikleri çıkarılır.

### Model 2 – Zaman modeli
- Hedef: kategori endeksinin önümüzdeki 1, 3 ve 6 aydaki yüzde değişimi.
- Girdiler: endeksin geçmiş aylık değişimleri (gecikmeli değerler), dolar/TL kurunun değişimi, ay bilgisi (mevsimsellik, ör. Kasım kampanyaları).
- Modeller: doğrusal regresyon, Ridge, rassal orman. Karşılaştırma tabanı: "son 12 ayın ortalama artışı kadar artar" diyen basit tahmin. Ayar ve model seçimi eğitim döneminde `TimeSeriesSplit` ile yapılır.
- Zamana göre ayırma: 2024 sonuna kadar eğitim, Ocak 2025 – Ekim 2026 test. Rastgele karıştırma yapılmaz.

### Birleştirme ve karar kuralı
- `gelecek_fiyat = bugünkü_tahmin × (1 + beklenen_değişim)`
- Karar kuralı (26.12.2026'da sadeleştirildi, mevduat karşılaştırması kaldırıldı):
  - Her süre için: fiyatın artması bekleniyorsa → **"Şimdi al"**, değilse → **"Bekle"** (`tahmin_et`)
  - Arayüzdeki tek öneri `en_uygun_zaman()`: bugün ve 1/3/6 ay içinde tahmini fiyatı en düşük olan an
    (en ucuz bugünse "Şimdi al", N ay sonraysa "N ay bekle")
- Hepsi tek bir `tahmin_et(urun_ozellikleri, ay)` fonksiyonundan çağrılabilir olmalı.

## 6. Klasör yapısı

```
fridgecast/
├── CLAUDE.md
├── README.md
├── requirements.txt
├── .gitignore            # .env, __pycache__, .ipynb_checkpoints
├── .env                  # EVDS_API_KEY=... (commit edilmez)
├── data/
│   ├── raw/              # urunler.csv, fred_cp0530.csv, evds_kur.csv ...
│   └── processed/        # temizlenmiş veriler
├── notebooks/            # keşif ve deneme defterleri
├── src/
│   ├── veri_indir.py     # FRED ve EVDS indirme
│   ├── temizle.py        # ürün verisini temizleme
│   ├── fiyat_modeli.py   # Model 1
│   ├── zaman_modeli.py   # Model 2
│   └── karar.py          # birleştirme + şimdi al / bekle
├── models/               # kaydedilmiş modeller (.joblib)
├── reports/figures/      # sunum grafikleri
└── app/
    └── streamlit_app.py  # arayüz
```

Kütüphaneler: `pandas, numpy, scikit-learn, matplotlib, evdspy, python-dotenv, joblib, streamlit` (script gerekirse `requests, beautifulsoup4`).

## 7. İş planı (10 iş günü, 14–25 Aralık 2026)

| Gün | İş | Bitti sayılması için |
| --- | --- | --- |
| 1 | Proje iskeleti, `requirements.txt`, `.gitignore`; FRED ve EVDS verisini indiren `veri_indir.py`; TÜİK'te TV endeksi araştırması; marka sitelerinin robots.txt kontrolü | Zaman serileri `data/raw` içinde, robots.txt özeti yazılmış |
| 2–3 | Ürün verisi toplama (elle, gerekirse izinli script) | 400–600 satırlık `urunler.csv` |
| 4 | Temizlik + keşif grafikleri | `data/processed/urunler_temiz.csv`, 4–5 grafik |
| 5 | Fiyat modeli v1 | MAE/MAPE karşılaştırma tablosu |
| 6 | Zaman modeli | Test hatası + tahmin grafiği |
| 7 | Birleştirme + karar kuralı + özellik önemi | Çalışan `tahmin_et()` |
| 8 | Streamlit arayüzü, Community Cloud'a yükleme | Çalışan web linki |
| 9 | Gerçek test: veride olmayan 10 güncel ürün | Tahmin ve gerçek fiyat tablosu |
| 10 | Sunum grafikleri ve demo provası | Sunuma hazır |

B planları: 3. gün sonunda 300 satırın altındaysak televizyon çıkarılır. MAPE %25'in üzerindeyse kategori başına model ve `log(fiyat)` denenir. Streamlit yayını sorun çıkarırsa demo yerelde `streamlit run` ile yapılır.

## 8. Streamlit arayüzü

- Kenar çubuğunda kategori seçimi ve o kategorinin özellik alanları.
- Çıktı: bugünkü tahmini fiyat, 1/3/6 ay sonrası tahmini fiyat, "şimdi al / bekle" önerisi ve kısa gerekçesi.
- "Paket" bölümü: seçilen ürünlerin toplamı, bugün ve 3 ay sonra.
- Altta küçük bir not: tahminlerin kaynakları ve sınırlamaları.

## 9. Sunumda göstereceklerimiz

Verinin nasıl toplandığı ve etiketin neden gerçek olduğu; özellik önemi grafikleri; model karşılaştırma tablosu; zaman modelinin 2025–2026 testi; canlı demo; 10 yeni üründe gerçek test; sınırlamalar.
