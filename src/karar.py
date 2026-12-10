"""Birleştirme ve karar kuralı: bugünkü fiyat + beklenen değişim → "Şimdi al" / "Bekle".

gelecek_fiyat = bugünkü_fiyat × (1 + beklenen_değişim)
Beklenen fiyat artışı > aynı süredeki net mevduat getirisi → "Şimdi al", değilse "Bekle".

Kullanım:
    from karar import tahmin_et
    tahmin_et({"kategori": "buzdolabi", "marka": "vestel", ...}, ay=3)
"""

import sys
from pathlib import Path

import joblib
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zaman_modeli import beklenen_degisim  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
FIYAT_MODEL_DOSYA = KOK / "models" / "fiyat_modeli.joblib"

# TL mevduat faizine uygulanan stopaj (vergi) oranı, 6 aya kadar vadeli hesaplar.
# Kaynak: 09.07.2025 tarihli Resmî Gazete, Cumhurbaşkanı Kararı (32951 sayılı) → %17,5.
# 10.12.2026 itibarıyla yeni bir değişiklik bulunamadı; değişirse buradan güncelleyin.
STOPAJ_ORANI = 0.175

# Süre (ay) → EVDS'deki faiz sütunu (1 aya / 3 aya / 6 aya kadar vadeli)
FAIZ_SUTUNU = {1: "mevduat_1ay", 3: "mevduat_3ay", 6: "mevduat_6ay"}


def net_mevduat_getirisi(ay):
    """Bugün yatırılan paranın 'ay' sonra elde edeceği net getiri (0.08 = %8).

    En son yayımlanan aylık ortalama yıllık faiz kullanılır, basit faiz varsayılır.
    """
    kur_faiz = pd.read_csv(KOK / "data" / "raw" / "evds_kur_faiz.csv", parse_dates=["tarih"])
    sutun = FAIZ_SUTUNU[ay]
    son = kur_faiz.dropna(subset=[sutun]).iloc[-1]
    yillik = son[sutun] / 100
    brut = yillik * ay / 12
    return brut * (1 - STOPAJ_ORANI), son["tarih"], son[sutun]


def bugunku_fiyat(urun_ozellikleri):
    """Model 1 ile bugünkü fiyatı tahmin eder.

    Fiyat modeli henüz eğitilmediyse ve kullanıcı gerçek fiyatı verdiyse ('fiyat_tl') onu kullanır.
    """
    if FIYAT_MODEL_DOSYA.exists():
        from fiyat_modeli import fiyat_tahmin  # Model 1 hazır olunca

        return fiyat_tahmin(urun_ozellikleri), "fiyat modeli"
    if urun_ozellikleri.get("fiyat_tl"):
        return float(urun_ozellikleri["fiyat_tl"]), "kullanıcının girdiği fiyat"
    raise FileNotFoundError("Fiyat modeli henüz yok; urun_ozellikleri içinde 'fiyat_tl' verin.")


def tahmin_et(urun_ozellikleri, ay):
    """Tek ürün için bugünkü ve 'ay' sonraki fiyatı, öneriyi ve gerekçesini döndürür.

    urun_ozellikleri: {"kategori": "buzdolabi", "marka": ..., <kategoriye özel özellikler>}
    ay: 1, 3 veya 6
    """
    kategori = urun_ozellikleri["kategori"]
    fiyat, fiyat_kaynagi = bugunku_fiyat(urun_ozellikleri)
    degisim = beklenen_degisim(kategori, ay)
    gelecek = fiyat * (1 + degisim)
    getiri, faiz_tarihi, yillik_faiz = net_mevduat_getirisi(ay)

    if degisim > getiri:
        oneri = "Şimdi al"
        gerekce = (f"Fiyatın {ay} ayda %{degisim * 100:.1f} artması bekleniyor; parayı faizde tutmanın "
                   f"net getirisi %{getiri * 100:.1f}. Fiyat artışı faizden hızlı.")
    else:
        oneri = "Bekle, parayı faizde tut"
        gerekce = (f"Fiyatın {ay} ayda %{degisim * 100:.1f} değişmesi bekleniyor; faizin net getirisi "
                   f"%{getiri * 100:.1f}. Faizde bekleyen para fiyat artışından fazla kazandırıyor.")

    return {
        "kategori": kategori,
        "ay": ay,
        "bugunku_fiyat": round(fiyat),
        "fiyat_kaynagi": fiyat_kaynagi,
        "beklenen_degisim": degisim,
        "gelecek_fiyat": round(gelecek),
        "net_mevduat_getirisi": getiri,
        "kullanilan_faiz": f"%{yillik_faiz:.2f} yıllık ({faiz_tarihi:%Y-%m}), stopaj %{STOPAJ_ORANI * 100:.1f}",
        "oneri": oneri,
        "gerekce": gerekce,
    }


def paket_hesapla(urun_listesi, ay):
    """Birden fazla ürünün bugünkü ve 'ay' sonraki toplam fiyatı."""
    sonuclar = [tahmin_et(u, ay) for u in urun_listesi]
    return {
        "urunler": sonuclar,
        "toplam_bugun": sum(s["bugunku_fiyat"] for s in sonuclar),
        "toplam_gelecek": sum(s["gelecek_fiyat"] for s in sonuclar),
    }


if __name__ == "__main__":
    # Deneme: Vestel sitesinden 10.12.2026'da alınan gerçek fiyatlar (fiyat modeli henüz yok)
    ornekler = [
        {"kategori": "buzdolabi", "fiyat_tl": 32999},  # Vestel NF45111
        {"kategori": "camasir_makinesi", "fiyat_tl": 42499},  # Vestel CMI 99342 KX
        {"kategori": "bulasik_makinesi", "fiyat_tl": 33999},  # Vestel BM 5001 G
        {"kategori": "televizyon", "fiyat_tl": 22999},  # Vestel 32FA9950B
    ]
    for ay in [1, 3, 6]:
        print(f"\n=== {ay} ay ===")
        for u in ornekler:
            s = tahmin_et(u, ay)
            print(f"{s['kategori']:18s} bugün {s['bugunku_fiyat']:>7,} TL → {s['gelecek_fiyat']:>7,} TL "
                  f"(%{s['beklenen_degisim'] * 100:+.1f})  faiz net %{s['net_mevduat_getirisi'] * 100:.1f}  → {s['oneri']}")
        p = paket_hesapla(ornekler, ay)
        print(f"Paket toplamı: bugün {p['toplam_bugun']:,} TL → {ay} ay sonra {p['toplam_gelecek']:,} TL")
    print("\nKullanılan faiz (3 ay):", tahmin_et(ornekler[0], 3)["kullanilan_faiz"])
