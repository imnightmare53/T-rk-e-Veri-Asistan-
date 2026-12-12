"""Plandan sonuç kartı başlığı ve "Anladığım" cümlesi.

Cümle parçalardan kurulur: düz metin ya da değiştirilebilir parça (alan). Ekler hep "sütun" kelimesine gelir
("[Bölge] sütununa göre", "[Satış Tutarı] sütununun"); sütun adına göre ünlü uyumu hesaplanmaz.

    Anladığım: [Ürün Kategorisi = Gıda] olan satırlarda [Bölge] sütununa göre gruplayıp [Satış Tutarı] sütununun
    [toplamını] aldım, sonucu [büyükten küçüğe] sıraladım, ilk [5] tanesini aldım.

Emin olunamayan P5 parçaları (soru kartı) "?" olarak yazılır: bilinmeyen={"ölçü"} -> "[?] sütununun".
Kullanıcı grafik türünü komutta yazdıysa (ui/grafik_istegi.py) cümle "…, [halka grafikle] gösterdim." ile biter;
bu parça P5 parçası değildir, tıklanınca grafik türü değişir.
"""
from __future__ import annotations

from dataclasses import dataclass

from nlu.schema import AnalizPlani, Islem

# Alan -> P5 parçası (nlu/secim.py PARCALAR)
ALAN_PARCA = {"filtre": "filtre", "boyut": "grup", "zaman": "grup", "periyot": "grup", "olcu": "ölçü",
              "olcu2": "ölçü", "islem": "işlem", "siralama_yon": "işlem", "siralama_n": "işlem",
              "grafik": None}                           # grafik: P5 parçası değil (arayüzün grafik türü)

# İşlem -> (köşeli parçanın metni, ardından gelen fiil)
ISLEM_KALIBI = {
    Islem.TOPLAM: ("toplamını", "aldım"),
    Islem.ORTALAMA: ("ortalamasını", "aldım"),
    Islem.SAYIM: ("satırları saydım", ""),
    Islem.MIN: ("en küçük değerini", "buldum"),
    Islem.MAKS: ("en büyük değerini", "buldum"),
    Islem.MEDYAN: ("medyanını", "aldım"),
    Islem.STD_SAPMA: ("standart sapmasını", "hesapladım"),
    Islem.LISTE: ("satırları listeledim", ""),
    Islem.DAGILIM: ("dağılımını", "çıkardım"),
    Islem.EGILIM: ("zaman içindeki değişimini", "çıkardım"),
    Islem.ILISKI: ("ilişkiye", "baktım"),
}
PERIYOT_ADI = {"gun": "günlere", "hafta": "haftalara", "ay": "aylara", "ceyrek": "çeyreklere", "yil": "yıllara",
               "ay_adi": "ay adlarına", "haftanin_gunu": "haftanın günlerine", "saat": "günün saatlerine"}
ISLEM_BASLIK = {Islem.TOPLAM: "toplam", Islem.ORTALAMA: "ortalama", Islem.MIN: "en küçük", Islem.MAKS: "en büyük",
                Islem.MEDYAN: "medyan", Islem.STD_SAPMA: "standart sapma"}
YON_ADI = {"azalan": "büyükten küçüğe", "artan": "küçükten büyüğe"}


@dataclass(frozen=True)
class Parca:
    metin: str
    alan: str | None = None          # None: düz metin; yoksa ALAN_PARCA anahtarı ("filtre:0" gibi sıra ekli)
    bilinmiyor: bool = False

    @property
    def p5_parcasi(self) -> str | None:
        return ALAN_PARCA[self.alan.split(":")[0]] if self.alan else None


def filtre_metni(f) -> str:
    from nlu.explain import _filtre
    try:
        return _filtre(f)
    except (KeyError, ValueError, TypeError, IndexError):
        return f"{f.sutun} {f.op} {f.deger}"


def anladigim(plan: AnalizPlani, bilinmeyen: set[str] | frozenset[str] = frozenset(),
              grafik: str | None = None) -> list[Parca]:
    """Cümlenin parçaları ("Anladığım: " ön eki dahil değil). grafik: "halka grafikle" gibi; verilirse cümle
    "…, [halka grafikle] gösterdim." ile biter."""
    p: list[Parca] = []

    def alan(metin: str, ad: str) -> None:
        b = ALAN_PARCA[ad.split(":")[0]] in bilinmeyen
        p.append(Parca("?" if b else metin, ad, b))

    def yazi(metin: str) -> None:
        p.append(Parca(metin))

    # Filtre
    if "filtre" in bilinmeyen:
        alan("", "filtre:0")
        yazi(" olan satırlarda ")
    elif plan.filtreler:
        for i, f in enumerate(plan.filtreler):
            if i:
                yazi(" ve ")
            alan(filtre_metni(f), f"filtre:{i}")
        yazi(" olan satırlarda ")

    # Gruplama (dağılımda ölçüsüz boyut, cümlenin öznesidir: gruplama yazılmaz)
    boyut_ozne = plan.islem is Islem.DAGILIM and plan.olcu is None and plan.boyut is not None
    if "grup" in bilinmeyen:
        alan("", "boyut")
        yazi(" sütununa göre gruplayıp ")
    else:
        gruplar = []
        if plan.boyut and not boyut_ozne:
            gruplar.append("boyut")
        if plan.zaman:
            gruplar.append("zaman")
        for i, g in enumerate(gruplar):
            if i:
                yazi(" ve ")
            if g == "boyut":
                alan(plan.boyut, "boyut")
                yazi(" sütununa göre")
            else:
                alan(plan.zaman.sutun, "zaman")
                yazi(" sütununu ")
                alan(PERIYOT_ADI.get(plan.zaman.periyot.value, plan.zaman.periyot.value), "periyot")
                yazi(" göre")
        if gruplar:
            yazi(" gruplayıp ")

    # Ölçü ve işlem
    kalip, fiil = ISLEM_KALIBI[plan.islem]
    if "işlem" in bilinmeyen:
        fiil = "hesapladım"
    if plan.islem is Islem.ILISKI:
        alan(plan.olcu2 or "", "olcu2")
        yazi(" sütunu ile ")
        alan(plan.olcu or "", "olcu")
        yazi(" sütunu arasındaki ")
        alan(kalip, "islem")
        yazi(f" {fiil}")
    elif plan.islem in (Islem.SAYIM, Islem.LISTE) and "ölçü" not in bilinmeyen:
        alan(kalip, "islem")
    else:
        if boyut_ozne and "ölçü" not in bilinmeyen:
            alan(plan.boyut, "boyut")
            yazi(" sütununun ")
        else:
            olculer = [plan.olcu or "", *plan.ek_olculer] if plan.olcu else [""]
            alan(", ".join(olculer) if "ölçü" not in bilinmeyen else "", "olcu")
            yazi(" sütunlarının " if len(olculer) > 1 else " sütununun ")
        alan(kalip, "islem")
        if fiil:
            yazi(f" {fiil}")
    if plan.pay is not None and "işlem" not in bilinmeyen:
        yazi(" ve sonucu yüzde olarak verdim")

    # Sıralama
    if plan.siralama is not None and "işlem" not in bilinmeyen:
        yazi(", sonucu ")
        if plan.islem is Islem.LISTE and plan.olcu and "ölçü" not in bilinmeyen:
            alan(plan.olcu, "olcu")
            yazi(" sütununa göre ")
        alan(YON_ADI[plan.siralama.yon], "siralama_yon")
        yazi(" sıraladım")
        if plan.siralama.n:
            yazi(", ilk ")
            alan(str(plan.siralama.n), "siralama_n")
            yazi(" tanesini aldım")
    if grafik:
        yazi(", ")
        alan(grafik, "grafik")
        yazi(" gösterdim")
    yazi(".")
    return p


def duz_metin(parcalar: list[Parca], kose: bool = True) -> str:
    """Parçaları tek satır metne çevirir; değiştirilebilir parçalar köşeli parantezde (testler, iz)."""
    return "".join(f"[{x.metin}]" if x.alan and kose else x.metin for x in parcalar)


_KARSILASTIRMA = {">": ">", ">=": "≥", "<": "<", "<=": "≤"}


def _baslik_degeri(d) -> str:
    from nlu.explain import _deger
    from ui import bicim
    if isinstance(d, (int, float)) and not isinstance(d, bool):
        s = bicim.sayi(d)
        return s.rstrip("0").rstrip(",") if "," in s else s          # 2,5 (2,50 değil)
    return _deger(d)


def baslik_filtresi(f) -> str:
    """Başlıktaki filtre: "Ürün Kategorisi: Gıda", "Ürün Kategorisi: Gıda, Giyim", "Satış Tutarı > 10.000"."""
    d = f.deger
    if f.op == "==":
        return f"{f.sutun}: {_baslik_degeri(d)}"
    if f.op == "in":
        return f"{f.sutun}: {', '.join(map(_baslik_degeri, d))}"
    if f.op == "!=":
        return f"{f.sutun}: {_baslik_degeri(d)} dışında"
    if f.op == "not in":
        return f"{f.sutun}: {', '.join(map(_baslik_degeri, d))} dışında"
    if f.op in _KARSILASTIRMA:
        return f"{f.sutun} {_KARSILASTIRMA[f.op]} {_baslik_degeri(d)}"
    if f.op == "arasi":
        return f"{f.sutun}: {_baslik_degeri(d[0])}–{_baslik_degeri(d[1])}"
    return filtre_metni(f)


def baslik(plan: AnalizPlani) -> str:
    """Sonuç kartının başlığı: "Bölge bazında toplam Satış Tutarı" gibi (şablon; model kullanılmaz; "bazında" ek
    gerektirmez)."""
    olcu = ", ".join([plan.olcu, *plan.ek_olculer]) if plan.olcu else ""
    i = plan.islem
    if i is Islem.SAYIM:
        govde = "kayıt sayısı"                 # baştaysa aşağıda büyük harfle başlar
    elif i is Islem.LISTE:
        govde = "Satırlar" + (f", {olcu} sırasıyla" if olcu and plan.siralama else "")
    elif i is Islem.ILISKI:
        govde = f"{plan.olcu2} ile {plan.olcu} ilişkisi"
    elif i is Islem.DAGILIM:
        govde = f"{olcu or plan.boyut} dağılımı"
    elif i is Islem.EGILIM:
        govde = f"{olcu} değişimi"
    else:
        govde = f"{ISLEM_BASLIK[i]} {olcu}"
    on = []
    if plan.boyut and not (i is Islem.DAGILIM and not plan.olcu):
        on.append(f"{plan.boyut} bazında")
    if plan.zaman:
        on.append(f"{PERIYOT_ADI.get(plan.zaman.periyot.value, plan.zaman.periyot.value)} göre")
    metin = (" ve ".join(on) + " " + govde) if on else govde
    if plan.pay is not None:
        metin += " (yüzde)"
    if plan.filtreler:
        metin += f" ({', '.join(baslik_filtresi(f) for f in plan.filtreler)})"
    if plan.siralama is not None and plan.siralama.n:
        metin += f", ilk {plan.siralama.n}"
    return metin[:1].upper() + metin[1:]


NOKTALAMA = {".", ",", ";", ":"}


def akis_birimleri(parcalar: list[Parca]) -> list[list[tuple[str, object]]]:
    """Cümleyi satır sonunda bölünmeyen birimlere ayırır: [("kelime", "gösterdim.")] ya da
    [("alan", Parca), ("kelime", ".")]. Noktalama hep önündeki kelimeye ya da parçaya bağlıdır; tek başına alt satıra
    düşmez."""
    birimler: list[list[tuple[str, object]]] = []
    for x in parcalar:
        if x.alan:
            birimler.append([("alan", x)])
            continue
        for kelime in x.metin.split():
            if kelime in NOKTALAMA and birimler:
                son = birimler[-1]
                if son[-1][0] == "kelime" and len(son) == 1:
                    son[-1] = ("kelime", son[-1][1] + kelime)
                else:
                    son.append(("kelime", kelime))
            else:
                birimler.append([("kelime", kelime)])
    return birimler
