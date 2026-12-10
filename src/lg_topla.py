"""LG resmi sitesinden ürün fiyatı ve (ürün adındaki) özellikleri toplar (yardımcı script).

- robots.txt kontrol edildi (reports/robots_ozeti.md): ürün sayfaları izinli;
  arama, ?category=, ?code=, .ajax, mylg vb. yasak → bunlara girilmez.
- Ürün listesi site haritasından (https://www.lg.com/tr/sitemap.xml) alınır.
- Fiyat ve ad, sayfadaki yapılandırılmış ürün bilgisinden (schema.org JSON-LD) okunur.
- Satıştan kalkmış (fiyatı boş) ürünler ve kampanya paketleri atlanır.
- İstekler arası en az 3 saniye; 403/429 gelirse durur.
- Özellikler yalnızca ürün adında açıkça yazıyorsa doldurulur; yoksa boş kalır.

Çalıştırma (proje kökünden):
    python src/lg_topla.py
Sonuç: data/raw/urunler_lg_ham.csv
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
CIKTI = KOK / "data" / "raw" / "urunler_lg_ham.csv"
SITEMAP = "https://www.lg.com/tr/sitemap.xml"
BEKLEME_SN = 3.5
SON_GUNCELLEME = "2025-01-01"  # bu tarihten önce güncellenmemiş ürün sayfaları atlanır
BASLIK = {"User-Agent": "Mozilla/5.0 (FridgeCast universite ogrenci projesi)"}


def kategori_bul(url):
    """Linkin yoluna göre kategori; bizim kategorilerden değilse None."""
    if "aksesuar" in url or "soundbar/soundbars" in url or "home-theater" in url:
        return None
    if re.match(r"https://www\.lg\.com/tr/buzdolabi/[^/]+/[^/]+/$", url):
        return "buzdolabi"
    if re.match(r"https://www\.lg\.com/tr/camasir-makinesi/(camasir-makineleri|kurutmali-camasir-makineleri|"
                r"camasir-yikama-kurutma-makinesi|tuem-cama_r-makineleri|all-laundry)/[^/]+/$", url):
        return "camasir_makinesi"
    if re.match(r"https://www\.lg\.com/tr/bulasik-makinesi/(d|dfc)[0-9a-z]+/$", url):
        return "bulasik_makinesi"
    if re.match(r"https://www\.lg\.com/tr/(tv-soundbar|tv-ler-ve-soundbar-lar)/[^/]+/[^/]+/$", url):
        return "televizyon"
    return None


def bul(desen, metin, tip=int):
    m = re.search(desen, metin, re.IGNORECASE)
    return tip(m.group(1).replace(",", ".")) if m else None


def var_mi(desen, metin):
    return 1 if re.search(desen, metin, re.IGNORECASE) else None


def renk_bul(ad):
    a = ad.lower()
    for anahtar, renk in [("beyaz", "beyaz"), ("siyah", "siyah"), ("inox", "inox"), ("paslanmaz", "inox"),
                          ("gümüş", "gri"), ("gri", "gri"), ("antrasit", "gri"), ("bej", "diger"), ("yeşil", "diger")]:
        if anahtar in a:
            return renk
    return None


def ozellik_cikar(kategori, ad):
    """Ürün adından özellikleri çıkarır; adında yazmayan özellik boş kalır."""
    o = {}
    if kategori == "buzdolabi":
        o["toplam_litre"] = bul(r"(\d{2,4})\s*(?:litre|lt|l)\b", ad)
        o["no_frost"] = var_mi(r"no\s*-?\s*frost", ad)
        o["ankastre"] = 1 if re.search(r"ankastre", ad, re.IGNORECASE) else None
        if re.search(r"üstten donduruculu|dondurucu üstte", ad, re.IGNORECASE):
            o["tip"] = "ust_dondurucu"
        elif re.search(r"alttan donduruculu|dondurucu altta", ad, re.IGNORECASE):
            o["tip"] = "alt_dondurucu"
        elif re.search(r"gardırop|amerikan|side.by.side|çok kapılı|french", ad, re.IGNORECASE):
            o["tip"] = "gardirop"
        o["inverter"] = var_mi(r"inverter", ad)
    elif kategori == "camasir_makinesi":
        o["kapasite_kg"] = bul(r"(\d{1,2}(?:[.,]\d)?)\s*kg", ad, float)
        o["devir_rpm"] = bul(r"(\d{3,4})\s*devir", ad)
        o["buhar"] = var_mi(r"steam|buhar", ad)
        o["inverter_motor"] = var_mi(r"inverter", ad)
        o["kurutmali"] = 1 if re.search(r"kurutmalı|yıkama ve kurutma|yıkayan.kurutan", ad, re.IGNORECASE) else 0
    elif kategori == "bulasik_makinesi":
        o["program_sayisi"] = bul(r"(\d{1,2})\s*programlı", ad)
        o["kisilik"] = bul(r"(\d{1,2})\s*kişilik", ad)
        if re.search(r"ankastre", ad, re.IGNORECASE):
            o["montaj"] = "ankastre"
    elif kategori == "televizyon":
        o["ekran_inc"] = bul(r"(\d{2,3})\s*(?:inç|inch|\")", ad)
        for desen, deger in [(r"8k", "8k"), (r"4k|uhd", "4k"), (r"full\s*hd|fhd", "fhd"), (r"\bhd\b", "hd")]:
            if re.search(desen, ad, re.IGNORECASE):
                o["cozunurluk"] = deger
                break
        for desen, deger in [(r"oled", "oled"), (r"mini\s*-?\s*led", "miniled"), (r"nanocell", "nanocell"),
                             (r"qned", "qned"), (r"\bled\b", "led")]:
            if re.search(desen, ad, re.IGNORECASE):
                o["panel"] = deger
                break
        o["yenileme_hz"] = bul(r"(\d{2,3})\s*hz", ad)
        if re.search(r"webos", ad, re.IGNORECASE):
            o["isletim_sistemi"] = "webos"
    return o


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
        for g in (ld if isinstance(ld, list) else ld.get("@graph", [ld])):
            if isinstance(g, dict) and g.get("@type") == "Product":
                urun = g
    if not urun:
        return None
    teklif = urun.get("offers") or {}
    if isinstance(teklif, list):
        teklif = teklif[0] if teklif else {}
    fiyat_ham = str(teklif.get("price") or "").strip()
    if not fiyat_ham:
        return None  # satıştan kalkmış
    ad = urun.get("name", "")
    if re.search(r"alımlarında|paket", ad, re.IGNORECASE):
        return None  # kampanya paketleri tek ürün değil
    if kategori == "camasir_makinesi" and re.search(r"kurutma makinesi|washtower", ad, re.IGNORECASE) \
            and not re.search(r"kurutmalı|yıkama ve kurutma", ad, re.IGNORECASE):
        return None  # tek başına kurutma makinesi kapsam dışı
    if kategori == "buzdolabi" and re.search(r"derin dondurucu", ad, re.IGNORECASE):
        return None

    fiyat = int(float(fiyat_ham))
    satir = {
        "kategori": kategori,
        "marka": "lg",
        "model": f"{urun.get('mpn', '')} {ad}".strip(),
        "fiyat_tl": fiyat,
        "indirimli_mi": 0,  # yapılandırılmış veride yalnızca tek fiyat var
        "liste_fiyati_tl": fiyat,
        "enerji_sinifi": None,
        "renk": renk_bul(ad),
        "kaynak_url": url,
        "toplama_tarihi": date.today().isoformat(),
        "baslik_ham": ad,
        "stok_ham": teklif.get("availability"),
    }
    satir.update(ozellik_cikar(kategori, ad))
    return satir


def main():
    xml = requests.get(SITEMAP, headers=BASLIK, timeout=60).text
    kayitlar = re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", xml)
    # Site haritasında satıştan kalkmış eski ürünler de var; 2025'ten beri güncellenmeyen
    # sayfaları gezmiyoruz (siteyi boşuna yormamak için). En yeniler önce.
    kayitlar = sorted([k for k in kayitlar if k[1] >= SON_GUNCELLEME], key=lambda k: k[1], reverse=True)
    linkler = [u for u, _ in kayitlar]
    hedefler, goruldu = [], set()
    for u in linkler:
        k = kategori_bul(u)
        model_kodu = u.rstrip("/").split("/")[-1]
        if k and model_kodu not in goruldu:  # aynı ürün birden çok kategori yolunda olabilir
            goruldu.add(model_kodu)
            hedefler.append((u, k))
    print(f"Site haritasında {len(linkler)} link, benzersiz hedef ürün {len(hedefler)}", flush=True)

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
        if i % 25 == 0:
            print(f"[{i}/{len(hedefler)}] fiyatlı ürün: {len(satirlar)}", flush=True)
            pd.DataFrame(satirlar).to_csv(CIKTI, index=False)

    df = pd.DataFrame(satirlar)
    df.to_csv(CIKTI, index=False)
    print(f"Bitti. {len(df)} satır → {CIKTI}")
    print(df["kategori"].value_counts().to_string())


if __name__ == "__main__":
    main()
