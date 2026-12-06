"""Geliştirme sırasında görülmemiş iki sentetik veri seti üretir: ayakkabı mağazası ve kafe (Faz 2).

Amaç genellemeyi ölçmek: sistem bu tabloları yazılırken hiç görmedi. Bunlar üzerindeki İLK ölçüm "görülmemiş veri"
sonucu olarak kaydedilir; ardından hata analizine açılır ve geliştirme verisine dönüşür (o andan sonra görülmemiş
sayılmaz). Dönem sonu için ayrıca yeni bir görülmemiş veri seti hazırlanır.

Tuzaklar bilerek konmuştur:
    ayakkabı : 'Ayakkabı Numarası' (adında "numara" var ama kimlik değil, 36-45 arası beden), 'Mağaza' (ilçe adları)
    kafe     : küçük harfli, boşluklu, para birimi simgeli adlar ('fiyat (₺)'), saatli tarih, 'bahşiş' çoğu boş
    kütüphane: bitişik büyük harfli adlar (xlsx), iki tarih sütunu, 'SayfaSayisi' ("X sayısı" ama sütun)
    emlak    : 'Oda Sayısı' metin ("3+1"), 'Brüt m²' simgeli, cp1254 ';' CSV, 'Kat' eksi değerli
    kargo    : alt çizgili ASCII adlar, kimlik 'gonderi_no', saatli tarih, teslim süresi teslim edilmeyenlerde boş

Kullanım:  python eval/datasets/uret_yeni.py
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

TOHUM = 20261207
KLASOR = Path(__file__).resolve().parent


def ayakkabi(n: int = 600) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM)
    marka = rng.choice(["Nike", "Adidas", "Puma", "Skechers", "Kinetix", "Lescon"], n, p=[.25, .22, .15, .13, .15, .10])
    taban = {"Nike": 3200, "Adidas": 3000, "Puma": 2400, "Skechers": 2600, "Kinetix": 1300, "Lescon": 1500}
    tur = rng.choice(["Spor", "Günlük", "Bot", "Sandalet"], n, p=[.45, .3, .15, .1])
    tarih = [datetime(2024, 1, 1) + timedelta(days=int(d)) for d in rng.integers(0, 731, n)]
    return pd.DataFrame({
        "Satış Tarihi": [t.strftime("%d.%m.%Y") for t in tarih],
        "Mağaza": rng.choice(["Kadıköy", "Bakırköy", "Beşiktaş", "Ataşehir"], n),
        "Marka": marka,
        "Model Türü": tur,
        "Renk": rng.choice(["Siyah", "Beyaz", "Lacivert", "Gri", "Kırmızı"], n),
        "Ayakkabı Numarası": np.clip(np.round(rng.normal(41, 2.5, n)), 36, 45).astype(int),
        "Fiyat": np.round([taban[m] * rng.uniform(0.7, 1.5) for m in marka], -1),
        "Adet": rng.choice([1, 1, 1, 2, 2, 3], n),
        "İade": rng.choice(["Evet", "Hayır"], n, p=[.08, .92]),
    })


def kafe(n: int = 900) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 1)
    urunler = {"Türk Kahvesi": ("sıcak içecek", 60), "Latte": ("sıcak içecek", 95), "Çay": ("sıcak içecek", 25),
               "Limonata": ("soğuk içecek", 80), "Soğuk Kahve": ("soğuk içecek", 110),
               "Cheesecake": ("tatlı", 140), "Brownie": ("tatlı", 115), "Tost": ("yiyecek", 120),
               "Sandviç": ("yiyecek", 150)}
    ad = rng.choice(list(urunler), n)
    zaman = [datetime(2025, 3, 1, 8) + timedelta(days=int(d), minutes=int(m))
             for d, m in zip(rng.integers(0, 120, n), rng.integers(0, 14 * 60, n))]
    adet = rng.choice([1, 1, 1, 2, 2, 3, 4], n)
    fiyat = np.array([urunler[u][1] for u in ad])
    bahsis = np.where(rng.random(n) < 0.3, np.round(rng.uniform(5, 50, n)), np.nan)
    return pd.DataFrame({
        "sipariş zamanı": [z.strftime("%Y-%m-%d %H:%M") for z in zaman],
        "şube": rng.choice(["Moda", "Cihangir", "Nişantaşı"], n, p=[.4, .35, .25]),
        "ürün": ad,
        "kategori": [urunler[u][0] for u in ad],
        "adet": adet,
        "fiyat (₺)": fiyat,
        "tutar (₺)": fiyat * adet,
        "ödeme yöntemi": rng.choice(["Kart", "Nakit", "Yemek Kartı"], n, p=[.6, .25, .15]),
        "bahşiş": bahsis,
    })


def kutuphane(n: int = 800) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 2)
    turler = {"Roman": 320, "Tarih": 410, "Bilim": 380, "Çocuk": 120, "Şiir": 110, "Felsefe": 260}
    tur = rng.choice(list(turler), n, p=[.3, .15, .15, .2, .08, .12])
    odunc = [datetime(2025, 1, 1) + timedelta(days=int(d)) for d in rng.integers(0, 365, n)]
    gecikme = np.where(rng.random(n) < 0.7, 0, rng.integers(1, 30, n))
    sure = rng.integers(7, 22, n) + gecikme
    return pd.DataFrame({
        "OduncTarihi": [o.strftime("%Y-%m-%d") for o in odunc],
        "IadeTarihi": [(o + timedelta(days=int(s))).strftime("%Y-%m-%d") for o, s in zip(odunc, sure)],
        "KitapTuru": tur,
        "SayfaSayisi": [max(24, int(rng.normal(turler[t], 0.2 * turler[t]))) for t in tur],
        "UyeTipi": rng.choice(["Öğrenci", "Akademisyen", "Personel", "Misafir"], n, p=[.6, .2, .12, .08]),
        "Sube": rng.choice(["Merkez", "Kanuni", "Tıp Fakültesi"], n, p=[.5, .3, .2]),
        "GecikmeGun": gecikme,
        "GecikmeCezasi": gecikme * 2.5,
    })


def emlak(n: int = 500) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 3)
    ilce = rng.choice(["Ortahisar", "Akçaabat", "Yomra", "Araklı", "Of"], n, p=[.45, .2, .15, .1, .1])
    oda = rng.choice(["1+1", "2+1", "3+1", "4+1", "5+1"], n, p=[.15, .3, .35, .15, .05])
    m2 = np.array([int(rng.normal(45 + 30 * int(o[0]), 12)) for o in oda])
    bina_yasi = rng.integers(0, 40, n)
    carpan = {"Ortahisar": 32000, "Akçaabat": 26000, "Yomra": 24000, "Araklı": 18000, "Of": 17000}
    fiyat = np.round([m2[i] * carpan[ilce[i]] * (1 - bina_yasi[i] / 100) * rng.uniform(.85, 1.15) for i in range(n)], -3)
    ilan = [datetime(2025, 6, 1) + timedelta(days=int(d)) for d in rng.integers(0, 240, n)]
    return pd.DataFrame({
        "İlan Tarihi": [t.strftime("%d.%m.%Y") for t in ilan],
        "İlçe": ilce,
        "Oda Sayısı": oda,
        "Brüt m²": m2,
        "Bina Yaşı": bina_yasi,
        "Kat": rng.integers(-1, 12, n),
        "Isınma": rng.choice(["Doğalgaz (Kombi)", "Merkezi", "Soba", "Klima"], n, p=[.6, .2, .12, .08]),
        "Eşyalı": rng.choice(["Evet", "Hayır"], n, p=[.2, .8]),
        "Fiyat (TL)": fiyat.astype(int),
    })


def kargo(n: int = 1200) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 4)
    firma = rng.choice(["Hızlı Kargo", "Yurtiçi Dağıtım", "Anadolu Lojistik", "Kuzey Ekspres"], n)
    cikis = [datetime(2025, 1, 1, 9) + timedelta(hours=int(h)) for h in rng.integers(0, 24 * 300, n)]
    agirlik = np.round(rng.gamma(2, 2.5, n), 1)
    teslim = np.round(rng.gamma(3, 12, n) + (firma == "Kuzey Ekspres") * 10)
    durum = rng.choice(["Teslim Edildi", "Yolda", "İade", "Kayıp"], n, p=[.85, .08, .05, .02])
    return pd.DataFrame({
        "gonderi_no": [f"KG{100000 + i}" for i in range(n)],
        "cikis_zamani": [c.strftime("%Y-%m-%d %H:%M") for c in cikis],
        "firma": firma,
        "cikis_sehri": rng.choice(["İstanbul", "Ankara", "İzmir", "Bursa", "Trabzon"], n, p=[.4, .2, .2, .1, .1]),
        "varis_sehri": rng.choice(["İstanbul", "Ankara", "İzmir", "Antalya", "Trabzon", "Erzurum", "Van"], n),
        "agirlik_kg": agirlik,
        "teslim_suresi_saat": np.where(durum == "Teslim Edildi", teslim, np.nan),
        "ucret_tl": np.round(60 + agirlik * 18 + rng.uniform(0, 20, n), 2),
        "durum": durum,
    })


def main() -> None:
    ayakkabi().to_csv(KLASOR / "gorulmemis_ayakkabi.csv", index=False, sep=";", encoding="utf-8")
    kafe().to_csv(KLASOR / "gorulmemis_kafe.csv", index=False, encoding="utf-8")
    kutuphane().to_excel(KLASOR / "gorulmemis_kutuphane.xlsx", index=False)
    emlak().to_csv(KLASOR / "gorulmemis_emlak.csv", index=False, sep=";", encoding="cp1254")
    kargo().to_csv(KLASOR / "gorulmemis_kargo.csv", index=False, encoding="utf-8")
    print("gorulmemis_{ayakkabi,kafe,emlak,kargo}.csv, gorulmemis_kutuphane.xlsx yazıldı")


if __name__ == "__main__":
    main()
