"""Tablo düzenleme: toplam satırlarını atma ve geniş biçimi uzun biçime çevirme.

Yükleyiciden (dosyayı olduğu gibi okur) sonra, profilleyiciden önce çalışır:

    yukle(...)  ->  duzenle(df)  ->  profille(df)

1. Toplam satırları: metin hücrelerinden biri "Toplam", "Genel Toplam", "Total"... olan satır atılır.
   Kalsaydı her toplama ve grafik o satırı ikinci kez sayardı.

2. Geniş biçim: en az 3 sütunun adı aynı türden zaman bilgisi (yıl, ay adı, yıl-ay, çeyrek) ve bu
   sütunların hepsi sayısalsa tablo geniş sayılır ve uzun biçime çevrilir:

       Müze Adı   2021   2022            Müze Adı   Yıl    Değer
       Atatürk    25564  54124    ->     Atatürk    2021   25564
                                         Atatürk    2022   54124

   - Boş hücreler satır olarak oluşturulmaz (o yıl veri yok; 0 yazmak yanlış bilgi olur).
   - Zaman sütunlarının yanındaki "Toplam" sütunu atılır (çevrilseydi bir yıl gibi davranırdı).
   - Değer sütununun adı "Değer"dir: dosyada değerlerin ne olduğu yazmaz.

Her işlem DuzenlemeSonucu.donusumler'e kullanıcıya gösterilebilir bir cümle olarak yazılır.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from ortak.metin import ascii_katla, tr_kucuk_harf

EN_AZ_ZAMAN_SUTUNU = 3

TOPLAM_ETIKETLERI = {"toplam", "genel toplam", "ara toplam", "toplamlar", "total", "grand total",
                     "sub total", "subtotal"}

_AY_ADLARI = ["ocak", "subat", "mart", "nisan", "mayis", "haziran",
              "temmuz", "agustos", "eylul", "ekim", "kasim", "aralik"]
_AY_GORUNUM = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
               "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
_AY_NO = {ad: i + 1 for i, ad in enumerate(_AY_ADLARI)} | {ad[:3]: i + 1 for i, ad in enumerate(_AY_ADLARI)}

_YIL = re.compile(r"^(19|20)\d{2}$")
_YIL_AY = re.compile(r"^((?:19|20)\d{2})[-/.](\d{1,2})(?:[-/.]0?1)?(?: 00:00:00)?$")   # 2023-01, 2023-01-01 00:00:00
_CEYREK = [
    re.compile(r"^(?P<yil>(?:19|20)\d{2})\s*[-/ ]?\s*(?:ç|c|q)(?P<c>[1-4])$"),               # 2023 Ç1, 2023-Q1
    re.compile(r"^(?:ç|c|q)(?P<c>[1-4])\s*[-/ ]?\s*(?P<yil>(?:19|20)\d{2})$"),               # Q1 2023
    re.compile(r"^(?P<yil>(?:19|20)\d{2})\s*[-/ ]?\s*(?P<c>[1-4])\.?\s*(?:ceyrek)$"),        # 2023 1. Çeyrek
    re.compile(r"^(?P<c>[1-4])\.?\s*(?:ceyrek)\s*[-/ ]?\s*(?P<yil>(?:19|20)\d{2})$"),        # 1. Çeyrek 2023
]

YIL, AY, YIL_AY, CEYREK = "yil", "ay", "yil_ay", "ceyrek"
_HEDEF_AD = {YIL: "Yıl", AY: "Ay", YIL_AY: "Tarih", CEYREK: "Tarih"}
DEGER_ADI = "Değer"


@dataclass
class DuzenlemeSonucu:
    df: pd.DataFrame
    donusumler: list[str] = field(default_factory=list)   # yapılan işlemler, kullanıcıya gösterilir
    genis_sutunlar: list[str] = field(default_factory=list)  # uzun biçime çevrilen sütunlar (boşsa çevrilmedi)
    zaman_sutunu: str | None = None
    deger_sutunu: str | None = None


# ---------------------------------------------------------------------------
# Dışarıya açık fonksiyon
# ---------------------------------------------------------------------------
def duzenle(df: pd.DataFrame, *, genis_cevir: bool = True) -> DuzenlemeSonucu:
    """Toplam satırlarını atar; tablo genişse (ve genis_cevir açıksa) uzun biçime çevirir."""
    sonuc = DuzenlemeSonucu(df=df)
    sonuc.df = _toplam_satirlarini_at(df, sonuc.donusumler)
    if genis_cevir:
        _genis_bicimi_cevir(sonuc)
    return sonuc


def zaman_basligi(ad: str) -> tuple[str, int | pd.Timestamp | str] | None:
    """Sütun adı bir zaman başlığıysa (tür, değer) döndürür: ('yil', 2021), ('ay', 'Ocak'),
    ('yil_ay', Timestamp('2023-01-01')), ('ceyrek', Timestamp('2023-04-01')). Değilse None."""
    s = " ".join(str(ad).strip().split())
    if _YIL.match(s):
        return YIL, int(s)
    if m := _YIL_AY.match(s):
        yil, ay = int(m.group(1)), int(m.group(2))
        return (YIL_AY, pd.Timestamp(yil, ay, 1)) if 1 <= ay <= 12 else None
    katli = ascii_katla(tr_kucuk_harf(s))
    if katli in _AY_NO:
        return AY, _AY_GORUNUM[_AY_NO[katli] - 1]
    for desen in _CEYREK:
        if m := desen.match(katli):
            return CEYREK, pd.Timestamp(int(m.group("yil")), 3 * int(m.group("c")) - 2, 1)
    return None


# ---------------------------------------------------------------------------
# 1. Toplam satırları
# ---------------------------------------------------------------------------
def _toplam_etiketi_mi(h) -> bool:
    return isinstance(h, str) and " ".join(tr_kucuk_harf(h).split()).rstrip(":") in TOPLAM_ETIKETLERI


def _toplam_satirlarini_at(df: pd.DataFrame, donusumler: list[str]) -> pd.DataFrame:
    metin_sutunlari = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
    if not metin_sutunlari or df.empty:
        return df
    maske = df[metin_sutunlari].map(_toplam_etiketi_mi).any(axis=1)
    if not maske.any():
        return df
    etiketler = sorted({h.strip() for h in df.loc[maske, metin_sutunlari].stack() if _toplam_etiketi_mi(h)})
    donusumler.append(f"{int(maske.sum())} toplam satırı atıldı ({', '.join(etiketler)}): "
                      "kalsaydı toplamlar iki kez sayılırdı.")
    return df.loc[~maske].reset_index(drop=True)


# ---------------------------------------------------------------------------
# 2. Geniş -> uzun biçim
# ---------------------------------------------------------------------------
def _zaman_sutunlari(df: pd.DataFrame) -> tuple[str, dict[str, object]] | None:
    """En kalabalık zaman başlığı türünü ve o türdeki sayısal sütunları bulur."""
    gruplar: dict[str, dict[str, object]] = {}
    for c in df.columns:
        if (z := zaman_basligi(c)) is not None:
            gruplar.setdefault(z[0], {})[c] = z[1]
    if not gruplar:
        return None
    tur, sutunlar = max(gruplar.items(), key=lambda kv: len(kv[1]))
    if len(sutunlar) < EN_AZ_ZAMAN_SUTUNU:
        return None
    if not all(pd.api.types.is_numeric_dtype(df[c]) for c in sutunlar):
        return None
    if len(set(sutunlar.values())) != len(sutunlar):   # aynı yıl iki kez: ne olduğu belirsiz
        return None
    return tur, sutunlar


def _bos_ad(ad: str, mevcut) -> str:
    aday, i = ad, 2
    while aday in mevcut:
        aday, i = f"{ad} {i}", i + 1
    return aday


def _genis_bicimi_cevir(sonuc: DuzenlemeSonucu) -> None:
    df = sonuc.df
    bulunan = _zaman_sutunlari(df)
    if bulunan is None:
        return
    tur, sutunlar = bulunan
    atilan = [c for c in df.columns if c not in sutunlar and _toplam_etiketi_mi(str(c))]
    kimlik = [c for c in df.columns if c not in sutunlar and c not in atilan]

    zaman_adi = _bos_ad(_HEDEF_AD[tur], kimlik)
    deger_adi = _bos_ad(DEGER_ADI, kimlik + [zaman_adi])
    sira = list(sutunlar)                               # sütunların dosyadaki sırası

    uzun = df.reset_index(names="__satir").melt(
        id_vars=["__satir", *kimlik], value_vars=sira, var_name="__sutun", value_name=deger_adi)
    bos = int(uzun[deger_adi].isna().sum())
    uzun = uzun.dropna(subset=[deger_adi])
    uzun["__sira"] = uzun["__sutun"].map({c: i for i, c in enumerate(sira)})
    uzun = uzun.sort_values(["__satir", "__sira"], kind="stable")
    zaman = uzun["__sutun"].map(sutunlar)
    if tur == YIL:
        zaman = zaman.astype("Int64")
    elif tur in (YIL_AY, CEYREK):
        zaman = pd.to_datetime(zaman)
    uzun.insert(uzun.columns.get_loc("__sutun"), zaman_adi, zaman)
    uzun = uzun.drop(columns=["__satir", "__sutun", "__sira"]).reset_index(drop=True)
    deger = uzun[deger_adi]
    if len(deger) and (deger == deger.round()).all():
        uzun[deger_adi] = deger.astype("Int64")

    ilk, son = sira[0], sira[-1]
    cumle = (f'{len(sira)} zaman sütunu ({ilk} … {son}) "{zaman_adi}" ve "{deger_adi}" sütunlarına çevrildi '
             f"(geniş → uzun biçim: {len(df)} satır → {len(uzun)} satır")
    cumle += f"; {bos} boş hücre atlandı)." if bos else ")."
    sonuc.donusumler.append(cumle)
    if atilan:
        sonuc.donusumler.append(f"{', '.join(map(str, atilan))} sütunu atıldı: zaman sütunlarının toplamı, "
                                "kalsaydı iki kez sayılırdı.")
    sonuc.df = uzun
    sonuc.genis_sutunlar = sira
    sonuc.zaman_sutunu = zaman_adi
    sonuc.deger_sutunu = deger_adi
