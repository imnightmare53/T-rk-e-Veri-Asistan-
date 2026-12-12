"""Sonuç kartında "Anladığım" parçalarının değiştirilmesi (arayüz dışı). Modeller çağrılmaz: yeni plan
planlayıcının son adımından (_bitir: geçerlilik denetimi + grafik seçimi) geçer ve tabloda yeniden çalıştırılır.

    secenekler("olcu", plan, pl)      -> [Secenek("Satış Adedi", yeni_plan), ...]
    uygula(pl, yurutucu, yeni_plan)   -> Duzenleme(plan, tablo, uyari, hata)
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, replace

import pandas as pd

from nlu.roles import Rol
from nlu.schema import AnalizPlani, Filtre, Islem, Periyot, Siralama, Zaman
from nlu.secim import SUPHELI_UYARI, Secenek
from ui.cumle import PERIYOT_ADI, YON_ADI, filtre_metni

ISLEM_ADI = {Islem.TOPLAM: "toplamı", Islem.ORTALAMA: "ortalaması", Islem.SAYIM: "satır sayısı",
             Islem.MIN: "en küçük değeri", Islem.MAKS: "en büyük değeri", Islem.MEDYAN: "medyanı",
             Islem.STD_SAPMA: "standart sapması", Islem.DAGILIM: "dağılımı", Islem.LISTE: "satırları listele"}
OLCULU = {Islem.TOPLAM, Islem.ORTALAMA, Islem.MIN, Islem.MAKS, Islem.MEDYAN, Islem.STD_SAPMA}
TAKVIM = (Periyot.GUN, Periyot.HAFTA, Periyot.AY, Periyot.CEYREK, Periyot.YIL)
DONGUSEL = (Periyot.AY_ADI, Periyot.HAFTANIN_GUNU, Periyot.SAAT)
OP_ADI = {"==": "eşittir", "!=": "eşit değil", ">": "büyüktür", ">=": "büyük ya da eşit", "<": "küçüktür",
          "<=": "küçük ya da eşit"}


@dataclass
class Duzenleme:
    plan: AnalizPlani | None
    tablo: pd.DataFrame | None
    uyari: str = ""
    hata: str = ""


def _kopya(plan: AnalizPlani, **alanlar) -> AnalizPlani | None:
    try:
        return replace(copy.deepcopy(plan), uyarilar=[], **alanlar)
    except (ValueError, TypeError):
        return None


def olcu_sutunlari(pl) -> list[str]:
    return [ad for ad, r in pl.roller.items() if r.olabilir(Rol.OLCU) and pl.profil.sutunlar[ad].tip == "sayisal"]


def grup_sutunlari(pl) -> list[str]:
    return [ad for ad, r in pl.roller.items() if ad not in pl.tarih_sutunlari and r.olabilir(Rol.BOYUT)]


def secenekler(alan: str, plan: AnalizPlani, pl) -> list[Secenek]:
    """Bir "Anladığım" parçasının seçenekleri; şimdiki değer dahil değil. Kurulamayan plan atlanır."""
    tur = alan.split(":")[0]
    sec: list[Secenek] = []

    def ekle(etiket: str, **alanlar) -> None:
        p = _kopya(plan, **alanlar)
        if p is not None:
            sec.append(Secenek(etiket, p))

    if tur == "olcu":
        for s in olcu_sutunlari(pl):
            if s != plan.olcu:
                ekle(s, olcu=s, ek_olculer=[x for x in plan.ek_olculer if x != s])
    elif tur == "olcu2":
        for s in olcu_sutunlari(pl):
            if s not in (plan.olcu2, plan.olcu):
                ekle(s, olcu2=s)
    elif tur == "islem":
        olcu = plan.olcu or next(iter(olcu_sutunlari(pl)), None)
        for i, ad in ISLEM_ADI.items():
            if i is plan.islem:
                continue
            if i in OLCULU:
                if olcu:
                    ekle(ad, islem=i, olcu=olcu, olcu2=None, pay=plan.pay if i is Islem.TOPLAM else None)
            elif i is Islem.SAYIM:
                ekle(ad, islem=i, olcu=None, olcu2=None, ek_olculer=[])
            elif i is Islem.DAGILIM:
                ekle(ad, islem=i, olcu=plan.olcu, olcu2=None, ek_olculer=[], pay=None,
                     boyut=None if plan.olcu else plan.boyut, zaman=None, siralama=None)
            elif i is Islem.LISTE:
                ekle(ad, islem=i, olcu=plan.olcu if plan.siralama else None, olcu2=None, ek_olculer=[],
                     boyut=None, zaman=None, pay=None)
    elif tur == "boyut":
        if plan.boyut is not None and plan.islem is not Islem.DAGILIM:
            ekle("gruplama yok", boyut=None)
        for s in grup_sutunlari(pl):
            if s != plan.boyut:
                ekle(s, boyut=s)
    elif tur == "zaman":
        for s in pl.tarih_sutunlari:
            if plan.zaman is None or s != plan.zaman.sutun:
                ekle(s, zaman=Zaman(s, plan.zaman.periyot if plan.zaman else Periyot.AY))
        ekle("zamana göre gruplama yok", zaman=None)
    elif tur == "periyot":
        for per in (*TAKVIM, *DONGUSEL):
            if plan.zaman is not None and per is not plan.zaman.periyot:
                ekle(PERIYOT_ADI[per.value], zaman=Zaman(plan.zaman.sutun, per))
    elif tur == "siralama_yon":
        for yon, ad in YON_ADI.items():
            if plan.siralama is None or yon != plan.siralama.yon:
                ekle(ad, siralama=Siralama(yon, plan.siralama.n if plan.siralama else None))
        ekle("sıralama yok", siralama=None)
    elif tur == "siralama_n":
        for n in (3, 5, 10, 20):
            if plan.siralama is not None and n != plan.siralama.n:
                ekle(str(n), siralama=Siralama(plan.siralama.yon, n))
        if plan.siralama is not None and plan.siralama.n is not None:
            ekle("hepsi", siralama=Siralama(plan.siralama.yon, None))
    elif tur == "filtre":
        i = int(alan.split(":")[1])
        if i < len(plan.filtreler):
            ekle(f"“{filtre_metni(plan.filtreler[i])}” filtresini kaldır",
                 filtreler=[f for j, f in enumerate(plan.filtreler) if j != i])
    return sec


def filtre_degerleri(pl, sutun: str, en_cok: int = 200) -> list:
    """Filtre ekleme kutusundaki değer seçenekleri (metin ve kategori sütunlarında)."""
    return sorted(pd.unique(pl.profil.df[sutun].dropna()).tolist(), key=str)[:en_cok]


def filtre_ekle(plan: AnalizPlani, sutun: str, op: str, deger) -> AnalizPlani | None:
    try:
        f = Filtre(sutun, op, deger)
    except ValueError:
        return None
    return _kopya(plan, filtreler=[*plan.filtreler, f])


def siralama_ekle(plan: AnalizPlani, yon: str, n: int | None) -> AnalizPlani | None:
    olcu = plan.olcu
    if plan.islem is Islem.LISTE and olcu is None:
        return None
    return _kopya(plan, siralama=Siralama(yon, n or None))


def uygula(pl, yurutucu, yeni: AnalizPlani | None) -> Duzenleme:
    """Yeni planı denetler, grafik seçer, tabloda çalıştırır. Çalışmazsa hata döner, plan değişmez."""
    if yeni is None:
        return Duzenleme(None, None, hata="Bu değişiklik bu planla birlikte yapılamıyor.")
    try:
        p = pl._bitir(copy.deepcopy(yeni), None)
    except (ValueError, KeyError, TypeError) as e:
        return Duzenleme(None, None, hata=f"Plan kurulamadı: {e}")
    tablo = yurutucu.tablo(p)
    if tablo is None:
        return Duzenleme(None, None, hata="Bu değişiklikle sonuç hesaplanamadı; önceki plan kaldı.")
    return Duzenleme(p, tablo, SUPHELI_UYARI if yurutucu.supheli(p) else "")
