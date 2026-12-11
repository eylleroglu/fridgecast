"""Gerçek test: veride olmayan güncel ürünlerde fiyat modelinin tahmini ile gerçek fiyatı karşılaştırır.

Girdi: data/raw/gercek_test.csv (urunler_sablon.csv ile aynı sütunlar, ekip elle doldurur)
Çıktı: reports/gercek_test_sonuc.csv

Çalıştırma (proje kökünden):
    python src/gercek_test.py
    python src/gercek_test.py baska_dosya.csv   # isteğe bağlı farklı dosya
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fiyat_modeli import fiyat_tahmin  # noqa: E402
from temizle import EVET_HAYIR, METIN, SAYISAL  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
TEST = KOK / "data" / "raw" / "gercek_test.csv"
EGITIM = KOK / "data" / "processed" / "urunler_temiz.csv"
CIKTI = KOK / "reports" / "gercek_test_sonuc.csv"


def sayiya_cevir(df):
    """Metinleri sayıya çevirir. Fiyatlar tam sayı TL: "45.999 TL" → 45999 (yalnızca rakamlar kalır).
    Diğer sayılar: virgüllü ondalık da kabul edilir ("8,5" → 8.5)."""
    for s in SAYISAL:
        if s not in df:
            continue
        metin = df[s].astype("string")
        if s in ("fiyat_tl", "liste_fiyati_tl"):
            metin = metin.str.split(",").str[0].str.replace(r"\D", "", regex=True)
        else:
            metin = metin.str.replace(r"[^\d,\.]", "", regex=True).str.replace(",", ".")
        df[s] = pd.to_numeric(metin, errors="coerce")
    for s in EVET_HAYIR:
        if s in df:
            df[s] = pd.to_numeric(df[s], errors="coerce")
    for s in METIN:
        if s in df:
            df[s] = df[s].astype("string").str.strip().str.lower()
    return df


def yukle(yol):
    df = pd.read_csv(yol, dtype=str).dropna(how="all").reset_index(drop=True)
    df = sayiya_cevir(df)
    # Liste fiyatı boşsa satış fiyatı liste fiyatıdır (indirim yok)
    df["liste_fiyati_tl"] = df["liste_fiyati_tl"].fillna(df["fiyat_tl"])
    return df


def kontrol(df):
    """Eksik zorunlu bilgi ve eğitim verisinde zaten olan ürünleri bildirir."""
    egitim = pd.read_csv(EGITIM)
    sorunlar = []
    for i, r in df.iterrows():
        for s in ["kategori", "marka", "model", "liste_fiyati_tl", "kaynak_url", "toplama_tarihi"]:
            if pd.isna(r.get(s)):
                sorunlar.append(f"satır {i + 2}: '{s}' boş")
        if r["kaynak_url"] in set(egitim["kaynak_url"]) or \
           str(r["model"]).strip().lower() in set(egitim["model"].astype(str).str.strip().str.lower()):
            sorunlar.append(f"satır {i + 2}: {r['marka']} {r['model']} eğitim verisinde zaten var")
    return sorunlar


if __name__ == "__main__":
    yol = Path(sys.argv[1]) if len(sys.argv) > 1 else TEST
    df = yukle(yol)
    print(f"{len(df)} test ürünü: {df['kategori'].value_counts().to_dict()}")
    sorunlar = kontrol(df)
    for s in sorunlar:
        print("  UYARI:", s)

    df["tahmin_tl"] = [round(fiyat_tahmin(r.to_dict())) for _, r in df.iterrows()]
    df["hata_tl"] = df["tahmin_tl"] - df["liste_fiyati_tl"]
    df["hata_yuzde"] = (df["hata_tl"] / df["liste_fiyati_tl"] * 100).round(1)
    sonuc = df[["kategori", "marka", "model", "liste_fiyati_tl", "tahmin_tl", "hata_tl", "hata_yuzde", "kaynak_url"]]
    CIKTI.parent.mkdir(exist_ok=True)
    sonuc.to_csv(CIKTI, index=False)

    print(sonuc.drop(columns="kaynak_url").to_string(index=False))
    print(f"\nOrtalama mutlak hata: {df['hata_tl'].abs().mean():,.0f} TL, "
          f"MAPE: %{df['hata_yuzde'].abs().mean():.1f} (model kartındaki test MAPE: %13,4)")
    print(f"Hatası %20'nin altında olan ürün: {(df['hata_yuzde'].abs() < 20).sum()} / {len(df)}")
    print(f"Kaydedildi: {CIKTI.relative_to(KOK)}")
