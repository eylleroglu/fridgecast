# FridgeCast – Model Kartı

Modelle birlikte teslim edilen kısa kullanma kılavuzu (BİL405, Ders 9).

## 1. Amaç

Boş bir eve beyaz eşya alacak, ama almak için acelesi olmayan kişiye yardımcı olmak.

- **Model 1 – Fiyat modeli:** girilen özelliklere göre ürünün bugünkü liste fiyatını tahmin eder.
- **Model 2 – Zaman modeli:** kategorinin fiyat endeksinin 1, 3 ve 6 ay sonra yüzde kaç değişeceğini tahmin eder.
- **Karar kuralı:** beklenen fiyat artışını aynı süredeki net mevduat getirisiyle (faiz − %17,5 stopaj) karşılaştırır. Artış daha büyükse "Şimdi al", değilse "Bekle, parayı faizde tut" der.
- **Segmentler (gözetimsiz):** ürünü kendi kategorisinde fiyat ve boyuta göre üç gruptan birine yerleştirir.

Tahmin, bir **satın alma zamanlaması kararına** dönüşür. Ürün seçimi ya da marka önerisi yapmaz.

## 2. Veri

| Veri | Kaynak | Boyut | Etiket |
| --- | --- | --- | --- |
| Ürün fiyatı ve özellikleri | Markaların resmi siteleri (Arçelik, Beko, Bosch, Grundig, LG, Profilo, Samsung, Siemens, Vestel) | 629 ürün: buzdolabı 278, TV 133, bulaşık 111, çamaşır 107 | Sitede yazan gerçek liste fiyatı |
| Kategori fiyat endeksleri | TÜİK TÜFE alt endeksleri (EVDS), 2005-01 – 2026-11 | 263 ay | Resmi endeks değeri |
| Dolar/TL kuru, mevduat faizi | TCMB EVDS | Aylık | — |

- **Toplama yöntemi:** Vestel, Bosch ve LG verisi robots.txt kurallarına uyan yavaş bir scriptle toplandı (en fazla 3,5 saniyede 1 istek). Diğer markalar ekip tarafından elle girildi. Akakçe, Hepsiburada ve Trendyol kullanılmadı.
- **Kaynak bilgisi:** her satırda kaynak URL'si ve toplama tarihi (10.12.2026) var.
- **Etiket:** etiketi biz koymadık; gerçek liste fiyatı ve resmi endeks kullanıldı.
- **Marka dengesi:** veri dengesiz. Vestel 224 ürün, Beko 25 ürün. Az ürünü olan markalarda tahmin daha belirsizdir.

## 3. Yöntem

Yalnızca derste işlenen modeller kullanıldı. Ön işleme ve model tek bir `Pipeline` içindedir; böylece sızıntı olmaz.

**Fiyat modeli**
- **Hedef:** log(liste fiyatı).
- **Bölme:** %80 eğitim / %20 test. Kategori oranları korunur; `random_state=42`.
- **Ayar seçimi:** eğitim verisinde 5 katlı `GridSearchCV`.
- **Model seçimi:** CV hatasına göre yapıldı. Test kümesi yalnızca en sonda raporlama için kullanıldı.
- **Denenen modeller:**
  - ortalama (taban)
  - doğrusal ve polinom regresyon
  - SVR (RBF)
  - karar ağacı
  - rassal orman
  - KNN
- **Seçilen:** kategori başına rassal orman.

**Zaman modeli**
- **Hedef:** endeksin gelecek ayki yüzde değişimi. 3 ve 6 aylık tahmin, bu tahmin ay ay ileri taşınarak bulunur (her ayın tahmini bir sonraki ayın girdisi olur). Böylece 1, 3 ve 6 aylık tahminler tek bir fiyat yolunun parçasıdır ve birbiriyle tutarlıdır. Gelecekteki dolar değişiminin son 3 ayın ortalaması kadar süreceği varsayılır.
- **Girdiler:** geçmiş aylık değişimler, dolar değişimi, ay bilgisi.
- **Bölme:** tahmin başlangıcı 2024 sonuna kadar olan aylar eğitim, 2025-01'den sonrası test.
- **Ayar ve model seçimi:** eğitim döneminde `TimeSeriesSplit` ile. Her katta model yalnızca o ana kadarki verilerle eğitilir, sonraki aylarda 1/3/6 aylık tahminleri denenir.
- **Denenenler:**
  - taban ("son 12 ayın ortalama artışı sürer")
  - doğrusal regresyon
  - Ridge
  - rassal orman
- **Seçilen:** üç endekste de Ridge. CV hatası üç endekste de tabandan düşük.

**Segmentler**
- **Girdiler:** log(fiyat) ve ana boyut (litre, kg, kişilik, inç), ölçeklenmiş.
- **Küme sayısı:** k=2…7 için dirsek ve silüet incelendi; k=3 seçildi.
- **Yöntem:** K-Means. Sonuç Ward hiyerarşik kümeleme ile karşılaştırıldı (ARI).

## 4. Metrikler

**Fiyat modeli – test kümesi (126 ürün)**

| Model | MAE (TL) | RMSE (TL) | R² | MAPE |
| --- | --- | --- | --- | --- |
| Ortalama (taban) | 28.361 | 52.573 | −0,02 | %46,1 |
| Doğrusal regresyon | 10.175 | 17.221 | 0,89 | %14,7 |
| **Rassal orman (seçilen)** | **9.476** | **19.289** | **0,86** | **%13,4** |

Tam tablo: `reports/fiyat_modeli_sonuclar.csv`.

Seçilen modelin kategori bazında sonuçları:

| Kategori | Test ürünü | MAE (TL) | MAPE |
| --- | --- | --- | --- |
| Çamaşır makinesi | 21 | 5.921 | %9,9 |
| Bulaşık makinesi | 22 | 6.208 | %11,4 |
| Televizyon | 27 | 16.316 | %12,0 |
| Buzdolabı | 56 | 8.795 | %16,2 |

**Zaman modeli – test dönemi (2025–2026)**

Ortalama mutlak hata yüzde puan cinsindendir; 1, 3 ve 6 aylık ufukların ortalamasıdır. Kalın: seçilen model.

| Endeks | Taban | Doğrusal | Ridge | Rassal orman |
| --- | --- | --- | --- | --- |
| Büyük mutfak | 2,75 | 2,42 | **1,99** | 2,00 |
| Çamaşır/kurutma | 2,81 | 2,87 | **2,52** | 2,40 |
| Ses-görüntü | 2,95 | 3,03 | **2,99** | 3,49 |

Model seçimi testten önce, eğitim dönemindeki CV hatasıyla yapıldı. Seçilen Ridge, testte iki endekste tabandan belirgin biçimde iyi. TV'de (ses-görüntü) ise tabanla neredeyse aynı.

**Gerçek test – veride olmayan 10 yeni ürün**

Ekip, eğitim verisinde olmayan 10 güncel ürün buldu (`data/raw/gercek_test.csv`, script: `src/gercek_test.py`). Sonuç: `reports/gercek_test_sonuc.csv`.

- Ortalama yüzde hata %17,8; MAE 16.031 TL.
- 10 ürünün 7'sinde hata %20'nin altında.
- En büyük hata Samsung 100" Mini LED TV'de (+%76,4). Veride 95" ve üstü yalnızca 4 TV var; ikisi ~1 milyon TL'lik OLED.
- Bu ürün çıkarıldığında kalan 9 üründe hata %11,3; test kümesindeki %13,4 ile uyumlu.

## 5. Bilinen sınırlar

- **Liste fiyatı, satış fiyatı değil.** Kampanya, kupon ve mağaza indirimi modelde yok.
- **Tek bir hafta.** Bütün fiyatlar Aralık 2026'da toplandı. Fiyat modeli zamanla eskir; zaman modeliyle güncellenir, ama bu bir yaklaşıktır.
- **Kategori endeksi ürün endeksi değil.** Bir modelin fiyatı, kategorinin ortalamasından farklı hareket edebilir (yeni model çıkışı, stok eritme).
- **Az ürünü olan markalar** (Beko 25, Samsung 38) ve uç ürünler (97" OLED, 999.999 TL) için hata büyüktür.
- **TV'de 6 aylık tahmin 3 aylıktan düşük.** Bu bir tutarsızlık değil: TV endeksi Ağustos–Kasım 2026'da düştü (ör. Ekim %−3,7). Model önce küçük bir artış, sonra hafif bir geri çekilme bekliyor. Kampanya dönemlerinde TV fiyatı oynak olduğu için bu tahmin belirsizdir.
- **Karar kuralı vergiler dışında maliyet saymaz.** Eski cihazın enerji maliyeti, taksit ve kur riski dahil değildir.
- **Faiz değişirse** öneri de değişir. Kullanılan faiz arayüzde gösterilir.

## 6. Kimler kullanmamalı?

- Mağaza ya da satıcılar, fiyat belirlemek için kullanmamalı. Model piyasa ortalamasını yansıtır; bir ürünün "doğru" fiyatını söylemez.
- Hemen cihaza ihtiyacı olanlar (bozulan buzdolabı gibi). Öneri, beklemenin mümkün olduğunu varsayar.
- Veride olmayan kategoriler (fırın, klima, kurutma makinesi) ya da veride olmayan özellikler için tahmin istenmemeli.
- Bu bir ders projesidir; yatırım ya da finansal tavsiye değildir.

## 7. Dersteki 10 soru

| # | Soru | Cevap |
| --- | --- | --- |
| 1 | Tahmin hangi karara dönüşüyor? | "Şimdi al" ya da "bekle". |
| 2 | Başarıyı TL ile ölçebiliyor muyum? | Evet: MAE ve RMSE TL cinsinden; karar, TL getiri karşılaştırmasına dayanıyor. |
| 3 | Dummy ve basit kuralı geçtim mi? | Evet. Fiyat modelinde MAPE %46 → %13. Zaman modelinde Ridge, "son 12 ay ortalaması" kuralını CV'de üç endekste de geçti. |
| 4 | Her öznitelik tahmin anında var mı? | Evet. Ürün özellikleri kullanıcıdan gelir; zaman modeli yalnızca o aya kadar bilinen verileri kullanır. |
| 5 | Bölme sahayı taklit ediyor mu? | Fiyatta rastgele bölme (ürünler bağımsız); zamanda geçmişle eğitim, gelecekle test. |
| 6 | Eşiği maliyete göre seçtim mi? | Eşik keyfî değil: net mevduat getirisi, yani paranın fırsat maliyeti. |
| 7 | Alt gruplarda performans tutarlı mı? | Kategori bazında MAPE %10–16. Buzdolabı en zayıf; marka bazında az veri var. |
| 8 | Pipeline tek dosyada ve sürümlü mü? | Evet: `models/*.joblib`; kod ve modeller git'te. |
| 9 | Kaymayı nasıl fark edeceğim? | Bölüm 4'teki "veride olmayan 10 yeni ürün" testi (%17,8) ve yeni ay endeksi geldiğinde test hatasını yeniden hesaplamak. |
| 10 | Model kartı yazıldı mı? | Bu belge. |
