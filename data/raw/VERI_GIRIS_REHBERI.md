# Ürün verisi giriş rehberi

Şablon: `urunler_sablon.csv` → Google Sheets'e aktarın, doldurun, CSV olarak `urunler.csv` adıyla kaydedin.

## Genel kurallar

- Her satır = bir ürün. Sadece markanın **resmi sitesinden** alın.
- Akakçe, Hepsiburada, Trendyol **kullanılmaz**.
- Bilmediğiniz değeri **boş bırakın**, tahmin etmeyin.
- Tüm fiyatlar **aynı hafta** içinde toplanır.
- Sayılarda nokta/virgül binlik ayırıcı kullanmayın: `45999` (doğru), `45.999 TL` (yanlış). Ondalık için nokta: `55.5`.
- Evet/hayır sütunları: `1` = evet, `0` = hayır.
- Yazım: küçük harf, Türkçe karakter yok, boşluk yerine `_` (ör. `camasir_makinesi`).

## Ortak sütunlar

| Sütun | Değerler / örnek |
| --- | --- |
| kategori | `buzdolabi`, `camasir_makinesi`, `bulasik_makinesi`, `televizyon` |
| marka | `arcelik`, `beko`, `vestel`, `bosch`, `samsung`, `lg` |
| model | Sitedeki model kodu, ör. `8 KG 1000 DEVIR` değil `9100 M` |
| fiyat_tl | Sitede şu an görünen satış fiyatı |
| indirimli_mi | Üstü çizili eski fiyat varsa `1`, yoksa `0` |
| liste_fiyati_tl | Üstü çizili fiyat; indirim yoksa `fiyat_tl` ile aynı |
| enerji_sinifi | `A`, `B`, `C`, `D`, `E`, `F`, `G` |
| renk | `beyaz`, `inox`, `siyah`, `gri`, `diger` |
| kaynak_url | Ürün sayfasının tam linki |
| toplama_tarihi | `2026-12-15` biçiminde |

## Kategoriye özel sütunlar (diğer kategorilerin sütunları boş kalır)

**Buzdolabı:** `toplam_litre` (sayı), `tip` (`ust_dondurucu`, `alt_dondurucu`, `gardirop`, `tek_kapi`, `mini`), `no_frost` (1/0), `ankastre` (1/0), `yukseklik_cm`, `inverter` (1/0)

**Çamaşır makinesi:** `kapasite_kg`, `devir_rpm`, `buhar` (1/0), `inverter_motor` (1/0), `program_sayisi`, `kurutmali` (1/0)

**Bulaşık makinesi:** `kisilik`, `program_sayisi`, `montaj` (`solo`, `ankastre`, `yari_ankastre`), `ucuncu_sepet` (1/0), `ses_db`

**Televizyon:** `ekran_inc`, `cozunurluk` (`hd`, `fhd`, `4k`, `8k`), `panel` (`led`, `qled`, `oled`, `miniled`, `nanocell`), `yenileme_hz`, `isletim_sistemi` (`android`, `google_tv`, `tizen`, `webos`, `vidaa`, `diger`)

## Hedef

Kategori başına 100–150 ürün, toplam 400–600 satır. Markalar arasında dengeli dağıtın.
