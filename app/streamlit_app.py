"""FridgeCast – Streamlit arayüzü.

Çalıştırma (proje kökünden):
    streamlit run app/streamlit_app.py
"""

import sys
from pathlib import Path

import streamlit as st

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))
from karar import FIYAT_MODEL_DOSYA, tahmin_et  # noqa: E402
from segment import ANA_BOYUT, MODEL_DOSYA as SEGMENT_DOSYA, segment_bul  # noqa: E402

st.set_page_config(page_title="FridgeCast", page_icon="🧊", layout="wide")

KATEGORILER = {
    "Buzdolabı": "buzdolabi",
    "Çamaşır makinesi": "camasir_makinesi",
    "Bulaşık makinesi": "bulasik_makinesi",
    "Televizyon": "televizyon",
}
MARKALAR = ["arcelik", "beko", "vestel", "bosch", "samsung", "lg", "grundig", "profilo", "siemens"]
TV_SATMAYAN = ["bosch", "profilo", "siemens"]  # veride TV'si yok → TV seçilince listede gösterilmez


# Seçeneklerin ekranda görünen adları (veride kısa kod olarak tutuluyorlar)
GORUNEN_AD = {
    "arcelik": "Arçelik", "lg": "LG",
    "inox": "İnox", "diger": "Diğer",
    "ust_dondurucu": "Üstten dondurucu", "alt_dondurucu": "Alttan dondurucu", "gardirop": "Gardırop (çift kapı)",
    "tek_kapi": "Tek kapı", "yari_ankastre": "Yarı ankastre",
    "hd": "HD", "fhd": "Full HD", "4k": "4K", "8k": "8K",
    "led": "LED", "qled": "QLED", "oled": "OLED", "miniled": "Mini LED", "nanocell": "NanoCell", "qned": "QNED",
    "android": "Android TV", "google_tv": "Google TV", "webos": "webOS", "vidaa": "VIDAA",
}


def goster(kod):
    """Kısa kodu ekranda okunur hale getirir: 'arcelik' → 'Arçelik', 'a' → 'A'."""
    kod = str(kod)
    return GORUNEN_AD.get(kod, kod.upper() if len(kod) == 1 else kod[:1].upper() + kod[1:])


def tl(x):
    return f"{x:,.0f} TL".replace(",", ".")


# ---------------- Kenar çubuğu: ürün özellikleri ----------------
st.sidebar.header("Ürün")
kategori_adi = st.sidebar.selectbox("Kategori", list(KATEGORILER))
kat = KATEGORILER[kategori_adi]
urun = {"kategori": kat}
markalar = [m for m in MARKALAR if not (kat == "televizyon" and m in TV_SATMAYAN)]
urun["marka"] = st.sidebar.selectbox("Marka", markalar, format_func=goster)
urun["enerji_sinifi"] = st.sidebar.selectbox("Enerji sınıfı", ["a", "b", "c", "d", "e", "f", "g"], index=2, format_func=goster)
urun["renk"] = st.sidebar.selectbox("Renk", ["beyaz", "inox", "siyah", "gri", "diger"], format_func=goster)

if kat == "buzdolabi":
    urun["toplam_litre"] = st.sidebar.number_input("Toplam hacim (litre)", 50, 900, 450, 10)
    urun["tip"] = st.sidebar.selectbox("Tip", ["ust_dondurucu", "alt_dondurucu", "gardirop", "tek_kapi", "mini"], format_func=goster)
    urun["no_frost"] = int(st.sidebar.checkbox("No Frost", True))
    urun["ankastre"] = int(st.sidebar.checkbox("Ankastre"))
    urun["inverter"] = int(st.sidebar.checkbox("Inverter kompresör"))
    urun["yukseklik_cm"] = st.sidebar.number_input("Yükseklik (cm)", 50, 220, 185)
elif kat == "camasir_makinesi":
    urun["kapasite_kg"] = st.sidebar.number_input("Kapasite (kg)", 5.0, 15.0, 9.0, 0.5)
    urun["devir_rpm"] = st.sidebar.selectbox("Devir", [800, 1000, 1200, 1400, 1600], index=3)
    urun["program_sayisi"] = st.sidebar.number_input("Program sayısı", 5, 30, 15)
    urun["buhar"] = int(st.sidebar.checkbox("Buhar"))
    urun["inverter_motor"] = int(st.sidebar.checkbox("Inverter motor", True))
    urun["kurutmali"] = int(st.sidebar.checkbox("Kurutmalı"))
elif kat == "bulasik_makinesi":
    urun["kisilik"] = st.sidebar.number_input("Kişilik", 6, 16, 13)
    urun["program_sayisi"] = st.sidebar.number_input("Program sayısı", 3, 12, 5)
    urun["montaj"] = st.sidebar.selectbox("Montaj", ["solo", "ankastre", "yari_ankastre"], format_func=goster)
    urun["ucuncu_sepet"] = int(st.sidebar.checkbox("Üçüncü sepet"))
    urun["ses_db"] = st.sidebar.number_input("Ses (dB)", 35, 55, 44)
else:
    urun["ekran_inc"] = st.sidebar.selectbox("Ekran (inç)", [24, 32, 40, 43, 50, 55, 65, 75, 85], index=5)
    urun["cozunurluk"] = st.sidebar.selectbox("Çözünürlük", ["hd", "fhd", "4k", "8k"], index=2, format_func=goster)
    urun["panel"] = st.sidebar.selectbox("Panel", ["led", "qled", "oled", "miniled", "nanocell", "qned"], format_func=goster)
    urun["yenileme_hz"] = st.sidebar.selectbox("Yenileme (Hz)", [50, 60, 100, 120, 144], index=1)
    urun["isletim_sistemi"] = st.sidebar.selectbox("İşletim sistemi",
                                                   ["android", "google_tv", "tizen", "webos", "vidaa", "diger"],
                                                   format_func=goster)

model_var = FIYAT_MODEL_DOSYA.exists()
st.sidebar.divider()
gercek_fiyat = st.sidebar.number_input(
    "Ürünün bugünkü fiyatını biliyorsanız (TL)" + ("" if model_var else " – zorunlu, fiyat modeli henüz yok"),
    min_value=0, value=0, step=500)
if gercek_fiyat > 0:
    urun["fiyat_tl"] = gercek_fiyat

# ---------------- Ana sayfa ----------------
st.title("🧊 FridgeCast")
st.caption("Beyaz eşya fiyat tahmincisi: bugün mü alsam, beklesem mi?")

if not model_var and gercek_fiyat == 0:
    st.info("Fiyat modeli henüz eğitilmedi. Soldan ürünün bugünkü fiyatını girin.")
    st.stop()

try:
    sonuclar = {ay: tahmin_et(urun, ay) for ay in [1, 3, 6]}
except Exception as e:  # ör. bu kategori için model yok
    st.error(f"Tahmin yapılamadı: {e}")
    st.stop()

s1 = sonuclar[1]
st.subheader(f"{kategori_adi} – {goster(urun['marka'])}")
kolonlar = st.columns(4)
kolonlar[0].metric("Bugün", tl(s1["bugunku_fiyat"]), help=s1["fiyat_kaynagi"])
for kolon, ay in zip(kolonlar[1:], [1, 3, 6]):
    s = sonuclar[ay]
    kolon.metric(f"{ay} ay sonra", tl(s["gelecek_fiyat"]), f"%{s['beklenen_degisim'] * 100:+.1f}",
                 delta_color="inverse")

# Ürün grubu (K-Means segmenti): fiyat + ana boyuta göre
if SEGMENT_DOSYA.exists():
    grup = segment_bul(kat, s1["bugunku_fiyat"], urun[ANA_BOYUT[kat][0]])
    st.caption(f"Ürün grubu: **{grup}** — {kategori_adi.lower()} ürünleri fiyat ve boyuta göre "
               "K-Means ile 3 gruba ayrıldı; bu ürün bu gruba düşüyor.")

st.markdown("### Öneri")
for ay in [1, 3, 6]:
    s = sonuclar[ay]
    simge = "🛒" if s["oneri"] == "Şimdi al" else "⏳"
    st.markdown(f"**{ay} ay:** {simge} **{s['oneri']}** — {s['gerekce']}")
st.caption(f"Kullanılan mevduat faizi: {sonuclar[3]['kullanilan_faiz']}")

# ---------------- Paket ----------------
st.divider()
st.markdown("### Paket")
if "paket" not in st.session_state:
    st.session_state.paket = []
c1, c2 = st.columns([1, 1])
if c1.button("Bu ürünü pakete ekle"):
    st.session_state.paket.append({"ad": f"{kategori_adi} ({goster(urun['marka'])})", "urun": dict(urun)})
if c2.button("Paketi temizle"):
    st.session_state.paket = []

if st.session_state.paket:
    satirlar, bugun, uc_ay = [], 0, 0
    for p in st.session_state.paket:
        s = tahmin_et(p["urun"], 3)
        bugun += s["bugunku_fiyat"]
        uc_ay += s["gelecek_fiyat"]
        satirlar.append({"Ürün": p["ad"], "Bugün": tl(s["bugunku_fiyat"]), "3 ay sonra": tl(s["gelecek_fiyat"]),
                         "Öneri (3 ay)": s["oneri"]})
    st.table(satirlar)
    st.markdown(f"**Toplam:** bugün {tl(bugun)} → 3 ay sonra {tl(uc_ay)} ({(uc_ay / bugun - 1) * 100:+.1f}%)")
else:
    st.caption("Paket boş. Ürün seçip 'pakete ekle' deyin.")

# ---------------- Not ----------------
st.divider()
st.caption(
    "Kaynaklar: ürün fiyatları markaların resmi sitelerinden; fiyat endeksleri TÜİK (EVDS üzerinden, 2025=100); "
    "dolar kuru ve mevduat faizi TCMB EVDS. Sınırlamalar: tahminler geçmiş eğilime dayanır, kampanya ve kur şokları "
    "öngörülemez; mevduat getirisi son faizle ve basit faizle hesaplanır, stopaj %17,5 varsayılmıştır. "
    "Bu bir ders projesidir, yatırım tavsiyesi değildir."
)
