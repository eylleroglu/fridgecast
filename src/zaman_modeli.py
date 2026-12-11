"""Model 2 – Zaman modeli: kategori fiyat endeksinin 1, 3 ve 6 ay sonraki yüzde değişimini tahmin eder.

Veri: TÜİK TÜFE alt endeksleri (EVDS) + dolar/TL kuru (EVDS).
Modeller (derste işlenenler):
  - Taban: "son 12 ayın ortalama aylık artışı devam eder"
  - Doğrusal regresyon, Ridge (düzenlileştirilmiş doğrusal), rassal orman
    Girdiler: gecikmeli aylık değişimler + dolar değişimi + ay bilgisi (mevsimsellik)

Yöntem: model yalnızca "gelecek ay endeks yüzde kaç değişir?" sorusunu öğrenir. 3 ve 6 aylık tahmin,
bu tahmin ay ay ileri taşınarak bulunur (tahmin edilen değişim bir sonraki ayın girdisi olur). Böylece
1, 3 ve 6 aylık tahminler aynı fiyat yolunun parçasıdır ve birbiriyle tutarlıdır. Gelecekteki dolar
değişimi bilinmediği için son 3 ayın ortalaması kadar sürdüğü varsayılır.

Ayırma: 2024 sonuna kadar eğitim, 2025-01'den sonrası test.
Ayar seçimi (GridSearchCV) ve model seçimi eğitim döneminde TimeSeriesSplit ile yapılır (zaman sırası
korunur, Ders 9); test dönemi yalnızca en sonda raporlama için kullanılır.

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
EGITIM_SON = pd.Timestamp(TEST_BASLANGIC) - pd.offsets.MonthBegin(1)  # 2024-12
MIN_GECMIS = 36  # CV'de bir başlangıç ayından önce en az bu kadar ay veri olsun

# Ürün kategorisi → kullanılacak TÜİK alt endeksi
KATEGORI_ENDEKS = {
    "buzdolabi": "buyuk_mutfak",
    "bulasik_makinesi": "buyuk_mutfak",
    "camasir_makinesi": "camasir_kurutma",
    "televizyon": "ses_goruntu",
}
ENDEKSLER = sorted(set(KATEGORI_ENDEKS.values()))
MODEL_ADLARI = {"taban_12ay": "Taban (12 ay ort.)", "dogrusal": "Doğrusal", "ridge": "Ridge",
                "rassal_orman": "Rassal orman"}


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
    # Mevsimsellik: tahmin edilen ay (t+1) için kukla değişkenler (ör. Kasım kampanyası)
    sonraki_ay = (df.index + pd.DateOffset(months=1)).month
    for ay in range(2, 13):
        X[f"ay_{ay}"] = (sonraki_ay == ay).astype(int)
    return X


def gercek_degisim(df, endeks, t, h):
    """t ayından h ay sonraki gerçek toplam değişim: I(t+h)/I(t) - 1"""
    return df.loc[t + pd.DateOffset(months=h), endeks] / df.loc[t, endeks] - 1


def modeller():
    """Derste işlenen regresyon modelleri ve denenecek ayarlar."""
    return {
        "dogrusal": (LinearRegression(), {}),
        "ridge": (Ridge(), {"model__alpha": [0.1, 1, 10, 100]}),
        "rassal_orman": (RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1),
                         {"model__max_depth": [3, 5, None], "model__min_samples_leaf": [1, 5]}),
    }


def egit(ad, df_kesit, endeks):
    """Gelecek ayın değişimini tahmin eden modeli, verilen döneme kadar olan veriyle eğitir.
    Ayarlar TimeSeriesSplit ile (zaman sırası bozulmadan) seçilir."""
    X = ozellikler(df_kesit, endeks)
    y = df_kesit[endeks].pct_change().shift(-1)  # gelecek ayın değişimi
    tablo = X.assign(y=y).dropna()  # son ayın hedefi henüz bilinmediği için düşer
    model, izgara = modeller()[ad]
    boru = Pipeline([("olcek", StandardScaler()), ("model", model)])
    gs = GridSearchCV(boru, izgara, cv=TimeSeriesSplit(n_splits=5), scoring="neg_mean_absolute_error")
    gs.fit(tablo.drop(columns="y"), tablo["y"])
    return gs.best_estimator_


def fiyat_yolu(ad, model, df_kesit, endeks, h=max(UFUKLAR)):
    """df_kesit'in son ayından başlayıp h ay boyunca toplam değişimler: [1 ay, 2 ay, ..., h ay].
    Model tahmini her ay bir sonraki ayın girdisi olur (ay ay ileri taşıma)."""
    aylik = df_kesit[endeks].pct_change()
    if ad == "taban_12ay":
        g = aylik.tail(12).mean()
        return [(1 + g) ** i - 1 for i in range(1, h + 1)]
    yol = df_kesit[[endeks, "usd_try"]].tail(30).copy()  # özellikler için yeterli geçmiş
    usd_g = yol["usd_try"].pct_change().tail(3).mean()  # dolar son 3 ayın ortalaması kadar değişir
    baslangic = yol[endeks].iloc[-1]
    sonuc = []
    for _ in range(h):
        r = float(model.predict(ozellikler(yol, endeks).iloc[[-1]])[0])
        yeni_ay = yol.index[-1] + pd.offsets.MonthBegin(1)
        yol.loc[yeni_ay] = [yol[endeks].iloc[-1] * (1 + r), yol["usd_try"].iloc[-1] * (1 + usd_g)]
        sonuc.append(yol[endeks].iloc[-1] / baslangic - 1)
    return sonuc


def hatalari_hesapla(ad, model, df, endeks, baslangiclar, son_tarih):
    """Verilen başlangıç aylarında 1/3/6 aylık tahmin hatalarını (mutlak, oran) ve tahminleri döndürür."""
    hatalar = {h: [] for h in UFUKLAR}
    tahminler = []
    for t in baslangiclar:
        yol = fiyat_yolu(ad, model, df.loc[:t], endeks)
        for h in UFUKLAR:
            if t + pd.DateOffset(months=h) <= son_tarih:
                gercek = gercek_degisim(df, endeks, t, h)
                hatalar[h].append(abs(yol[h - 1] - gercek))
                if h == 3:
                    tahminler.append((t, ad, yol[h - 1], gercek))
    return hatalar, tahminler


def cv_hatasi(ad, df, endeks):
    """Eğitim döneminde TimeSeriesSplit: her katta o ana kadarki veriyle eğit, sonraki aylarda dene."""
    baslangiclar = df.loc[:EGITIM_SON].index[MIN_GECMIS:]
    toplam = {h: [] for h in UFUKLAR}
    for egt, dog in TimeSeriesSplit(n_splits=5).split(baslangiclar):
        egitim_son = baslangiclar[egt[-1]]
        model = None if ad == "taban_12ay" else egit(ad, df.loc[:egitim_son], endeks)
        hatalar, _ = hatalari_hesapla(ad, model, df, endeks, baslangiclar[dog], EGITIM_SON)
        for h in UFUKLAR:
            toplam[h] += hatalar[h]
    return {h: float(np.mean(v)) for h, v in toplam.items()}


def degerlendir(df):
    """Her endeks ve model için CV hatası (seçim için) ve 2025–2026 test hatası (rapor için)."""
    satirlar, grafik_verisi = [], []
    test_baslangic = df.loc[TEST_BASLANGIC:].index
    for endeks in ENDEKSLER:
        for ad in ["taban_12ay", *modeller()]:
            cv = cv_hatasi(ad, df, endeks)
            model = None if ad == "taban_12ay" else egit(ad, df.loc[:EGITIM_SON], endeks)
            test, tahminler = hatalari_hesapla(ad, model, df, endeks, test_baslangic, df.index.max())
            for h in UFUKLAR:
                satirlar.append({"endeks": endeks, "ufuk_ay": h, "model": ad,
                                 "cv_mae_yuzde_puan": round(cv[h] * 100, 2),
                                 "mae_yuzde_puan": round(float(np.mean(test[h])) * 100, 2),
                                 "test_sayisi": len(test[h])})
            grafik_verisi += [{"endeks": endeks, "tarih": t, "model": m, "tahmin": p, "gercek": g}
                              for t, m, p, g in tahminler]
        print(f"  {endeks} bitti")
    return pd.DataFrame(satirlar), pd.DataFrame(grafik_verisi)


def grafik(tahmin_df):
    """3 aylık ufukta gerçek ve tahmin edilen değişim (test dönemi)."""
    fig, eksenler = plt.subplots(1, len(ENDEKSLER), figsize=(15, 4), sharey=True)
    basliklar = {"buyuk_mutfak": "Büyük mutfak (buzdolabı, bulaşık)",
                 "camasir_kurutma": "Çamaşır makinesi", "ses_goruntu": "Televizyon"}
    for ax, endeks in zip(eksenler, ENDEKSLER):
        d = tahmin_df[tahmin_df["endeks"] == endeks]
        gercek = d.drop_duplicates("tarih")
        ax.plot(gercek["tarih"], gercek["gercek"] * 100, "k-", lw=2, label="Gerçek")
        for ad, cizgi in [("taban_12ay", "--"), ("dogrusal", "-"), ("ridge", "-"), ("rassal_orman", "-")]:
            m = d[d["model"] == ad]
            ax.plot(m["tarih"], m["tahmin"] * 100, cizgi, label=MODEL_ADLARI[ad])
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
    Seçim test dönemine bakılmadan yapılır."""
    paket = {"son_tarih": df.index.max(), "secim": {}, "modeller": {}}
    for endeks in ENDEKSLER:
        ort = sonuclar[sonuclar["endeks"] == endeks].groupby("model")["cv_mae_yuzde_puan"].mean()
        secim = paket["secim"][endeks] = ort.idxmin()
        paket["modeller"][endeks] = None if secim == "taban_12ay" else egit(secim, df, endeks)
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
    secim = paket["secim"][endeks]
    return float(fiyat_yolu(secim, paket["modeller"][endeks], paket["veri"], endeks, ay)[ay - 1])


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
