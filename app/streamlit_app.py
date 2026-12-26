"""FridgeCast – Streamlit arayüzü.

Çalıştırma (proje kökünden):
    streamlit run app/streamlit_app.py
"""

import sys
from pathlib import Path

import streamlit as st

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "src"))
from karar import FIYAT_MODEL_DOSYA, en_uygun_zaman, tahmin_et  # noqa: E402
from segment import ANA_BOYUT, MODEL_DOSYA as SEGMENT_DOSYA, segment_bul  # noqa: E402

st.set_page_config(page_title="FridgeCast", page_icon="🧊", layout="wide")

KATEGORILER = {
    "Buzdolabı": "buzdolabi",
    "Çamaşır makinesi": "camasir_makinesi",
    "Bulaşık makinesi": "bulasik_makinesi",
    "Televizyon": "televizyon",
}
SIMGE = {"Buzdolabı": "🧊", "Çamaşır makinesi": "🧺", "Bulaşık makinesi": "🍽️", "Televizyon": "📺"}
MARKALAR = ["arcelik", "beko", "vestel", "bosch", "samsung", "lg", "grundig", "profilo", "siemens"]
TV_SATMAYAN = ["bosch", "profilo", "siemens"]  # veride TV'si yok → TV seçilince listede gösterilmez
AYLAR = [1, 3, 6]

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
# Paket listesinde ürünün ana boyutunun birimi
BIRIM = {"buzdolabi": " L", "camasir_makinesi": " kg", "bulasik_makinesi": " kişilik", "televizyon": " inç"}


def goster(kod):
    """Kısa kodu ekranda okunur hale getirir: 'arcelik' → 'Arçelik', 'a' → 'A'."""
    kod = str(kod)
    return GORUNEN_AD.get(kod, kod.upper() if len(kod) == 1 else kod[:1].upper() + kod[1:])


def tl(x):
    return f"{x:,.0f} TL".replace(",", ".")


def sayi(x):
    """9.0 → '9', 9.5 → '9,5' (ekranda gösterim için)."""
    return f"{x:g}".replace(".", ",")


def buton_sec(etiket, secenekler, varsayilan, anahtar, gosterim=goster):
    """Seçenekleri yan yana butonlar olarak gösterir; her zaman bir seçim kalır."""
    return st.segmented_control(etiket, secenekler, default=varsayilan, required=True,
                                format_func=gosterim, key=anahtar)


def varsayilana_don(kat):
    """Seçilen kategorinin bütün seçimlerini siler; sayfa varsayılan değerlerle yeniden çizilir."""
    for k in [k for k in st.session_state if str(k).startswith(kat + "_")]:
        del st.session_state[k]


# ---------------- Üst kısım: kategori ----------------
st.title("🧊 FridgeCast")
st.caption("Beyaz eşya fiyat tahmincisi: bugün mü alsam, beklesem mi?")

kategori_adi = st.segmented_control("Ne almak istiyorsunuz?", list(KATEGORILER), default="Buzdolabı",
                                    required=True, format_func=lambda k: f"{SIMGE[k]} {k}", key="kategori")
kat = KATEGORILER[kategori_adi]
urun = {"kategori": kat}

sol, sag = st.columns([1, 1.3], gap="large")

# ---------------- Sol: ürün özellikleri ----------------
with sol:
    with st.container(border=True):
        st.markdown("#### Ürün özellikleri")
        markalar = [m for m in MARKALAR if not (kat == "televizyon" and m in TV_SATMAYAN)]
        urun["marka"] = st.pills("Marka", markalar, default="arcelik", required=True,
                                 format_func=goster, key=f"{kat}_marka")

        if kat == "buzdolabi":
            urun["toplam_litre"] = st.slider("Toplam hacim (litre)", 80, 900, 450, 10, key=f"{kat}_litre")
            urun["tip"] = buton_sec("Tip", ["alt_dondurucu", "ust_dondurucu", "gardirop", "tek_kapi"],
                                    "alt_dondurucu", f"{kat}_tip")
            urun["yukseklik_cm"] = st.slider("Yükseklik (cm)", 80, 210, 185, key=f"{kat}_yukseklik")
            t1, t2, t3 = st.columns(3)
            urun["no_frost"] = int(t1.toggle("No Frost", True, key=f"{kat}_nofrost"))
            urun["ankastre"] = int(t2.toggle("Ankastre", key=f"{kat}_ankastre"))
            urun["inverter"] = int(t3.toggle("Inverter", key=f"{kat}_inverter"))
        elif kat == "camasir_makinesi":
            urun["kapasite_kg"] = buton_sec("Kapasite (kg)", [7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 16.0],
                                            9.0, f"{kat}_kapasite", sayi)
            urun["devir_rpm"] = buton_sec("Devir (dakikada)", [800, 1000, 1200, 1400, 1600], 1400,
                                          f"{kat}_devir", str)
            urun["program_sayisi"] = st.slider("Program sayısı", 5, 30, 15, key=f"{kat}_program")
            t1, t2, t3 = st.columns(3)
            urun["buhar"] = int(t1.toggle("Buhar", key=f"{kat}_buhar"))
            urun["inverter_motor"] = int(t2.toggle("Inverter motor", True, key=f"{kat}_inverter"))
            urun["kurutmali"] = int(t3.toggle("Kurutmalı", key=f"{kat}_kurutmali"))
        elif kat == "bulasik_makinesi":
            urun["kisilik"] = buton_sec("Kişilik", [12, 13, 14, 15, 16], 13, f"{kat}_kisilik", str)
            urun["montaj"] = buton_sec("Montaj", ["solo", "ankastre", "yari_ankastre"], "solo", f"{kat}_montaj")
            urun["program_sayisi"] = st.slider("Program sayısı", 3, 12, 5, key=f"{kat}_program")
            urun["ses_db"] = st.slider("Ses (dB) – düşük olan daha sessiz", 35, 55, 44, key=f"{kat}_ses")
            urun["ucuncu_sepet"] = int(st.toggle("Üçüncü sepet", key=f"{kat}_sepet"))
        else:
            urun["ekran_inc"] = buton_sec("Ekran (inç)", [24, 32, 40, 43, 50, 55, 65, 75, 85, 100], 55,
                                          f"{kat}_ekran", str)
            urun["cozunurluk"] = buton_sec("Çözünürlük", ["hd", "fhd", "4k", "8k"], "4k", f"{kat}_cozunurluk")
            urun["panel"] = buton_sec("Panel", ["led", "qled", "oled", "miniled", "nanocell", "qned"], "led",
                                      f"{kat}_panel")
            urun["yenileme_hz"] = buton_sec("Yenileme (Hz)", [50, 60, 100, 120, 144], 60, f"{kat}_hz", str)
            urun["isletim_sistemi"] = buton_sec("İşletim sistemi",
                                                ["android", "google_tv", "tizen", "webos", "vidaa", "diger"],
                                                "android", f"{kat}_os")

        urun["enerji_sinifi"] = buton_sec("Enerji sınıfı", ["a", "b", "c", "d", "e", "f", "g"], "c", f"{kat}_enerji")
        urun["renk"] = buton_sec("Renk", ["beyaz", "inox", "siyah", "gri", "diger"], "beyaz", f"{kat}_renk")

        model_var = FIYAT_MODEL_DOSYA.exists()
        with st.expander("Ürünün bugünkü fiyatını biliyorum" + ("" if model_var else " (zorunlu)"),
                         expanded=not model_var):
            gercek_fiyat = st.number_input("Bugünkü fiyat (TL)", min_value=0, value=0, step=500,
                                           key=f"{kat}_fiyat",
                                           help="Girerseniz tahmin yerine bu fiyat kullanılır.")
        if gercek_fiyat > 0:
            urun["fiyat_tl"] = gercek_fiyat

        st.button("↺ Varsayılanlara dön", on_click=varsayilana_don, args=(kat,), use_container_width=True)

# ---------------- Sağ: tahmin ve öneri ----------------
with sag:
    if not model_var and gercek_fiyat == 0:
        st.info("Fiyat modeli henüz eğitilmedi. Soldan ürünün bugünkü fiyatını girin.")
        st.stop()

    try:
        sonuclar = {ay: tahmin_et(urun, ay) for ay in AYLAR}
    except Exception as e:  # ör. bu kategori için model yok
        st.error(f"Tahmin yapılamadı: {e}")
        st.stop()

    s1 = sonuclar[1]
    boyut = urun[ANA_BOYUT[kat][0]]
    urun_adi = f"{kategori_adi} · {goster(urun['marka'])} · {sayi(boyut)}{BIRIM[kat]}"

    with st.container(border=True):
        st.markdown(f"#### {SIMGE[kategori_adi]} {urun_adi}")
        # 2 x 2 düzen: dar ekranlarda fiyatlar kesilmesin
        ust, alt = st.columns(2), st.columns(2)
        ust[0].metric("Bugün", tl(s1["bugunku_fiyat"]), help=s1["fiyat_kaynagi"])
        for kolon, ay in zip([ust[1], alt[0], alt[1]], AYLAR):
            s = sonuclar[ay]
            kolon.metric(f"{ay} ay sonra", tl(s["gelecek_fiyat"]), f"%{s['beklenen_degisim'] * 100:+.1f}",
                         delta_color="inverse")
        # Ürün grubu (K-Means segmenti): fiyat + ana boyuta göre
        if SEGMENT_DOSYA.exists():
            grup = segment_bul(kat, s1["bugunku_fiyat"], boyut)
            st.caption(f"Ürün grubu: **{grup}** · {kategori_adi.lower()} ürünleri fiyat ve boyuta göre "
                       "K-Means ile 3 gruba ayrıldı.")

    # Tek öneri: bugün ve 1/3/6 ay içinde tahmini fiyatın en düşük olduğu an
    st.markdown("#### Öneri")
    karar = en_uygun_zaman(sonuclar)
    en_pahali = max(AYLAR, key=lambda a: sonuclar[a]["gelecek_fiyat"])
    if karar["ay"] == 0:
        fazla = sonuclar[en_pahali]["gelecek_fiyat"] - s1["bugunku_fiyat"]
        st.success(f"### 🛒 Şimdi al\nÖnümüzdeki 6 ayda fiyatın düşmesi beklenmiyor. "
                   f"Beklerseniz {en_pahali} ay sonra yaklaşık **{tl(fazla)} daha fazla** ödersiniz.")
    else:
        st.info(f"### ⏳ {karar['ay']} ay bekle\nFiyatın {karar['ay']} ay sonra en düşük seviyede olması bekleniyor: "
                f"**{tl(karar['fiyat'])}**, bugünden **{tl(-karar['fark_tl'])} ucuz**.")

    st.markdown("**Beklerseniz ne olur?**")
    kartlar = st.columns(3)
    for kart, ay in zip(kartlar, AYLAR):
        s = sonuclar[ay]
        fark = s["gelecek_fiyat"] - s1["bugunku_fiyat"]
        with kart.container(border=True):
            st.markdown(f"**{ay} ay sonra**")
            if fark > 0:
                st.markdown(f":red[**+{tl(fark)}** daha pahalı]")
            else:
                st.markdown(f":green[**{tl(-fark)}** daha ucuz]")
            st.caption(f"Beklenen fiyat artışı: %{s['beklenen_degisim'] * 100:+.1f}")
    with st.expander("Bu öneri nasıl veriliyor?"):
        st.markdown("Zaman modeli, ürünün kategorisindeki resmi fiyat endeksine bakarak fiyatın 1, 3 ve 6 ayda "
                    "yüzde kaç değişeceğini tahmin eder. Bugün ve bu üç tarih içinde tahmini fiyatı **en düşük** olan "
                    "an önerilir: fiyat hep artıyorsa **Şimdi al**, bir tarihte düşüyorsa o tarihe kadar **bekle**.")

# ---------------- Paket ----------------
st.divider()
st.markdown("### 🛍️ Paket")
if "paket" not in st.session_state:
    st.session_state.paket = []

b1, b2, _ = st.columns([1.3, 1, 2.5])
if b1.button("➕ Bu ürünü pakete ekle", type="primary", use_container_width=True):
    # Tahminler eklerken bir kez saklanır; her yenilemede yeniden hesaplanmaz
    st.session_state.paket.append({"ad": urun_adi, "tahmin": sonuclar})
    st.toast(f"Pakete eklendi: {urun_adi}")
if b2.button("🗑️ Paketi temizle", use_container_width=True, disabled=not st.session_state.paket):
    st.session_state.paket = []
    st.rerun()

if st.session_state.paket:
    toplam = {"bugun": 0, 1: 0, 3: 0, 6: 0}
    baslik = st.columns([3, 2, 2, 2, 2, 1])
    for kolon, ad in zip(baslik, ["Ürün", "Bugün", "1 ay sonra", "3 ay sonra", "6 ay sonra"]):
        kolon.markdown(f"**{ad}**")
    for i, p in enumerate(st.session_state.paket):
        tahminler = p["tahmin"]
        satir = st.columns([3, 2, 2, 2, 2, 1])
        satir[0].write(p["ad"])
        satir[1].write(tl(tahminler[1]["bugunku_fiyat"]))
        toplam["bugun"] += tahminler[1]["bugunku_fiyat"]
        for kolon, ay in zip(satir[2:5], AYLAR):
            kolon.write(tl(tahminler[ay]["gelecek_fiyat"]))
            toplam[ay] += tahminler[ay]["gelecek_fiyat"]
        if satir[5].button("✖", key=f"sil_{i}", help="Paketten çıkar"):
            st.session_state.paket.pop(i)
            st.rerun()

    with st.container(border=True):
        t = st.columns(4)
        t[0].metric("Paket bugün", tl(toplam["bugun"]))
        for kolon, ay in zip(t[1:], AYLAR):
            kolon.metric(f"{ay} ay sonra", tl(toplam[ay]), f"%{(toplam[ay] / toplam['bugun'] - 1) * 100:+.1f}",
                         delta_color="inverse")
else:
    st.caption("Paket boş. Ürünü seçip **Bu ürünü pakete ekle** butonuna basın.")

# ---------------- Not ----------------
st.divider()
st.caption(
    "Kaynaklar: ürün fiyatları markaların resmi sitelerinden; fiyat endeksleri TÜİK (EVDS üzerinden, 2025=100); "
    "dolar kuru TCMB EVDS. Sınırlamalar: tahminler geçmiş eğilime dayanır, kampanya ve kur şokları "
    "öngörülemez. Bu bir ders projesidir, yatırım tavsiyesi değildir."
)
