"""Tanınıp plana yerleşmeyen parçalar (karar 2026-12-09: hiçbir kelime sessizce yok sayılmaz).

Kurallar bir parçayı tanıyıp plana koyamıyorsa ("pazartesi günleri" -> plan tarih kullanmıyor; "fiyat ve adet
ortalaması" -> ikinci ölçü düştü; "toplam içindeki payı" -> pay yok) o parça açıklanamamış sayılır: komut modele
gider; model de yerleştiremezse kural planı "şu kısmı uygulayamadım" uyarısıyla kısmi cevap olarak gösterilir.

Bir parça plana şu durumda yerleşmiş sayılır:
    sütun / değer eşleşmesi   sütunu (ya da bir alternatifi) planın herhangi bir yerinde geçer: ölçü, ölçü2, ek
                              ölçüler, boyut, zaman, filtreler, pay koşulu. Yalnız güçlü eşleşmeler sayılır (tam
                              ad, değer, eş anlamlı, tamlamanın başı); niteleyici ("kaç satış" -> Satış Tutarı,
                              "sipariş sayısı" -> sipariş zamanı: satırın kendisi), bulanık ve anlam eşleşmesi
                              sayılmaz. Kimlik sütunu (satırın kendisi) ve liste planında her sütun (liste bütün
                              sütunları gösterir) yerleşmiş sayılır; sayımda sayılan şey de ("kaç satış", "satış
                              sayısı"). Zaman sütunu eşleşmesi planda herhangi bir
                              zaman öğesi varsa yerleşmiştir.
    zaman ifadesi             planda zaman ya da bir zaman sütununa (tarih, yıl, ay) filtre / gruplama var.
    oran / pay kelimesi       planda pay var ("oranı", "yüzde kaçı", "payı").
    gün adı, "saat"           planda haftanın günü / saat periyodu ya da gun_in / saat_arasi filtresi var.
    açık işlem kelimesi       planın işlemi o kelimenin işlemi ("ortalaması" ama plan toplam -> yerleşmedi);
                              "toplam" sayımda da yerleşmiştir ("toplam kaç hasta var").
Bir sütun eşleşmesinin aralığındaki kelime ("İndirim Oranı") kelime kuralına girmez.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Iterable

from nlu.column_matcher import BAS, DEGER_ESLESMESI, DEGER_SUTUN, ESANLAMLI, TAM_AD
from nlu.normalizer import ISLEV, KELIME, Token
from nlu.schema import Islem, Periyot
from ortak.metin import ascii_katla

if TYPE_CHECKING:
    from nlu.schema import AnalizPlani

PAY_KELIMESI = re.compile(r"^(oran|yuzde|pay(i|in|lar|da|ini|inin)?$)")
GUNLER = ("pazartesi", "sali", "carsamba", "persembe", "cuma", "cumartesi", "pazar")
GUN_KELIMESI = re.compile(rf"^({'|'.join(GUNLER)})(lari|leri|i|si|u|nun|nin|in|un|ya|ye|e|a|da|de|ta|te)?$")
SAAT_KELIMESI = re.compile(r"^saat(ler|lere|lerde|lerine|e|te|i|in)?$")
DONGUSEL_FILTRE = {"gun_in", "saat_arasi"}
DONGUSEL_ADI = {Periyot.HAFTANIN_GUNU: "haftanın günü", Periyot.SAAT: "günün saati", Periyot.AY_ADI: "ay adı"}
GUCLU_KANITLAR = {TAM_AD, DEGER_ESLESMESI, ESANLAMLI, DEGER_SUTUN, BAS}
# Açık işlem kelimeleri: söylenen işlem plandaki işlem değilse kelime yerleşmemiştir. Sayım, "en çok" gibi
# sıralama sözleri ve grafik sözleri girmez (onlar başka alanlara yerleşir ya da etiket kuralı işlemi değiştirir).
ACIK_ISLEMLER = {Islem.ORTALAMA, Islem.TOPLAM, Islem.MEDYAN, Islem.STD_SAPMA}


@dataclass
class Yerlesmeyen:
    bas: int
    bit: int
    ifade: str
    neden: str


def plan_sutunlari(plan: AnalizPlani) -> set[str]:
    s = {plan.olcu, plan.olcu2, plan.boyut, *plan.ek_olculer, *(f.sutun for f in plan.filtreler)}
    if plan.zaman is not None:
        s.add(plan.zaman.sutun)
    if plan.pay is not None:
        s |= {f.sutun for f in plan.pay.kosul}
    return {x for x in s if x}


def _zaman_var(plan: AnalizPlani, zaman_sutunlari: set[str]) -> bool:
    return (plan.zaman is not None or plan.boyut in zaman_sutunlari
            or any(f.sutun in zaman_sutunlari for f in plan.filtreler))


def _dongusel_var(plan: AnalizPlani) -> bool:
    return ((plan.zaman is not None and plan.zaman.periyot in (Periyot.HAFTANIN_GUNU, Periyot.SAAT))
            or any(f.op in DONGUSEL_FILTRE for f in plan.filtreler))


def _ifade(tokenler: list[Token], bas: int, bit: int) -> str:
    return " ".join(t.yuzey for t in tokenler[bas:bit])


def yerlesmeyenler(tokenler: list[Token], adimlar: dict[str, Any], plan: AnalizPlani | None,
                   kimlik_sutunlari: Iterable[str] = (), zaman_sutunlari: Iterable[str] = (),
                   tarih_var: bool = False) -> list[Yerlesmeyen]:
    """Kuralların tanıdığı ama plana girmeyen parçalar (komuttaki sırayla). zaman_sutunlari: tarih sütunları ve
    zaman rolündeki sayısal / kategorik sütunlar (Yıl, Ay)."""
    if plan is None:
        return []
    from nlu.intent import ISLEM_KELIMELERI      # döngüsel içe aktarma yok, ama intent ağır: geç yükle
    sutunlar = plan_sutunlari(plan)
    kimlik, zaman = set(kimlik_sutunlari), set(zaman_sutunlari)
    liste = plan.islem is Islem.LISTE
    sonuc: list[Yerlesmeyen] = []
    kapali: set[int] = set()
    for x in adimlar.get("icermeler", ()) or ():
        kapali |= set(range(x.bas, x.bit))
    sonuc += _satir_sorusu(tokenler, adimlar, plan, kimlik)
    sonuc += _sifat_islem(tokenler, adimlar, plan)
    for e in adimlar.get("eslesmeler", ()) or ():
        kapali |= set(range(e.bas, e.bit))
        if liste or not {k.tur for k in e.secilen.kanitlar} & GUCLU_KANITLAR:
            continue
        if plan.islem is Islem.SAYIM and _sayilan(tokenler, e.bas, e.bit):
            continue
        adaylar = {e.sutun} | {a.sutun for a in e.alternatifler}
        if adaylar & (sutunlar | kimlik):
            continue
        if adaylar & zaman and _zaman_var(plan, zaman):
            continue
        ne = f"'{e.secilen.deger}' değeri" if e.secilen.deger else f"{e.sutun} sütunu"
        sonuc.append(Yerlesmeyen(e.bas, e.bit, _ifade(tokenler, e.bas, e.bit), f"{ne} plana girmedi"))
    for z in adimlar.get("zamanlar", ()) or ():
        kapali |= set(range(z.bas, z.bit))
        if not _zaman_var(plan, zaman):
            sonuc.append(Yerlesmeyen(z.bas, z.bit, _ifade(tokenler, z.bas, z.bit), "zaman ifadesi plana girmedi"))
    if tarih_var:                                    # döngüsel zaman yalnız açık işaretle (nlu/dongusel.py)
        from nlu.dongusel import isaretler
        for d in isaretler(tokenler):
            if plan.zaman is None or plan.zaman.periyot is not d.periyot:
                sonuc.append(Yerlesmeyen(d.bas, d.bit, _ifade(tokenler, d.bas, d.bit),
                                         f"döngüsel zaman ({DONGUSEL_ADI[d.periyot]}) plana girmedi"))
                kapali |= set(range(d.bas, d.bit))
    for i, t in enumerate(tokenler):
        if i in kapali or t.tur not in (KELIME, ISLEV):      # "yüzde" işlev kelimesi olarak etiketlenir
            continue
        y = ascii_katla(t.yuzey).lower()
        if PAY_KELIMESI.match(y) and plan.pay is None:
            sonuc.append(Yerlesmeyen(i, i + 1, t.yuzey, "oran / pay hesaplanmadı"))
        elif (GUN_KELIMESI.match(y) or SAAT_KELIMESI.match(y)) and not _dongusel_var(plan):
            sonuc.append(Yerlesmeyen(i, i + 1, t.yuzey, "gün / saat koşulu plana girmedi"))
        else:
            islem = ISLEM_KELIMELERI.get(ascii_katla(t.kok)) or ISLEM_KELIMELERI.get(y)
            islem = islem[0] if isinstance(islem, tuple) else islem
            if islem in ACIK_ISLEMLER and plan.islem is not islem and not _islem_baska_yerde(plan, islem):
                sonuc.append(Yerlesmeyen(i, i + 1, t.yuzey, f"istenen işlem ({islem.value}) planda yok"))
    return _birlestir(sorted(sonuc, key=lambda x: x.bas), tokenler)


def _satir_sorusu(tokenler: list[Token], adimlar: dict[str, Any], plan: AnalizPlani,
                  kimlik: set[str]) -> list[Yerlesmeyen]:
    """"en yüksek olan kişinin mesleği", "en uzun olan öğrenciyi": "en … olan" + satırın kendisini anan ad
    (kimlik sütununa bağlı ya da hiçbir sütuna bağlı olmayan ad). Soru bir satırı istiyor olabilir; plan
    gruplama yaptıysa sessiz kalmaz, model denenir (karar 2026-12-09: kurallar düzeltmez, yalnız işaretler)."""
    if plan.islem is Islem.LISTE or plan.boyut is None:
        return []
    sutun = {i: e.sutun for e in adimlar.get("eslesmeler", ()) or () for i in range(e.bas, e.bit)}
    for j, t in enumerate(tokenler):
        if ascii_katla(t.kok) != "olan" or j + 1 >= len(tokenler):
            continue
        en = next((i for i in range(max(0, j - 3), j) if ascii_katla(tokenler[i].kok) == "en"), None)
        ad = tokenler[j + 1]
        if en is None or ad.tur != KELIME or "cogul" in ad.ek_turleri:
            continue
        if j + 1 not in sutun or sutun[j + 1] in kimlik:
            return [Yerlesmeyen(en, j + 2, _ifade(tokenler, en, j + 2),
                                "tek bir kayıt soruluyor olabilir, plan gruplama yaptı")]
    return []


_EGILIM_KOKLERI = {"trend", "egilim", "seyir", "gidisat"}


def _sifat_islem(tokenler: list[Token], adimlar: dict[str, Any], plan: AnalizPlani) -> list[Yerlesmeyen]:
    """Eğilim kelimesi eksiz ve hemen bir sütun adının önünde ("trend renk"): sıfat (moda, popüler) olarak
    okunabilir, eğilim olarak da. Eğilim planı ölçüsüzse sessiz kalmaz, model denenir (karar 2026-12-09)."""
    if plan.islem is not Islem.EGILIM or plan.olcu is not None:
        return []
    sutunlu = {e.bas for e in adimlar.get("eslesmeler", ()) or ()}
    for i, t in enumerate(tokenler[:-1]):
        if ascii_katla(t.kok) in _EGILIM_KOKLERI and not t.ekler and i + 1 in sutunlu:
            return [Yerlesmeyen(i, i + 2, _ifade(tokenler, i, i + 2),
                                f"'{t.yuzey}' sıfat olarak da okunabilir, eğilim olarak uygulandı")]
    return []


def _birlestir(parcalar: list[Yerlesmeyen], tokenler: list[Token]) -> list[Yerlesmeyen]:
    """Bitişik parçalar tek parçadır: "pazartesi" + "günleri" -> "pazartesi günleri" (nedenler birlikte)."""
    sonuc: list[Yerlesmeyen] = []
    for y in parcalar:
        if sonuc and y.bas <= sonuc[-1].bit:
            o = sonuc[-1]
            bit = max(o.bit, y.bit)
            neden = o.neden if y.neden in o.neden else f"{o.neden}; {y.neden}"
            sonuc[-1] = Yerlesmeyen(o.bas, bit, _ifade(tokenler, o.bas, bit), neden)
        else:
            sonuc.append(y)
    return sonuc


def kapsananlar(parcalar: list[Yerlesmeyen]) -> set[int]:
    return {i for y in parcalar for i in range(y.bas, y.bit)}


def _sayilan(tokenler: list[Token], bas: int, bit: int) -> bool:
    """Sayımda sayılan şey satırın kendisidir: "kaç satış", "satış sayısı"."""
    onceki = ascii_katla(tokenler[bas - 1].kok) if bas > 0 else ""
    sonraki = ascii_katla(tokenler[bit].kok) if bit < len(tokenler) else ""
    return onceki == "kac" or sonraki in ("sayi", "adet")


def _islem_baska_yerde(plan: AnalizPlani, islem: Islem) -> bool:
    """"toplam içindeki payı": pay hesabı toplamı kendisi kullanır; "toplam kaç hasta": toplam sayı."""
    return islem is Islem.TOPLAM and (plan.pay is not None or plan.islem is Islem.SAYIM)


YERLESMEYEN_ONEKI = "Uygulayamadım: "
BILINMEYEN_ONEKI = "Tanımadığım kelime"


def yerlesmeyen_uyarisi(yerlesmeyen: list[Yerlesmeyen]) -> str | None:
    """Tanınıp plana yerleşmeyen parça: "Uygulayamadım: '…' (neden)." (boşsa None; karar 2026-12-09)."""
    if not yerlesmeyen:
        return None
    return YERLESMEYEN_ONEKI + "; ".join(f"'{y.ifade}' ({y.neden})" for y in yerlesmeyen) + "."


def bilinmeyen_uyarisi(bilinmeyen: list[str]) -> str | None:
    """Tabloya bağlanamayan kelime. Kademeli yolda model aynı (eşdeğer) planı bulursa kaldırılır: kelime planı
    etkilememiştir (karar 2026-12-09, seçenek b)."""
    if not bilinmeyen:
        return None
    kelimeler = ", ".join(f"'{k}'" for k in bilinmeyen)
    if len(bilinmeyen) == 1:
        return f"{BILINMEYEN_ONEKI}: {kelimeler}. Sonuç bu kelime dikkate alınmadan hesaplandı."
    return f"{BILINMEYEN_ONEKI}ler: {kelimeler}. Sonuç bu kelimeler dikkate alınmadan hesaplandı."


def kismi_uyari_mi(u: str) -> bool:
    return u.startswith(YERLESMEYEN_ONEKI) or u.startswith(BILINMEYEN_ONEKI)
