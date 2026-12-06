"""Plan geçerlilik denetimi (Faz 1f, İG-10).

Karar 2a: mantıksız plan çalıştırılmadan bırakılmaz; otomatik düzeltilir ve kullanıcıya uyarı gösterilir.

    Kural                                                     Düzeltme
    ölçü sütunu sayısal değil ("kliniklerin ortalaması")       sayım (sütun boyut olur)
    toplam/ortalama/... istendi ama ölçü yok                   sayım
    ilişki için iki sayısal sütun yok                          tek ölçü varsa dağılım, yoksa sayım
    eğilim istendi ama tarih sütunu yok                        sayısal zaman boyutu (Yıl) varsa ona göre toplam
    liste sıralaması için ölçü yok                             sıralama kaldırılır
    zaman filtresi verinin tarih aralığının dışında            uyarı ("veride 2024'ten sonrası yok")
"""
from __future__ import annotations

import copy
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd

from nlu.roles import Rol, SutunRolu
from nlu.schema import AnalizPlani, Islem

if TYPE_CHECKING:
    from data.profiler import VeriProfili

OLCU_GEREKEN = {Islem.TOPLAM, Islem.ORTALAMA, Islem.MIN, Islem.MAKS}
_ISLEM_ADI = {Islem.TOPLAM: "toplam", Islem.ORTALAMA: "ortalama", Islem.MIN: "en düşük değer",
              Islem.MAKS: "en yüksek değer", Islem.DAGILIM: "değer dağılımı"}


def denetle(plan: AnalizPlani, roller: dict[str, SutunRolu], profil: VeriProfili | None = None) -> AnalizPlani:
    """Gerekirse düzeltilmiş bir KOPYA döndürür; uyarıları plan.uyarilar'a ekler."""
    p = copy.deepcopy(plan)
    u = p.uyarilar

    def olcu_olabilir(sutun: str | None) -> bool:
        return sutun is not None and sutun in roller and roller[sutun].olabilir(Rol.OLCU)

    # 1. Ölçü sütunu sayısal değil: sayım
    if p.olcu and not olcu_olabilir(p.olcu) and (p.islem in OLCU_GEREKEN or p.islem is Islem.DAGILIM):
        u.append(f"{p.olcu} sayısal bir sütun değil; {_ISLEM_ADI[p.islem]} yerine kayıtlar sayıldı.")
        if p.boyut is None and roller.get(p.olcu) is not None and roller[p.olcu].olabilir(Rol.BOYUT):
            p.boyut = p.olcu
        p.islem, p.olcu = Islem.SAYIM, None

    # 2. Ölçü gereken işlemde ölçü yok
    if p.islem in OLCU_GEREKEN and not p.olcu:
        u.append(f"Hangi sayısal sütunun {_ISLEM_ADI[p.islem]} alınacağı anlaşılamadı; kayıtlar sayıldı.")
        p.islem = Islem.SAYIM

    if p.islem is Islem.DAGILIM and not (p.olcu or p.boyut):
        u.append("Dağılımı gösterilecek sütun anlaşılamadı; kayıtlar sayıldı.")
        p.islem = Islem.SAYIM

    # 3. İlişki
    if p.islem is Islem.ILISKI and not (olcu_olabilir(p.olcu) and olcu_olabilir(p.olcu2)):
        tek = next((s for s in (p.olcu, p.olcu2) if olcu_olabilir(s)), None)
        u.append("İlişki için iki sayısal sütun gerekli" + (f"; yalnız {tek} bulundu, dağılımı gösterildi." if tek
                                                          else "; kayıtlar sayıldı."))
        p.islem, p.olcu, p.olcu2 = (Islem.DAGILIM, tek, None) if tek else (Islem.SAYIM, None, None)
    if p.islem is not Islem.ILISKI:
        p.olcu2 = None

    # 4. Eğilim ama tarih sütunu yok
    if p.islem is Islem.EGILIM and not p.zaman:
        yeni = Islem.TOPLAM if p.olcu else Islem.SAYIM
        if p.boyut and roller.get(p.boyut) is not None and roller[p.boyut].ana is Rol.ZAMAN:
            u.append(f"Tarih sütunu yok; değişim {p.boyut} sütununa göre gösterildi.")
        else:
            u.append("Değişimi göstermek için bir zaman sütunu bulunamadı.")
        p.islem = yeni

    # 5. Liste sıralaması için ölçü
    if p.islem is Islem.LISTE and p.siralama and not p.olcu:
        u.append("Satırları sıralamak için sayısal sütun bulunamadı; sıralama yapılmadı.")
        p.siralama = None
    if p.islem is Islem.LISTE and not p.siralama:
        p.olcu = None                                  # sıralamasız listede ölçü yok (etiket kuralı, Karar a)

    # 6. Sayımda ölçü gereksiz
    if p.islem is Islem.SAYIM:
        p.olcu = None

    # 7. Zaman filtresi verinin dışında
    if profil is not None:
        u.extend(_aralik_disi(p, profil))
    return p


def _aralik_disi(p: AnalizPlani, profil: VeriProfili) -> list[str]:
    uyarilar = []
    for f in p.filtreler:
        sp = profil.sutunlar.get(f.sutun)
        if sp is None:
            continue
        if sp.tip == "tarih" and sp.istatistik.get("ilk") is not None:
            ilk, son = pd.Timestamp(sp.istatistik["ilk"]), pd.Timestamp(sp.istatistik["son"])
            aralik = _filtre_araligi(f.op, f.deger)
            if aralik is None:
                continue
            alt, ust = aralik
            if (ust is not None and ust < ilk.date()) or (alt is not None and alt > son.date()):
                uyarilar.append(f"Verideki tarihler {ilk:%m.%Y}–{son:%m.%Y} arasında; {f.sutun} filtresine "
                                "uyan kayıt olmayabilir.")
        elif sp.tip == "sayisal" and _yil_sutunu(sp) and f.op in ("==", "yil==", ">", ">=", "<", "<=", "arasi"):
            enk, enb = sp.istatistik.get("min"), sp.istatistik.get("maks")
            degerler = f.deger if isinstance(f.deger, list) else [f.deger]
            try:
                sayilar = [int(d) for d in degerler]
            except (TypeError, ValueError):
                continue
            disarida = {"==": lambda: sayilar[0] < enk or sayilar[0] > enb, "yil==": lambda: sayilar[0] < enk or sayilar[0] > enb,
                        ">": lambda: sayilar[0] >= enb, ">=": lambda: sayilar[0] > enb,
                        "<": lambda: sayilar[0] <= enk, "<=": lambda: sayilar[0] < enk,
                        "arasi": lambda: sayilar[1] < enk or sayilar[0] > enb}[f.op]()
            if disarida:
                uyarilar.append(f"Verideki {f.sutun} değerleri {enk}–{enb} arasında; filtreye uyan kayıt olmayabilir.")
    return uyarilar


def _yil_sutunu(sp) -> bool:
    return "yil_olabilir" in sp.ipuclari


def _filtre_araligi(op: str, deger) -> tuple[date | None, date | None] | None:
    """Tarih filtresinin kapsadığı [alt, üst] aralığı (bilinmiyorsa None)."""
    try:
        if op == "yil==":
            y = int(deger)
            return date(y, 1, 1), date(y, 12, 31)
        if op == "arasi":
            return date.fromisoformat(str(deger[0])[:10]), date.fromisoformat(str(deger[1])[:10])
        if op == "==":
            d = date.fromisoformat(str(deger)[:10])
            return d, d
        if op in (">", ">="):
            return date.fromisoformat(str(deger)[:10]), None
        if op in ("<", "<="):
            return None, date.fromisoformat(str(deger)[:10])
    except (TypeError, ValueError):
        return None
    return None
