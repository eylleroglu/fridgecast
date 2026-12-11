"""Model 1 – Fiyat modeli: ürün özelliklerinden bugünkü (liste) fiyatı tahmin eder.

Derste (BİL405) işlenen akışı izler:
  1. Veriyi %80 eğitim / %20 test olarak ayır (random_state=42, kategori oranı korunur).
  2. Ön işleme + model tek Pipeline içinde (sızıntı olmasın diye, Ders 2).
  3. Her modelin ayarlarını eğitim kümesinde 5 katlı GridSearchCV ile seç (Ders 4).
  4. Test kümesinde yalnızca en sonda bir kez ölç: MAE, RMSE, R² (+ MAPE).

Hedef: log(liste_fiyati_tl)
Modeller (derste işlenenler): ortalama (Dummy, taban), doğrusal regresyon, polinom regresyon,
SVR, karar ağacı, rassal orman, KNN
Yaklaşımlar: (A) tek model + kategori sütunu, (B) kategori başına ayrı model

Çalıştırma (proje kökünden, önce temizle.py):
    python src/fiyat_modeli.py
"""

import warnings
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold, train_test_split, validation_curve
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, PolynomialFeatures, StandardScaler
from sklearn.svm import SVR
from sklearn.tree import DecisionTreeRegressor

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Bir kategoride hiç doldurulmamış sütun olunca sklearn uyarı verir; bu beklenen bir durum
warnings.filterwarnings("ignore", message="Skipping features without any observed values")
# Paralel çalışmada sklearn'ün zararsız bir uyarısı (sonuçları etkilemez)
warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "data" / "processed" / "urunler_temiz.csv"
MODEL_DOSYA = KOK / "models" / "fiyat_modeli.joblib"
RAPOR = KOK / "reports"
SEED = 42

# Kategoriye özel özellikler (CLAUDE.md'deki sütunlar)
OZEL = {
    "buzdolabi": ["toplam_litre", "tip", "no_frost", "ankastre", "yukseklik_cm", "inverter"],
    "camasir_makinesi": ["kapasite_kg", "devir_rpm", "buhar", "inverter_motor", "program_sayisi", "kurutmali"],
    "bulasik_makinesi": ["kisilik", "program_sayisi", "montaj", "ucuncu_sepet", "ses_db"],
    "televizyon": ["ekran_inc", "cozunurluk", "panel", "yenileme_hz", "isletim_sistemi"],
}
KATEGORIK_SUTUNLAR = {"kategori", "marka", "enerji_sinifi", "renk", "tip", "montaj",
                      "cozunurluk", "panel", "isletim_sistemi"}
GENEL = ["marka", "enerji_sinifi", "renk"]

# Türkçe model adları (rapor ve sunum için)
MODEL_ADLARI = {
    "ortalama": "Ortalama (taban)",
    "dogrusal": "Doğrusal regresyon",
    "polinom": "Polinom regresyon",
    "svr": "Destek vektör regresyonu (SVR)",
    "karar_agaci": "Karar ağacı",
    "rassal_orman": "Rassal orman",
    "knn": "K-en yakın komşu (KNN)",
}


def sutunlar(kategori=None):
    """Tek model için tüm sütunlar; kategori verilirse yalnızca o kategorininkiler."""
    if kategori:
        return GENEL + OZEL[kategori]
    tum = ["kategori"] + GENEL
    for liste in OZEL.values():
        tum += [s for s in liste if s not in tum]
    return tum


def on_isleme(ozellikler):
    """Kategorik → one-hot; sayısal → boşları medyanla doldur (+ 'boş muydu' bilgisi),
    polinom öznitelik (varsayılan derece 1 = değişiklik yok) ve standart ölçekleme.
    Ölçekleme KNN ve SVR için şart; ağaçlar ve doğrusal regresyon için zararsız (Ders 2)."""
    kat = [s for s in ozellikler if s in KATEGORIK_SUTUNLAR]
    say = [s for s in ozellikler if s not in KATEGORIK_SUTUNLAR]
    sayisal = Pipeline([
        ("doldur", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
        ("poly", PolynomialFeatures(degree=1, include_bias=False)),
        ("olcek", StandardScaler()),
    ])
    return ColumnTransformer([
        ("kat", make_pipeline(SimpleImputer(strategy="constant", fill_value="bilinmiyor"),
                              OneHotEncoder(handle_unknown="ignore")), kat),
        ("say", sayisal, say),
    ])


def modeller():
    """Her model ve GridSearchCV ile denenecek ayarları (yanlılık–varyans düğmeleri)."""
    return {
        "ortalama": (DummyRegressor(strategy="mean"), {}),
        "dogrusal": (LinearRegression(), {}),
        "polinom": (LinearRegression(), {"on__say__poly__degree": [2, 3]}),
        "svr": (SVR(kernel="rbf"), {"model__C": [1, 10, 100],
                                    "model__epsilon": [0.01, 0.05, 0.1],
                                    "model__gamma": ["scale", 0.01, 0.1]}),
        "karar_agaci": (DecisionTreeRegressor(random_state=SEED),
                        {"model__max_depth": [3, 4, 5, 6, 8, None],
                         "model__min_samples_leaf": [1, 2, 5]}),
        "rassal_orman": (RandomForestRegressor(n_estimators=300, random_state=SEED, n_jobs=-1),
                         {"model__max_depth": [6, 10, None],
                          "model__min_samples_leaf": [1, 2],
                          "model__max_features": [1.0, "sqrt"]}),
        "knn": (KNeighborsRegressor(), {"model__n_neighbors": list(range(1, 22, 2)),
                                        "model__weights": ["uniform", "distance"]}),
    }


def hazirla(df, ozellikler):
    X = df[ozellikler].copy()
    for s in ozellikler:
        if s in KATEGORIK_SUTUNLAR:
            X[s] = X[s].astype(object).where(X[s].notna(), np.nan)
        else:
            X[s] = pd.to_numeric(X[s], errors="coerce")
    return X


def ayarla_ve_egit(df, ozellikler, model_adi):
    """Pipeline'ı kurar, eğitim verisinde 5 katlı GridSearchCV ile en iyi ayarı seçip eğitir."""
    model, izgara = modeller()[model_adi]
    boru = Pipeline([("on", on_isleme(ozellikler)), ("model", model)])
    kfold = KFold(n_splits=min(5, len(df)), shuffle=True, random_state=SEED)
    gs = GridSearchCV(boru, izgara, cv=kfold, scoring="neg_mean_absolute_error", n_jobs=-1)
    gs.fit(hazirla(df, ozellikler), df["log_fiyat"])
    return gs


def hatalar(gercek_log, tahmin_log):
    """Metrikler TL cinsinden hesaplanır (log'dan geri çevrilerek)."""
    gercek, tahmin = np.exp(gercek_log), np.exp(tahmin_log)
    return {"mae_tl": round(float(mean_absolute_error(gercek, tahmin))),
            "rmse_tl": round(float(mean_squared_error(gercek, tahmin) ** 0.5)),
            "r2": round(float(r2_score(gercek, tahmin)), 3),
            "mape_yuzde": round(float(np.mean(np.abs(tahmin - gercek) / gercek) * 100), 1)}


def karsilastir(egitim, test):
    """Her model için (A) tek model ve (B) kategori başına model; CV ile ayar, testte ölçüm."""
    satirlar, ayarlar = [], {}
    for ad in modeller():
        # A: tek model
        gs = ayarla_ve_egit(egitim, sutunlar(), ad)
        p = gs.predict(hazirla(test, sutunlar()))
        ayarlar[("tek_model", ad)] = gs.best_params_
        satirlar.append({"yaklasim": "tek_model", "model": ad,
                         "cv_log_mae": round(-gs.best_score_, 4), **hatalar(test["log_fiyat"], p)})

        # B: kategori başına (test tahminleri birleştirilip toplam hata hesaplanır)
        p_b = pd.Series(index=test.index, dtype=float)
        cv_toplam = 0.0
        for kat, parca in egitim.groupby("kategori"):
            gs = ayarla_ve_egit(parca, sutunlar(kat), ad)
            t = test[test["kategori"] == kat]
            p_b[t.index] = gs.predict(hazirla(t, sutunlar(kat)))
            cv_toplam += -gs.best_score_ * len(parca)
            ayarlar[("kategori_basina", ad, kat)] = gs.best_params_
        satirlar.append({"yaklasim": "kategori_basina", "model": ad,
                         "cv_log_mae": round(cv_toplam / len(egitim), 4), **hatalar(test["log_fiyat"], p_b)})
        print(f"  {MODEL_ADLARI[ad]} bitti")
    return pd.DataFrame(satirlar), ayarlar


def kategori_hatalari(egitim, test, yaklasim, model_adi):
    """Seçilen model için test hatasını kategori kategori verir; gerçek–tahmin grafiğini çizer."""
    tahmin = pd.Series(index=test.index, dtype=float)
    if yaklasim == "tek_model":
        gs = ayarla_ve_egit(egitim, sutunlar(), model_adi)
        tahmin[:] = gs.predict(hazirla(test, sutunlar()))
    else:
        for kat, parca in egitim.groupby("kategori"):
            t = test[test["kategori"] == kat]
            tahmin[t.index] = ayarla_ve_egit(parca, sutunlar(kat), model_adi).predict(hazirla(t, sutunlar(kat)))
    tablo = pd.DataFrame([{"kategori": kat, "n_test": len(t), **hatalar(t["log_fiyat"], tahmin[t.index])}
                          for kat, t in test.groupby("kategori")])

    # Gerçek – tahmin grafiği (Ders 2'deki gibi; ideal doğru y = ŷ)
    gercek, tah = np.exp(test["log_fiyat"]), np.exp(tahmin)
    fig, ax = plt.subplots(figsize=(6, 6))
    for kat, t in test.groupby("kategori"):
        ax.scatter(gercek[t.index] / 1000, tah[t.index] / 1000, s=14, label=kat, alpha=0.75)
    sinir = [gercek.min() / 1000, gercek.max() / 1000]
    ax.plot(sinir, sinir, color="gray", linestyle="--", linewidth=1)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Gerçek fiyat (bin TL)"); ax.set_ylabel("Tahmin (bin TL)")
    ax.set_title(f"Test kümesi: gerçek – tahmin ({MODEL_ADLARI[model_adi]})")
    ax.legend()
    fig.tight_layout()
    fig.savefig(RAPOR / "figures" / "fiyat_gercek_tahmin.png", dpi=150)
    plt.close(fig)
    return tablo


def derinlik_grafigi(egitim):
    """Karar ağacında max_depth arttıkça eğitim R² yükselir, CV R² bir yerden sonra düşer (Ders 4)."""
    oz = sutunlar()
    boru = Pipeline([("on", on_isleme(oz)), ("model", DecisionTreeRegressor(random_state=SEED))])
    derinlikler = [1, 2, 3, 4, 5, 6, 8, 10, 15, 20]
    egt, cv = validation_curve(boru, hazirla(egitim, oz), egitim["log_fiyat"],
                               param_name="model__max_depth", param_range=derinlikler,
                               cv=KFold(5, shuffle=True, random_state=SEED), scoring="r2")
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(derinlikler, egt.mean(axis=1), marker="o", label="Eğitim R²")
    ax.plot(derinlikler, cv.mean(axis=1), marker="o", label="5 katlı CV R²")
    ax.set_xlabel("max_depth"); ax.set_ylabel("R² (log fiyat)")
    ax.set_title("Karar ağacı: derinlik ve aşırı öğrenme")
    ax.legend()
    fig.tight_layout()
    fig.savefig(RAPOR / "figures" / "fiyat_agac_derinlik.png", dpi=150)
    plt.close(fig)


def ozellik_onemi_grafigi(df, ayar):
    """Tek model yaklaşımında rassal ormanın özellik önemleri (feature_importances_)."""
    oz = sutunlar()
    model, _ = modeller()["rassal_orman"]
    boru = Pipeline([("on", on_isleme(oz)), ("model", model)]).set_params(**ayar)
    boru.fit(hazirla(df, oz), df["log_fiyat"])
    isimler = boru[0].get_feature_names_out()
    onem = pd.Series(boru[-1].feature_importances_, index=isimler)

    # Parçalanmış sütunları ana özelliğe topla
    # (ör. "kat__marka_vestel" → marka, "say__missingindicator_ekran_inc" → ekran_inc)
    def ana_ozellik(isim):
        isim = isim.split("__", 1)[1].replace("missingindicator_", "")
        return max((o for o in oz if isim.startswith(o)), key=len)

    ana = onem.groupby(ana_ozellik).sum().sort_values().tail(15)
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.barh(ana.index, ana.values)
    ax.set_title("Özellik önemi (rassal orman, tek model)")
    fig.tight_layout()
    fig.savefig(RAPOR / "figures" / "fiyat_ozellik_onemi.png", dpi=150)
    plt.close(fig)
    return ana


def son_model_egit(df, yaklasim, model_adi):
    """Seçilen yaklaşım + modeli tüm veriyle (ayarı yeniden CV ile seçerek) eğitip kaydeder."""
    paket = {"yaklasim": yaklasim, "model_adi": model_adi, "modeller": {}, "ayarlar": {}}
    if yaklasim == "tek_model":
        gs = ayarla_ve_egit(df, sutunlar(), model_adi)
        paket["modeller"]["hepsi"], paket["ayarlar"]["hepsi"] = gs.best_estimator_, gs.best_params_
    else:
        for kat, parca in df.groupby("kategori"):
            gs = ayarla_ve_egit(parca, sutunlar(kat), model_adi)
            paket["modeller"][kat], paket["ayarlar"][kat] = gs.best_estimator_, gs.best_params_
    MODEL_DOSYA.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(paket, MODEL_DOSYA, compress=3)
    return paket


def fiyat_tahmin(urun_ozellikleri, paket=None):
    """Tek ürün için tahmini bugünkü liste fiyatı (TL)."""
    if paket is None:
        paket = joblib.load(MODEL_DOSYA)
    kat = urun_ozellikleri["kategori"]
    if paket["yaklasim"] == "tek_model":
        boru, oz = paket["modeller"]["hepsi"], sutunlar()
    elif kat in paket["modeller"]:
        boru, oz = paket["modeller"][kat], sutunlar(kat)
    else:
        raise ValueError(f"'{kat}' kategorisi için eğitilmiş fiyat modeli yok (veri yetersiz).")
    X = hazirla(pd.DataFrame([{s: urun_ozellikleri.get(s) for s in oz}]), oz)
    return float(np.exp(boru.predict(X)[0]))


if __name__ == "__main__":
    df = pd.read_csv(VERI)
    print(f"Veri: {len(df)} ürün")
    print(df["kategori"].value_counts().to_string())
    (RAPOR / "figures").mkdir(parents=True, exist_ok=True)

    # 1) %80 eğitim / %20 test (kategori oranları korunur)
    egitim, test = train_test_split(df, test_size=0.2, random_state=SEED, stratify=df["kategori"])
    print(f"Eğitim: {len(egitim)}, test: {len(test)}\n")

    # 2–3) Tüm modeller: eğitimde GridSearchCV, testte ölçüm
    sonuc, ayarlar = karsilastir(egitim, test)
    sonuc.insert(2, "model_adi", sonuc["model"].map(MODEL_ADLARI))
    sonuc = sonuc.sort_values("cv_log_mae")
    sonuc.to_csv(RAPOR / "fiyat_modeli_sonuclar.csv", index=False)
    print("\nTest kümesi sonuçları (model seçimi CV hatasına göre; test yalnızca raporlama):")
    print(sonuc.drop(columns="model").to_string(index=False))

    # 4) Model seçimi: test kümesine bakmadan, en düşük CV hatası
    en_iyi = sonuc.iloc[0]
    print(f"\nSeçilen: {en_iyi['yaklasim']} / {MODEL_ADLARI[en_iyi['model']]}")
    kat_tablo = kategori_hatalari(egitim, test, en_iyi["yaklasim"], en_iyi["model"])
    kat_tablo.to_csv(RAPOR / "fiyat_modeli_kategori_hatalari.csv", index=False)
    print(kat_tablo.to_string(index=False))

    # Sunum grafikleri
    derinlik_grafigi(egitim)
    onem = ozellik_onemi_grafigi(df, ayarlar[("tek_model", "rassal_orman")])
    print("\nEn önemli özellikler:", ", ".join(onem.sort_values(ascending=False).index[:6]))

    # Son model: tüm veriyle eğit ve kaydet
    paket = son_model_egit(df, en_iyi["yaklasim"], en_iyi["model"])
    print(f"Kaydedilen model: {paket['yaklasim']} / {paket['model_adi']}")
    print("Seçilen ayarlar:", paket["ayarlar"])
