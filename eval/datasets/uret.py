"""Sentetik değerlendirme veri setlerini üretir: hastane, okul, insan kaynakları.

Kişi düzeyindeki hastane, öğrenci ve personel verisi KVKK nedeniyle açık değildir; bu alanlar için
gerçekçi ama tamamen üretilmiş veri kullanılır. Tohum sabittir: betik her çalıştırıldığında aynı
veriyi üretir (tests/test_sentetik.py bunu dosyalarla karşılaştırarak denetler).

Sütun adı biçimleri bilerek farklıdır (sütun eşleştirmenin sınavı):
    hastane : Türkçe karakterli, boşluklu, birimli      Yatış Süresi (gün), Tedavi Maliyeti (TL), SGK
    okul    : ASCII, alt çizgili, kısaltmalı             ogr_no, vize_notu, devamsizlik_gun
    ik      : bitişik büyük harfli (PascalCase)          IseGirisTarihi, BrutMaas, PerformansPuani

Dosya biçimleri de farklıdır (yükleyicinin sınavı):
    hastane.csv : Türkçe Excel çıktısı: ';' ayraç, ',' ondalık, cp1254 kodlama, gg.aa.yyyy tarih
    okul.csv    : UTF-8, ',' ayraç, '.' ondalık
    ik.xlsx     : Excel, tarih hücreleri

Kullanım:  python eval/datasets/uret.py [hedef_klasör]
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

TOHUM = 2026
KLASOR = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# Hastane: 2024 yılı yatışları
# ---------------------------------------------------------------------------
_KLINIKLER = {  # klinik: (ağırlık, ortalama yatış günü, günlük maliyet TL, yaş aralığı)
    "Dahiliye": (18, 5, 2400, (25, 90)),
    "Genel Cerrahi": (14, 4, 4200, (18, 85)),
    "Kardiyoloji": (12, 4, 5200, (40, 90)),
    "Ortopedi": (10, 5, 3800, (15, 85)),
    "Kadın Hastalıkları ve Doğum": (12, 2, 3100, (18, 45)),
    "Çocuk Sağlığı ve Hastalıkları": (14, 3, 2600, (0, 17)),
    "Nöroloji": (8, 6, 3400, (30, 90)),
    "Göğüs Hastalıkları": (12, 6, 2900, (30, 90)),
}
_ILCELER = {"Ortahisar": 40, "Akçaabat": 14, "Yomra": 8, "Araklı": 7, "Of": 8, "Vakfıkebir": 5,
            "Sürmene": 5, "Maçka": 4, "Beşikdüzü": 4, "Arsin": 5}
_TABURCU = {"İyileşme": 82, "Sevk": 7, "Kendi İsteğiyle": 6, "Exitus": 5}


def _sec(rng: np.random.Generator, agirliklar: dict, n: int) -> np.ndarray:
    anahtarlar = list(agirliklar)
    a = np.array([agirliklar[k] if not isinstance(agirliklar[k], tuple) else agirliklar[k][0]
                  for k in anahtarlar], dtype=float)
    return np.array(anahtarlar, dtype=object)[rng.choice(len(anahtarlar), size=n, p=a / a.sum())]


def hastane(n: int = 2000) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM)
    klinik = _sec(rng, _KLINIKLER, n)
    satirlar = []
    for k in klinik:
        _, ort_gun, gunluk, (yas_alt, yas_ust) = _KLINIKLER[k]
        yas = int(rng.integers(yas_alt, yas_ust + 1))
        cinsiyet = "Kadın" if k == "Kadın Hastalıkları ve Doğum" else ("Kadın" if rng.random() < 0.52 else "Erkek")
        # Kış aylarında göğüs hastalıkları ve dahiliye yatışları artar.
        gun_no = int(rng.integers(0, 366))
        if k in ("Göğüs Hastalıkları", "Dahiliye") and rng.random() < 0.35:
            gun_no = int(rng.choice([*range(0, 60), *range(320, 366)]))
        yatis = date(2024, 1, 1) + timedelta(days=gun_no)
        sure = max(1, int(round(rng.gamma(2.0, ort_gun / 2.0) + (yas > 65) * rng.integers(0, 3))))
        sigorta = "SGK" if rng.random() < 0.86 else ("Özel Sigorta" if rng.random() < 0.7 else "Ücretli")
        maliyet = sure * gunluk * rng.uniform(0.8, 1.25) * (1.15 if sigorta != "SGK" else 1.0)
        taburcu_sekli = _sec(rng, _TABURCU, 1)[0]
        if taburcu_sekli == "Exitus" and yas < 50:
            taburcu_sekli = "İyileşme"
        taburcu = yatis + timedelta(days=sure)
        satirlar.append({
            "Yatış Tarihi": yatis,
            "Taburcu Tarihi": taburcu if taburcu <= date(2024, 12, 31) else None,   # yıl sonunda hâlâ yatan
            "Klinik": k,
            "Yaş": yas,
            "Cinsiyet": cinsiyet,
            "İlçe": _sec(rng, _ILCELER, 1)[0],
            "SGK": "Evet" if sigorta == "SGK" else "Hayır",
            "Sigorta Türü": sigorta,
            "Yatış Süresi (gün)": sure,
            "Tedavi Maliyeti (TL)": round(maliyet, 2),
            "Taburcu Şekli": taburcu_sekli if taburcu <= date(2024, 12, 31) else None,
        })
    df = pd.DataFrame(satirlar).sort_values("Yatış Tarihi", kind="stable").reset_index(drop=True)
    df.insert(0, "Protokol No", [f"2024{i + 1:05d}" for i in range(len(df))])   # geliş sırasına göre
    return df


# ---------------------------------------------------------------------------
# Okul: bir lisenin 2024-2025 not çizelgesi (öğrenci × ders × dönem)
# ---------------------------------------------------------------------------
_DERSLER = {  # ders: (zorluk: ortalamadan düşülen puan, haftalık saat)
    "Matematik": (12, 6), "Fizik": (10, 4), "Kimya": (9, 4), "Biyoloji": (5, 3),
    "Türk Dili ve Edebiyatı": (2, 5), "Tarih": (3, 2), "Coğrafya": (2, 2), "İngilizce": (6, 4),
}


def okul(ogrenci_sayisi: int = 160) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 1)
    satirlar = []
    for o in range(ogrenci_sayisi):
        sinif = 9 + o * 4 // ogrenci_sayisi
        sube = "ABCD"[o % 4]
        cinsiyet = "K" if rng.random() < 0.5 else "E"
        yetenek = rng.normal(68, 12)
        for donem, kayma in (("2024-2025 Güz", 0.0), ("2024-2025 Bahar", 2.0)):
            for ders, (zorluk, saat) in _DERSLER.items():
                temel = yetenek - zorluk + kayma + (3 if sube == "A" else 0)
                vize = float(np.clip(round(rng.normal(temel, 9)), 0, 100))
                final = float(np.clip(round(rng.normal(temel + 0.3 * (vize - temel), 10)), 0, 100))
                devamsizlik = int(min(rng.poisson(1.2 + max(0.0, 60 - yetenek) / 15), saat * 4))
                girmedi = devamsizlik >= saat * 3 and rng.random() < 0.5        # sınava girmeyen: boş
                satirlar.append({
                    "ogr_no": 1000 + o,
                    "sinif": sinif,
                    "sube": sube,
                    "cinsiyet": cinsiyet,
                    "donem": donem,
                    "ders": ders,
                    "haftalik_saat": saat,
                    "vize_notu": vize,
                    "final_notu": None if girmedi else final,
                    "devamsizlik_gun": devamsizlik,
                })
    df = pd.DataFrame(satirlar)
    df["final_notu"] = df["final_notu"].astype("Int64")
    df["vize_notu"] = df["vize_notu"].astype("Int64")
    return df


# ---------------------------------------------------------------------------
# İnsan kaynakları: bir şirketin personel listesi
# ---------------------------------------------------------------------------
_DEPARTMANLAR = {"Üretim": 30, "Satış": 18, "Lojistik": 12, "Muhasebe": 8, "Bilgi İşlem": 10,
                 "İnsan Kaynakları": 6, "Pazarlama": 8, "Ar-Ge": 8}
_UNVANLAR = [  # (unvan, oran, taban brüt maaş)
    ("Uzman Yardımcısı", 30, 38000), ("Uzman", 32, 52000), ("Kıdemli Uzman", 20, 70000),
    ("Müdür Yardımcısı", 10, 95000), ("Müdür", 8, 130000),
]
_SEHIRLER = {"İstanbul": 45, "Ankara": 15, "İzmir": 12, "Bursa": 10, "Trabzon": 8, "Kocaeli": 10}
_DEPARTMAN_CARPANI = {"Bilgi İşlem": 1.2, "Ar-Ge": 1.15, "Satış": 1.05, "Pazarlama": 1.05}


def ik(n: int = 450) -> pd.DataFrame:
    rng = np.random.default_rng(TOHUM + 2)
    satirlar = []
    unvan_oran = np.array([u[1] for u in _UNVANLAR], dtype=float)
    for i in range(n):
        departman = _sec(rng, _DEPARTMANLAR, 1)[0]
        u = int(rng.choice(len(_UNVANLAR), p=unvan_oran / unvan_oran.sum()))
        unvan, _, taban = _UNVANLAR[u]
        kidem = int(np.clip(rng.normal(2 + 3.5 * u, 2.5), 0, 30))
        giris = date(2025, 12, 31) - timedelta(days=int(kidem * 365 + rng.integers(0, 365)))
        dogum_yili = int(np.clip(giris.year - rng.integers(22, 30) - (u >= 3) * rng.integers(0, 8), 1962, 2003))
        maas = taban * _DEPARTMAN_CARPANI.get(departman, 1.0) * (1 + 0.025 * kidem) * rng.uniform(0.92, 1.08)
        calisilan_gun = (date(2025, 12, 31) - giris).days
        ayrildi = rng.random() < 0.12 and calisilan_gun > 180            # ayrılış tarihi geleceğe düşmesin
        ayrilis = giris + timedelta(days=int(rng.integers(120, max(121, calisilan_gun))))
        satirlar.append({
            "PersonelNo": f"P{i + 1:04d}",
            "Departman": departman,
            "Unvan": unvan,
            "Cinsiyet": "Kadın" if rng.random() < (0.55 if departman == "İnsan Kaynakları" else 0.38) else "Erkek",
            "DogumYili": dogum_yili,
            "IseGirisTarihi": datetime.combine(giris, datetime.min.time()),
            "Sehir": _sec(rng, _SEHIRLER, 1)[0],
            "CalismaSekli": "Tam Zamanlı" if rng.random() < 0.8 else ("Hibrit" if rng.random() < 0.75 else "Uzaktan"),
            "BrutMaas": round(maas / 100) * 100,
            "PerformansPuani": round(float(np.clip(rng.normal(3.4, 0.7), 1, 5)), 1),
            "KullanilanIzinGun": int(np.clip(rng.normal(12 + kidem * 0.4, 4), 0, 30)),
            "AyrilisTarihi": datetime.combine(ayrilis, datetime.min.time()) if ayrildi else None,
        })
    return pd.DataFrame(satirlar)


# ---------------------------------------------------------------------------
# Yazma
# ---------------------------------------------------------------------------
def _tr_sayi(h) -> str:
    if h is None or (isinstance(h, float) and np.isnan(h)):
        return ""
    if isinstance(h, float):
        return f"{h:.2f}".replace(".", ",")
    if isinstance(h, date):
        return h.strftime("%d.%m.%Y")
    return str(h)


def hastane_yaz(df: pd.DataFrame, yol: Path) -> None:
    metin = df.astype(object).map(_tr_sayi)
    with open(yol, "w", encoding="cp1254", newline="") as f:
        metin.to_csv(f, sep=";", index=False, lineterminator="\r\n")


def okul_yaz(df: pd.DataFrame, yol: Path) -> None:
    df.to_csv(yol, index=False, encoding="utf-8", lineterminator="\n")


def ik_yaz(df: pd.DataFrame, yol: Path) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Personel"
    ws.append(list(df.columns))
    for satir in df.itertuples(index=False):
        ws.append([None if pd.isna(h) else (h.item() if hasattr(h, "item") else h) for h in satir])
    for sutun in ("F", "L"):                                  # IseGirisTarihi, AyrilisTarihi
        for hucre in ws[sutun][1:]:
            hucre.number_format = "DD.MM.YYYY"
    sabit = datetime(2026, 1, 1)                              # dosya meta verisi her üretimde aynı olsun
    wb.properties.created = wb.properties.modified = sabit
    wb.save(yol)


URETICILER = {
    "sentetik_hastane.csv": (hastane, hastane_yaz),
    "sentetik_okul.csv": (okul, okul_yaz),
    "sentetik_ik.xlsx": (ik, ik_yaz),
}


def main(hedef: Path = KLASOR) -> None:
    for ad, (uret, yaz) in URETICILER.items():
        df = uret()
        yaz(df, hedef / ad)
        print(f"{ad}: {len(df)} satır, {len(df.columns)} sütun")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else KLASOR)
