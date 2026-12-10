"""Ürün verisini temizler: data/raw/urunler*.csv → data/processed/urunler_temiz.csv

- urunler.csv (elle toplanan) ve urunler_<marka>_ham.csv (script) dosyalarını birleştirir.
- ornek_sahte_*.csv dosyaları ASLA alınmaz.
- Aynı ürün linki iki kez varsa elle girilen satır tercih edilir.
- Fiyatı olmayan satırlar atılır; metinler küçük harfe çevrilir.

Çalıştırma (proje kökünden):
    python src/temizle.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent.parent
HAM = KOK / "data" / "raw"
CIKTI = KOK / "data" / "processed" / "urunler_temiz.csv"

# Modele alınmayan markalar. Bosch televizyon satmadığı için ekip kararıyla çıkarıldı (10.12.2026).
# Ham veri (urunler_bosch_ham.csv) duruyor; geri almak için listeden silmek yeterli.
HARIC_MARKALAR = ["bosch"]

ORTAK = ["kategori", "marka", "model", "fiyat_tl", "indirimli_mi", "liste_fiyati_tl",
         "enerji_sinifi", "renk", "kaynak_url", "toplama_tarihi"]
SAYISAL = ["fiyat_tl", "liste_fiyati_tl", "toplam_litre", "yukseklik_cm", "kapasite_kg", "devir_rpm",
           "program_sayisi", "kisilik", "ses_db", "ekran_inc", "yenileme_hz"]
EVET_HAYIR = ["indirimli_mi", "no_frost", "ankastre", "inverter", "buhar", "inverter_motor",
              "kurutmali", "ucuncu_sepet"]
METIN = ["kategori", "marka", "enerji_sinifi", "renk", "tip", "montaj", "cozunurluk", "panel",
         "isletim_sistemi"]


def dosyalari_oku():
    """Elle girilen dosyayı önce, script dosyalarını sonra okur."""
    dosyalar = []
    if (HAM / "urunler.csv").exists():
        dosyalar.append(HAM / "urunler.csv")
    dosyalar += sorted(HAM.glob("urunler_*_ham.csv"))
    dosyalar = [d for d in dosyalar if not d.name.startswith("ornek_sahte_")]
    parcalar = []
    for d in dosyalar:
        df = pd.read_csv(d)
        df["kaynak_dosya"] = d.name
        parcalar.append(df)
        print(f"Okundu: {d.name} ({len(df)} satır)")
    return pd.concat(parcalar, ignore_index=True)


def temizle(df):
    # Şablondaki tüm sütunlar her zaman bulunsun (verisi olmayanlar boş kalır)
    sablon = pd.read_csv(HAM / "urunler_sablon.csv").columns.tolist()
    df = df.reindex(columns=sablon + [c for c in df.columns if c not in sablon])
    # Sayısal sütunlar: "45.999 TL" gibi yazılmışsa sayıya çevir
    for s in SAYISAL:
        if s in df:
            if df[s].dtype == object:
                df[s] = df[s].astype(str).str.replace(r"[^\d,\.]", "", regex=True).str.replace(",", ".")
            df[s] = pd.to_numeric(df[s], errors="coerce")
    for s in EVET_HAYIR:
        if s in df:
            df[s] = pd.to_numeric(df[s], errors="coerce")
    for s in METIN:
        if s in df:
            df[s] = df[s].astype("string").str.strip().str.lower()

    oncesi = len(df)
    df = df[~df["marka"].isin(HARIC_MARKALAR)]
    df = df.dropna(subset=["fiyat_tl", "kategori", "marka"])
    df = df[df["fiyat_tl"] > 0]
    df = df.drop_duplicates(subset=["kaynak_url"], keep="first")  # elle girilen önce geldiği için o kalır
    print(f"Temizlik: {oncesi} → {len(df)} satır (hariç markalar, fiyatsız/tekrarlı satırlar atıldı)")

    # Liste fiyatı yoksa satış fiyatına eşitle; hedef olarak log(liste fiyatı) kullanılacak
    df["liste_fiyati_tl"] = df["liste_fiyati_tl"].fillna(df["fiyat_tl"])
    df["indirimli_mi"] = df["indirimli_mi"].fillna((df["liste_fiyati_tl"] > df["fiyat_tl"]).astype(int))
    df["log_fiyat"] = np.log(df["liste_fiyati_tl"])

    # Ham yardımcı sütunları at
    df = df.drop(columns=[c for c in df.columns if c.endswith("_ham")])
    return df


if __name__ == "__main__":
    df = temizle(dosyalari_oku())
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CIKTI, index=False)
    print(f"Kaydedildi: {CIKTI}")
    print(df.groupby(["kategori", "marka"]).size().unstack(fill_value=0).to_string())
