"""Birleştirme ve karar kuralı: bugünkü fiyat + beklenen değişim → "Şimdi al" / "Bekle".

gelecek_fiyat = bugünkü_fiyat × (1 + beklenen_değişim)
Fiyatın artması bekleniyorsa → "Şimdi al"; değişmemesi ya da düşmesi bekleniyorsa → "Bekle".
Tek öneri için en_uygun_zaman(): bugün, 1, 3 ve 6 ay içinde tahmini fiyatı en düşük olan an seçilir.

Kullanım:
    from karar import tahmin_et
    tahmin_et({"kategori": "buzdolabi", "marka": "vestel", ...}, ay=3)
"""

import sys
from pathlib import Path

import joblib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zaman_modeli import beklenen_degisim  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
FIYAT_MODEL_DOSYA = KOK / "models" / "fiyat_modeli.joblib"

def bugunku_fiyat(urun_ozellikleri):
    """Bugünkü fiyat: kullanıcı gerçek fiyatı ('fiyat_tl') verdiyse o, yoksa Model 1 tahmini."""
    if urun_ozellikleri.get("fiyat_tl"):
        return float(urun_ozellikleri["fiyat_tl"]), "kullanıcının girdiği fiyat"
    if FIYAT_MODEL_DOSYA.exists():
        from fiyat_modeli import fiyat_tahmin

        return fiyat_tahmin(urun_ozellikleri), "fiyat modeli tahmini"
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

    # Fiyat artacaksa beklemek pahalıya patlar → şimdi al; artmayacak/düşecekse → bekle
    if degisim > 0:
        oneri = "Şimdi al"
        gerekce = f"Fiyatın {ay} ayda %{degisim * 100:.1f} artması bekleniyor; beklerseniz daha pahalıya alırsınız."
    else:
        oneri = "Bekle"
        gerekce = f"Fiyatın {ay} ayda %{abs(degisim) * 100:.1f} düşmesi bekleniyor; beklerseniz daha ucuza alabilirsiniz."

    return {
        "kategori": kategori,
        "ay": ay,
        "bugunku_fiyat": round(fiyat),
        "fiyat_kaynagi": fiyat_kaynagi,
        "beklenen_degisim": degisim,
        "gelecek_fiyat": round(gelecek),
        "oneri": oneri,
        "gerekce": gerekce,
    }


def en_uygun_zaman(sonuclar):
    """1/3/6 aylık tahminlerden tek bir öneri çıkarır: fiyatın en düşük olacağı an.

    sonuclar: {1: tahmin_et(..., 1), 3: ..., 6: ...}
    Dönüş: {"ay": 0 (bugün) ya da 1/3/6, "fiyat": ..., "fark_tl": bugüne göre fark (eksi = ucuz)}
    """
    bugun = next(iter(sonuclar.values()))["bugunku_fiyat"]
    adaylar = {0: bugun} | {ay: s["gelecek_fiyat"] for ay, s in sonuclar.items()}
    en_iyi = min(adaylar, key=adaylar.get)  # eşitlikte sözlük sırası → önce bugün
    return {"ay": en_iyi, "fiyat": adaylar[en_iyi], "fark_tl": adaylar[en_iyi] - bugun}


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
                  f"(%{s['beklenen_degisim'] * 100:+.1f})  → {s['oneri']}")
        p = paket_hesapla(ornekler, ay)
        print(f"Paket toplamı: bugün {p['toplam_bugun']:,} TL → {ay} ay sonra {p['toplam_gelecek']:,} TL")
