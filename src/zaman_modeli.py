"""Model 2 – Zaman modeli: kategori fiyat endeksinin 1, 3 ve 6 ay sonraki yüzde değişimini tahmin eder.

Veri: TÜİK TÜFE alt endeksleri (EVDS) + dolar/TL kuru (EVDS).
Modeller (derste işlenenler):
  - Taban: "son 12 ayın ortalama aylık artışı devam eder"
  - Doğrusal regresyon, Ridge (düzenlileştirilmiş doğrusal), rassal orman
    Girdiler: gecikmeli aylık değişimler + dolar değişimi + ay bilgisi (mevsimsellik)
Ayırma: tahmin başlangıcı 2024 sonuna kadar olanlar eğitim, 2025-01'den sonrası test.
Ayar ve model seçimi eğitim döneminde TimeSeriesSplit ile (zaman sırası korunur, Ders 9);
test dönemi yalnızca en sonda raporlama için kullanılır.

Çalıştırma (proje kökünden):
    python src/zaman_modeli.py
"""

import warnings
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Paralel çalışmada sklearn'ün zararsız bir uyarısı (sonuçları etkilemez)
warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")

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
    """Bir endeks için regresyon modellerinin kullanacağı özellik tablosunu üretir (t anında bilinenler)."""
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


def modeller():
    """Derste işlenen regresyon modelleri ve denenecek ayarlar."""
    return {
        "dogrusal": (LinearRegression(), {}),
        "ridge": (Ridge(), {"model__alpha": [0.1, 1, 10, 100]}),
        "rassal_orman": (RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1),
                         {"model__max_depth": [3, 5, None], "model__min_samples_leaf": [1, 5]}),
    }


def ayarla_ve_egit(ad, X, y, h):
    """Zaman sırasını bozmadan (TimeSeriesSplit) ayar seçer ve eğitir.
    gap=h: doğrulama ayının hedefi eğitime sızmasın diye araya h ay boşluk bırakılır."""
    model, izgara = modeller()[ad]
    boru = Pipeline([("olcek", StandardScaler()), ("model", model)])
    tss = TimeSeriesSplit(n_splits=5, gap=h)
    gs = GridSearchCV(boru, izgara, cv=tss, scoring="neg_mean_absolute_error")
    gs.fit(X, y)
    return gs


def taban_cv_hatasi(tablo, h):
    """Taban modelin, diğer modellerle aynı TimeSeriesSplit doğrulama aylarındaki hatası."""
    hatalar = [np.mean(np.abs(tablo["taban"].iloc[d] - tablo["y"].iloc[d]))
               for _, d in TimeSeriesSplit(n_splits=5, gap=h).split(tablo)]
    return float(np.mean(hatalar))


def degerlendir(df):
    """Her endeks ve ufuk için modelleri karşılaştırır.
    cv_mae: eğitim döneminde zaman sıralı CV hatası (model seçimi buna göre),
    mae_yuzde_puan: 2025-01 sonrası test hatası (yalnızca raporlama)."""
    satirlar = []
    tahminler = []  # grafik için
    egitim_son = pd.Timestamp(TEST_BASLANGIC) - pd.offsets.MonthBegin(1)
    for endeks in ENDEKSLER:
        X = ozellikler(df, endeks)
        for h in UFUKLAR:
            tablo = X.assign(y=hedef(df, endeks, h), taban=taban_tahmin(df, endeks, h)).dropna()
            # Eğitim: hedefi de 2024 sonuna kadar bilinen satırlar (sızıntı yok)
            egitim = tablo[tablo.index + pd.DateOffset(months=h) <= egitim_son]
            test = tablo[tablo.index >= TEST_BASLANGIC]
            Xe, Xt = egitim.drop(columns=["y", "taban"]), test.drop(columns=["y", "taban"])

            sonuc = {"taban_12ay": (taban_cv_hatasi(egitim, h), test["taban"].values)}
            for ad in modeller():
                gs = ayarla_ve_egit(ad, Xe, egitim["y"], h)
                sonuc[ad] = (-gs.best_score_, gs.predict(Xt))

            for ad, (cv, p) in sonuc.items():
                satirlar.append({"endeks": endeks, "ufuk_ay": h, "model": ad,
                                 "cv_mae_yuzde_puan": round(cv * 100, 2),
                                 "mae_yuzde_puan": round(float(np.mean(np.abs(p - test["y"].values))) * 100, 2),
                                 "test_sayisi": len(test)})
            if h == 3:
                tahminler.append(pd.DataFrame({"endeks": endeks, "tarih": test.index, "gercek": test["y"].values,
                                               **{ad: p for ad, (_, p) in sonuc.items()}}))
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
        ax.plot(d["tarih"], d["dogrusal"] * 100, label="Doğrusal")
        ax.plot(d["tarih"], d["ridge"] * 100, label="Ridge")
        ax.plot(d["tarih"], d["rassal_orman"] * 100, label="Rassal orman")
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
    """Her endeks için CV hatası (3 ufkun ortalaması) en düşük modeli seçer, tüm veriyle yeniden eğitir.

    Seçim test dönemine bakılmadan yapılır. Tek model seçiyoruz ki 1, 3, 6 aylık tahminler tutarlı olsun.
    """
    paket = {"son_tarih": df.index.max(), "secim": {}, "modeller": {}}
    for endeks in ENDEKSLER:
        ort = sonuclar[sonuclar["endeks"] == endeks].groupby("model")["cv_mae_yuzde_puan"].mean()
        secim = paket["secim"][endeks] = ort.idxmin()
        if secim == "taban_12ay":
            continue
        X = ozellikler(df, endeks)
        for h in UFUKLAR:
            tablo = X.assign(y=hedef(df, endeks, h)).dropna()
            gs = ayarla_ve_egit(secim, tablo.drop(columns="y"), tablo["y"], h)
            paket["modeller"][(endeks, h)] = gs.best_estimator_
    paket["veri"] = df  # tahmin anında son değerler için
    MODEL_DOSYA.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(paket, MODEL_DOSYA, compress=3)
    return paket


def beklenen_degisim(kategori, ay, paket=None):
    """Bir ürün kategorisinde, son veri ayından 'ay' sonra beklenen fiyat değişimi (0.05 = %5).

    ay: 1, 3 veya 6
    """
    if paket is None:
        paket = joblib.load(MODEL_DOSYA)
    endeks = KATEGORI_ENDEKS[kategori]
    df = paket["veri"]
    if paket["secim"][endeks] == "taban_12ay":
        return float(taban_tahmin(df, endeks, ay).iloc[-1])
    X = ozellikler(df, endeks).iloc[[-1]]
    return float(paket["modeller"][(endeks, ay)].predict(X)[0])


if __name__ == "__main__":
    df = veri_yukle()
    print(f"Veri: {df.index.min():%Y-%m} – {df.index.max():%Y-%m}, {len(df)} ay")

    sonuclar, tahminler = degerlendir(df)
    RAPOR.mkdir(exist_ok=True)
    sonuclar.to_csv(RAPOR / "zaman_modeli_sonuclar.csv", index=False)
    grafik(tahminler)

    print("\nEğitim dönemi CV hatası (MAE, yüzde puan) – model seçimi buna göre:")
    print(sonuclar.pivot_table(index=["endeks", "ufuk_ay"], columns="model", values="cv_mae_yuzde_puan").to_string())
    print("\nTest hatası 2025–2026 (MAE, yüzde puan) – küçük olan iyi:")
    print(sonuclar.pivot_table(index=["endeks", "ufuk_ay"], columns="model", values="mae_yuzde_puan").to_string())

    paket = son_model_egit(df, sonuclar)
    print(f"\nSeçilen modeller: {paket['secim']}")
    print(f"Son veri ayı: {paket['son_tarih']:%Y-%m}. Beklenen değişimler:")
    for kat in KATEGORI_ENDEKS:
        degerler = [f"{ay} ay: %{beklenen_degisim(kat, ay, paket) * 100:.1f}" for ay in UFUKLAR]
        print(f"  {kat:18s} " + " | ".join(degerler))
