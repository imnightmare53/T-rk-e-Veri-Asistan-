"""Planı Türkçe cümleye çevirir (İG-8): kullanıcı sistemin ne yaptığını görür ve yanlışsa düzeltir.

    "2024 yılı ve Şehir = İstanbul filtrelendi; Bölge ve aylara göre Satış Tutarı toplandı."

Ekli çekim yerine sütun adlarının yalın hâli kullanılır ("Bölge'ye" yerine "Bölge sütununa göre" gibi
kalıplar): sütun adları ASCII ya da İngilizce olabilir, ek uyumu güvenilmez olur.
"""
from __future__ import annotations

from datetime import date

from nlu.schema import AnalizPlani, Filtre, Islem

_PERIYOT = {"gun": "günlere", "hafta": "haftalara", "ay": "aylara", "ceyrek": "çeyreklere", "yil": "yıllara",
            # K2 döngüsel periyotlar (taze tur 3 ölçümünde çökme, 2026-12-10)
            "ay_adi": "ay adlarına (yıllar birleşik)", "haftanin_gunu": "haftanın günlerine (haftalar birleşik)",
            "saat": "günün saatlerine (günler birleşik)"}
_FIIL = {Islem.TOPLAM: "toplandı", Islem.ORTALAMA: "ortalaması alındı", Islem.MIN: "en düşük değeri bulundu",
         Islem.MAKS: "en yüksek değeri bulundu", Islem.EGILIM: "toplandı (değişim)",
         Islem.MEDYAN: "medyanı alındı", Islem.STD_SAPMA: "örneklem standart sapması (n−1) hesaplandı"}
_AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
_OP = {"==": "=", "!=": "≠", ">": ">", ">=": "≥", "<": "<", "<=": "≤"}


def acikla(plan: AnalizPlani) -> str:
    parcalar = []
    if plan.filtreler:
        parcalar.append(", ".join(_filtre(f) for f in plan.filtreler) + " filtrelendi")
    parcalar.append(_hesap(plan))
    if plan.siralama and plan.islem is Islem.LISTE and plan.olcu:
        yon = "büyükten küçüğe" if plan.siralama.yon == "azalan" else "küçükten büyüğe"
        parcalar.append(f"{plan.olcu} sütununa göre {yon} sıralandı"
                        + (f", ilk {plan.siralama.n} gösterildi" if plan.siralama.n else ""))
    elif plan.siralama:
        yon = "büyükten küçüğe" if plan.siralama.yon == "azalan" else "küçükten büyüğe"
        parcalar.append(f"{yon} sıralandı" + (f", ilk {plan.siralama.n} gösterildi" if plan.siralama.n else ""))
    cumle = "; ".join(parcalar) + "."
    return cumle[0].upper() + cumle[1:]


def _gruplama(plan: AnalizPlani) -> str:
    """'Bölge sütununa göre', 'aylara göre', 'Bölge sütununa ve aylara göre'."""
    if plan.boyut and plan.zaman:
        return f"{plan.boyut} sütununa ve {_PERIYOT[plan.zaman.periyot.value]} göre "
    if plan.boyut:
        return f"{plan.boyut} sütununa göre "
    if plan.zaman:
        return f"{_PERIYOT[plan.zaman.periyot.value]} göre "
    return ""


def _hesap(plan: AnalizPlani) -> str:
    g = _gruplama(plan)
    if plan.islem is Islem.SAYIM:
        return f"{g}kayıtlar sayıldı" if g else "kayıtlar sayıldı"
    if plan.islem is Islem.LISTE:
        return "satırlar listelendi"
    if plan.islem is Islem.ILISKI:
        return f"{plan.olcu2} ile {plan.olcu} arasındaki ilişki gösterildi"
    if plan.islem is Islem.DAGILIM:
        if plan.olcu:
            return f"{plan.olcu} değerlerinin dağılımı gösterildi" + (f" ({plan.boyut} için ayrı)" if plan.boyut else "")
        return f"{plan.boyut} değerlerinin dağılımı (kayıt sayısı) gösterildi"
    return f"{g}{plan.olcu} {_FIIL[plan.islem]}"


def _filtre(f: Filtre) -> str:
    d = f.deger
    if f.op == "yil==":
        return f"{d} yılı"
    if f.op == "ay==":
        return f"{_AYLAR[int(d) - 1]} ayı"
    if f.op == "son_n_ay":
        return f"son {d} ay"
    if f.op == "son_n_gun":
        return f"son {d} gün"
    if f.op == "arasi":
        return f"{f.sutun} {_deger(d[0])}–{_deger(d[1])} arası"
    if f.op == "in":
        return f"{f.sutun} = {' / '.join(map(_deger, d))}"
    if f.op == "not in":
        return f"{f.sutun} ≠ {' / '.join(map(_deger, d))}"
    if f.op == "ay_in":
        aylar = sorted(int(a) for a in d)
        if len(aylar) > 2 and aylar == list(range(aylar[0], aylar[-1] + 1)):
            return f"{_AYLAR[aylar[0] - 1]}–{_AYLAR[aylar[-1] - 1]} ayları"
        return ", ".join(_AYLAR[a - 1] for a in aylar) + " ayları"
    if f.op == "yil_in":
        yillar = sorted(int(y) for y in d)
        if len(yillar) > 2 and yillar == list(range(yillar[0], yillar[-1] + 1)):
            return f"{yillar[0]}–{yillar[-1]} yılları"
        return ", ".join(map(str, yillar)) + " yılları"
    if f.op == "dolu":
        return f"{f.sutun} dolu olanlar"
    if f.op in ("icerir", "icermez"):
        parcalar = " / ".join(f"'{x}'" for x in (d if isinstance(d, (list, tuple)) else [d]))
        return f"{f.sutun} içinde {parcalar} {'geçenler' if f.op == 'icerir' else 'geçmeyenler'}"
    return f"{f.sutun} {_OP[f.op]} {_deger(d)}"


def _deger(d) -> str:
    if isinstance(d, float) and d == int(d):
        return f"{int(d):,}".replace(",", ".")
    if isinstance(d, int):
        return str(d)
    try:
        return f"{date.fromisoformat(str(d)[:10]):%d.%m.%Y}" if len(str(d)) >= 10 and str(d)[4] == "-" else str(d)
    except ValueError:
        return str(d)
