"""Sütun rolü denemesinin üç tablosu (kullanıcının tanımı, 2026-12-11; sabit tohum). Geliştirme setine (eval/datasets)
girmez: eval/rol_deneme/veri/ altına yazılır.

    python -m eval.rol_deneme.tablolar
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

KLASOR = Path(__file__).resolve().parent / "veri"
TOHUM = 20261211


def ulasim(rng: np.random.Generator) -> pd.DataFrame:
    """Saatlik toplu taşıma özeti: (gün, saat, hat) başına bir satır. Hattın araç türü sabit."""
    hatlar = [f"Hat {h}" for h in ("A1", "A2", "B1", "B2", "C1", "C2", "M1", "M2", "T1", "T2")]
    arac = {h: (1, 1, 2, 2, 2, 3, 3, 3, 1, 2)[i] for i, h in enumerate(hatlar)}     # 1 otobüs, 2 metrobüs, 3 tramvay
    satirlar = []
    gunler = [date(2026, 3, 1) + timedelta(days=i) for i in range(20)]
    for _ in range(240):
        g, s, h = gunler[rng.integers(len(gunler))], int(rng.integers(0, 24)), hatlar[rng.integers(len(hatlar))]
        yogun = 1.0 + 1.5 * (s in (7, 8, 9, 17, 18, 19))
        sefer = int(max(1, round(rng.normal(4 * yogun, 1.5))))
        yolcu = int(max(5, round(sefer * rng.normal(85, 25))))
        hiz = round(float(rng.normal(28 - 6 * (yogun > 1), 3)), 1)
        satirlar.append({"trip_date": g.isoformat(), "trip_hour": s, "vehicle_type_id": arac[h], "route_name": h,
                         "number_of_trips": sefer, "number_of_riders": yolcu, "average_speed": hiz})
    df = pd.DataFrame(satirlar).sort_values(["trip_date", "trip_hour", "route_name"]).reset_index(drop=True)
    return df


def siparis(rng: np.random.Generator) -> pd.DataFrame:
    sehirler = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya"]
    musteriler = sorted(rng.choice(np.arange(20000, 99999), size=40, replace=False).tolist())
    satirlar = []
    for i in range(250):
        adet = int(rng.integers(1, 31))
        satirlar.append({
            "Sipariş No": 500001 + i * 3 + int(rng.integers(0, 3)),
            "Sipariş Tarihi": (date(2026, 1, 1) + timedelta(days=int(rng.integers(0, 120)))).isoformat(),
            "Müşteri Numarası": int(musteriler[rng.integers(len(musteriler))]),
            "Ürün Kodu": int(rng.integers(1001, 1051)),
            "Şehir": sehirler[rng.integers(len(sehirler))],
            "Ürün Sayısı": adet,
            "Tutar": round(adet * float(rng.uniform(40, 400)), 2),
        })
    return pd.DataFrame(satirlar)


def musteri(rng: np.random.Generator) -> pd.DataFrame:
    n = 180
    numaralar = rng.choice(np.arange(100000, 1000000), size=n, replace=False)
    segmentler = ["Bireysel", "KOBİ", "Kurumsal", "Kamu"]
    return pd.DataFrame({
        "Index": np.arange(1, n + 1),
        "customer_number": numaralar,
        "No_of_Reviews": rng.integers(0, 60, size=n),
        "rating": np.round(rng.uniform(1.0, 5.0, size=n), 1),
        "annual_revenue": np.round(rng.lognormal(12, 0.8, size=n), 2),
        "segment": [segmentler[i] for i in rng.integers(0, 4, size=n)],
    })


def kenar(rng: np.random.Generator) -> pd.DataFrame:
    """D) Yalnız rol testi (sürüm 2), komut yok. Ürün Kodu baştaki sıfırlı metin olarak yazılır ("001")."""
    n = 150
    saat = rng.integers(0, 24, size=n).astype(float)
    saat[rng.choice(n, size=round(n * 0.05), replace=False)] = np.nan
    return pd.DataFrame({
        "total_customer_id": rng.integers(1, 41, size=n),
        "hour_id": rng.integers(0, 24, size=n),
        "Count of Order ID": rng.integers(1, 21, size=n),
        "row_index": np.arange(n, dtype=float),
        "Kod": np.round(rng.uniform(10, 99, size=n), 2),
        "Ders Saati": rng.integers(2, 7, size=n),
        "flight_hours": rng.integers(0, 5001, size=n),
        "Saat": pd.array(saat, dtype="Int64"),
        "key": rng.integers(0, 12, size=n),
        "Ürün Kodu": [f"{i:03d}" for i in rng.integers(1, 61, size=n)],
        # son kural seti (2026-12-11): sonradan eklendi, öncekilerin değerleri değişmesin diye sonda
        "haftalik_saat": rng.integers(20, 61, size=n),
        "Ürün Adı": [f"{'ABCDEF'[i // 9]}{i % 9 + 1}" for i in rng.integers(0, 54, size=n)],
        "ad_id": rng.integers(1, 31, size=n),
    })


def main() -> int:
    rng = np.random.default_rng(TOHUM)
    KLASOR.mkdir(exist_ok=True)
    for ad, f in (("ulasim_deneme.csv", ulasim), ("siparis_deneme.csv", siparis), ("musteri_deneme.csv", musteri)):
        df = f(rng)
        df.to_csv(KLASOR / ad, index=False, encoding="utf-8")
        print(f"{ad}: {len(df)} satır, {len(df.columns)} sütun")
    df = kenar(np.random.default_rng(TOHUM + 4))          # ayrı tohum: A-C tabloları değişmez
    df.to_csv(KLASOR / "rol_kenar_durumlari.csv", index=False, encoding="utf-8")
    print(f"rol_kenar_durumlari.csv: {len(df)} satır, {len(df.columns)} sütun")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
