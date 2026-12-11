"""Ürün segmentleri: her kategoride ürünleri fiyat ve ana boyuta göre gruplar (gözetimsiz öğrenme, Ders 7).

Adımlar (derste işlenen sırayla):
  1. Özellikler: log(fiyat) + kategorinin ana boyutu (litre, kg, kişilik, inç); boşlar medyanla doldurulur.
  2. Standart ölçekleme (K-Means uzaklığa dayanır).
  3. k = 2…7 için dirsek (WCSS) ve silüet skoru. Seçim: k = 3. Gerekçe: WCSS'deki en büyük
     düşüş çoğu kategoride k=3'te (dirsek); silüet k=3'te en iyiye yakın; silüet tek başına
     güvenilmez (kişilik, kg gibi az değerli sayılar küçük kümeler üretip skoru şişiriyor, Ders 7)
     ve 'ekonomik / orta / premium' kullanıcı için yorumlanabilir.
  4. K-Means (k-means++, n_init=10) ile kümeler; kümeler ortalama fiyata göre adlandırılır.
  5. Aynı veride Ward bağlantılı hiyerarşik kümeleme + dendrogram; K-Means ile uyumu ARI ile ölçülür.

Çalıştırma (proje kökünden, önce temizle.py):
    python src/segment.py
"""

from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import dendrogram, linkage
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.impute import SimpleImputer
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "data" / "processed" / "urunler_temiz.csv"
MODEL_DOSYA = KOK / "models" / "segment_modeli.joblib"
RAPOR = KOK / "reports"
SEKIL = RAPOR / "figures"
SEED = 42
K_ARALIGI = range(2, 8)
SECILEN_K = 3  # gerekçe dosyanın başında

# Her kategoride fiyatın yanına konacak ana boyut
ANA_BOYUT = {
    "buzdolabi": ("toplam_litre", "Toplam hacim (L)"),
    "camasir_makinesi": ("kapasite_kg", "Kapasite (kg)"),
    "bulasik_makinesi": ("kisilik", "Kişilik"),
    "televizyon": ("ekran_inc", "Ekran (inç)"),
}

# Kümeler hem fiyat hem boyut seviyesiyle adlandırılır (k = 3 için sıralı seviyeler).
# Neden: bazı kategorilerde K-Means fiyattan çok boyuta göre ayırıyor; yalnızca "ucuz → pahalı"
# adı vermek yanıltıcı olurdu.
# Grafik başlıklarında görünecek kategori adları
KATEGORI_AD = {"buzdolabi": "Buzdolabı", "camasir_makinesi": "Çamaşır makinesi",
               "bulasik_makinesi": "Bulaşık makinesi", "televizyon": "Televizyon"}

FIYAT_SEVIYE = ["Düşük fiyat", "Orta fiyat", "Yüksek fiyat"]
BOYUT_SEVIYE = ["küçük boy", "orta boy", "büyük boy"]


def ozellikler(df, kategori):
    """K-Means'e girecek iki sütun: log fiyat ve ana boyut."""
    boyut = ANA_BOYUT[kategori][0]
    return pd.DataFrame({"log_fiyat": np.log(df["liste_fiyati_tl"]),
                         boyut: pd.to_numeric(df[boyut], errors="coerce")}, index=df.index)


def k_sec(X_s):
    """k = 2…7 için WCSS (inertia_) ve silüet skoru."""
    satirlar = []
    for k in K_ARALIGI:
        km = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(X_s)
        satirlar.append({"k": k, "wcss": km.inertia_, "siluet": silhouette_score(X_s, km.labels_)})
    return pd.DataFrame(satirlar)


def kategori_segmentle(df, kategori):
    """Bir kategori için k seçimi, K-Means, hiyerarşik kümeleme ve küme profilleri."""
    X = ozellikler(df, kategori)
    on = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    X_s = on.fit_transform(X)

    secim = k_sec(X_s)
    k = SECILEN_K
    km = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(X_s)

    # Her kümenin ortalama fiyat ve boyut sırasına göre ad ver (ör. "Yüksek fiyat · küçük boy")
    boyut = ANA_BOYUT[kategori][0]
    ortalama = X.fillna(X.median()).groupby(km.labels_).mean()
    f_sira = ortalama["log_fiyat"].rank(method="first").astype(int) - 1
    b_sira = ortalama[boyut].rank(method="first").astype(int) - 1
    ad_haritasi = {e: f"{FIYAT_SEVIYE[f_sira[e]]} · {BOYUT_SEVIYE[b_sira[e]]}" for e in ortalama.index}
    sirali_adlar = [ad_haritasi[e] for e in f_sira.sort_values().index]  # ucuzdan pahalıya
    segment = pd.Series(km.labels_, index=X.index).map(ad_haritasi)

    # Hiyerarşik (Ward) ile karşılaştırma
    hc = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(X_s)
    ari = adjusted_rand_score(km.labels_, hc)

    profil = (pd.DataFrame({"segment": segment, "fiyat": df["liste_fiyati_tl"], boyut: X[boyut]})
              .groupby("segment")
              .agg(urun_sayisi=("fiyat", "size"), ort_fiyat=("fiyat", "mean"),
                   min_fiyat=("fiyat", "min"), max_fiyat=("fiyat", "max"), **{f"ort_{boyut}": (boyut, "mean")})
              .round(0).reindex(sirali_adlar))
    profil.insert(0, "kategori", kategori)

    return {"k": k, "secim": secim, "kmeans": km, "on_isleme": on, "ad_haritasi": ad_haritasi,
            "sirali_adlar": sirali_adlar, "segment": segment, "ari": ari, "X": X, "X_s": X_s, "profil": profil}


def grafikler(sonuclar):
    """Dirsek + silüet, küme dağılımı ve dendrogram grafikleri (her biri 4 kategori yan yana)."""
    kategoriler = list(sonuclar)

    # 1) Dirsek ve silüet
    fig, eksenler = plt.subplots(2, 4, figsize=(16, 6))
    for i, kat in enumerate(kategoriler):
        s = sonuclar[kat]["secim"]
        eksenler[0, i].plot(s["k"], s["wcss"], marker="o")
        eksenler[0, i].set_title(KATEGORI_AD[kat])
        eksenler[1, i].plot(s["k"], s["siluet"], marker="o", color="tab:orange")
        eksenler[1, i].axvline(sonuclar[kat]["k"], color="gray", linestyle="--")
        eksenler[1, i].set_xlabel("k")
    eksenler[0, 0].set_ylabel("WCSS (dirsek)")
    eksenler[1, 0].set_ylabel("Silüet skoru")
    fig.suptitle("Küme sayısı seçimi: dirsek ve silüet (kesikli çizgi: seçilen k)")
    fig.tight_layout()
    fig.savefig(SEKIL / "segment_k_secimi.png", dpi=150)
    plt.close(fig)

    # 2) Küme dağılımı (ana boyut – fiyat)
    fig, eksenler = plt.subplots(1, 4, figsize=(18, 4.5))
    for ax, kat in zip(eksenler, kategoriler):
        r = sonuclar[kat]
        boyut, etiket = ANA_BOYUT[kat]
        for ad in r["sirali_adlar"]:
            m = r["segment"] == ad
            ax.scatter(r["X"].loc[m, boyut], np.exp(r["X"].loc[m, "log_fiyat"]) / 1000, s=12, label=ad, alpha=0.75)
        ax.set_yscale("log")
        ax.set_xlabel(etiket)
        ax.set_title(f"{KATEGORI_AD[kat]} (k={r['k']})")
        ax.legend(fontsize=8)
    eksenler[0].set_ylabel("Liste fiyatı (bin TL, log ölçek)")
    fig.suptitle("K-Means ürün segmentleri")
    fig.tight_layout()
    fig.savefig(SEKIL / "segment_dagilim.png", dpi=150)
    plt.close(fig)

    # 3) Dendrogram (Ward)
    fig, eksenler = plt.subplots(1, 4, figsize=(18, 4))
    for ax, kat in zip(eksenler, kategoriler):
        Z = linkage(sonuclar[kat]["X_s"], method="ward")
        dendrogram(Z, ax=ax, no_labels=True, truncate_mode="lastp", p=30, color_threshold=None)
        ax.set_title(f"{KATEGORI_AD[kat]} – ARI={sonuclar[kat]['ari']:.2f}")
    eksenler[0].set_ylabel("Birleşme uzaklığı")
    fig.suptitle("Hiyerarşik kümeleme (Ward) – dendrogram; ARI: K-Means ile uyum (1 = aynı kümeler)")
    fig.tight_layout()
    fig.savefig(SEKIL / "segment_dendrogram.png", dpi=150)
    plt.close(fig)


def segment_bul(kategori, fiyat_tl, boyut_degeri, paket=None):
    """Bir ürünün (fiyat + ana boyut) hangi segmente düştüğünü söyler. Örn. 'Yüksek fiyat · büyük boy'."""
    if paket is None:
        paket = joblib.load(MODEL_DOSYA)
    p = paket[kategori]
    boyut = ANA_BOYUT[kategori][0]
    X = pd.DataFrame({"log_fiyat": [np.log(fiyat_tl)], boyut: [boyut_degeri]})
    etiket = int(p["kmeans"].predict(p["on_isleme"].transform(X))[0])
    return p["ad_haritasi"][etiket]


if __name__ == "__main__":
    df = pd.read_csv(VERI)
    SEKIL.mkdir(parents=True, exist_ok=True)

    sonuclar = {kat: kategori_segmentle(parca, kat) for kat, parca in df.groupby("kategori")}
    grafikler(sonuclar)

    profiller = pd.concat(r["profil"] for r in sonuclar.values())
    profiller.to_csv(RAPOR / "segment_profilleri.csv")
    for kat, r in sonuclar.items():
        en_iyi = r["secim"].set_index("k").loc[r["k"]]
        print(f"\n{kat}: k={r['k']} (silüet {en_iyi['siluet']:.2f}), hiyerarşik ile uyum ARI={r['ari']:.2f}")
        print(r["profil"].drop(columns="kategori").to_string())

    # Arayüzde kullanmak için küçük model paketi
    paket = {kat: {"kmeans": r["kmeans"], "on_isleme": r["on_isleme"], "ad_haritasi": r["ad_haritasi"]}
             for kat, r in sonuclar.items()}
    joblib.dump(paket, MODEL_DOSYA, compress=3)
    print(f"\nKaydedildi: {MODEL_DOSYA.name}")
