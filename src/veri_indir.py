"""Zaman serisi verilerini indirir ve data/raw klasörüne kaydeder.

Çalıştırma (proje kökünden):
    python src/veri_indir.py
"""

from datetime import date
from io import StringIO
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

# Proje kökü ve ham veri klasörü
KOK = Path(__file__).resolve().parent.parent
HAM_KLASOR = KOK / "data" / "raw"

# FRED: HICP Household Appliances for Turkey (beyaz eşya fiyat endeksi, aylık)
FRED_SERI = "CP0530TRM086NEST"
FRED_URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={FRED_SERI}"

# EVDS (TCMB) seri kodları – EVDS 3 üzerinde arayarak doğrulandı (10.12.2026)
EVDS_SERILER = {
    "TP.DK.USD.A.YTL": "usd_try",  # ABD doları döviz alış kuru (günlük → aylık ortalama)
    "TP.TRY.MT01": "mevduat_1ay",  # TL mevduat faizi, 1 aya kadar vadeli, yeni açılan (%)
    "TP.TRY.MT02": "mevduat_3ay",  # TL mevduat faizi, 3 aya kadar vadeli (%)
    "TP.TRY.MT03": "mevduat_6ay",  # TL mevduat faizi, 6 aya kadar vadeli (%)
}
EVDS_URL = "https://evds3.tcmb.gov.tr?seriler="

# TÜİK TÜFE alt endeksleri (2025=100, COICOP-2018) – EVDS üzerinden, bie_tukfiy2025 grubu
TUFE_SERILER = {
    "TP.TUKFIY2025.GENEL": "tufe_genel",  # Genel TÜFE
    "TP.TUKFIY2025.0531": "buyuk_ev_aletleri",  # Büyük ev aletleri (toplam)
    "TP.TUKFIY2025.05311": "buyuk_mutfak",  # Elektrikli büyük mutfak eşyaları → buzdolabı, bulaşık
    "TP.TUKFIY2025.05312": "camasir_kurutma",  # Çamaşır ve kurutma makineleri
    "TP.TUKFIY2025.08140": "ses_goruntu",  # Ses ve görüntü ekipmanları → televizyon
}


def fred_indir():
    """FRED'den beyaz eşya endeksini indirir, data/raw/fred_cp0530.csv olarak kaydeder."""
    cevap = requests.get(FRED_URL, timeout=30)
    cevap.raise_for_status()  # indirme başarısızsa hata verir

    df = pd.read_csv(StringIO(cevap.text))
    # İlk sütun tarih, ikinci sütun endeks değeri
    df.columns = ["tarih", "endeks"]
    df["tarih"] = pd.to_datetime(df["tarih"])
    # FRED eksik değerleri "." olarak verebilir; bunları boş (NaN) yapıyoruz
    df["endeks"] = pd.to_numeric(df["endeks"], errors="coerce")

    # Her satıra kaynak ve toplama tarihi (proje kuralı)
    df["kaynak_url"] = FRED_URL
    df["toplama_tarihi"] = date.today().isoformat()

    HAM_KLASOR.mkdir(parents=True, exist_ok=True)
    dosya = HAM_KLASOR / "fred_cp0530.csv"
    df.to_csv(dosya, index=False)

    print(f"Kaydedildi: {dosya}")
    print(f"Satır sayısı: {len(df)}, eksik değer: {df['endeks'].isna().sum()}")
    print(f"Tarih aralığı: {df['tarih'].min():%Y-%m} – {df['tarih'].max():%Y-%m}")
    print(df.tail(5).to_string(index=False))
    return df


def evds_indir():
    """EVDS'den dolar/TL kuru ve TL mevduat faizlerini aylık ortalama olarak indirir.

    API anahtarı .env dosyasındaki EVDS_API_KEY'den okunur.
    Sonuç: data/raw/evds_kur_faiz.csv
    """
    load_dotenv(KOK / ".env")
    from evdspy import get_series  # anahtar yüklendikten sonra içe aktarıyoruz

    df = get_series(
        tuple(EVDS_SERILER),
        start_date="1996-01-01",
        frequency="monthly",
        aggregation="avg",  # günlük/haftalık veriyi ayın ortalamasına çevirir
    )
    df = df.rename(columns={"Tarih": "tarih", **EVDS_SERILER})

    df["kaynak_url"] = EVDS_URL + ",".join(EVDS_SERILER)
    df["toplama_tarihi"] = date.today().isoformat()

    HAM_KLASOR.mkdir(parents=True, exist_ok=True)
    dosya = HAM_KLASOR / "evds_kur_faiz.csv"
    df.to_csv(dosya, index=False)

    print(f"Kaydedildi: {dosya}")
    print(f"Satır sayısı: {len(df)}")
    print(f"Tarih aralığı: {df['tarih'].min():%Y-%m} – {df['tarih'].max():%Y-%m}")
    print("Eksik değer sayısı:")
    print(df[list(EVDS_SERILER.values())].isna().sum().to_string())
    print(df.tail(5).drop(columns=["kaynak_url"]).to_string(index=False))
    return df


def tufe_indir():
    """TÜİK TÜFE alt endekslerini (kategori bazında) EVDS'den indirir.

    Sonuç: data/raw/tuik_tufe_alt.csv
    """
    load_dotenv(KOK / ".env")
    from evdspy import get_series

    df = get_series(tuple(TUFE_SERILER), start_date="2005-01-01", frequency="monthly")
    df = df.rename(columns={"Tarih": "tarih", **TUFE_SERILER})

    df["kaynak_url"] = EVDS_URL + ",".join(TUFE_SERILER)
    df["toplama_tarihi"] = date.today().isoformat()

    dosya = HAM_KLASOR / "tuik_tufe_alt.csv"
    df.to_csv(dosya, index=False)

    print(f"Kaydedildi: {dosya}")
    print(f"Satır sayısı: {len(df)}")
    print(f"Tarih aralığı: {df['tarih'].min():%Y-%m} – {df['tarih'].max():%Y-%m}")
    print("Eksik değer sayısı:")
    print(df[list(TUFE_SERILER.values())].isna().sum().to_string())
    print(df.tail(3).drop(columns=["kaynak_url"]).to_string(index=False))
    return df


if __name__ == "__main__":
    fred_indir()
    evds_indir()
    tufe_indir()
