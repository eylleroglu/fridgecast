"""Sunum için özet grafikler (reports/figures/sunum_*.png).

Önce temizle.py, fiyat_modeli.py ve zaman_modeli.py çalışmış olmalı.
Çalıştırma (proje kökünden):
    python src/sunum_grafikleri.py
"""

from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
RAPOR = KOK / "reports"
SEKIL = RAPOR / "figures"
HAM = KOK / "data" / "raw"

# Renkler (sabit sırayla): vurgulanan seri mavi, ikinci seri turuncu, diğerleri gri
MAVI, TURUNCU, GRI, METIN = "#257de0", "#f47230", "#b5b5b5", "#191919"
KATEGORI_AD = {"buzdolabi": "Buzdolabı", "camasir_makinesi": "Çamaşır mak.",
               "bulasik_makinesi": "Bulaşık mak.", "televizyon": "Televizyon"}

plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#999999", "axes.titlesize": 12, "font.size": 10})


def kaydet(fig, ad):
    fig.tight_layout()
    fig.savefig(SEKIL / ad, dpi=150)
    plt.close(fig)
    print("  ", ad)


def model_karsilastirma():
    """Fiyat modeli: her modelin test MAPE'si (iki yaklaşımdan CV'de iyi olanı)."""
    s = pd.read_csv(RAPOR / "fiyat_modeli_sonuclar.csv")
    en_iyi = s.sort_values("cv_log_mae").groupby("model").head(1).sort_values("mape_yuzde", ascending=False)
    secilen = s.sort_values("cv_log_mae").iloc[0]["model"]
    renk = [MAVI if m == secilen else GRI for m in en_iyi["model"]]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh(en_iyi["model_adi"], en_iyi["mape_yuzde"], color=renk, height=0.6)
    for y, (v, r2) in enumerate(zip(en_iyi["mape_yuzde"], en_iyi["r2"])):
        ax.text(v + 0.6, y, f"%{v:.1f}  (R² {r2:.2f})", va="center", color=METIN, fontsize=9)
    ax.set_xlabel("Test kümesinde ortalama yüzde hata (MAPE)\nMavi çubuk: CV hatasına göre seçilen model")
    ax.set_xlim(0, en_iyi["mape_yuzde"].max() * 1.3)
    ax.set_title("Fiyat modeli: modellerin test hatası (126 ürün)")
    kaydet(fig, "sunum_model_karsilastirma.png")


def veri_ozeti():
    """Toplanan veri: kategori ve marka başına ürün sayısı."""
    df = pd.read_csv(KOK / "data" / "processed" / "urunler_temiz.csv")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8))
    k = df["kategori"].map(KATEGORI_AD).value_counts().sort_values()
    a1.barh(k.index, k.values, color=MAVI, height=0.6)
    ozel = {"lg": "LG", "arcelik": "Arçelik"}
    m = df["marka"].map(lambda x: ozel.get(x, x.title())).value_counts().sort_values()
    a2.barh(m.index, m.values, color=MAVI, height=0.6)
    for ax, seri in [(a1, k), (a2, m)]:
        for y, v in enumerate(seri.values):
            ax.text(v + 2, y, str(v), va="center", color=METIN, fontsize=9)
        ax.set_xlim(0, seri.max() * 1.15)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
    a1.set_title("Kategoriye göre ürün sayısı")
    a2.set_title("Markaya göre ürün sayısı")
    fig.suptitle(f"Toplanan veri: {len(df)} ürün, resmi marka siteleri, 10.12.2026", fontsize=12)
    kaydet(fig, "sunum_veri_ozeti.png")


def fiyat_dagilimi():
    """Kategorilere göre liste fiyatı dağılımı (kutu grafiği, log ölçek)."""
    df = pd.read_csv(KOK / "data" / "processed" / "urunler_temiz.csv")
    sira = ["buzdolabi", "camasir_makinesi", "bulasik_makinesi", "televizyon"]
    veri = [df.loc[df["kategori"] == k, "liste_fiyati_tl"] / 1000 for k in sira]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.boxplot(veri, tick_labels=[KATEGORI_AD[k] for k in sira], widths=0.5, patch_artist=True,
               boxprops={"facecolor": "#d6e6f9", "edgecolor": MAVI},
               medianprops={"color": MAVI, "linewidth": 2},
               flierprops={"marker": "o", "markersize": 4, "markerfacecolor": GRI, "markeredgecolor": GRI})
    ax.set_yscale("log")
    ax.set_yticks([10, 20, 50, 100, 200, 500, 1000], ["10", "20", "50", "100", "200", "500", "1.000"])
    ax.set_ylabel("Liste fiyatı (bin TL, log ölçek)")
    ax.set_title("Kategorilere göre fiyat dağılımı")
    kaydet(fig, "sunum_fiyat_dagilimi.png")


def fiyat_ve_faiz():
    """Karar kuralının mantığı: beyaz eşya yıllık fiyat artışı ile yıllık net mevduat getirisi."""
    tufe = pd.read_csv(HAM / "tuik_tufe_alt.csv", parse_dates=["tarih"]).set_index("tarih")
    kur = pd.read_csv(HAM / "evds_kur_faiz.csv", parse_dates=["tarih"]).set_index("tarih")
    artis = (tufe["buyuk_mutfak"].pct_change(12) * 100).loc["2018":]
    net_faiz = (kur["mevduat_3ay"] * (1 - 0.175)).loc["2018":].dropna()
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(artis.index, artis.values, color=MAVI, linewidth=2)
    ax.plot(net_faiz.index, net_faiz.values, color=TURUNCU, linewidth=2)
    ax.text(artis.index[-1], artis.iloc[-1] - 5, "  Buzdolabı/bulaşık\n  fiyat artışı", color=METIN,
            va="center", fontsize=9)
    ax.text(net_faiz.index[-1], net_faiz.iloc[-1] + 5, "  Net mevduat\n  getirisi", color=METIN,
            va="center", fontsize=9)
    ax.axhline(0, color="#999999", linewidth=0.5)
    ax.set_ylabel("Yıllık %")
    ax.set_title("Büyük mutfak aletleri yıllık fiyat artışı ve 3 aylık mevduatın net faizi")
    ax.text(0, -0.16, "Kaynak: TÜİK TÜFE alt endeksi (05311), TCMB EVDS. Net faiz bugünkü %17,5 stopajla hesaplandı.",
            transform=ax.transAxes, color="#666666", fontsize=8)
    ax.set_xlim(artis.index[0], artis.index[-1] + pd.DateOffset(months=15))
    kaydet(fig, "sunum_fiyat_ve_faiz.png")


OZELLIK_AD = {"marka": "Marka", "enerji_sinifi": "Enerji sınıfı", "renk": "Renk", "toplam_litre": "Hacim (L)",
              "tip": "Tip", "no_frost": "No Frost", "ankastre": "Ankastre", "yukseklik_cm": "Yükseklik",
              "inverter": "Inverter", "kapasite_kg": "Kapasite (kg)", "devir_rpm": "Devir", "buhar": "Buhar",
              "inverter_motor": "Inverter motor", "program_sayisi": "Program sayısı", "kurutmali": "Kurutmalı",
              "kisilik": "Kişilik", "montaj": "Montaj", "ucuncu_sepet": "3. sepet", "ses_db": "Ses (dB)",
              "ekran_inc": "Ekran (inç)", "cozunurluk": "Çözünürlük", "panel": "Panel",
              "yenileme_hz": "Yenileme (Hz)", "isletim_sistemi": "İşletim sistemi"}


def ozellik_onemi():
    """Kaydedilen fiyat modelinden (kategori başına rassal orman) her kategorinin en önemli 5 özelliği."""
    import joblib
    import sys
    sys.path.insert(0, str(KOK / "src"))
    from fiyat_modeli import sutunlar
    paket = joblib.load(KOK / "models" / "fiyat_modeli.joblib")
    sira = ["buzdolabi", "camasir_makinesi", "bulasik_makinesi", "televizyon"]
    fig, eksenler = plt.subplots(1, 4, figsize=(16, 3.8))
    for ax, kat in zip(eksenler, sira):
        boru, oz = paket["modeller"][kat], sutunlar(kat)
        onem = pd.Series(boru[-1].feature_importances_, index=boru[0].get_feature_names_out())

        def ana(isim):
            isim = isim.split("__", 1)[1].replace("missingindicator_", "").split(" ")[0].split("^")[0]
            return max((o for o in oz if isim.startswith(o)), key=len)

        ilk5 = onem.groupby(ana).sum().sort_values().tail(5)
        ax.barh([OZELLIK_AD[i] for i in ilk5.index], ilk5.values * 100, color=MAVI, height=0.6)
        for y, v in enumerate(ilk5.values * 100):
            ax.text(v + 1, y, f"%{v:.0f}", va="center", color=METIN, fontsize=9)
        ax.set_xlim(0, 100)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.set_title(KATEGORI_AD[kat])
    fig.suptitle("Fiyatı en çok belirleyen 5 özellik (rassal orman, önem payı)", fontsize=12)
    kaydet(fig, "sunum_ozellik_onemi.png")


if __name__ == "__main__":
    SEKIL.mkdir(parents=True, exist_ok=True)
    model_karsilastirma()
    veri_ozeti()
    fiyat_dagilimi()
    fiyat_ve_faiz()
    ozellik_onemi()
