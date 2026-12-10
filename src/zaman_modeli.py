"""Model 2 – Zaman modeli: kategori fiyat endeksinin 1, 3 ve 6 ay sonraki yüzde değişimini tahmin eder.

Veri: TÜİK TÜFE alt endeksleri (EVDS) + dolar/TL kuru (EVDS).
Modeller:
  - Taban: "son 12 ayın ortalama aylık artışı devam eder"
  - Ridge regresyon: gecikmeli aylık değişimler + dolar değişimi + ay bilgisi
  - SARIMAX: endeksin aylık log-değişimi üzerinde mevsimsel ARIMA
Ayırma: tahmin başlangıcı 2024 sonuna kadar olanlar eğitim, 2025-01'den sonrası test.

Çalıştırma (proje kökünden):
    python src/zaman_modeli.py
"""

import warnings
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.statespace.sarimax import SARIMAX

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

warnings.filterwarnings("ignore")  # SARIMAX yakınsama uyarıları ekranı doldurmasın

KOK = Path(__file__).resolve().parent.parent
HAM = KOK / "data" / "raw"
RAPOR = KOK / "reports"
SEKIL = RAPOR / "figures"
MODEL_DOSYA = KOK / "models" / "zaman_modeli.joblib"

UFUKLAR = [1, 3, 6]  # kaç ay sonrası
TEST_BASLANGIC = "2025-01-01"

# Ürün kategorisi → kullanılacak TÜİK alt endeksi
KATEGORI_ENDEKS = {
    "buzdolabi": "buyuk_mutfak",
    "bulasik_makinesi": "buyuk_mutfak",
    "camasir_makinesi": "camasir_kurutma",
    "televizyon": "ses_goruntu",
}
ENDEKSLER = sorted(set(KATEGORI_ENDEKS.values()))


def veri_yukle():
    """Endeksleri ve dolar kurunu aylık tek tabloda birleştirir (yalnızca tamamlanmış aylar)."""
    tufe = pd.read_csv(HAM / "tuik_tufe_alt.csv", parse_dates=["tarih"])
    kur = pd.read_csv(HAM / "evds_kur_faiz.csv", parse_dates=["tarih"])
    df = tufe[["tarih", *ENDEKSLER]].merge(kur[["tarih", "usd_try"]], on="tarih", how="inner")
    # Endeksin yayımlandığı son aydan sonrasını (ör. yarım kalan ay) at
    df = df.dropna().set_index("tarih").sort_index()
    df.index.freq = "MS"
    return df


def ozellikler(df, endeks):
    """Bir endeks için Ridge'in kullanacağı özellik tablosunu üretir (t anında bilinenler)."""
    aylik = df[endeks].pct_change()  # aylık % değişim
    usd = df["usd_try"].pct_change()
    X = pd.DataFrame(index=df.index)
    for g in [1, 2, 3]:
        X[f"degisim_lag{g - 1}"] = aylik.shift(g - 1)  # lag0 = bu ayın değişimi
    X["degisim_ort12"] = aylik.rolling(12).mean()
    X["usd_lag0"] = usd
    X["usd_lag1"] = usd.shift(1)
    X["usd_ort3"] = usd.rolling(3).mean()
    # Mevsimsellik: hedefin içine düşeceği ay için kukla değişkenler (ör. Kasım kampanyası)
    for ay in range(2, 13):
        X[f"ay_{ay}"] = (df.index.month == ay).astype(int)
    return X


def hedef(df, endeks, h):
    """t anından h ay sonraki toplam yüzde değişim: I(t+h)/I(t) - 1"""
    return df[endeks].shift(-h) / df[endeks] - 1


def taban_tahmin(df, endeks, h):
    """Son 12 ayın ortalama aylık artışı h ay boyunca sürer."""
    g = df[endeks].pct_change().rolling(12).mean()
    return (1 + g) ** h - 1


def ridge_egit(X, y):
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(X, y)
    return model


def sarimax_kur(seri):
    """Endeksin aylık log-değişimi üzerinde mevsimsel ARIMA(1,0,1)(1,0,0,12) modeli kurar."""
    logdeg = np.log(seri).diff().dropna()
    return SARIMAX(logdeg, order=(1, 0, 1), seasonal_order=(1, 0, 0, 12), trend="c")


def sarimax_egit(seri):
    """Modeli eğitir, yalnızca parametreleri döndürür (kayıt dosyası küçük kalsın diye)."""
    return sarimax_kur(seri).fit(disp=False).params


def sarimax_tahmin(parametreler, seri_kesit, h):
    """Eğitilmiş parametrelerle, seri_kesit'in son ayından h ay sonrası toplam değişimi."""
    sonuc = sarimax_kur(seri_kesit).filter(parametreler)  # parametreler sabit, veri güncel
    return float(np.exp(sonuc.forecast(h).sum()) - 1)


def degerlendir(df):
    """Test dönemi (2025-01 sonrası başlangıçlar) için üç modeli karşılaştırır."""
    satirlar = []
    tahminler = []  # grafik için
    for endeks in ENDEKSLER:
        X = ozellikler(df, endeks)
        egitim_son = pd.Timestamp(TEST_BASLANGIC) - pd.offsets.MonthBegin(1)
        sar = sarimax_egit(df.loc[:egitim_son, endeks])

        for h in UFUKLAR:
            y = hedef(df, endeks, h)
            tablo = X.assign(y=y, taban=taban_tahmin(df, endeks, h)).dropna()
            # Eğitim: hedefi de 2024 sonuna kadar bilinen satırlar (sızıntı yok)
            egitim = tablo[tablo.index + pd.DateOffset(months=h) <= egitim_son]
            test = tablo[tablo.index >= TEST_BASLANGIC]

            ridge = ridge_egit(egitim.drop(columns=["y", "taban"]), egitim["y"])
            p_ridge = ridge.predict(test.drop(columns=["y", "taban"]))
            p_sar = np.array([sarimax_tahmin(sar, df.loc[:t, endeks], h) for t in test.index])

            for ad, p in [("taban_12ay", test["taban"].values), ("ridge", p_ridge), ("sarimax", p_sar)]:
                hata = np.abs(p - test["y"].values) * 100  # yüzde puan
                satirlar.append({"endeks": endeks, "ufuk_ay": h, "model": ad,
                                 "mae_yuzde_puan": round(hata.mean(), 2), "test_sayisi": len(test)})
            if h == 3:
                tahminler.append(pd.DataFrame({"endeks": endeks, "tarih": test.index, "gercek": test["y"].values,
                                               "taban_12ay": test["taban"].values, "ridge": p_ridge, "sarimax": p_sar}))
    return pd.DataFrame(satirlar), pd.concat(tahminler)


def grafik(tahmin_df):
    """3 aylık ufukta gerçek ve tahmin edilen değişim (test dönemi)."""
    fig, eksenler = plt.subplots(1, len(ENDEKSLER), figsize=(15, 4), sharey=True)
    basliklar = {"buyuk_mutfak": "Büyük mutfak (buzdolabı, bulaşık)",
                 "camasir_kurutma": "Çamaşır makinesi", "ses_goruntu": "Televizyon"}
    for ax, endeks in zip(eksenler, ENDEKSLER):
        d = tahmin_df[tahmin_df["endeks"] == endeks]
        ax.plot(d["tarih"], d["gercek"] * 100, "k-", lw=2, label="Gerçek")
        ax.plot(d["tarih"], d["taban_12ay"] * 100, "--", label="Taban (12 ay ort.)")
        ax.plot(d["tarih"], d["ridge"] * 100, label="Ridge")
        ax.plot(d["tarih"], d["sarimax"] * 100, label="SARIMAX")
        ax.set_title(basliklar[endeks])
        ax.axhline(0, color="gray", lw=0.5)
        ax.tick_params(axis="x", rotation=45)
    eksenler[0].set_ylabel("3 ay sonraki değişim (%)")
    eksenler[0].legend(fontsize=8)
    fig.suptitle("Zaman modeli – test dönemi (2025–2026), 3 aylık ufuk")
    fig.tight_layout()
    SEKIL.mkdir(parents=True, exist_ok=True)
    fig.savefig(SEKIL / "zaman_modeli_test_3ay.png", dpi=150)
    plt.close(fig)


def son_model_egit(df, sonuclar):
    """Her endeks için testte (3 ufkun ortalamasında) en iyi modeli seçer, tüm veriyle yeniden eğitir.

    Tek model seçiyoruz ki 1, 3, 6 aylık tahminler birbiriyle tutarlı olsun.
    """
    paket = {"son_tarih": df.index.max(), "secim": {}, "ridge": {}, "sarimax": {}}
    for endeks in ENDEKSLER:
        X = ozellikler(df, endeks)
        paket["sarimax"][endeks] = sarimax_egit(df[endeks])
        ort = sonuclar[sonuclar["endeks"] == endeks].groupby("model")["mae_yuzde_puan"].mean()
        paket["secim"][endeks] = ort.idxmin()
        for h in UFUKLAR:
            tablo = X.assign(y=hedef(df, endeks, h)).dropna()
            paket["ridge"][(endeks, h)] = ridge_egit(tablo.drop(columns="y"), tablo["y"])
    paket["veri"] = df  # tahmin anında son değerler için
    MODEL_DOSYA.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(paket, MODEL_DOSYA)
    return paket


def beklenen_degisim(kategori, ay, paket=None):
    """Bir ürün kategorisinde, son veri ayından 'ay' sonra beklenen fiyat değişimi (0.05 = %5).

    ay: 1, 3 veya 6
    """
    if paket is None:
        paket = joblib.load(MODEL_DOSYA)
    endeks = KATEGORI_ENDEKS[kategori]
    df = paket["veri"]
    secim = paket["secim"][endeks]
    if secim == "ridge":
        X = ozellikler(df, endeks).iloc[[-1]]
        return float(paket["ridge"][(endeks, ay)].predict(X)[0])
    if secim == "sarimax":
        return sarimax_tahmin(paket["sarimax"][endeks], df[endeks], ay)
    return float(taban_tahmin(df, endeks, ay).iloc[-1])


if __name__ == "__main__":
    df = veri_yukle()
    print(f"Veri: {df.index.min():%Y-%m} – {df.index.max():%Y-%m}, {len(df)} ay")

    sonuclar, tahminler = degerlendir(df)
    RAPOR.mkdir(exist_ok=True)
    sonuclar.to_csv(RAPOR / "zaman_modeli_sonuclar.csv", index=False)
    grafik(tahminler)

    print("\nTest hatası (MAE, yüzde puan) – küçük olan iyi:")
    print(sonuclar.pivot_table(index=["endeks", "ufuk_ay"], columns="model", values="mae_yuzde_puan").to_string())

    paket = son_model_egit(df, sonuclar)
    print(f"\nSeçilen modeller: {paket['secim']}")
    print(f"Son veri ayı: {paket['son_tarih']:%Y-%m}. Beklenen değişimler:")
    for kat in KATEGORI_ENDEKS:
        degerler = [f"{ay} ay: %{beklenen_degisim(kat, ay, paket) * 100:.1f}" for ay in UFUKLAR]
        print(f"  {kat:18s} " + " | ".join(degerler))
