"""Bosch resmi sitesinden ürün fiyatı ve teknik özellikleri toplar (yardımcı script).

- robots.txt kontrol edildi (reports/robots_ozeti.md): /tr/product/ sayfaları izinli;
  arama, karşılaştırma, ajax, graphql, checkout yasak → bunlara girilmez.
- Veri, sayfadaki yapılandırılmış ürün bilgisinden (schema.org JSON-LD) okunur.
- İstekler arası en az 3 saniye; 403/429 gelirse durur.
- Sadece sayfada yazan bilgi alınır; olmayan sütun boş kalır.
- Bosch televizyon satmıyor; buzdolabı, çamaşır ve bulaşık makinesi toplanır.

Çalıştırma (proje kökünden):
    python src/bosch_topla.py
Sonuç: data/raw/urunler_bosch_ham.csv
"""

import json
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

KOK = Path(__file__).resolve().parent.parent
CIKTI = KOK / "data" / "raw" / "urunler_bosch_ham.csv"
SITEMAP = "https://www.bosch-home.com.tr/tr/sherpa-sitemap-1.xml"
BEKLEME_SN = 3.5
BASLIK = {"User-Agent": "Mozilla/5.0 (FridgeCast universite ogrenci projesi)"}
URUN_KOK = "https://www.bosch-home.com.tr/tr/product/"


def kategori_bul(url):
    """Ürün linkinin yoluna göre kategori; bizim kategorilerden değilse None."""
    if not url.startswith(URUN_KOK) or "aksesuar" in url:
        return None
    yol = url[len(URUN_KOK):]
    if yol.startswith("buzdolaplari-derin-dondurucular/buzdolaplari/"):
        return "buzdolabi"
    if yol.startswith(("camasir-ve-kurutma-makineleri/camasir-makineleri/",
                       "camasir-ve-kurutma-makineleri/kurutmali-camasir-makineleri/")):
        return "camasir_makinesi"
    if yol.startswith(("bulasik-makineleri/solo-bulasik-makineleri/",
                       "bulasik-makineleri/ankastre-bulasik-makineleri/")):
        return "bulasik_makinesi"
    return None


def sayi(metin):
    """'284 litre' → 284.0 ; bulunamazsa None"""
    m = re.search(r"\d+(?:[.,]\d+)?", str(metin or ""))
    return float(m.group().replace(",", ".")) if m else None


def mevcut_mu(deger):
    """'Mevcut' / 'Var' → 1, 'Mevcut değil' / 'Yok' → 0, diğer → None"""
    if deger is None:
        return None
    d = str(deger).strip().lower()
    if d in ("mevcut değil", "yok"):
        return 0
    if d in ("mevcut", "var"):
        return 1
    return None


def renk_bul(deger):
    d = str(deger or "").lower()
    for anahtar, renk in [("inox", "inox"), ("paslanmaz", "inox"), ("beyaz", "beyaz"), ("siyah", "siyah"),
                          ("gri", "gri"), ("gümüş", "gri"), ("antrasit", "gri")]:
        if anahtar in d:
            return renk
    return None


def sayfa_oku(url, kategori):
    cevap = requests.get(url, headers=BASLIK, timeout=30)
    if cevap.status_code in (403, 429):
        raise RuntimeError(f"Site engelledi ({cevap.status_code}). Durduruluyor.")
    if cevap.status_code != 200:
        return None

    s = BeautifulSoup(cevap.text, "html.parser")
    urun = None
    for sc in s.find_all("script", type="application/ld+json"):
        try:
            ld = json.loads(sc.string or "")
        except json.JSONDecodeError:
            continue
        for g in ld.get("@graph", [ld]):
            if g.get("@type") == "Product":
                urun = g
    if not urun or not urun.get("offers", {}).get("price"):
        return None  # fiyatı olmayan ürün atlanır

    ozellik = {}
    for p in urun.get("additionalProperty", []):
        ozellik.setdefault(p["name"].strip(), p["value"])  # aynı ad iki kez varsa ilki
    ad = urun["name"]
    fiyat = int(float(urun["offers"]["price"]))

    satir = {
        "kategori": kategori,
        "marka": "bosch",
        "model": f"{urun.get('mpn', '')} {ad}".strip(),
        "fiyat_tl": fiyat,
        "indirimli_mi": 0,  # sayfada üstü çizili fiyat görülmedi; yalnızca tek fiyat var
        "liste_fiyati_tl": fiyat,
        "enerji_sinifi": (ozellik.get("Enerji Verimlilik Sınıfı") or "").strip().lower() or None,
        "renk": renk_bul(ozellik.get("Renk")),
        "kaynak_url": url,
        "toplama_tarihi": date.today().isoformat(),
        "baslik_ham": ad,
    }
    yol = url[len(URUN_KOK):]
    olcu = ozellik.get("Ürün Ölçüleri  (Yükseklik x Genişlik x Derinlik)") or ozellik.get(
        "Ürün Ölçüleri (Yükseklik x Genişlik x Derinlik)")

    if kategori == "buzdolabi":
        sogutucu = sayi(ozellik.get("Soğutucu bölümü kapasitesi"))
        dondurucu = sayi(ozellik.get("Derin dondurucu bölümü kapasitesi"))
        if sogutucu is not None:
            satir["toplam_litre"] = sogutucu + (dondurucu or 0)
        ad_k = ad.lower()
        if "alttan donduruculu" in ad_k:
            satir["tip"] = "alt_dondurucu"
        elif "üstten donduruculu" in ad_k:
            satir["tip"] = "ust_dondurucu"
        elif "side by side" in ad_k or "gardırop" in ad_k or "çok kapılı" in ad_k or "french door" in ad_k:
            satir["tip"] = "gardirop"
        elif "tek kapılı" in ad_k:
            satir["tip"] = "tek_kapi"
        if "nofrost" in ad_k.replace(" ", "") or mevcut_mu(ozellik.get("Total No Frost")) == 1:
            satir["no_frost"] = 1
        satir["ankastre"] = 1 if "ankastre" in yol or "ankastre" in ad_k else 0
        if olcu:
            satir["yukseklik_cm"] = round(sayi(olcu) / 10, 1)  # mm → cm
    elif kategori == "camasir_makinesi":
        satir["kapasite_kg"] = sayi(ozellik.get("Maksimum kapasite (kg)"))
        satir["devir_rpm"] = sayi(ozellik.get("Maksimum sıkma devri"))
        # EcoSilence Drive: Bosch'un fırçasız (inverter) motoru
        satir["inverter_motor"] = mevcut_mu(ozellik.get("EcoSilence Drive - verimli ve ekstra sessiz"))
        satir["kurutmali"] = 1 if "kurutmali" in yol else 0
    elif kategori == "bulasik_makinesi":
        satir["kisilik"] = sayi(ozellik.get("Kapasite"))
        satir["ses_db"] = sayi(ozellik.get("Ses seviyesi"))
        satir["ucuncu_sepet"] = mevcut_mu(ozellik.get("3. çekmece"))
        if "program" in " ".join(ozellik).lower():
            satir["program_sayisi"] = sayi(ozellik.get("Program sayısı"))
        if "tam-ankastre" in yol:
            satir["montaj"] = "ankastre"
        elif "yari-ankastre" in yol:
            satir["montaj"] = "yari_ankastre"
        elif "solo" in yol:
            satir["montaj"] = "solo"
    return satir


def main():
    xml = requests.get(SITEMAP, headers=BASLIK, timeout=60).text
    linkler = re.findall(r"<loc>([^<]+)</loc>", xml)
    hedefler = [(u, kategori_bul(u)) for u in linkler]
    hedefler = [(u, k) for u, k in hedefler if k]
    print(f"Site haritasında {len(linkler)} link, kategorilerimize uyan {len(hedefler)}", flush=True)

    satirlar = []
    for i, (url, kat) in enumerate(hedefler, 1):
        time.sleep(BEKLEME_SN)
        try:
            satir = sayfa_oku(url, kat)
        except requests.RequestException as e:
            print(f"[{i}] ağ hatası, atlandı: {e}", flush=True)
            continue
        if satir:
            satirlar.append(satir)
        if i % 20 == 0:
            print(f"[{i}/{len(hedefler)}] fiyatlı ürün: {len(satirlar)}", flush=True)
            pd.DataFrame(satirlar).to_csv(CIKTI, index=False)

    df = pd.DataFrame(satirlar)
    df.to_csv(CIKTI, index=False)
    print(f"Bitti. {len(df)} satır → {CIKTI}")
    print(df["kategori"].value_counts().to_string())


if __name__ == "__main__":
    main()
