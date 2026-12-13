"""Otomatik veri profilleme (İG-2).

Her sütun için: tip, eksik değer oranı, benzersiz değer sayısı, temel istatistikler.
Metin olarak gelen tarihler ve evet/hayır değerleri burada dönüştürülür.

Profiler GÖRDÜĞÜNÜ yazar, YORUMLAMAZ: "Yıl sütunu zamandır" kararını nlu/roles.py verir.
Profiler bunun için yalnızca not düşer (ipuclari: "yil_olabilir", "ikili_olabilir", ...).

Akış (her sütun için):
    1. Tip tespiti: tarih -> sayısal -> mantıksal -> metin (ilk uyan kazanır)
    2. Gerekirse dönüştürme (metin tarih -> datetime, evet/hayır -> boolean)
    3. Temel sayımlar (eksik, benzersiz) ve tipe göre istatistikler
    4. İpuçları (rol tespiti için)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

import pandas as pd

from ortak.metin import tr_kucuk_harf

SAYISAL, TARIH, MANTIKSAL, METIN = "sayisal", "tarih", "mantiksal", "metin"

TARIH_ESIK = 0.95        # değerlerin en az %95'i aynı biçime uymalı
TARIH_BENZERLIK_ESIK = 0.5  # tek biçim yetmese de değerlerin yarısı bir tarih biçimine uyuyorsa: "tarih_olabilir"
ORNEK_BOYUTU = 1000      # biçim seçimi için denenen değer sayısı

# Sıra önemli: eşit başarıda öndeki seçilir. Gün.ay biçimleri ay.gün'den önce (Türkiye'de gün önce yazılır).
TARIH_BICIMLERI = [
    "%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
    "%d.%m.%Y", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M",
    "%d/%m/%Y", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
    "%d-%m-%Y",
    "%m.%d.%Y", "%m/%d/%Y", "%m/%d/%Y %H:%M",
    "%Y/%m/%d", "%Y.%m.%d",
    "%m.%Y", "%m/%Y", "%Y-%m",
    "%d %m %Y", "%m %Y",          # Türkçe ay adları sayıya çevrildikten sonra ("15 Mart 2024" -> "15 03 2024")
]
_AY_ADI_GOSTERIMI = {"%d %m %Y": "%d %B %Y (Türkçe ay adı)", "%m %Y": "%B %Y (Türkçe ay adı)"}

AYLAR = {
    "ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6,
    "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12,
    "oca": 1, "şub": 2, "mar": 3, "nis": 4, "may": 5, "haz": 6,
    "tem": 7, "ağu": 8, "eyl": 9, "eki": 10, "kas": 11, "ara": 12,
}
_AY_DESENI = re.compile(r"\b(" + "|".join(sorted(AYLAR, key=len, reverse=True)) + r")\b")

IKILI_CIFTLER = [  # (doğru, yanlış)
    ("evet", "hayır"), ("var", "yok"), ("doğru", "yanlış"), ("true", "false"),
    ("e", "h"), ("yes", "no"), ("açık", "kapalı"), ("aktif", "pasif"),
]

PERIYOT_SIRASI = ["gun", "hafta", "ay", "ceyrek", "yil"]  # nlu.schema.Periyot değerleri


@dataclass
class SutunProfili:
    ad: str
    tip: str                                  # "sayisal" | "tarih" | "mantiksal" | "metin"
    eksik_sayi: int
    eksik_oran: float                         # 0.0 – 1.0
    benzersiz_sayi: int
    benzersiz_oran: float                     # benzersiz / dolu değer sayısı
    istatistik: dict[str, Any] = field(default_factory=dict)
    ornek_degerler: list[Any] = field(default_factory=list)
    tarih_bicimi: str | None = None           # metinden çevrilen tarihlerde kullanılan biçim
    ipuclari: list[str] = field(default_factory=list)
    birim: str | None = None                  # sayısal sütunda değerlerden ayıklanan birim ("TL", "%", "km")


@dataclass
class VeriProfili:
    df: pd.DataFrame                          # dönüştürülmüş KOPYA; orijinal df değişmez
    sutunlar: dict[str, SutunProfili]
    satir_sayisi: int
    uyarilar: list[str] = field(default_factory=list)   # kullanıcıya gösterilecek notlar


@dataclass
class _TarihAnalizi:
    """Bir metin sütununun tarih biçimlerine ne kadar uyduğu."""
    bicim: str | None                         # tek başına eşiği geçen biçim (yoksa None)
    oranlar: dict[str, float]                 # gösterilecek ayırt edici biçimler -> uyan değer oranı
    benzerlik: float                          # herhangi bir biçime uyan değer oranı


# ---------------------------------------------------------------------------
# Dışarıya açık fonksiyon
# ---------------------------------------------------------------------------
def profille(df: pd.DataFrame) -> VeriProfili:
    yeni = df.copy()
    sutunlar: dict[str, SutunProfili] = {}
    uyarilar: list[str] = []
    for ad in df.columns:
        tip, seri, bicim, karisik = _tip_belirle(df[ad])
        yeni[ad] = seri
        profil = _sutun_profili(ad, seri, tip, bicim, donusmeden_once=df[ad])
        if tip == SAYISAL:
            profil.birim = df.attrs.get("birimler", {}).get(ad)   # data.loader yazar
        if karisik:
            profil.ipuclari = ["tarih_olabilir"] + [i for i in profil.ipuclari if i != "kod_olabilir"]
            profil.istatistik["tarih_bicimleri"] = karisik
            ozet = ", ".join(f"%{o * 100:.0f} '{_ornek_tarih(b)}' gibi" for b, o in karisik.items())
            uyarilar.append(
                f"'{ad}' sütunu tarihe benziyor ama değerler karışık biçimlerde ({ozet}); "
                f"tarih olarak kullanılamadı. Tarihleri tek biçimde yazıp dosyayı yeniden yükleyin."
            )
        sutunlar[ad] = profil
    return VeriProfili(df=yeni, sutunlar=sutunlar, satir_sayisi=len(df), uyarilar=uyarilar)


# ---------------------------------------------------------------------------
# 1-2. Tip tespiti ve dönüştürme
# ---------------------------------------------------------------------------
def _tip_belirle(seri: pd.Series) -> tuple[str, pd.Series, str | None, dict[str, float] | None]:
    """(tip, dönüştürülmüş seri, tarih biçimi, karışık tarih bilgisi) döndürür.

    Karışık tarih bilgisi: sütun tarihe benziyor ama tek bir biçimle okunamıyorsa
    {biçim veya "Excel tarihi": oran}; değilse None.
    """
    if pd.api.types.is_bool_dtype(seri):
        return MANTIKSAL, seri.astype("boolean"), None, None
    if pd.api.types.is_datetime64_any_dtype(seri):
        return TARIH, seri, None, None
    if pd.api.types.is_numeric_dtype(seri):
        return SAYISAL, seri, None, None

    dolu = seri.dropna()
    if dolu.empty:
        return METIN, seri, None, None
    tarih_nesnesi = dolu.map(lambda h: isinstance(h, (datetime, date)))
    if tarih_nesnesi.all():                                     # Excel'den tarih nesneleri
        return TARIH, pd.to_datetime(seri), None, None
    if not all(isinstance(h, str) for h in dolu):               # karışık tipler: dokunma
        return METIN, seri, None, _karisik_excel_tarihi(dolu, tarih_nesnesi)

    analiz = _tarih_analizi(seri)
    tarihli = _metinden_tarih(seri, analiz)
    if tarihli is not None:
        return TARIH, tarihli[0], tarihli[1], None

    ikili = _metinden_mantiksal(seri)
    if ikili is not None:
        return MANTIKSAL, ikili, None, None

    karisik = analiz.oranlar if analiz.benzerlik >= TARIH_BENZERLIK_ESIK else None
    return METIN, seri, None, karisik


def _ay_adlarini_cevir(s: str) -> str:
    """'15 Mart 2024' -> '15 03 2024'. Ay adı yoksa metni olduğu gibi döndürür."""
    kucuk = tr_kucuk_harf(s)
    if not _AY_DESENI.search(kucuk):
        return s
    return " ".join(_AY_DESENI.sub(lambda m: f"{AYLAR[m.group(1)]:02d}", kucuk).split())


def _bicim_maskeleri(degerler: pd.Series) -> dict[str, pd.Series]:
    """Her tarih biçimi için: hangi değerler bu biçime uyuyor (True/False)."""
    hazir = degerler.map(_ay_adlarini_cevir)
    return {b: pd.to_datetime(hazir, format=b, errors="coerce").notna() for b in TARIH_BICIMLERI}


def _tarih_analizi(seri: pd.Series) -> _TarihAnalizi:
    """Her tarih biçimini örnek değerler üzerinde dener; hangi biçime ne kadar uyulduğunu döndürür."""
    ornek = seri.dropna().drop_duplicates().head(ORNEK_BOYUTU)
    if ornek.empty:
        return _TarihAnalizi(None, {}, 0.0)

    maskeler = _bicim_maskeleri(ornek)
    oranlar = {b: float(m.mean()) for b, m in maskeler.items() if m.any()}
    bicim = max(oranlar, key=oranlar.get) if oranlar else None   # eşitlikte listede öndeki (gün.ay)
    if bicim is not None and oranlar[bicim] < TARIH_ESIK:
        bicim = None
    return _TarihAnalizi(bicim, _ayirt_edici(maskeler, len(ornek)), _herhangi(maskeler, len(ornek)))


def _metinden_tarih(seri: pd.Series, analiz: _TarihAnalizi) -> tuple[pd.Series, str] | None:
    """Analizde tek bir biçim eşiği geçtiyse sütunun tamamını o biçimle tarihe çevirir."""
    if analiz.bicim is None:
        return None
    hazir = seri.map(_ay_adlarini_cevir, na_action="ignore")
    tarihler = pd.to_datetime(hazir, format=analiz.bicim, errors="coerce")
    if tarihler.notna().sum() < TARIH_ESIK * hazir.notna().sum():  # örnek iyi ama sütunun tamamı değil
        return None
    return tarihler, _AY_ADI_GOSTERIMI.get(analiz.bicim, analiz.bicim)


def _karisik_excel_tarihi(dolu: pd.Series, tarih_nesnesi: pd.Series) -> dict[str, float] | None:
    """Excel'de bazı hücreler tarih, bazıları metin olarak girilmişse biçim oranlarını döndürür."""
    if not tarih_nesnesi.any():
        return None
    ornek = dolu.head(ORNEK_BOYUTU)
    nesne = tarih_nesnesi.head(ORNEK_BOYUTU)
    metin = ornek.map(lambda h: isinstance(h, str)) & ~nesne
    maskeler = {"Excel tarihi": nesne}
    for b, m in _bicim_maskeleri(ornek[metin]).items():
        maskeler[b] = m.reindex(ornek.index, fill_value=False)   # metin olmayan satırlar: uymuyor
    if _herhangi(maskeler, len(ornek)) < TARIH_BENZERLIK_ESIK:
        return None
    return _ayirt_edici(maskeler, len(ornek))


def _ornek_tarih(bicim: str) -> str:
    """Biçim kodunu kullanıcının anlayacağı örneğe çevirir: '%d.%m.%Y' -> '15.03.2024'."""
    if bicim == "Excel tarihi":
        return "Excel tarih hücresi"
    if bicim.startswith("%d %B %Y"):
        return "15 Mart 2024"
    if bicim.startswith("%B %Y"):
        return "Mart 2024"
    return datetime(2024, 3, 15, 14, 30).strftime(bicim)


def _herhangi(maskeler: dict[str, pd.Series], n: int) -> float:
    """Değerlerin ne kadarı en az bir biçime uyuyor."""
    if not maskeler or n == 0:
        return 0.0
    return float(pd.concat(maskeler.values(), axis=1).any(axis=1).sum() / n)


def _ayirt_edici(maskeler: dict[str, pd.Series], n: int, en_fazla: int = 3) -> dict[str, float]:
    """Kullanıcıya gösterilecek biçimler: en çok uyulandan başlayarak, yalnızca öncekilerin
    açıklamadığı değerleri açıklayan biçimler. Böylece '03.04.2024' hem gün.ay hem ay.gün'e
    uyduğu için iki biçim birden listelenmez. Döndürülen oran: biçime uyan değerlerin oranı.
    """
    sirali = sorted(((b, m) for b, m in maskeler.items() if m.any()), key=lambda x: -x[1].sum())
    secilen: dict[str, float] = {}
    kapsanan = None
    for b, m in sirali:
        if kapsanan is not None and not (m & ~kapsanan).any():
            continue
        secilen[_AY_ADI_GOSTERIMI.get(b, b)] = float(m.sum() / n)
        kapsanan = m if kapsanan is None else (kapsanan | m)
        if len(secilen) == en_fazla:
            break
    return secilen


def _metinden_mantiksal(seri: pd.Series) -> pd.Series | None:
    degerler = {tr_kucuk_harf(h) for h in seri.dropna().unique()}
    for dogru, yanlis in IKILI_CIFTLER:
        if degerler <= {dogru, yanlis}:
            return seri.map(lambda h: tr_kucuk_harf(h) == dogru, na_action="ignore").astype("boolean")
    return None


# ---------------------------------------------------------------------------
# 3. Sayımlar ve istatistikler
# ---------------------------------------------------------------------------
def _sutun_profili(ad: str, seri: pd.Series, tip: str, bicim: str | None,
                   donusmeden_once: pd.Series) -> SutunProfili:
    n = len(seri)
    dolu = seri.dropna()
    benzersiz = int(dolu.nunique())
    profil = SutunProfili(
        ad=ad,
        tip=tip,
        eksik_sayi=n - len(dolu),
        eksik_oran=_oran(n - len(dolu), n),
        benzersiz_sayi=benzersiz,
        benzersiz_oran=_oran(benzersiz, len(dolu)),
        ornek_degerler=[_python(h) for h in dolu.drop_duplicates().head(5)],
        tarih_bicimi=bicim,
    )
    if dolu.empty:
        profil.ipuclari.append("tamamen_bos")
        return profil

    if tip == SAYISAL:
        profil.istatistik = _sayisal_istatistik(dolu)
    elif tip == TARIH:
        profil.istatistik = _tarih_istatistik(dolu)
        cevrilemeyen = int(donusmeden_once.notna().sum() - len(dolu))
        if cevrilemeyen:
            profil.istatistik["cevrilemeyen"] = cevrilemeyen   # tarihe uymayan, eksik sayılan değerler
    elif tip == MANTIKSAL:
        profil.istatistik = {"dogru_orani": float(dolu.mean())}
    else:
        profil.istatistik = _metin_istatistik(dolu)

    profil.ipuclari = _ipuclari(dolu, tip)
    return profil


def _sayisal_istatistik(dolu: pd.Series) -> dict[str, Any]:
    tam_sayi = bool((dolu % 1 == 0).all())
    std = dolu.std()
    return {
        "min": _python(dolu.min()),
        "maks": _python(dolu.max()),
        "ortalama": float(dolu.mean()),
        "medyan": float(dolu.median()),
        "std": None if pd.isna(std) else float(std),
        "toplam": _python(dolu.sum()),
        "tam_sayi": tam_sayi,
    }


def _tarih_istatistik(dolu: pd.Series) -> dict[str, Any]:
    ilk, son = dolu.min(), dolu.max()
    siklik = _siklik(dolu)
    return {
        "ilk": ilk,
        "son": son,
        "gun_araligi": int((son - ilk).days),
        "siklik": siklik,
        "onerilen_periyot": _onerilen_periyot(ilk, son, siklik),
    }


def _siklik(dolu: pd.Series) -> str:
    """Ardışık farklı tarihler arasındaki aralıkların %80'i aynı gruptaysa o grup, yoksa 'duzensiz'."""
    farklar = dolu.drop_duplicates().sort_values().diff().dropna().dt.days
    if farklar.empty:
        return "duzensiz"
    gruplar = pd.cut(farklar, bins=[0, 1, 7, 31, 92, 366], labels=PERIYOT_SIRASI, include_lowest=True)
    sayimlar = gruplar.value_counts(normalize=True)
    return str(sayimlar.idxmax()) if sayimlar.max() >= 0.8 else "duzensiz"


def _onerilen_periyot(ilk: pd.Timestamp, son: pd.Timestamp, siklik: str) -> str:
    """Zaman özetlerinde varsayılan periyot: kapsanan süreye göre, verinin sıklığından ince olmamak üzere."""
    gun = (son - ilk).days
    sureye_gore = "gun" if gun <= 31 else "hafta" if gun <= 180 else "ay" if gun <= 3 * 366 else "yil"
    if siklik in PERIYOT_SIRASI:
        return max(sureye_gore, siklik, key=PERIYOT_SIRASI.index)
    return sureye_gore


def _metin_istatistik(dolu: pd.Series) -> dict[str, Any]:
    en_sik = dolu.value_counts().head(10)
    return {
        "en_sik": [(str(d), int(s)) for d, s in en_sik.items()],
        "ortalama_uzunluk": float(dolu.astype(str).str.len().mean()),
    }


# ---------------------------------------------------------------------------
# 4. İpuçları (yorum değil, gözlem; kararı nlu/roles.py verir)
# ---------------------------------------------------------------------------
def _ipuclari(dolu: pd.Series, tip: str) -> list[str]:
    ipuclari = []
    if tip == SAYISAL and (dolu % 1 == 0).all():
        degerler = set(dolu.unique())
        if degerler <= {0, 1}:
            ipuclari.append("ikili_olabilir")              # 0/1: evet/hayır olabilir
        if dolu.between(1900, 2100).all():
            ipuclari.append("yil_olabilir")
        if dolu.between(1, 12).all() and len(degerler) > 2:
            ipuclari.append("ay_olabilir")
    if tip == METIN:
        metin = dolu.astype(str)
        if metin.str.len().nunique() == 1 and metin.str.contains(r"\d").all():
            ipuclari.append("kod_olabilir")                # M1061, TR-0034 gibi sabit uzunlukta kodlar
    if len(dolu) > 1 and dolu.nunique() == len(dolu):
        ipuclari.append("hepsi_benzersiz")                 # kimlik olabilir (ya da sürekli ölçü)
    return ipuclari


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def _oran(pay: int, payda: int) -> float:
    return pay / payda if payda else 0.0


def _python(h: Any) -> Any:
    """numpy/pandas sayılarını sade Python sayısına çevirir (JSON ve ekran için)."""
    return h.item() if hasattr(h, "item") and not isinstance(h, pd.Timestamp) else h
