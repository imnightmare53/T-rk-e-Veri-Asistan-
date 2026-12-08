"""Analiz planını pandas işlemlerine dönüştürüp çalıştırır (İG-4).

Sıra (SQL'deki WHERE -> GROUP BY -> ORDER BY -> LIMIT ile aynı):
    1. Kontrol   : sütunlar var mı, tipler işleme uygun mu (değilse PlanHatasi)
    2. Filtre    : plan.filtreler
    3. Dönem     : plan.zaman varsa tarihleri periyot başına yuvarla (15.03.2024 -> 01.03.2024)
    4. Hesaplama : gruplama + toplam/ortalama/sayım/...
    5. Sıralama  : plan.siralama (değere göre sırala, ilk n)

Girdi tablosu, profiler'dan geçmiş olmalı (tarih sütunları datetime tipinde): profille(df).df

Executor "çalıştırılabilir mi?" sorusuna bakar. "Mantıklı mı?" (Yıl'ın ortalaması alınır mı?)
sorusu nlu/validator.py'nin işidir.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from ortak.metin import tr_kucuk_harf
from nlu.schema import AnalizPlani, Filtre, Islem

LISTE_SINIRI = 1000

_HESAP = {Islem.TOPLAM: "sum", Islem.ORTALAMA: "mean", Islem.MIN: "min", Islem.MAKS: "max"}
_ETIKET = {Islem.TOPLAM: "Toplam", Islem.ORTALAMA: "Ortalama", Islem.MIN: "En Düşük", Islem.MAKS: "En Yüksek"}
SAYIM_ADI = "Kayıt Sayısı"

# nlu.schema.Periyot değeri -> pandas dönem kodu
_DONEM = {"gun": "D", "hafta": "W", "ay": "M", "ceyrek": "Q", "yil": "Y"}

_TR_ALFABE = "abcçdefgğhıijklmnoöprsştuüvyz"
_TR_SIRA = {h: chr(0x100 + i) for i, h in enumerate(_TR_ALFABE)}


class PlanHatasi(Exception):
    """Plan bu veri üzerinde çalıştırılamıyor. Mesaj Türkçe ve kullanıcıya gösterilebilir."""


@dataclass
class Sonuc:
    tablo: pd.DataFrame
    tur: str                     # "sayi" | "tablo" | "seri" | "ham"
    x: str | None = None         # grafikte X ekseni
    y: str | None = None         # grafikte Y ekseni (hesaplanan değer sütunu)
    renk: str | None = None      # çok serili grafikte serileri ayıran sütun
    satir_once: int = 0          # filtreden önce
    satir_sonra: int = 0         # filtreden sonra
    uyarilar: list[str] = field(default_factory=list)
    ek: dict[str, Any] = field(default_factory=dict)

    @property
    def deger(self) -> Any:
        """Tek sayı sonucunda o sayı."""
        if self.tur != "sayi":
            raise ValueError("Sonuç tek bir sayı değil")
        return self.tablo.iat[0, 0]


# ---------------------------------------------------------------------------
# Dışarıya açık fonksiyon
# ---------------------------------------------------------------------------
def calistir(df: pd.DataFrame, plan: AnalizPlani) -> Sonuc:
    _kontrol(df, plan)
    uyarilar: list[str] = []
    ek: dict[str, Any] = {}

    veri = _filtrele(df, plan.filtreler, uyarilar, ek)
    if veri.empty:
        uyarilar.append("Filtreye uyan kayıt yok.")

    islem = plan.islem
    if islem is Islem.LISTE:
        sonuc = _liste(veri, plan, uyarilar)
    elif islem is Islem.ILISKI:
        sonuc = _iliski(veri, plan, uyarilar, ek)
    elif islem is Islem.DAGILIM and plan.olcu:
        sonuc = _dagilim(veri, plan, uyarilar)
    else:
        sonuc = _ozetle(veri, plan, uyarilar)

    sonuc.satir_once, sonuc.satir_sonra = len(df), len(veri)
    sonuc.uyarilar, sonuc.ek = uyarilar, ek
    return sonuc


# ---------------------------------------------------------------------------
# 1. Kontrol
# ---------------------------------------------------------------------------
def _kontrol(df: pd.DataFrame, plan: AnalizPlani) -> None:
    adlar = [plan.olcu, plan.olcu2, plan.boyut, plan.zaman.sutun if plan.zaman else None]
    adlar += [f.sutun for f in plan.filtreler]
    for ad in adlar:
        if ad is not None and ad not in df.columns:
            raise PlanHatasi(f"'{ad}' adlı sütun veride yok. Mevcut sütunlar: {', '.join(map(str, df.columns))}")

    islem = plan.islem
    if islem in _HESAP:
        if not plan.olcu:
            raise PlanHatasi(f"'{islem.value}' işlemi için bir ölçü sütunu gerekli.")
        tarih_olabilir = islem in (Islem.MIN, Islem.MAKS)   # "en son tarih" anlamlı
        if not (_sayisal(df[plan.olcu]) or (tarih_olabilir and _tarih(df[plan.olcu]))):
            raise PlanHatasi(f"'{plan.olcu}' sütunu sayısal değil; {islem.value} hesaplanamaz.")
    if islem is Islem.ILISKI:
        for ad in (plan.olcu, plan.olcu2):
            if not _sayisal(df[ad]):
                raise PlanHatasi(f"İlişki için iki sayısal sütun gerekli; '{ad}' sayısal değil.")
    if islem is Islem.EGILIM and not plan.zaman:
        raise PlanHatasi("Eğilim için bir zaman sütunu gerekli.")
    if islem is Islem.DAGILIM:
        if not (plan.olcu or plan.boyut):
            raise PlanHatasi("Dağılım için bir ölçü ya da boyut sütunu gerekli.")
        if plan.olcu and not _sayisal(df[plan.olcu]):
            raise PlanHatasi(f"'{plan.olcu}' sütunu sayısal değil; değer dağılımı çizilemez.")
    if islem is Islem.LISTE and plan.siralama and not plan.olcu:
        raise PlanHatasi("Satırları sıralamak için bir ölçü sütunu gerekli.")
    if plan.zaman and not _tarih(df[plan.zaman.sutun]):
        raise PlanHatasi(f"'{plan.zaman.sutun}' sütunu tarih değil; zamana göre özetlenemez.")


def _sayisal(seri: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(seri)


def _tarih(seri: pd.Series) -> bool:
    return pd.api.types.is_datetime64_any_dtype(seri)


def _metin(seri: pd.Series) -> bool:
    return not (_sayisal(seri) or _tarih(seri) or pd.api.types.is_bool_dtype(seri))


# ---------------------------------------------------------------------------
# 2. Filtreler
# ---------------------------------------------------------------------------
def _filtrele(df: pd.DataFrame, filtreler: list[Filtre], uyarilar: list[str], ek: dict) -> pd.DataFrame:
    maske = pd.Series(True, index=df.index)
    for f in filtreler:
        maske &= _filtre_maskesi(df[f.sutun], f, uyarilar, ek)
    return df[maske]


def _filtre_maskesi(seri: pd.Series, f: Filtre, uyarilar: list[str], ek: dict) -> pd.Series:
    op, deger = f.op, f.deger

    if op == "dolu":
        return _bool(seri.notna())

    if op == "yil_in":
        if _tarih(seri):
            parca = seri.dt.year
        elif _sayisal(seri):
            parca = seri                       # sayısal "Yıl" sütunu
        else:
            raise PlanHatasi(f"'{f.sutun}' sütunu tarih değil; yıl filtresi uygulanamaz.")
        return _bool(parca.isin([int(y) for y in deger]))

    if op == "ay_in":
        if _tarih(seri):
            parca = seri.dt.month
        elif _sayisal(seri):
            parca = seri                       # sayısal "Ay" sütunu
        else:
            raise PlanHatasi(f"'{f.sutun}' sütunu tarih değil; ay filtresi uygulanamaz.")
        return _bool(parca.isin([int(a) for a in deger]))

    if op in ("yil==", "ay=="):
        if _tarih(seri):
            parca = seri.dt.year if op == "yil==" else seri.dt.month
        elif op == "yil==" and _sayisal(seri):
            parca = seri                       # sayısal "Yıl" sütunu
        else:
            raise PlanHatasi(f"'{f.sutun}' sütunu tarih değil; {op[:-2]} filtresi uygulanamaz.")
        return _bool(parca == int(deger))

    if op in ("son_n_gun", "son_n_ay"):
        if not _tarih(seri):
            raise PlanHatasi(f"'{f.sutun}' sütunu tarih değil; 'son N' filtresi uygulanamaz.")
        son = seri.max()
        if pd.isna(son):
            return pd.Series(False, index=seri.index)
        n = int(deger)
        baslangic = son - (pd.DateOffset(days=n) if op == "son_n_gun" else pd.DateOffset(months=n))
        ek["referans_tarih"] = son
        uyarilar.append(f"'Son {n} {'gün' if op == 'son_n_gun' else 'ay'}' verideki son tarihe "
                        f"({son:%d.%m.%Y}) göre hesaplandı.")
        return _bool(seri > baslangic)

    # Karşılaştırmalar: metin sütunlarında Türkçe kurala göre büyük/küçük harf duyarsız
    if _metin(seri):
        if op not in ("==", "!=", "in", "not in"):
            raise PlanHatasi(f"'{f.sutun}' metin sütunu; '{op}' karşılaştırması yapılamaz.")
        seri = seri.map(lambda h: tr_kucuk_harf(str(h)), na_action="ignore")
        deger = ([tr_kucuk_harf(str(d)) for d in deger] if op in ("in", "not in")
                 else tr_kucuk_harf(str(deger)))
    elif _tarih(seri):
        deger = [pd.Timestamp(d) for d in deger] if op in ("in", "not in", "arasi") else pd.Timestamp(deger)

    if op == "in":
        return _bool(seri.isin(deger))
    if op == "not in":
        return _bool(~seri.isin(deger)) & seri.notna()   # boş değerler "dışında" koşulunu da sağlamaz
    if op == "arasi":
        alt, ust = deger
        return _bool(seri.between(alt, ust))
    karsilastir = {"==": seri.__eq__, "!=": seri.__ne__, ">": seri.__gt__,
                   ">=": seri.__ge__, "<": seri.__lt__, "<=": seri.__le__}
    sonuc = _bool(karsilastir[op](deger))
    return sonuc & seri.notna()  # boş değerler hiçbir koşulu sağlamaz ("!=" dahil)


def _bool(seri: pd.Series) -> pd.Series:
    return seri.fillna(False).astype(bool)


# ---------------------------------------------------------------------------
# 3-5. Hesaplama
# ---------------------------------------------------------------------------
def _ozetle(veri: pd.DataFrame, plan: AnalizPlani, uyarilar: list[str]) -> Sonuc:
    """toplam / ortalama / min / maks / sayım / eğilim; kategorik dağılım (= sayım)."""
    islem = plan.islem
    if islem is Islem.EGILIM:
        islem = Islem.TOPLAM if plan.olcu else Islem.SAYIM
    if islem is Islem.DAGILIM:
        islem = Islem.SAYIM
    sayim = islem is Islem.SAYIM
    deger_adi = SAYIM_ADI if sayim else f"{_ETIKET[islem]} {plan.olcu}"

    anahtarlar: list[str] = []
    zaman = plan.zaman.sutun if plan.zaman else None
    if zaman:
        veri = _bos_at(veri, zaman, uyarilar)
        veri = veri.assign(**{zaman: veri[zaman].dt.to_period(_DONEM[plan.zaman.periyot.value])})
        anahtarlar.append(zaman)
    if plan.boyut:
        veri = _bos_at(veri, plan.boyut, uyarilar)
        anahtarlar.append(plan.boyut)
    if not sayim:
        _bos_say(veri, plan.olcu, uyarilar)

    if not anahtarlar:
        deger = len(veri) if sayim else _hesapla(veri[plan.olcu], islem)
        return Sonuc(pd.DataFrame({deger_adi: [deger]}), "sayi", y=deger_adi)

    gruplar = veri.groupby(anahtarlar, observed=True, sort=False)
    seri = gruplar.size() if sayim else _hesapla(gruplar[plan.olcu], islem)
    if zaman and not veri.empty:
        seri = _bos_donemleri_doldur(seri, veri, zaman, plan.boyut, doldur=islem in (Islem.TOPLAM, Islem.SAYIM))
    tablo = seri.rename(deger_adi).reset_index()
    if sayim:
        tablo[deger_adi] = tablo[deger_adi].astype("Int64")
    if zaman:
        tablo[zaman] = tablo[zaman].dt.start_time

    tur = "seri" if zaman else "tablo"
    if plan.siralama:
        tablo = tablo.sort_values(deger_adi, ascending=plan.siralama.yon == "artan", kind="stable",
                                  na_position="last")
        if plan.siralama.n:
            tablo = _ilk_n_esitlerle(tablo, deger_adi, plan.siralama.n, uyarilar, zaman or plan.boyut)
        tur = "tablo"                    # değere göre sıralanmış dönemler artık bir zaman serisi değil
    else:
        tablo = _tr_sirala(tablo, anahtarlar)

    return Sonuc(
        tablo.reset_index(drop=True), tur,
        x=zaman or plan.boyut, y=deger_adi,
        renk=plan.boyut if zaman and plan.boyut else None,
    )


def _hesapla(nesne, islem: Islem):
    """Seri ya da grup üzerinde hesap. Toplamda hiç değeri olmayan grup 0 değil boş (NaN) olur."""
    if islem is Islem.TOPLAM:
        return nesne.sum(min_count=1)
    return getattr(nesne, _HESAP[islem])()


def _bos_donemleri_doldur(seri: pd.Series, veri: pd.DataFrame, zaman: str, boyut: str | None,
                          doldur: bool) -> pd.Series:
    """Hiç kaydı olmayan dönemleri ekler: toplam/sayımda 0, diğerlerinde boş (NaN)."""
    donemler = pd.period_range(veri[zaman].min(), veri[zaman].max(), freq=veri[zaman].dt.freq)
    if boyut:
        indeks = pd.MultiIndex.from_product([donemler, veri[boyut].unique()], names=[zaman, boyut])
    else:
        indeks = pd.PeriodIndex(donemler, name=zaman)
    var_olan = seri.index
    seri = seri.reindex(indeks)
    if doldur:
        yeni = ~indeks.isin(var_olan)          # yalnızca hiç kaydı olmayanlar 0 olur
        seri[yeni] = 0
    return seri


def _dagilim(veri: pd.DataFrame, plan: AnalizPlani, uyarilar: list[str]) -> Sonuc:
    """Sayısal dağılım: ham değerler (histogramı grafik modülü çizer)."""
    sutunlar = [plan.olcu] + ([plan.boyut] if plan.boyut else [])
    _bos_say(veri, plan.olcu, uyarilar)
    tablo = veri[sutunlar].dropna(subset=[plan.olcu]).reset_index(drop=True)
    return Sonuc(tablo, "ham", x=plan.olcu, renk=plan.boyut)


def _iliski(veri: pd.DataFrame, plan: AnalizPlani, uyarilar: list[str], ek: dict) -> Sonuc:
    sutunlar = [plan.olcu2, plan.olcu] + ([plan.boyut] if plan.boyut else [])
    tablo = veri[sutunlar].dropna(subset=[plan.olcu2, plan.olcu]).reset_index(drop=True)
    atilan = len(veri) - len(tablo)
    if atilan:
        uyarilar.append(f"{atilan} satırda {plan.olcu2} ya da {plan.olcu} boş, hesaba katılmadı.")
    if len(tablo) >= 2 and tablo[plan.olcu2].std() > 0 and tablo[plan.olcu].std() > 0:
        ek["korelasyon"] = float(tablo[plan.olcu2].astype(float).corr(tablo[plan.olcu].astype(float)))
    return Sonuc(tablo, "ham", x=plan.olcu2, y=plan.olcu, renk=plan.boyut)


def _liste(veri: pd.DataFrame, plan: AnalizPlani, uyarilar: list[str]) -> Sonuc:
    tablo = veri
    sinir = LISTE_SINIRI
    if plan.siralama:
        tablo = tablo.sort_values(plan.olcu, ascending=plan.siralama.yon == "artan", kind="stable",
                                  na_position="last")
        sinir = min(plan.siralama.n or LISTE_SINIRI, LISTE_SINIRI)
        if plan.siralama.n:
            return Sonuc(_ilk_n_esitlerle(tablo, plan.olcu, sinir, uyarilar).reset_index(drop=True), "ham")
    if len(tablo) > sinir and not (plan.siralama and plan.siralama.n):
        uyarilar.append(f"{len(tablo)} satırın ilk {sinir} tanesi gösteriliyor.")
    return Sonuc(tablo.head(sinir).reset_index(drop=True), "ham")


def _ilk_n_esitlerle(tablo: pd.DataFrame, sutun: str, n: int, uyarilar: list[str],
                     etiket: str | None = None) -> pd.DataFrame:
    """Sıralı tablonun ilk n satırı; n. satırın değerine EŞİT olanlar da eklenir (karar 3a, 2026-12-07):
    "en ucuz şube" sorusunda üç şube de 25 ₺ ise üçü de gösterilir. Tablo değer sütununa göre sıralı olmalı."""
    if len(tablo) <= n:
        return tablo
    sinir = tablo[sutun].iloc[n - 1]
    if pd.isna(sinir):
        return tablo.head(n)
    esit = (tablo.iloc[n:][sutun] == sinir).fillna(False).astype(bool)   # boş hücre: eşit değil (NA maskesi çökertiyordu)
    ek = int(esit.sum())
    if not ek:
        return tablo.head(n)
    sonuc = pd.concat([tablo.head(n), tablo.iloc[n:][esit.to_numpy()]])
    adlar = (", ".join(str(x) for x in sonuc.loc[(sonuc[sutun] == sinir).fillna(False).astype(bool), etiket]) if etiket and etiket in sonuc
             else f"{int((sonuc[sutun] == sinir).sum())} kayıt")
    uyarilar.append(f"Eşitlik: {adlar} aynı değerde ({sinir}); hepsi gösterildi.")
    return sonuc


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def _bos_at(veri: pd.DataFrame, sutun: str, uyarilar: list[str]) -> pd.DataFrame:
    bos = int(veri[sutun].isna().sum())
    if bos:
        uyarilar.append(f"{bos} satırda {sutun} boş, hesaba katılmadı.")
        veri = veri[veri[sutun].notna()]
    return veri


def _bos_say(veri: pd.DataFrame, sutun: str, uyarilar: list[str]) -> None:
    bos = int(veri[sutun].isna().sum())
    if bos:
        uyarilar.append(f"{bos} satırda {sutun} boş, hesaba katılmadı.")


def _tr_anahtar(h: Any) -> Any:
    """Türkçe alfabe sırası: Ç, C'den sonra; İ, I'dan sonra; Ü, U'dan sonra..."""
    if not isinstance(h, str):
        return h
    return "".join(_TR_SIRA.get(c, c) for c in tr_kucuk_harf(h))


def _tr_sirala(tablo: pd.DataFrame, anahtarlar: list[str]) -> pd.DataFrame:
    return tablo.sort_values(
        anahtarlar,
        key=lambda s: s.map(_tr_anahtar) if s.dtype == object or pd.api.types.is_string_dtype(s) else s,
        kind="stable",
    )
