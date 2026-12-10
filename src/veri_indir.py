"""Zaman serisi verilerini indirir ve data/raw klasörüne kaydeder.

Çalıştırma (proje kökünden):
    python src/veri_indir.py
"""

from datetime import date
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

# Proje kökü ve ham veri klasörü
KOK = Path(__file__).resolve().parent.parent
HAM_KLASOR = KOK / "data" / "raw"

# FRED: HICP Household Appliances for Turkey (beyaz eşya fiyat endeksi, aylık)
FRED_SERI = "CP0530TRM086NEST"
FRED_URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={FRED_SERI}"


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
    """EVDS'den dolar/TL kuru ve mevduat faizini indirir.

    TODO: API anahtarı .env dosyasına yazıldıktan ve seri kodları EVDS'de
    doğrulandıktan sonra doldurulacak.
    """
    pass


if __name__ == "__main__":
    fred_indir()
