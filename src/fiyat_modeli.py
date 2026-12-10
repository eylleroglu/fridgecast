"""Model 1 – Fiyat modeli: ürün özelliklerinden bugünkü (liste) fiyatı tahmin eder.

Hedef: log(liste_fiyati_tl)
Modeller: Linear Regression (taban), Random Forest, XGBoost
Yaklaşımlar: (A) tek model + kategori sütunu, (B) kategori başına ayrı model
Değerlendirme: 5 katlı çapraz doğrulama; MAE (TL) ve MAPE (%)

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
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBRegressor

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Bir kategoride hiç doldurulmamış sütun olunca sklearn uyarı verir; bu beklenen bir durum
warnings.filterwarnings("ignore", message="Skipping features without any observed values")

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "data" / "processed" / "urunler_temiz.csv"
MODEL_DOSYA = KOK / "models" / "fiyat_modeli.joblib"
RAPOR = KOK / "reports"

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


def sutunlar(kategori=None):
    """Tek model için tüm sütunlar; kategori verilirse yalnızca o kategorininkiler."""
    if kategori:
        return GENEL + OZEL[kategori]
    tum = ["kategori"] + GENEL
    for liste in OZEL.values():
        tum += [s for s in liste if s not in tum]
    return tum


def on_isleme(ozellikler):
    """Kategorik → one-hot, sayısal → boşları medyanla doldur (+ 'boş muydu' bilgisi)."""
    kat = [s for s in ozellikler if s in KATEGORIK_SUTUNLAR]
    say = [s for s in ozellikler if s not in KATEGORIK_SUTUNLAR]
    return ColumnTransformer([
        ("kat", make_pipeline(SimpleImputer(strategy="constant", fill_value="bilinmiyor"),
                              OneHotEncoder(handle_unknown="ignore")), kat),
        ("say", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True), say),
    ])


def modeller():
    return {
        "linear": LinearRegression(),
        "random_forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=2, random_state=42, n_jobs=-1),
        "xgboost": XGBRegressor(n_estimators=400, learning_rate=0.05, max_depth=4, subsample=0.8,
                                colsample_bytree=0.8, random_state=42),
    }


def hazirla(df, ozellikler):
    X = df[ozellikler].copy()
    for s in ozellikler:
        if s in KATEGORIK_SUTUNLAR:
            X[s] = X[s].astype(object).where(X[s].notna(), np.nan)
        else:
            X[s] = pd.to_numeric(X[s], errors="coerce")
    return X


def cv_tahmin(df, ozellikler, model):
    """5 katlı çapraz doğrulamayla her satır için (görmediği veriden) log-fiyat tahmini."""
    boru = make_pipeline(on_isleme(ozellikler), model)
    kfold = KFold(n_splits=min(5, len(df)), shuffle=True, random_state=42)
    return cross_val_predict(boru, hazirla(df, ozellikler), df["log_fiyat"], cv=kfold)


def hatalar(gercek_log, tahmin_log):
    gercek, tahmin = np.exp(gercek_log), np.exp(tahmin_log)
    return {"mae_tl": round(float(np.mean(np.abs(tahmin - gercek)))),
            "mape_yuzde": round(float(np.mean(np.abs(tahmin - gercek) / gercek) * 100), 1)}


def karsilastir(df):
    """(A) tek model ve (B) kategori başına model; üç algoritma; 5 katlı CV."""
    satirlar = []
    for ad, model in modeller().items():
        # A: tek model
        p = cv_tahmin(df, sutunlar(), model)
        satirlar.append({"yaklasim": "tek_model", "model": ad, **hatalar(df["log_fiyat"], p)})
        # B: kategori başına (tahminleri birleştirip toplam hatayı hesapla)
        p_b = pd.Series(index=df.index, dtype=float)
        for kat, parca in df.groupby("kategori"):
            if len(parca) < 10:
                continue  # çok az ürün varsa bu kategori için ayrı model kurulmaz
            p_b[parca.index] = cv_tahmin(parca, sutunlar(kat), modeller()[ad])
        ok = p_b.notna()
        satirlar.append({"yaklasim": "kategori_basina", "model": ad, **hatalar(df.loc[ok, "log_fiyat"], p_b[ok])})
    return pd.DataFrame(satirlar)


def ozellik_onemi_grafigi(df, model_adi):
    """Tek model yaklaşımında ağaç modelinin özellik önemleri (sunum için)."""
    oz = sutunlar()
    boru = make_pipeline(on_isleme(oz), modeller()[model_adi])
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
    ax.set_title(f"Özellik önemi ({model_adi}, tek model)")
    fig.tight_layout()
    (RAPOR / "figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(RAPOR / "figures" / "fiyat_ozellik_onemi.png", dpi=150)
    plt.close(fig)
    return ana


def son_model_egit(df, sonuc):
    """En düşük MAPE'li yaklaşım + modeli tüm veriyle eğitip kaydeder."""
    en_iyi = sonuc.sort_values("mape_yuzde").iloc[0]
    paket = {"yaklasim": en_iyi["yaklasim"], "model_adi": en_iyi["model"], "modeller": {}}
    if en_iyi["yaklasim"] == "tek_model":
        boru = make_pipeline(on_isleme(sutunlar()), modeller()[en_iyi["model"]])
        paket["modeller"]["hepsi"] = boru.fit(hazirla(df, sutunlar()), df["log_fiyat"])
    else:
        for kat, parca in df.groupby("kategori"):
            boru = make_pipeline(on_isleme(sutunlar(kat)), modeller()[en_iyi["model"]])
            paket["modeller"][kat] = boru.fit(hazirla(parca, sutunlar(kat)), parca["log_fiyat"])
    MODEL_DOSYA.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(paket, MODEL_DOSYA)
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
    sonuc = karsilastir(df)
    RAPOR.mkdir(exist_ok=True)
    sonuc.to_csv(RAPOR / "fiyat_modeli_sonuclar.csv", index=False)
    print("\n5 katlı çapraz doğrulama (küçük olan iyi):")
    print(sonuc.sort_values("mape_yuzde").to_string(index=False))

    onem = ozellik_onemi_grafigi(df, "random_forest")
    print("\nEn önemli özellikler:", ", ".join(onem.sort_values(ascending=False).index[:6]))
    paket = son_model_egit(df, sonuc)
    print(f"\nKaydedilen model: {paket['yaklasim']} / {paket['model_adi']}")
