"""Eğitim verisi üreteci için yeni sentetik tablolar (karar 2026-12-09, eval/egitim/URETEC_TASARIM.md).

Alanlar taze, doğrulama ve tur 1 alanlarından uzak seçildi (şarj, kültür-sanat, hava kalitesi, hal fiyatları,
ayakkabı, müze, uyku, sosyal medya, öğrenci; araç kiralama da çıkarıldı). Sütun adı biçimleri bilerek karışık:

    otel_konaklama        Türkçe boşluklu, birimli ("Gecelik Fiyat (TL)")
    online_kurs_kayitlari ascii snake_case, saatli tarih
    spor_salonu_uyelik    İngilizce CamelCase, saatli tarih
    cagri_merkezi         Türkçe boşluklu, birimli, saatli tarih
    sigorta_hasar         İngilizce snake_case; YALNIZ doğrulamada (sentetik doğrulama)

Her tabloda boş değerler var; bazı gruplarda ölçünün hiç değeri yok.

Kullanım:  python eval/datasets/uret_egitim.py
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

TOHUM = 20261209
KLASOR = Path(__file__).resolve().parent / "egitim"
ILLER = ["İstanbul", "Ankara", "İzmir", "Antalya", "Bursa", "Trabzon", "Gaziantep", "Eskişehir"]


def _tarih(rng, n, bas="2024-01-01", gun=540, saatli=False):
    t0 = datetime.fromisoformat(bas)
    gunler = rng.integers(0, gun, n)
    saniye = rng.integers(8 * 3600, 23 * 3600, n) if saatli else np.zeros(n, dtype=int)
    return pd.to_datetime([t0 + pd.Timedelta(days=int(g), seconds=int(s)) for g, s in zip(gunler, saniye)])


def _bosalt(rng, seri: pd.Series, oran: float) -> pd.Series:
    s = seri.astype("object" if seri.dtype == object else "float64").copy()
    s[rng.random(len(s)) < oran] = np.nan
    return s


def otel(n=1400) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM)
    otel_adi = rng.choice(["Liman Otel", "Yayla Palas", "Deniz Yıldızı", "Kent Suites", "Çınar Butik"], n)
    oda = rng.choice(["Standart", "Deluxe", "Aile", "Suit"], n, p=[.45, .25, .2, .1])
    gece = rng.integers(1, 10, n)
    fiyat = np.round(rng.normal(2400, 600, n).clip(900) * pd.Series(oda).map(
        {"Standart": 1, "Deluxe": 1.4, "Aile": 1.6, "Suit": 2.3}).to_numpy(), -1)
    giris = _tarih(rng, n)
    df = pd.DataFrame({
        "Rezervasyon No": [f"R{100000 + i}" for i in range(n)],
        "Giriş Tarihi": giris,
        "Çıkış Tarihi": giris + pd.to_timedelta(gece, unit="D"),
        "Otel": otel_adi,
        "Şehir": rng.choice(["Antalya", "Trabzon", "İzmir", "Muğla", "Nevşehir"], n),
        "Oda Tipi": oda,
        "Rezervasyon Kanalı": rng.choice(["Web Sitesi", "Acente", "Telefon", "Mobil Uygulama"], n),
        "Kişi Sayısı": rng.integers(1, 6, n),
        "Gece Sayısı": gece,
        "Gecelik Fiyat (TL)": fiyat,
        "Toplam Tutar (TL)": fiyat * gece,
        "İptal": rng.choice(["Evet", "Hayır"], n, p=[.12, .88]),
    })
    df["Gecelik Fiyat (TL)"] = _bosalt(rng, df["Gecelik Fiyat (TL)"], .03)
    return df


def kurs(n=1600) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 1)
    kurslar = {"Yazılım": ["Python ile Veri Analizi", "Web Geliştirme Temelleri", "Python ile Otomasyon",
                           "Mobil Uygulama Geliştirme"],
               "Tasarım": ["Grafik Tasarım Temelleri", "Arayüz Tasarımı", "Fotoğrafçılık"],
               "Dil": ["İngilizce Konuşma", "Almanca Başlangıç", "İş İngilizcesi"],
               "Kişisel Gelişim": ["Zaman Yönetimi", "Etkili İletişim", "Proje Yönetimi"]}
    kategori = rng.choice(list(kurslar), n, p=[.4, .2, .25, .15])
    kurs_adi = [rng.choice(kurslar[k]) for k in kategori]
    ucret = pd.Series(kategori).map({"Yazılım": 1200, "Tasarım": 900, "Dil": 750, "Kişisel Gelişim": 450}).to_numpy()
    ilerleme = rng.integers(0, 101, n)
    df = pd.DataFrame({
        "kayit_id": [f"K-{i:05d}" for i in range(1, n + 1)],
        "kayit_tarihi": _tarih(rng, n, "2024-03-01", 400, saatli=True),
        "kurs_adi": kurs_adi,
        "kategori": kategori,
        "egitmen": rng.choice(["Ayşe Demir", "Mehmet Kaya", "Zeynep Arslan", "Can Öztürk", "Elif Şahin"], n),
        "seviye": rng.choice(["Başlangıç", "Orta", "İleri"], n, p=[.5, .35, .15]),
        "cihaz": rng.choice(["Bilgisayar", "Telefon", "Tablet"], n, p=[.55, .35, .1]),
        "sehir": rng.choice(ILLER, n),
        "ucret_tl": (ucret * rng.choice([1, .8, .5], n, p=[.7, .2, .1])).round(),
        "ilerleme_yuzde": ilerleme,
        "puan": np.round(rng.normal(4.1, .6, n).clip(1, 5), 1),
        "tamamlandi": np.where(ilerleme == 100, "Evet", "Hayır"),
    })
    df["puan"] = _bosalt(rng, df["puan"], .25)          # puanı herkes vermez
    return df


def spor(n=1100) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 2)
    tip = rng.choice(["Monthly", "Quarterly", "Annual", "Student"], n, p=[.4, .2, .25, .15])
    df = pd.DataFrame({
        "MemberID": [f"M{2000 + i}" for i in range(n)],
        "JoinDate": _tarih(rng, n, "2023-06-01", 600),
        "MembershipType": tip,
        "Branch": rng.choice(["Kadıköy", "Beşiktaş", "Ataşehir", "Bakırköy"], n),
        "Gender": rng.choice(["Female", "Male"], n),
        "Age": rng.integers(17, 66, n),
        "MonthlyFee": pd.Series(tip).map({"Monthly": 1500, "Quarterly": 1300, "Annual": 1100,
                                          "Student": 900}).to_numpy(),
        "WeeklyVisits": rng.integers(0, 7, n),
        "LastCheckIn": _tarih(rng, n, "2025-01-01", 120, saatli=True),
        "PersonalTrainer": rng.choice(["Yes", "No"], n, p=[.2, .8]),
    })
    df["LastCheckIn"] = df["LastCheckIn"].where(df["WeeklyVisits"] > 0)       # hiç gelmeyende boş
    return df


def cagri(n=2200) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 3)
    cozuldu = rng.choice(["Evet", "Hayır"], n, p=[.78, .22])
    df = pd.DataFrame({
        "Çağrı No": np.arange(500001, 500001 + n),
        "Çağrı Zamanı": _tarih(rng, n, "2024-09-01", 240, saatli=True),
        "Konu": rng.choice(["Fatura", "Arıza", "İptal Talebi", "Bilgi Alma", "Şikayet"], n),
        "Kanal": rng.choice(["Telefon", "Canlı Destek", "E-posta"], n, p=[.6, .3, .1]),
        "Temsilci": rng.choice(["Temsilci 01", "Temsilci 02", "Temsilci 03", "Temsilci 04", "Temsilci 05",
                                "Temsilci 06"], n),
        "Şehir": rng.choice(ILLER, n),
        "Bekleme Süresi (sn)": rng.gamma(2, 45, n).round(),
        "Görüşme Süresi (dk)": rng.gamma(2.5, 2.4, n).round(1),
        "Memnuniyet Puanı": rng.integers(1, 6, n).astype(float),
        "Çözüldü": cozuldu,
    })
    df["Memnuniyet Puanı"] = _bosalt(rng, df["Memnuniyet Puanı"], .35)
    df.loc[df["Kanal"] == "E-posta", "Bekleme Süresi (sn)"] = np.nan   # e-postada bekleme yok: grubun hiç değeri yok
    return df


def sigorta(n=900) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 4)
    hasar = _tarih(rng, n, "2023-01-01", 700)
    talep = np.round(rng.lognormal(10, .8, n), -2)
    durum = rng.choice(["Paid", "Rejected", "Pending"], n, p=[.65, .15, .2])
    df = pd.DataFrame({
        "claim_no": [f"C{30000 + i}" for i in range(n)],
        "incident_date": hasar,
        "report_date": hasar + pd.to_timedelta(rng.integers(0, 30, n), unit="D"),
        "policy_type": rng.choice(["Home", "Business", "Health"], n, p=[.5, .2, .3]),
        "claim_type": rng.choice(["Water Damage", "Fire", "Theft", "Medical", "Glass Breakage"], n),
        "province": rng.choice(ILLER, n),
        "status": durum,
        "claimed_amount_tl": talep,
        "paid_amount_tl": np.where(durum == "Paid", np.round(talep * rng.uniform(.6, 1, n), -2), np.nan),
        "adjuster_days": rng.integers(1, 45, n),
    })
    return df


URETICILER = {"otel_konaklama.csv": otel, "online_kurs_kayitlari.csv": kurs, "spor_salonu_uyelik.csv": spor,
              "cagri_merkezi.csv": cagri, "sigorta_hasar.csv": sigorta}


def main() -> None:
    KLASOR.mkdir(exist_ok=True)
    for ad, f in URETICILER.items():
        df = f()
        df.to_csv(KLASOR / ad, index=False, encoding="utf-8")
        print(f"{ad}: {len(df)} satır, {len(df.columns)} sütun")


if __name__ == "__main__":
    main()
