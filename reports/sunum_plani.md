# FridgeCast – Sunum Planı

Toplam süre: yaklaşık 12–15 dakika (12 slayt + 2 dakika canlı demo). Grafiklerin hepsi `reports/figures/` klasöründe.

Konuşma notları kısa tutuldu. Kendi cümlelerinizle söyleyin, ezberlemeyin.

---

## 1. Başlık
**Slayt:** FridgeCast – "Bugün mü alsam, beklesem mi?" · BİL405 · ekip isimleri

**Not:** Boş bir eve beyaz eşya alacak, ama acelesi olmayan biri için bir karar aracı yaptık.

## 2. Problem ve fikir
**Slayt:** 3 soru:
- Bu ürün bugün kaça?
- 1, 3 ve 6 ay sonra kaça olur?
- Şimdi mi almalıyım, beklemeli miyim?

Kategoriler: buzdolabı, çamaşır makinesi, bulaşık makinesi, TV.

**Not:**
- İki model ve bir karar kuralı var.
- Türkiye'de fiyatlar neredeyse her ay artıyor. Bu yüzden soru "fiyat artacak mı" değil, "paramı bekletirsem faiz bu artışı karşılar mı".

## 3. Veri nasıl toplandı?
**Grafik:** `sunum_veri_ozeti.png`

**Not:**
- 629 ürün, 9 markanın resmi sitesinden, aynı gün toplandı.
- Vestel, Bosch ve LG verisi robots.txt kurallarına uyan, 3,5 saniyede bir istek atan yavaş bir scriptle toplandı.
- Arçelik, Beko ve Samsung gibi siteler botları engellediği için zorlamadık; bu markaları elle girdik.
- Akakçe, Hepsiburada ve Trendyol kullanılmadı (kullanım şartları).
- Her satırda kaynak linki ve tarih var. Ayrıntı: `robots_ozeti.md`.

## 4. Etiket neden gerçek?
**Slayt:** iki kutu:
- Fiyat modeli etiketi → sitede yazan liste fiyatı.
- Zaman modeli etiketi → TÜİK'in resmi fiyat endeksi.

**Grafik:** `sunum_fiyat_dagilimi.png`

**Not:**
- Etiketi biz koymadık.
- Fiyatlar 8 bin TL ile 1 milyon TL arasında çok geniş bir aralıkta. Bu yüzden fiyatın logaritmasını tahmin ediyoruz.

## 5. Model 1 – Fiyat modeli: yöntem
**Slayt:** akış: %80 eğitim / %20 test → Pipeline (doldurma + one-hot + ölçekleme) → GridSearchCV (5 kat) → testte bir kez ölçüm.

**Not:**
- Derste gördüğümüz 7 modeli denedik: ortalama, doğrusal, polinom, SVR, karar ağacı, rassal orman, KNN.
- Hangi modelin seçileceğine test kümesine bakmadan, çapraz doğrulama hatasıyla karar verdik.

## 6. Model 1: sonuçlar
**Grafik:** `sunum_model_karsilastirma.png` (yanına isterseniz `fiyat_gercek_tahmin.png`)

**Not:**
- Herkese ortalama fiyatı söyleyen model %46 yanılıyor. Rassal orman %13,4 yanılıyor, R² 0,86.
- Kategori bazında hata %10–16. En zor kategori buzdolabı, çünkü fiyat aralığı en geniş olan o.

## 7. Aşırı öğrenme ve özellik önemi
**Grafik:** `fiyat_agac_derinlik.png` + `fiyat_ozellik_onemi.png`

**Not:**
- Ağaç derinleştikçe eğitim R²'si 1'e gidiyor, CV R²'si ise bir yerden sonra artmıyor. Bu ezberdir; bu yüzden derinliği çapraz doğrulamayla seçtik.
- Fiyatı en çok belirleyen özellikler hacim, ekran boyu ve yenileme hızı. Marka da önemli.

## 8. Model 2 – Zaman modeli
**Grafik:** `zaman_modeli_test_3ay.png`

**Not:**
- Model, kategori endeksinin gelecek ayki değişimini tahmin ediyor. 3 ve 6 ay, bu tahmin ay ay ileri taşınarak bulunuyor.
- Eğitim 2024 sonuna kadar, test 2025–2026. Veriyi karıştırmadık; zaman sırasına uygun TimeSeriesSplit kullandık.
- Seçilen model Ridge. Basit "son 12 ay ortalaması" yöntemini çapraz doğrulamada geçti.

## 9. Karar kuralı
**Grafik:** `sunum_fiyat_ve_faiz.png`

**Not:**
- Beklenen fiyat artışı net mevduat getirisinden büyükse "Şimdi al", değilse "Bekle".
- Net getiri, faizden %17,5 stopaj düşülerek hesaplanıyor.
- 2022–2023'te fiyatlar faizden hızlı arttı; o dönem "şimdi al" doğru karardı.
- Bugün faiz, fiyat artışından yüksek, bu yüzden sistem "bekle" diyor.

## 10. Ürün grupları (K-Means)
**Grafik:** `segment_dagilim.png` (soru gelirse `segment_k_secimi.png` ve `segment_dendrogram.png`)

**Not:**
- Etiketsiz öğrenme: ürünleri fiyat ve boyuta göre 3 gruba ayırdık.
- k=3'ü dirsek grafiğine ve silüet skoruna bakarak seçtik.
- Sonucu hiyerarşik kümelemeyle (Ward) karşılaştırdık.
- Site, seçilen ürünün hangi gruba düştüğünü gösteriyor.

## 11. Canlı demo (2 dakika)
**Slayt:** `site_onizleme.png` (demo açılmazsa yedek)

Adımlar:
1. Buzdolabı → Arçelik, 500 L, No Frost, alttan dondurucu. Bugün yaklaşık 65 bin TL, 6 ay sonra yaklaşık 71,5 bin TL.
2. Öneri: 6 ayda fiyat %9,8 artıyor, faizin net getirisi %16,9 → "Bekle".
3. "Pakete ekle" → TV ve çamaşır makinesi ekleyip paket toplamını gösterin.

Demo talimatı README'de: terminale `.venv\Scripts\activate` ve ardından `streamlit run app/streamlit_app.py` yazılır.

## 12. Gerçek test (10 yeni ürün)
**Slayt:** `gercek_test_sonuc.csv` tablosu (ürün, gerçek fiyat, tahmin, % hata).

**Not:** Model, hiç görmediği 10 güncel üründe ortalama %17,8 yanıldı (MAE 16.031 TL). 10 ürünün 7'sinde hata %20'nin altında kaldı. En büyük hata Samsung 100" Mini LED TV'de (+%76,4): veride 95" ve üstü yalnızca 4 TV var. Bu ürün çıkarıldığında hata %11,3.

## 13. Sınırlamalar ve sonuç
**Slayt (madde madde):**
- Liste fiyatı kullanıyoruz; kampanyalar modelde yok.
- Fiyatlar tek bir haftada toplandı; zamanla eskir.
- Kategori endeksi tek bir ürünün fiyatını değil, kategorinin ortalamasını gösterir.
- Az ürünü olan markalarda hata daha büyük.
- Bu bir ders projesi, yatırım tavsiyesi değil.

**Not:** Ayrıntılar model kartında: `model_karti.md`.

---

## Olası sorular ve kısa cevaplar

| Soru | Cevap |
| --- | --- |
| Neden XGBoost ya da derin öğrenme yok? | Derste işlenen modellerle sınırlı kaldık. Rassal orman zaten basit modeli üç kat iyileştirdi. |
| Test kümesine bakıp model seçmediniz mi? | Hayır. Seçim çapraz doğrulama hatasıyla yapıldı; test yalnızca en sonda ölçüldü. |
| TV'de 6 aylık fiyat neden 3 aylıktan düşük? | TV endeksi son 4 ayda gerçekten düştü. Model önce küçük bir artış, sonra hafif bir geri çekilme bekliyor. |
| Neden log(fiyat)? | Fiyatlar 8 bin ile 1 milyon TL arasında. Log alınca hatalar yüzde gibi davranıyor ve pahalı ürünler modeli domine etmiyor. |
| Veri sızıntısını nasıl önlediniz? | Bütün ön işleme Pipeline içinde; ölçekleyici ve doldurucu yalnızca eğitim verisine fit ediliyor. |
| Bosch neden TV listesinde yok? | Bosch, Profilo ve Siemens TV satmıyor. Her kategori kendi verisiyle eğitildiği için bu, modeli bozmuyor. |
