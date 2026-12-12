"""Ret, açma ve uyarı kartlarının içeriği (arayüz dışı; Streamlit kullanmaz).

    ret_icerigi(k, pl)          -> RetIcerigi(baslik, neden, ornekler)
    acma_icerigi(k, pl)         -> AcmaIcerigi(parcalar, ornek)
    supheli_uyari(plan, pl)     -> Uyari(baslik, neden, oneri_etiketi, oneri_plani) | None
    plandan_komut(plan, pl)     -> kuralların aynı plana çevirdiği Türkçe komut | None
"""
from __future__ import annotations

import copy
import difflib
from dataclasses import dataclass, field, replace

import pandas as pd

from nlu.schema import AnalizPlani, Filtre, Islem
from nlu.secim import PARCALAR, RET, RP, Karar
from ortak.metin import tr_kucuk_harf
from ui.cumle import baslik_filtresi
from ui.ornekler import PERIYOT_GORE, ornek_komutlar

# --- ret -----------------------------------------------------------------------------------------------------
RET_BASLIGI = {
    "tahmin": "Bu bir tahmin isteği",
    "tabloda_yok": "İstenen bilgi bu tabloda yok",
    "veri_degistirme": "Veriyi değiştiremem",
    "anlamsiz": "Komuttan bir analiz isteği çıkaramadım",
    "": "Bu komutu bu tabloyla yapamıyorum",
}
RET_NEDENI = {
    "tahmin": "Tablo yalnız geçmiş kayıtları içeriyor; ileriye dönük tahmin yapmıyorum. Geçmiş dönemleri "
              "sorabilirsiniz.",
    "tabloda_yok": "Komutta geçen bilgiye karşılık gelen bir sütun ya da değer bulamadım.",
    "veri_degistirme": "Satır silmek, eklemek ya da değer düzeltmek bu sistemin işi değil; yalnız okuyup "
                       "hesaplıyorum. Dosyanızın kendisi değişmez.",
    "anlamsiz": "Komutta bir hesap (toplam, ortalama, sayım…) ya da tablodaki bir sütun göremedim.",
    "": "Adayların hiçbiri bu komut için tabloda çalışan bir plan kurmadı.",
}


@dataclass
class RetIcerigi:
    baslik: str
    neden: str
    ornekler: list[str]
    sutunlar: list[str] = field(default_factory=list)      # "tabloda yok" nedeninde tablodaki sütunlar


def ret_icerigi(k: Karar, pl) -> RetIcerigi:
    neden = k.ret_nedeni if k.ret_nedeni in RET_NEDENI else ""
    metin = RET_NEDENI[neden]
    if k.cevaplar.get(RP) == RET:
        metin = "Sorduğumda bu komutu yapmamamı seçtiniz."
    ornekler = ornek_komutlar(pl.profil, pl.roller, n=3)
    if neden == "tahmin":                                   # zamana göre örnek öne
        ornekler.sort(key=lambda o: " göre " not in o)
    return RetIcerigi(RET_BASLIGI[neden], metin, ornekler[:2],
                      list(pl.profil.df.columns) if neden == "tabloda_yok" else [])


# --- açma ------------------------------------------------------------------------------------------------------
PARCA_ADI = {RP: "yapılıp yapılmayacağı", "işlem": "hesap", "ölçü": "sütun", "grup": "gruplama", "filtre": "filtre"}
ISLEM_KELIMESI = {Islem.TOPLAM: "toplam", Islem.ORTALAMA: "ortalama", Islem.MEDYAN: "medyan"}


@dataclass
class AcmaIcerigi:
    parcalar: list[tuple[str, list[str]]]       # [(parça adı, adayların farklı değerleri)]
    ornek: str | None


def acma_icerigi(k: Karar, pl) -> AcmaIcerigi:
    from ui.oturum import karar_izi, taban_plan
    iz = karar_izi(k)
    parcalar = []
    for pc in k.sorulan or iz.ayrisan:
        degerler = list(dict.fromkeys(v for v in iz.oylar.get(pc, {}).values() if v not in ("okunamadı",)))
        parcalar.append((PARCA_ADI.get(pc, pc), degerler))
    taban = taban_plan(k)
    ornek = plandan_komut(taban, pl) if taban is not None else None
    if ornek is None:
        ornekler = ornek_komutlar(pl.profil, pl.roller, n=1)
        ornek = ornekler[0] if ornekler else None
    return AcmaIcerigi(parcalar, ornek)


def _komut_metni(p: AnalizPlani, pl) -> str | None:
    i = p.islem
    if i is Islem.SAYIM:
        govde = f"her {p.boyut} için kaç kayıt var" if p.boyut else "kaç kayıt var"
        on = ""
    elif i is Islem.ILISKI and p.olcu and p.olcu2:
        return f"{p.olcu2} ile {p.olcu} arasındaki ilişki"
    elif i is Islem.DAGILIM and (p.olcu or p.boyut):
        govde, on = f"{p.olcu or p.boyut} sütununun dağılımı", ""
    elif i in ISLEM_KELIMESI and p.olcu:
        govde = f"{ISLEM_KELIMESI[i]} {p.olcu}"
        on = f"{p.boyut} bazında " if p.boyut else ""
    else:
        return None
    if p.zaman is not None:
        if p.zaman.periyot.value not in PERIYOT_GORE or len(pl.tarih_sutunlari) != 1:
            return None
        on += f"{PERIYOT_GORE[p.zaman.periyot.value]} göre "
    filtre = ""
    for f in p.filtreler:
        if f.op != "==" or not isinstance(f.deger, str):
            return None
        filtre += f"{f.sutun} {f.deger} olan satırlarda "
    son = ""
    if p.siralama is not None:
        son = f", {'büyükten küçüğe' if p.siralama.yon == 'azalan' else 'küçükten büyüğe'}"
        son += f" ilk {p.siralama.n}" if p.siralama.n else ""
    return filtre + on + govde + son


def _ayni(a: AnalizPlani, b: AnalizPlani) -> bool:
    def anahtar(p):
        d = p.to_dict()
        return {x: d.get(x) for x in ("islem", "olcu", "olcu2", "boyut", "zaman", "filtreler", "siralama", "pay")}
    return anahtar(a) == anahtar(b)


def plandan_komut(plan: AnalizPlani, pl) -> str | None:
    """Planı yazıya çevirir; yalnız kuralların yazıyı yine aynı plana çevirdiği durumda döner (örnek komut
    kullanıcıya önerildiğinde aynı sonucu versin)."""
    metin = _komut_metni(plan, pl)
    if metin is None:
        return None
    try:
        geri = pl.planla(metin).plan
    except Exception:                                       # noqa: BLE001 (öneri yalnızca; olmazsa önerilmez)
        return None
    return metin if geri is not None and _ayni(geri, plan) else None


# --- sonuç kontrolü uyarısı ---------------------------------------------------------------------------------
@dataclass
class Uyari:
    baslik: str
    neden: str
    oneri_etiketi: str = ""
    oneri_plani: AnalizPlani | None = None


def _satir_sayisi(df: pd.DataFrame, f: Filtre) -> int | None:
    from data.executor import calistir
    try:
        return calistir(df, AnalizPlani(islem=Islem.SAYIM, filtreler=[f])).deger
    except Exception:                                       # noqa: BLE001
        return None


def _yakin_deger(df: pd.DataFrame, f: Filtre):
    """Metin filtresinde, yazılan değere en çok benzeyen tablodaki değer (büyük-küçük harf ve yazım farkı)."""
    if f.op not in ("==", "!=") or not isinstance(f.deger, str) or f.sutun not in df.columns:
        return None
    degerler = [str(v) for v in pd.unique(df[f.sutun].dropna())]
    ara = tr_kucuk_harf(f.deger)
    kucuk = {tr_kucuk_harf(v): v for v in degerler}
    if ara in kucuk and kucuk[ara] != f.deger:
        return kucuk[ara]
    yakin = difflib.get_close_matches(ara, list(kucuk), n=1, cutoff=0.6)
    return kucuk[yakin[0]] if yakin and kucuk[yakin[0]] != f.deger else None


def supheli_uyari(plan: AnalizPlani, pl, tablo: pd.DataFrame) -> Uyari | None:
    """Sonuç kontrolü (nlu/secim.py Yurutucu.supheli) uyarısının ayrıntısı: neden ve bir öneri."""
    df = pl.profil.df
    n = len(df)
    for i, f in enumerate(plan.filtreler):                  # tek başına hiçbir satırın uymadığı filtre
        if _satir_sayisi(df, f) == 0:
            neden = f"“{baslik_filtresi(f)}” koşuluna uyan satır yok."
            if (yakin := _yakin_deger(df, f)) is not None:
                yeni = _filtreli(plan, i, replace(f, deger=yakin))
                return Uyari("Uyarı: sonuç boş", neden + f" Tabloda “{yakin}” var.", f"“{yakin}” ile dene", yeni)
            return Uyari("Uyarı: sonuç boş", neden, "Bu filtreyi kaldır", _filtreli(plan, i, None))
    if tablo is None or tablo.empty:
        if not plan.filtreler:
            return Uyari("Uyarı: sonuç boş", "Hesaplanacak değer kalmadı.")
        return Uyari("Uyarı: sonuç boş", "Filtrelerin hepsine birden uyan satır yok.",
                     "Filtreleri kaldır", _kopya(plan, filtreler=[]))
    for i, f in enumerate(plan.filtreler):                  # bütün satırların uyduğu filtre
        if _satir_sayisi(df, f) == n:
            # Bütün satırların uyduğu filtre bir bilgidir, hata değil: başka bir değer önerilmez (kullanıcının
            # istemediği bir sonuca götürür); yalnız filtreyi kaldırmak önerilir.
            neden = (f"“{baslik_filtresi(f)}” koşulunu {n:,} satırın hepsi sağlıyor".replace(",", ".")
                     + "; filtre sonucu değiştirmedi.")
            return Uyari("Uyarı: filtre etkisiz", neden, "Bu filtreyi kaldır", _filtreli(plan, i, None))
    if plan.filtreler:
        return Uyari("Uyarı: filtre etkisiz",
                     "Filtreler sonucu değiştirmedi; komutu doğru anladığımdan emin değilim.")
    return None


def _kopya(plan: AnalizPlani, **alanlar) -> AnalizPlani:
    return replace(copy.deepcopy(plan), uyarilar=[], **alanlar)


def _filtreli(plan: AnalizPlani, i: int, yeni: Filtre | None) -> AnalizPlani:
    filtreler = [f for f in plan.filtreler]
    if yeni is None:
        del filtreler[i]
    else:
        filtreler[i] = yeni
    return _kopya(plan, filtreler=filtreler)


__all__ = ["RetIcerigi", "ret_icerigi", "AcmaIcerigi", "acma_icerigi", "plandan_komut", "Uyari", "supheli_uyari",
           "PARCALAR"]
