"""Analiz planını pandas işlemlerine dönüştürüp çalıştırır (İG-4).

Sıra (SQL'deki WHERE -> GROUP BY -> ORDER BY -> LIMIT ile aynı):
    1. Kontrol   : sütunlar var mı, tipler işleme uygun mu (değilse PlanHatasi)
    2. Filtre    : plan.filtreler
    3. Dönem     : plan.zaman varsa tarihleri periyot başına yuvarla (15.03.2024 -> 01.03.2024); döngüsel
                   periyotta (ay adı, haftanın günü, saat) yıllar birleşir: Ocak..Aralık, Pazartesi..Pazar, 0..23
    4. Hesaplama : gruplama + toplam/ortalama/sayım/medyan/std...; ek ölçüler ayrı sütunlar; pay -> yüzde
    5. Sıralama  : plan.siralama (değere göre, ilk ölçüye; ilk n)

Girdi tablosu, profiler'dan geçmiş olmalı (tarih sütunları datetime tipinde): profille(df).df

Executor "çalıştırılabilir mi?" sorusuna bakar. "Mantıklı mı?" (Yıl'ın ortalaması alınır mı?)
sorusu nlu/validator.py'nin işidir.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from ortak.metin import ascii_katla, tr_kucuk_harf
from nlu.schema import DONGUSEL, AnalizPlani, Filtre, Islem, Periyot

LISTE_SINIRI = 1000

_HESAP = {Islem.TOPLAM: "sum", Islem.ORTALAMA: "mean", Islem.MIN: "min", Islem.MAKS: "max",
          Islem.MEDYAN: "median", Islem.STD_SAPMA: "std"}
_ETIKET = {Islem.TOPLAM: "Toplam", Islem.ORTALAMA: "Ortalama", Islem.MIN: "En Düşük", Islem.MAKS: "En Yüksek",
           Islem.MEDYAN: "Medyan", Islem.STD_SAPMA: "Standart Sapma"}
SAYIM_ADI = "Kayıt Sayısı"
BOS_GOSTERIM = "—"          # hesaplanamayan değer (tek kayıtlı grupta standart sapma): tabloda böyle gösterilir
PAY_ADI = "Pay (%)"

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
_DONGU_ETIKET = {Periyot.AY_ADI: "Ay", Periyot.HAFTANIN_GUNU: "Haftanın Günü", Periyot.SAAT: "Saat"}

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
    adlar = [plan.olcu, plan.olcu2, plan.boyut, plan.zaman.sutun if plan.zaman else None, *plan.ek_olculer]
    adlar += [f.sutun for f in plan.filtreler] + [f.sutun for f in (plan.pay.kosul if plan.pay else [])]
    for ad in adlar:
        if ad is not None and ad not in df.columns:
            raise PlanHatasi(f"'{ad}' adlı sütun veride yok. Mevcut sütunlar: {', '.join(map(str, df.columns))}")

    islem = plan.islem
    if islem in _HESAP:
        if not plan.olcu:
            raise PlanHatasi(f"'{islem.value}' işlemi için bir ölçü sütunu gerekli.")
        tarih_olabilir = islem in (Islem.MIN, Islem.MAKS)   # "en son tarih" anlamlı
        for ad in (plan.olcu, *plan.ek_olculer):
            if not (_sayisal(df[ad]) or (tarih_olabilir and _tarih(df[ad]))):
                raise PlanHatasi(f"'{ad}' sütunu sayısal değil; {islem.value} hesaplanamaz.")
    if plan.ek_olculer:
        if islem not in _HESAP and islem is not Islem.EGILIM:
            raise PlanHatasi(f"'{islem.value}' işleminde birden çok ölçü kullanılamaz.")
        for ad in plan.ek_olculer:
            if not _sayisal(df[ad]):
                raise PlanHatasi(f"'{ad}' sütunu sayısal değil; ölçü olamaz.")
    if plan.pay is not None and islem not in (Islem.SAYIM, Islem.TOPLAM):
        raise PlanHatasi("Pay (yüzde) yalnız kayıt sayısı ve toplam için hesaplanır.")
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
    saatli = [plan.zaman.sutun] if plan.zaman and plan.zaman.periyot is Periyot.SAAT else []
    saatli += [f.sutun for f in plan.filtreler if f.op == "saat_arasi"]
    for ad in saatli:
        if not saat_bilgisi_var(df[ad]):
            raise PlanHatasi(f"'{ad}' sütununda saat bilgisi yok (bütün değerler 00:00); saate göre hesaplanamaz.")


def saat_bilgisi_var(seri: pd.Series) -> bool:
    """Tarih sütununda en az bir değerin saati/dakikası/saniyesi 00:00:00 değil mi."""
    if not _tarih(seri):
        return False
    s = seri.dropna()
    return bool(((s.dt.hour != 0) | (s.dt.minute != 0) | (s.dt.second != 0)).any())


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

    if op == "gun_in":
        if not _tarih(seri):
            raise PlanHatasi(f"'{f.sutun}' sütunu tarih değil; haftanın günü filtresi uygulanamaz.")
        return _bool((seri.dt.day_of_week + 1).isin([int(g) for g in deger]))

    if op == "saat_arasi":
        if not _tarih(seri):
            raise PlanHatasi(f"'{f.sutun}' sütunu tarih değil; saat filtresi uygulanamaz.")
        alt, ust = (int(x) for x in deger)
        return _bool(seri.dt.hour.between(alt, ust))

    if op in ("icerir", "icermez"):
        if not _metin(seri):
            raise PlanHatasi(f"'{f.sutun}' metin sütunu değil; '{op}' filtresi uygulanamaz.")
        parcalar = [ascii_katla(str(d)) for d in (deger if isinstance(deger, (list, tuple)) else [deger])]
        katli = seri.map(lambda h: ascii_katla(str(h)), na_action="ignore")
        var = katli.map(lambda h: any(p in h for p in parcalar), na_action="ignore")
        return _bool(var) if op == "icerir" else _bool(var == False) & seri.notna()  # noqa: E712 (NaN korunur)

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
        if _tarih(seri) and ust == ust.normalize():
            # Bitiş yalnız gün ise o gün bütünüyle dahil: "2023-03-31" -> 2023-03-31 23:59:59.999… (saatli sütun)
            return _bool((seri >= alt) & (seri < ust + pd.Timedelta(days=1)))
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
def _bos_notu(tablo: pd.DataFrame, adlar: list[str], anahtarlar: list[str | None], islem: Islem,
              uyarilar: list[str], oran: bool = False) -> None:
    """Boş sonuç değeri (NaN) tabloda ve tek sonuçta aynı biçimde (BOS_GOSTERIM) gösterilir, grafikte boşluktur;
    hangi gruplarda olduğu uyarıyla söylenir (karar 2026-12-09). Standart sapma (n-1) tek kayıtlı grupta da
    tanımsızdır; diğer işlemlerde grup ya da dönemde ölçünün hiç değeri yoktur. Oranda (pay) boş değer, grubun
    bölüneceği toplamın 0 olduğu (grupta satır yok ya da değerlerin toplamı 0) anlamına gelir; uyarı bunu söyler."""
    bos = tablo[tablo[adlar].isna().any(axis=1)]
    if bos.empty:
        return
    sutunlar = [a for a in dict.fromkeys(anahtarlar) if a is not None]
    adlar_ = [" / ".join(str(v) for v in satir) for satir in bos[sutunlar].itertuples(index=False)]
    ornek = ", ".join(adlar_[:5]) + (f" ve {len(adlar_) - 5} grup daha" if len(adlar_) > 5 else "")
    if oran:
        uyarilar.append(f"{len(bos)} grupta oran hesaplanamadı ({BOS_GOSTERIM}): bölünecek toplam 0 (grupta satır "
                        f"yok ya da değerlerin toplamı 0): {ornek}.")
    elif islem is Islem.STD_SAPMA:
        uyarilar.append(f"Standart sapma en az iki kayıt ister; {len(bos)} grupta ikiden az kayıt olduğu için değer "
                        f"hesaplanamadı ({BOS_GOSTERIM}): {ornek}.")
    else:
        uyarilar.append(f"{len(bos)} grupta hesaplanacak değer yok, sonuç boş gösterildi ({BOS_GOSTERIM}): {ornek}.")


def _bos_tek(tablo: pd.DataFrame, adlar: list[str]) -> pd.DataFrame:
    """Boş değerin tek biçimi: Float64 / Int64 sütunlardaki <NA> düz NaN olur (gösterimde BOS_GOSTERIM)."""
    for ad in adlar:
        if ad in tablo and tablo[ad].isna().any() and isinstance(tablo[ad].dtype, pd.api.extensions.ExtensionDtype):
            tablo[ad] = tablo[ad].astype("float64")
    return tablo


def _ozetle(veri: pd.DataFrame, plan: AnalizPlani, uyarilar: list[str]) -> Sonuc:
    """toplam / ortalama / min / maks / medyan / std / sayım / eğilim; kategorik dağılım (= sayım).
    Ek ölçüler ayrı değer sütunlarıdır; pay varsa değerler yüzdeye çevrilir."""
    islem = plan.islem
    if islem is Islem.EGILIM:
        islem = Islem.TOPLAM if plan.olcu else Islem.SAYIM
    if islem is Islem.DAGILIM:
        islem = Islem.SAYIM
    sayim = islem is Islem.SAYIM
    olculer = [] if sayim else [plan.olcu, *plan.ek_olculer]
    adlar = [SAYIM_ADI] if sayim else [f"{_ETIKET[islem]} {o}" for o in olculer]

    anahtarlar: list[str] = []
    zaman = plan.zaman.sutun if plan.zaman else None
    dongusel = bool(plan.zaman and plan.zaman.periyot in DONGUSEL)
    zaman_anahtari = None
    if zaman:
        veri = _bos_at(veri, zaman, uyarilar)
        if dongusel:
            zaman_anahtari = f"{zaman} ({_DONGU_ETIKET[plan.zaman.periyot]})"
            veri = veri.assign(**{zaman_anahtari: _dongu_degeri(veri[zaman], plan.zaman.periyot)})
        else:
            zaman_anahtari = zaman
            veri = veri.assign(**{zaman: veri[zaman].dt.to_period(_DONEM[plan.zaman.periyot.value])})
        anahtarlar.append(zaman_anahtari)
    if plan.boyut:
        veri = _bos_at(veri, plan.boyut, uyarilar)
        anahtarlar.append(plan.boyut)
    for o in olculer:
        _bos_say(veri, o, uyarilar)

    def hesapla(v: pd.DataFrame) -> pd.DataFrame:
        if not anahtarlar:
            return pd.DataFrame({ad: [len(v) if sayim else _hesapla(v[o], islem)]
                                 for ad, o in zip(adlar, olculer or [None])})
        gruplar = v.groupby(anahtarlar, observed=True, sort=False)
        if sayim:
            return gruplar.size().rename(SAYIM_ADI).to_frame()
        return pd.concat({ad: _hesapla(gruplar[o], islem) for ad, o in zip(adlar, olculer)}, axis=1)

    tablo = hesapla(veri)
    if anahtarlar and zaman and not dongusel and not veri.empty:
        tablo = pd.concat({ad: _bos_donemleri_doldur(tablo[ad], veri, zaman, plan.boyut,
                                                      doldur=islem in (Islem.TOPLAM, Islem.SAYIM))
                           for ad in adlar}, axis=1)
    if plan.pay is not None:
        tablo, adlar = _pay(tablo, adlar, veri, plan, hesapla, anahtarlar, zaman_anahtari, uyarilar)
    elif sayim:
        tablo[SAYIM_ADI] = tablo[SAYIM_ADI].astype("Int64")

    tablo = _bos_tek(tablo, adlar)
    if not anahtarlar:
        if islem is Islem.STD_SAPMA and tablo[adlar].isna().any(axis=None):
            uyarilar.append(f"Standart sapma en az iki kayıt ister; {len(veri)} kayıt var, değer hesaplanamadı "
                            f"({BOS_GOSTERIM}).")
        elif tablo[adlar].isna().any(axis=None):
            uyarilar.append(f"Hesaplanacak değer yok, sonuç boş gösterildi ({BOS_GOSTERIM}).")
        return Sonuc(tablo, "sayi" if len(adlar) == 1 else "tablo", y=adlar[0])
    tablo = tablo.reset_index()
    if zaman and not dongusel:
        tablo[zaman] = tablo[zaman].dt.start_time

    tur = "seri" if zaman and not dongusel else "tablo"
    if plan.siralama:
        tablo = tablo.sort_values(adlar[0], ascending=plan.siralama.yon == "artan", kind="stable",
                                  na_position="last")
        if plan.siralama.n:
            tablo = _ilk_n_esitlerle(tablo, adlar[0], plan.siralama.n, uyarilar, zaman_anahtari or plan.boyut)
        tur = "tablo"                    # değere göre sıralanmış dönemler artık bir zaman serisi değil
    else:
        tablo = _tr_sirala(tablo, anahtarlar)

    _bos_notu(tablo, adlar, [zaman_anahtari or plan.boyut, plan.boyut if zaman else None], islem, uyarilar,
              oran=plan.pay is not None)
    return Sonuc(
        tablo.reset_index(drop=True), tur,
        x=zaman_anahtari or plan.boyut, y=adlar[0],
        renk=plan.boyut if zaman and plan.boyut else None,
    )


def _dongu_degeri(seri: pd.Series, periyot: Periyot) -> pd.Series:
    """Yılları birleştiren dönem: ay adı / gün adı (takvim sırasıyla sıralı kategori) ya da saat (0-23)."""
    if periyot is Periyot.SAAT:
        return seri.dt.hour.astype(int)
    if periyot is Periyot.AY_ADI:
        adlar, no = AYLAR, seri.dt.month - 1
    else:
        adlar, no = GUNLER, seri.dt.day_of_week
    return pd.Series(pd.Categorical.from_codes(no.astype(int), categories=adlar, ordered=True), index=seri.index)


def _pay(tablo: pd.DataFrame, adlar: list[str], veri: pd.DataFrame, plan: AnalizPlani, hesapla,
         anahtarlar: list[str], zaman_anahtari: str | None, uyarilar: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Değerleri yüzdeye çevirir.
    kosul boş : değer / bütün grupların toplamı (zaman + boyut varsa aynı dönemdeki grupların toplamı)
    kosul dolu: koşulu sağlayan satırlardaki değer / bütün satırlardaki değer (grup başına)"""
    yeni_adlar = [PAY_ADI] if len(adlar) == 1 else [f"{PAY_ADI} {ad}" for ad in adlar]
    payda = tablo.astype(float)
    if plan.pay.kosul:
        maske = _filtrele(veri, plan.pay.kosul, uyarilar, {})
        pay = hesapla(maske).astype(float)
        pay = pay.reindex(payda.index).fillna(0.0) if anahtarlar else pay
        with np.errstate(divide="ignore", invalid="ignore"):     # payda 0: NaN (aşağıda), uyarı _bos_notu'da
            oran = pay.to_numpy() / payda.to_numpy()
        sonuc = pd.DataFrame(oran * 100, index=payda.index, columns=adlar)
    elif zaman_anahtari and plan.boyut:
        sonuc = payda / payda.groupby(level=zaman_anahtari, observed=True).transform("sum") * 100
    else:
        sonuc = payda / payda.sum() * 100
    sonuc = sonuc.replace([float("inf"), float("-inf")], float("nan"))
    sonuc.columns = yeni_adlar
    return sonuc, yeni_adlar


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
