"""Vestel resmi sitesinden ürün fiyatı ve öne çıkan özellikleri toplar (yardımcı script).

- robots.txt kontrol edildi (reports/robots_ozeti.md): ürün sayfaları izinli;
  /api/, /search?, /cart/ yasak → bunlara girilmez.
- İstekler arası en az 3 saniye beklenir.
- Site 403/429 dönerse script durur (zorlama yok).
- Sadece sayfada açıkça yazan bilgi alınır; olmayan sütun boş kalır.
- Üye fiyatı (giriş gerektirir) kullanılmaz; herkese açık fiyat alınır.

Çalıştırma (proje kökünden):
    python src/vestel_topla.py
Sonuç: data/raw/urunler_vestel_ham.csv (ekip eksik sütunları elle tamamlar)
"""

import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

KOK = Path(__file__).resolve().parent.parent
CIKTI = KOK / "data" / "raw" / "urunler_vestel_ham.csv"
SITEMAP = "https://statics.vestel.com.tr/vstlsitemap/product.xml"
BEKLEME_SN = 3.5
BASLIK = {"User-Agent": "Mozilla/5.0 (FridgeCast universite ogrenci projesi)"}

# Öne çıkanlarda tek başına yazan renk → bizim renk değerimiz
RENKLER = {"beyaz": "beyaz", "inox": "inox", "siyah": "siyah", "gri": "gri", "gümüş": "gri",
           "antrasit": "gri", "kırmızı": "diger", "bordo": "diger", "mavi": "diger", "krem": "diger"}


def kategori_bul(url):
    """Linkteki kelimelere göre kategori belirler; bizim kategorilerden değilse None."""
    if "dondurucu" in url or "kurutma-makinesi" in url:
        return None  # derin dondurucu ve tek başına kurutma makinesi kapsam dışı
    if "buzdolabi" in url:
        return "buzdolabi"
    if "camasir-makinesi" in url:
        return "camasir_makinesi"
    if "bulasik-makinesi" in url:
        return "bulasik_makinesi"
    if "-tv-" in url or url.endswith("-tv") or "televizyon" in url:
        return "televizyon"
    return None


URUN_ADI = {
    "buzdolabi": r"buzdolab",
    "camasir_makinesi": r"çamaşır makinesi",
    "bulasik_makinesi": r"bulaşık makinesi",
    "televizyon": r"\btv\b|televizyon",
}
AKSESUAR = r"kumanda|stand|askı|aparat|hortum|tutucu|kablo|filtre|aksesuar|mobil buzdolab|deterjan"


def urun_mu(kategori, baslik):
    """Başlıkta kategorinin adı geçiyor ve aksesuar kelimesi geçmiyorsa gerçek üründür."""
    return bool(re.search(URUN_ADI[kategori], baslik, re.IGNORECASE)) and \
        not re.search(AKSESUAR, baslik, re.IGNORECASE)


def sayi(metin):
    """'42.499 TL' veya '42.499' → 42499"""
    if not metin:
        return None
    temiz = re.sub(r"[^\d]", "", metin.split(",")[0])
    return int(temiz) if temiz else None


def bul(desen, metin, tip=int):
    """Metinde deseni arar, ilk grubu döndürür; yoksa None."""
    m = re.search(desen, metin, re.IGNORECASE)
    return tip(m.group(1).replace(",", ".")) if m else None


def var_mi(desen, metin):
    """Desen metinde geçiyorsa 1, geçmiyorsa None (yokluğu kesin bilmediğimiz için 0 yazmıyoruz)."""
    return 1 if re.search(desen, metin, re.IGNORECASE) else None


def sayfa_oku(url, kategori):
    """Bir ürün sayfasını indirir ve bir satır (sözlük) döndürür."""
    cevap = requests.get(url, headers=BASLIK, timeout=30)
    if cevap.status_code in (403, 429):
        raise RuntimeError(f"Site engelledi ({cevap.status_code}). Durduruluyor.")
    if cevap.status_code != 200:
        return None

    s = BeautifulSoup(cevap.text, "html.parser")
    h1 = s.select_one(".product-title__text")
    if not h1:
        return None
    baslik = h1.get_text(" ", strip=True)
    if not urun_mu(kategori, baslik):
        return None  # aksesuar (kumanda, hortum vb.)

    # Fiyatlar: herkese açık fiyat 'product-price__current'; üye fiyatı alınmaz
    fiyat_el = s.select_one(".product-price__current")
    fiyat = sayi(fiyat_el.get("data-price-raw")) if fiyat_el else None
    if fiyat is None:
        return None  # fiyatı olmayan (satıştan kalkmış) ürünü atla

    # Diğer fiyat alanlarını ham haliyle sakla (eski/üstü çizili fiyat sınıfı henüz görülmedi)
    ham_fiyatlar = []
    eski_fiyat = None
    for el in s.select(".product-price [data-price-raw]"):
        sinif = " ".join(el.get("class", []))
        ham_fiyatlar.append(f"{sinif}={el.get('data-price-raw')}")
        if re.search(r"old|strike|original|list|eski", sinif):
            eski_fiyat = sayi(el.get("data-price-raw"))

    one_cikanlar = [li.get_text(" ", strip=True) for li in s.select(".product-highlights__item")]
    metin = baslik + " | " + " | ".join(one_cikanlar)

    # Enerji sınıfı: öne çıkanlarda 'A', 'B', 'A-%20' gibi yazılır → harfi alıyoruz
    enerji = None
    renk = None
    for o in one_cikanlar:
        o = o.strip()
        m = re.fullmatch(r"([A-G])(\s*-\s*%\s*\d+)?(\s+Enerji Sınıfı)?", o, re.IGNORECASE)
        if m:
            enerji = m.group(1).upper()
        if o.lower() in RENKLER:
            renk = RENKLER[o.lower()]

    satir = {
        "kategori": kategori,
        "marka": "vestel",
        "model": baslik,
        "fiyat_tl": fiyat,
        "indirimli_mi": 1 if eski_fiyat and eski_fiyat > fiyat else 0,
        "liste_fiyati_tl": eski_fiyat if eski_fiyat and eski_fiyat > fiyat else fiyat,
        "enerji_sinifi": enerji,
        "renk": renk,
        "kaynak_url": url,
        "toplama_tarihi": date.today().isoformat(),
        "baslik_ham": baslik,
        "one_cikanlar_ham": " | ".join(one_cikanlar),
        "fiyatlar_ham": "; ".join(ham_fiyatlar),
    }

    if kategori == "buzdolabi":
        satir["toplam_litre"] = bul(r"(\d{2,4})\s*(?:lt|litre)\b", metin)
        satir["no_frost"] = var_mi(r"no[\s-]*frost", metin)
        satir["ankastre"] = var_mi(r"ankastre", metin)
    elif kategori == "camasir_makinesi":
        satir["kapasite_kg"] = bul(r"(\d{1,2}(?:[.,]\d)?)\s*kg", metin, float)
        satir["devir_rpm"] = bul(r"(\d{3,4})\s*devir", metin)
        satir["inverter_motor"] = var_mi(r"inverter", metin)
        satir["buhar"] = var_mi(r"buhar", metin)
        satir["kurutmali"] = 1 if re.search(r"kurutmal", metin, re.IGNORECASE) else 0
    elif kategori == "bulasik_makinesi":
        satir["program_sayisi"] = bul(r"(\d{1,2})\s*program", metin)
        satir["kisilik"] = bul(r"(\d{1,2})\s*ki[sş]ilik", metin)
        satir["montaj"] = "ankastre" if re.search(r"ankastre", metin, re.IGNORECASE) else None
    elif kategori == "televizyon":
        satir["ekran_inc"] = bul(r"\b(\d{2,3})\s*(?:\"|inç|inch|''|”)", metin) or bul(r"(\d{2,3})\s+\d{2,3}\s*ekran", metin)
        coz = None
        for desen, deger in [(r"8k", "8k"), (r"4k|uhd", "4k"), (r"full\s*hd|fhd", "fhd"), (r"hd\s*ready|\bhd\b", "hd")]:
            if re.search(desen, metin, re.IGNORECASE):
                coz = deger
                break
        satir["cozunurluk"] = coz
        for desen, deger in [(r"oled", "oled"), (r"qled", "qled"), (r"mini\s*led", "miniled")]:
            if re.search(desen, metin, re.IGNORECASE):
                satir["panel"] = deger
                break
        for desen, deger in [(r"google\s*tv", "google_tv"), (r"android", "android"), (r"webos", "webos")]:
            if re.search(desen, metin, re.IGNORECASE):
                satir["isletim_sistemi"] = deger
                break
    return satir


def main():
    xml = requests.get(SITEMAP, headers=BASLIK, timeout=60).text
    linkler = re.findall(r"<loc>([^<]+)</loc>", xml)
    hedefler = [(u, kategori_bul(u)) for u in linkler]
    hedefler = [(u, k) for u, k in hedefler if k]
    print(f"Site haritasında {len(linkler)} ürün, kategorilerimize uyan {len(hedefler)}")

    satirlar = []
    for i, (url, kat) in enumerate(hedefler, 1):
        time.sleep(BEKLEME_SN)
        try:
            satir = sayfa_oku(url, kat)
        except requests.RequestException as e:
            print(f"[{i}] ağ hatası, atlandı: {e}")
            continue
        if satir:
            satirlar.append(satir)
        if i % 25 == 0:
            print(f"[{i}/{len(hedefler)}] fiyatlı ürün: {len(satirlar)}")
            pd.DataFrame(satirlar).to_csv(CIKTI, index=False)  # ara kayıt

    df = pd.DataFrame(satirlar)
    df.to_csv(CIKTI, index=False)
    print(f"Bitti. {len(df)} satır → {CIKTI}")
    print(df["kategori"].value_counts().to_string())


if __name__ == "__main__":
    main()
