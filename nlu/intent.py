"""Niyet / işlem çıkarımı (Faz 1e): işlem, sıralama ve açıkça istenen grafik türü.

Şimdilik yalnız kurallar (karakter n-gram TF-IDF sınıflandırıcı 7. adıma ertelendi).

    Kelime                                        Sonuç
    toplam, ortalama, min, maks                   işlem
    medyan, ortanca                               medyan (K3)
    standart sapma, std; "sapma" tek başına       standart sapma (K3); tek "sapma" yalnız tablodaki hiçbir
                                                  sütunun adında geçmiyorsa ("Bütçe Sapması" olabilir)
    kaç / "X sayısı" (X sütun değilse, Karar 3a)  sayım ("abone sayısı" bir sütunsa ölçüdür: 1b eşleştirir)
    dağılım                                       dağılım
    değişim, trend, seyir, gidişat, zamanla       eğilim (yalnız "aylık" eğilim DEĞİLDİR: periyottur, Karar 4a)
    ilişki, korelasyon, "X ile Y" (iki ölçü)      ilişki
    listele, liste                                liste
    en çok / en yüksek                            boyut varsa azalan sıralama, yoksa maks (Karar 2a)
    en az / en düşük                              boyut varsa artan sıralama, yoksa min
    ilk 5, en çok satan 5 şehir, son 3            sıralamanın n'si
    hangi X, tekil X ("en az tüketen ilçe")       yalnız birinci (n=1); çoğul ya da "göre" ise hepsi sıralı
    en pahalı 5 (gruplama yok)                    sıralı ilk 5 satır (liste); "en az 15" ise eşiktir
    listele + gruplama + en çok                   "göster" anlamında, işlem değil
    pasta, çizgi, sütun grafik, histogram...      istenen grafik

İşlem söylenmemişse (Karar 1b) komut belirsizdir: ölçü varsa toplam çalıştırılır, ortalama ve sayım seçenek
olarak sunulur ("Bunu mu demek istediniz?"); ölçü yoksa yalnız sayım mümkündür, seçenek sunulmaz.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import TYPE_CHECKING

from nlu.case_roles import BOYUT, KARSILASTIRMA, OLCU, SAYILAN, RolIpucu
from nlu.normalizer import SAYI, Token
from nlu.schema import Grafik, Islem, Siralama
from nlu.sozluk import KAYNAKLAR
from nlu.stemmer import ARAC, BULUNMA, COGUL
from ortak.metin import ascii_katla, tr_kucuk_harf

if TYPE_CHECKING:
    from collections.abc import Iterable

    from nlu.column_matcher import Eslesme
    from nlu.zaman import ZamanIfadesi

# Kökler Türkçe karaktersiz yazılır
ISLEM_KELIMELERI = {
    "toplam": (Islem.TOPLAM, 0.95), "topla": (Islem.TOPLAM, 0.95),
    "ortalama": (Islem.ORTALAMA, 0.95), "ort": (Islem.ORTALAMA, 0.9),
    "minimum": (Islem.MIN, 0.95), "min": (Islem.MIN, 0.95),
    "maksimum": (Islem.MAKS, 0.95), "maks": (Islem.MAKS, 0.95),
    "medyan": (Islem.MEDYAN, 0.95), "ortanca": (Islem.MEDYAN, 0.95), "std": (Islem.STD_SAPMA, 0.95),
    "dagilim": (Islem.DAGILIM, 0.9),
    "egilim": (Islem.EGILIM, 0.9), "degisim": (Islem.EGILIM, 0.9), "trend": (Islem.EGILIM, 0.9),
    "seyir": (Islem.EGILIM, 0.9), "gidisat": (Islem.EGILIM, 0.9),
    "iliski": (Islem.ILISKI, 0.95), "korelasyon": (Islem.ILISKI, 0.95), "etki": (Islem.ILISKI, 0.9),
    "liste": (Islem.LISTE, 0.9), "listele": (Islem.LISTE, 0.9),
    "pay": (Islem.TOPLAM, 0.6), "oran": (Islem.TOPLAM, 0.6),
}
# K3: "standart sapma" ve "std" her zaman standart sapmadır; tek başına "sapma" yalnız sütun adlarında geçmiyorsa
SAPMA_KOKU, STANDART_KOKU = "sapma", "standart"
P_SAPMA = 0.9
SAYIM_KELIMELERI = {"sayi", "sayim", "adet"}      # sütun adının parçası değilse sayım (Karar 3a)
P_KAC = 0.9
P_SAYI_KELIMESI = 0.85
P_KAC_OLCU = 0.9                # kaç adet satıldı: Satış Adedi toplamı (D5)
P_SAYILAN = 0.85
P_ZAMANLA = 0.85
P_EN_COK_MAKS = 0.85            # en yüksek maaş (boyut yok)
P_IKI_OLCU = 0.7                # satış tutarı ile adet
P_DAGILIM_GRAFIGI = 0.95        # dağılım grafiği + iki sayısal sütun ("dağılım" kelimesinin 0.9'unu geçer)
P_VARSAYILAN = 0.5              # işlem belirtilmedi (Karar 1b)
P_OLCU_YOK = 0.7                # ölçü yok: yalnız sayım
P_EN_COK_AD = 0.88              # 1. grup kural C: "en çok hasta yatan klinik" -> sayım (karar 2a, 2026-12-07)
MIKTAR_KELIMELERI = {"cok", "fazla", "az"}
# sıfat-fiil (fiil, ad değil): satan, ödenen, gelen, yatmış, alınan, verdiği
YARDIMCI_FIILLER = ("et", "ed", "ol", "yap", "kil")     # "ziyaret edilen", "tercih edilmiş": ad fiilin parçası
SIFAT_FIIL = re.compile(r"([ae]n|y[ae]n|m[iıuü]s|d[iıuü]g[iıuü]|t[iıuü]g[iıuü])(l[ae]r)?$")

COK_KELIMELERI = {"cok", "fazla", "yuksek", "buyuk", "uzun", "pahali"}
AZ_KELIMELERI = {"az", "dusuk", "kucuk", "kisa", "ucuz"}
ESIK_KELIMELERI = {"cok", "fazla", "az"}        # "en az 15 adet": sayı eşiktir (karşılaştırma), ilk N değil
HANGI_KELIMELERI = {"hangi", "hangisi"}
GORE_KELIMELERI = {"gore", "bazinda", "basina"}
YON_KELIMELERI = {"azalan": "azalan", "artan": "artan"}

GRAFIK_GUCLU = {"pasta": Grafik.PASTA, "histogram": Grafik.HISTOGRAM, "cizgi": Grafik.CIZGI,
                "cubuk": Grafik.SUTUN, "serpme": Grafik.DAGILIM}
GRAFIK_ZAYIF = {"sutun": Grafik.SUTUN, "dilim": Grafik.PASTA, "tablo": Grafik.TABLO, "nokta": Grafik.DAGILIM,
                "kart": Grafik.SAYI}
GRAFIK_ARDINDAN = {"grafik", "cizelge", "olarak", "halinde", "seklinde", "biciminde"}


@dataclass
class Niyet:
    islem: Islem
    guven: float
    kanit: str
    kaynak: str = "kural"                       # "kural" | "varsayilan" | "siniflandirici" (7. adım)
    belirsiz: bool = False
    alternatifler: list[Islem] = field(default_factory=list)    # "Bunu mu demek istediniz?" seçenekleri
    siralama: Siralama | None = None
    istenen_grafik: Grafik | None = None
    notlar: list[str] = field(default_factory=list)            # diğer kanıtlar (açıklama ve hata analizi)
    olcu_parcalari: tuple[str, ...] = ()        # fiilin ölçüsü: "satılan" -> adet, miktar... (D5)
    kac_genel_olcu: bool = False                # "kaç kişi" + tablodaki tek, adsız ölçü: toplamı (D5)


@lru_cache(maxsize=1)
def _sayim_bilgisi() -> tuple[tuple[str, ...], frozenset[str], frozenset[str]]:
    """(sayılabilir sütun parçaları, adsız ölçü adları, kişi/adet birim kelimeleri) - resources/birimler.json."""
    veri = json.loads((KAYNAKLAR / "birimler.json").read_text(encoding="utf-8"))
    birim = veri["birimler"]
    return (tuple(veri["sayim_sutunu_parcalari"]), frozenset(veri["genel_olcu_adlari"]),
            frozenset(birim["kisi"]["kelimeler"]) | frozenset(birim["adet"]["kelimeler"]))


def sayilabilir_sutun(sutun: str) -> bool:
    """Adı bir sayıyı söyleyen ölçü: Satış Adedi, passanger_cnt, gaz_abone_sayisi."""
    return any(p in ascii_katla(sutun) for p in _sayim_bilgisi()[0])


def genel_olcu(sutun: str) -> bool:
    """Adı ne ölçtüğünü söylemeyen ölçü: Değer, Value."""
    from nlu.sozluk import sutun_adi_kelimeleri
    kelimeler = {ascii_katla(k) for k in sutun_adi_kelimeleri(sutun)}
    return bool(kelimeler) and kelimeler <= _sayim_bilgisi()[1]


@lru_cache(maxsize=1)
def ustunluk_sifatlari() -> dict[str, tuple[str, tuple[str, ...]]]:
    """resources/ustunluk.json: sıfat başı -> (yön, ölçü sütunu parçaları): "pahalı" -> azalan, fiyat/tutar..."""
    veri = json.loads((KAYNAKLAR / "ustunluk.json").read_text(encoding="utf-8"))["sifatlar"]
    return {k: (v["yon"], tuple(v["sutun_parcalari"])) for k, v in veri.items()}


def _ustunluk(t: Token | None) -> tuple[str, tuple[str, ...]] | None:
    y = ascii_katla(t.yuzey.split("'")[0]) if t is not None else ""
    return next((v for k, v in ustunluk_sifatlari().items() if y.startswith(k)), None)


@lru_cache(maxsize=1)
def fiil_olculeri() -> dict[str, tuple[str, ...]]:
    """resources/fiil_olculeri.json: fiil başı -> ölçü sütunu parçaları ("satıl" -> adet, miktar...)."""
    veri = json.loads((KAYNAKLAR / "fiil_olculeri.json").read_text(encoding="utf-8"))["fiiller"]
    return {k: tuple(v) for k, v in veri.items()}


def _fiil_olcusu(tokenler: list[Token], sutunda: set[int]) -> tuple[str, tuple[str, ...]] | None:
    """'kaç ürün satıldı' -> ('satıldı', adet parçaları). Sütun/değer adının parçası olan kelimeler sayılmaz."""
    for i, t in enumerate(tokenler):
        yazi = ascii_katla(t.yuzey.split("'")[0])
        if i not in sutunda and (p := next((v for k, v in fiil_olculeri().items() if yazi.startswith(k)), None)):
            return t.yuzey, p
    return None


def _kac_genel_olcu(tokenler: list[Token], sutunda: set[int], olcu_sutunlari: set[str]) -> bool:
    """'2023'te kaç kişi ziyaret etti': 'kaç' + kişi/ziyaretçi/adet (bir sütuna eşleşmemiş) ve tablodaki tek ölçü
    adsız ('Değer'): satırlar değil o ölçü sayılır. Kararı plan kurucu verir (uyarı + sayım seçeneği)."""
    if len(olcu_sutunlari) != 1 or not genel_olcu(next(iter(olcu_sutunlari))):
        return False
    birimler = _sayim_bilgisi()[2]
    return any(_kok(t) == "kac" and i + 1 not in sutunda and _kok(_al(tokenler, i + 1)) in birimler
               for i, t in enumerate(tokenler))


def _kok(t: Token | None) -> str:
    return ascii_katla(t.kok) if t is not None else ""


def _al(t: list[Token], i: int) -> Token | None:
    return t[i] if 0 <= i < len(t) else None


def _eksiz_sayi(tokenler: list[Token], disarida: set[int], bas: int = 0) -> int | None:
    """bas'tan itibaren ilk eksiz, zaman/karşılaştırma dışı küçük tam sayı ("en pahalı 5", "en çok satan 3")."""
    for i in range(bas, len(tokenler)):
        t = tokenler[i]
        if (t.tur == SAYI and not t.ekler and i not in disarida
                and t.deger and t.deger == int(t.deger) and t.deger <= 1000):
            return int(t.deger)
    return None


def _tekil_boyut(tokenler: list[Token], rol_ipuclari: list[RolIpucu], olcu_sutunlari: set[str]) -> str | None:
    """Gruplama sütununu anan kelime tekil ve 'göre/bazında' kalıbında değilse o ifade ("en az tüketen ilçe",
    "en çok bahşiş bırakılan şubeyi"); yoksa None."""
    for r in rol_ipuclari:
        if r.rol != BOYUT or r.sutun in olcu_sutunlari:
            continue
        son = tokenler[r.bit - 1]
        if COGUL in son.ek_turleri or _kok(_al(tokenler, r.bit)) in GORE_KELIMELERI:
            continue
        return r.ifade
    return None


def sayim_kelimesi_mi(e: Eslesme, tokenler: list[Token], eslesmeler: list[Eslesme]) -> bool:
    """Karar 3a: "sayısı" tek başına yalnız sütun adının baş kelimesine benzediği için eşleştiyse
    ("kayıt sayısı" ~ gaz_abone_sayisi) sütun değil, sayım kelimesidir. Sütun adının tamamı / eş anlamlısı
    eşleşmişse ya da hemen önündeki kelime aynı sütunun niteleyicisiyse ("abone sayısı" ~ gaz_abone_sayisi)
    ölçüdür."""
    from nlu.column_matcher import BAS
    if not (e.bit - e.bas == 1 and _kok(tokenler[e.bas]) in SAYIM_KELIMELERI and e.secilen.kanitlar[0].tur == BAS):
        return False
    sutunlari = {a.sutun for a in [e.secilen, *e.alternatifler]}
    onceki = next((x for x in eslesmeler if x.bit == e.bas), None)
    return onceki is None or not ({a.sutun for a in [onceki.secilen, *onceki.alternatifler]} & sutunlari)


def niyet_bul(tokenler: list[Token], eslesmeler: list[Eslesme], rol_ipuclari: list[RolIpucu],
              zamanlar: list[ZamanIfadesi], olcu_sutunlari: set[str] = frozenset(),
              yogun_sutunlar: set[str] = frozenset(), sutun_adlari: Iterable[str] = ()) -> Niyet:
    """olcu_sutunlari: ana rolü ölçü olan sütunlar (1d). "Satış tutarını satış adedine göre dağılım grafiği":
    1c ikinci ölçüyü 'göre' yüzünden boyut sayar; burada iki sayısal sütun olarak görülür (ilişki).
    sutun_adlari: tablodaki bütün sütunlar; tek başına "sapma" yalnız hiçbirinin adında geçmiyorsa işlemdir (K3)."""
    sapma_sutunda = any(SAPMA_KOKU in ascii_katla(tr_kucuk_harf(str(s))) for s in sutun_adlari)
    sutunda = {i for e in eslesmeler if not sayim_kelimesi_mi(e, tokenler, eslesmeler) for i in range(e.bas, e.bit)}
    zamanda = {i for z in zamanlar for i in range(z.bas, z.bit)}
    karsilastirmada = {i for r in rol_ipuclari if r.rol == KARSILASTIRMA for i in range(r.bas, r.bit + 2)}
    esik_sutunlari = {r.sutun for r in rol_ipuclari if r.rol == KARSILASTIRMA}
    # D5: 'kaç'tan sonraki iki kelimedeki sayılabilir ölçü: "kaç adet", "kaç yolcu" (eşik sütunu değilse:
    # "satış adedi 10'dan fazla olan kaç kayıt" sayımdır)
    kac_olculeri = {r.bas: r for r in rol_ipuclari
                    if r.rol == OLCU and sayilabilir_sutun(r.sutun) and r.sutun not in esik_sutunlari}
    olculer = [r for r in rol_ipuclari if r.rol == OLCU]
    sayisal_sutunlar = {r.sutun for r in rol_ipuclari if r.rol in (OLCU, BOYUT) and r.sutun in olcu_sutunlari}
    sayisal_sutunlar |= {r.sutun for r in olculer}
    boyut_var = any(r.rol == BOYUT and r.sutun not in olcu_sutunlari for r in rol_ipuclari)
    notlar: list[str] = []
    fiil = None if olculer else _fiil_olcusu(tokenler, sutunda)      # "kaç ürün satıldı" -> adet (D5)

    # 1. İşlem adayları: (puan, sıra, işlem, kanıt)
    adaylar: list[tuple[float, int, Islem, str]] = []
    for i, t in enumerate(tokenler):
        kok = _kok(t)
        if kok == "zaman" and ARAC in t.ek_turleri:     # "zamanla": eş anlamlısı Tarih sütunu olsa da
            adaylar.append((P_ZAMANLA, i, Islem.EGILIM, "'zamanla' kelimesi"))
            continue
        if (kok == SAPMA_KOKU and _kok(_al(tokenler, i - 1)) in (STANDART_KOKU, "std")
                and i - 1 not in sutunda):
            # "standart sapma" her zaman işlemdir (karar 2026-12-09): "sapması" yalnız başına "Bütçe Sapması"na
            # eşleşmiş olsa da. Sütunun adı "Standart Sapma" ise eşleşme iki kelimeyi de kapsar, sütun kazanır.
            adaylar.append((ISLEM_KELIMELERI["std"][1], i, Islem.STD_SAPMA,
                            f"'{tokenler[i - 1].yuzey} {t.yuzey}' kelimeleri"))
            continue
        if i in sutunda:
            continue                                   # "abone sayısı" sütunun adı: işlem kelimesi değil
        if ascii_katla(t.yuzey).endswith(("dikca", "dukca", "tikca", "tukca", "dikce", "dukce", "tikce", "tukce"))                 and len(sayisal_sutunlar) >= 2:
            adaylar.append((P_IKI_OLCU, i, Islem.ILISKI, f"'{t.yuzey}': biri arttıkça diğeri (ilişki)"))
            continue
        if kok == "toplam" and _kok(_al(tokenler, i + 1)) == "kac":
            continue                                   # "toplam kaç satış var": 'kaç' karar verir (sayım)
        if kok in ISLEM_KELIMELERI:
            islem, puan = ISLEM_KELIMELERI[kok]
            adaylar.append((puan, i, islem, f"'{t.yuzey}' kelimesi"))
        elif kok == SAPMA_KOKU and not sapma_sutunda:     # tek başına "sapma" ("standart sapma" yukarıda)
            adaylar.append((P_SAPMA, i, Islem.STD_SAPMA, f"'{t.yuzey}' kelimesi (sütun adlarında yok)"))
        elif kok == "kac":
            sonraki = kac_olculeri.get(i + 1) or kac_olculeri.get(i + 2)
            if sonraki is not None:                                              # kaç adet, kaç yolcu
                adaylar.append((P_KAC_OLCU, i, Islem.TOPLAM,
                                f"'{t.yuzey} {sonraki.ifade}': {sonraki.sutun} sütununun toplamı"))
            elif fiil is not None:                                               # kaç ürün satıldı
                adaylar.append((P_KAC_OLCU, i, Islem.TOPLAM, f"'{t.yuzey}' + '{fiil[0]}': satılan miktar toplanır"))
            else:
                adaylar.append((P_KAC, i, Islem.SAYIM, f"'{t.yuzey}' kelimesi"))
        elif kok in SAYIM_KELIMELERI:
            onceki = next((r for r in olculer if r.bit == i), None)
            if onceki is not None and onceki.sutun in esik_sutunlari:
                continue                               # "ziyaretçi sayısı 1 milyonu geçen": eşiğin sütun adı
            if onceki is not None and (sayilabilir_sutun(onceki.sutun) or genel_olcu(onceki.sutun)):
                adaylar.append((P_SAYI_KELIMESI, i, Islem.TOPLAM,           # müzelerin ziyaretçi sayısı -> Değer
                                f"'{onceki.ifade} {t.yuzey}': {onceki.sutun} sütununun toplamı"))
            elif fiil is not None:                                           # satılan kitap sayısı
                adaylar.append((P_SAYI_KELIMESI, i, Islem.TOPLAM, f"'{fiil[0]} ... {t.yuzey}': miktar toplanır"))
            else:
                adaylar.append((P_SAYI_KELIMESI, i, Islem.SAYIM,
                                f"'{t.yuzey}' bir sütun adı değil: satırlar sayılır"))
    for r in rol_ipuclari:
        if r.rol == SAYILAN:
            adaylar.append((P_SAYILAN, r.bas, Islem.SAYIM, f"{r.ifade}: {r.kanit}"))

    # İki ölçü "ile" bağlıysa ve başka işlem yoksa ilişki: "satış tutarı ile satış adedi". "ve" ilişki değildir
    # ("toplam tutar ve bahşiş": iki ölçü; kurallar kurmaz, plana yerleşmeyen ölçü modele gider; karar
    # 2026-12-09); "ve" ile ilişki ancak "ilişki / korelasyon / etki" kelimesiyle (ISLEM_KELIMELERI).
    for a, b in zip(olculer, olculer[1:]):
        arada = [_kok(x) for x in tokenler[a.bit:b.bas]]
        if arada == ["ile"] and a.sutun != b.sutun:
            adaylar.append((P_IKI_OLCU, a.bas, Islem.ILISKI, f"iki sayısal sütun: {a.ifade} {arada[0]} {b.ifade}"))
    # "dağılım grafiği" + iki sayısal sütun: serpme grafik, yani ilişki
    for i, t in enumerate(tokenler):
        if (_kok(t) == "dagilim" and _kok(_al(tokenler, i + 1)) in ("grafik", "cizelge")
                and len(sayisal_sutunlar) >= 2):
            adaylar.append((P_DAGILIM_GRAFIGI, i, Islem.ILISKI,
                            f"dağılım grafiği + iki sayısal sütun ({', '.join(sorted(sayisal_sutunlar))})"))

    # 2. "en çok / en az": sıralama ya da maks/min (Karar 2a). Soru kalıbında "daha çok" da aynıdır:
    #    "kayıp kargolar daha çok hangi firmada"
    hangi_var = any(_kok(t) in HANGI_KELIMELERI for t in tokenler)
    siralama: Siralama | None = None
    ustunluk_parcalari: tuple[str, ...] = ()
    for i, t in enumerate(tokenler):
        if (_kok(t) != "en" and not (_kok(t) == "daha" and hangi_var)) or i in karsilastirmada:
            continue                                   # "en az 15 adet": eşik (karşılaştırma), sıralama değil
        s = _al(tokenler, i + 1)
        # kök bulucu "uzun"u uz+un sanabilir: yazılışa da bakılır
        sonraki = next((k for k in (_kok(s), ascii_katla(s.yuzey) if s else "")
                        if k in COK_KELIMELERI | AZ_KELIMELERI), _kok(s))
        yon = "azalan" if sonraki in COK_KELIMELERI else "artan" if sonraki in AZ_KELIMELERI else None
        if (ust := _ustunluk(s)) is not None and not olculer:
            # "en pahalı 5 satış", "en yaşlı hasta": sıfat ölçünün türünü söyler (dış paket KS 4)
            yon, ustunluk_parcalari = ust
            sonraki = "pahali" if yon == "azalan" else "ucuz"
            notlar.append(f"'{t.yuzey} {s.yuzey}': ölçü adında {'/'.join(ustunluk_parcalari[:3])}...")
        if yon is None:
            continue
        ifade = f"{t.yuzey} {tokenler[i + 1].yuzey}"
        ad = _al(tokenler, i + 2)
        ardindan = _al(tokenler, i + 3)
        tek_genel = len(olcu_sutunlari) == 1 and genel_olcu(next(iter(olcu_sutunlari)))
        if (sonraki in MIKTAR_KELIMELERI and _kok(t) == "en" and ad is not None and ad.tur == "kelime"
                and i + 2 not in sutunda | zamanda and ardindan is not None
                and not ascii_katla(ardindan.yuzey).startswith(YARDIMCI_FIILLER)   # birleşik fiil
                # "en çok gaz tüketen": sayılabilir ölçü anıldı, o toplanır. Yoğun ölçü (süre, fiyat) "en çok
                # hasta yatmış"ın cevabı olamaz: sayılan yine hastalardır
                and not any(r.sutun not in yogun_sutunlar for r in olculer)
                and not tek_genel                     # satırlar özet: tek genel ölçü (Değer) sayıyı tutar
                and not SIFAT_FIIL.search(ascii_katla(ad.yuzey)) and not _bilinen_kelime(ad)):
            # "en çok hasta yatan klinik", "en çok kaydı olan kişi": sütun olmayan ad sayılan şeydir (kural C)
            adaylar.append((P_EN_COK_AD, i + 2, Islem.SAYIM,
                            f"'{ifade} {ad.yuzey}': '{ad.yuzey}' bir sütun değil, kayıtlar sayılır"))
        if boyut_var:
            siralama = siralama or Siralama(yon)
            notlar.append(f"'{ifade}' + gruplama: {yon} sıralama")
            continue
        n_satir = None if sonraki in ESIK_KELIMELERI else _eksiz_sayi(tokenler, zamanda | karsilastirmada, i + 2)
        if n_satir:                                    # "en pahalı 5 satış": sıralı ilk N satır
            siralama = Siralama(yon, n_satir)
            adaylar.append((P_EN_COK_MAKS, i, Islem.LISTE, f"'{ifade} {n_satir}' (gruplama yok): ilk {n_satir} satır"))
        else:
            islem = Islem.MAKS if yon == "azalan" else Islem.MIN
            adaylar.append((P_EN_COK_MAKS, i, islem, f"'{ifade}' (gruplama yok)"))

    # 3. ilk N / son N / sırala / azalan-artan
    n = None
    for i, t in enumerate(tokenler):
        kok = _kok(t)
        if kok in ("ilk", "son") and i not in zamanda:
            sayi = _al(tokenler, i + 1)
            if sayi is not None and sayi.tur == SAYI and sayi.deger and sayi.deger == int(sayi.deger):
                n = int(sayi.deger)
                yon = "azalan" if kok == "ilk" else "artan"
                siralama = Siralama(siralama.yon if siralama else yon, n)
                notlar.append(f"'{t.yuzey} {sayi.yuzey}': ilk {n}")
        elif kok in YON_KELIMELERI:
            siralama = Siralama(YON_KELIMELERI[kok], siralama.n if siralama else None)
            notlar.append(f"'{t.yuzey}' sıralama")
        elif kok == "sirala" and siralama is None:
            siralama = Siralama("azalan")
            notlar.append("'sırala' (yön belirtilmedi: azalan)")
    if siralama is not None and siralama.n is None:
        # "en çok satış yapılan 5 şehir": eksiz, zaman/karşılaştırma dışı tam sayı
        if (n_ := _eksiz_sayi(tokenler, zamanda | karsilastirmada)) is not None:
            siralama = Siralama(siralama.yon, n_)
            notlar.append(f"ilk {n_}")
    if siralama is not None and siralama.n is None and boyut_var:
        # Tekil/çoğul (Karar a): "hangi ilçe", "en az tüketen ilçe" -> yalnız birinci;
        # "ilçelere göre", "en çok tüketen ilçeler" -> hepsi sıralı
        tekil = _tekil_boyut(tokenler, rol_ipuclari, olcu_sutunlari)
        if hangi_var or tekil:
            siralama = Siralama(siralama.yon, 1)
            notlar.append("'hangi' sorusu: yalnız birinci" if hangi_var else f"tekil '{tekil}': yalnız birinci")
    if siralama is not None and boyut_var and siralama.n in (None, 1):
        # "en çok bahşiş bırakılan şubeyi listele": gruplama varken 'listele' yalnız 'göster' demektir
        liste_kaniti = [a for a in adaylar if a[2] is Islem.LISTE]
        if liste_kaniti:
            adaylar = [a for a in adaylar if a[2] is not Islem.LISTE]
            notlar.append(f"{liste_kaniti[0][3]} gruplamayla birlikte: 'göster' anlamında, işlem değil")

    # "kişi sayılarını listele", "hasta sayısını göster": sayı kelimesi sayımı söyler; 'listele' yalnız 'göster'
    # demektir, satır listesi değil (karar 2026-12-09)
    if any(a[0] == P_SAYI_KELIMESI and a[2] is Islem.SAYIM for a in adaylar):
        liste_fiili = [a for a in adaylar if a[2] is Islem.LISTE and _kok(tokenler[a[1]]) in ("listele", "liste")]
        if liste_fiili:
            adaylar = [a for a in adaylar if a not in liste_fiili]
            notlar.append(f"{liste_fiili[0][3]} sayı kelimesiyle birlikte: 'göster' anlamında, işlem değil")

    # 4. İstenen grafik
    grafik = _istenen_grafik(tokenler, len(sayisal_sutunlar) >= 2)
    if grafik is not None:
        notlar.append(f"istenen grafik: {grafik.value}")

    # 5. Karar
    if adaylar:
        adaylar.sort(key=lambda a: (-a[0], a[1]))
        puan, _, islem, kanit = adaylar[0]
        digerleri = []
        for _, _, x, k in adaylar[1:]:
            if x != islem and x not in digerleri:
                digerleri.append(x)
                notlar.append(f"diğer işlem kanıtı: {x.value} ({k})")
        kac_genel = islem is Islem.SAYIM and _kac_genel_olcu(tokenler, sutunda, olcu_sutunlari)
        return Niyet(islem, puan, kanit, alternatifler=digerleri, siralama=siralama, istenen_grafik=grafik,
                     notlar=notlar, olcu_parcalari=ustunluk_parcalari or (fiil[1] if fiil else ()),
                     kac_genel_olcu=kac_genel)
    if fiil is not None:
        notlar.append(f"'{fiil[0]}': ölçü adında {'/'.join(fiil[1][:3])}...")
    if olculer or fiil is not None or ustunluk_parcalari:   # "en çok satılan ürün": ölçüyü fiil söyler (D5)
        return Niyet(Islem.TOPLAM, P_VARSAYILAN, "işlem belirtilmedi: toplam alındı, seçenekler sunuluyor",
                     kaynak="varsayilan", belirsiz=True, alternatifler=[Islem.ORTALAMA, Islem.SAYIM],
                     siralama=siralama, istenen_grafik=grafik, notlar=notlar,
                     olcu_parcalari=ustunluk_parcalari or (fiil[1] if fiil else ()))
    return Niyet(Islem.SAYIM, P_OLCU_YOK, "işlem belirtilmedi, sayısal sütun yok: satırlar sayıldı",
                 kaynak="varsayilan", siralama=siralama, istenen_grafik=grafik, notlar=notlar)


def _bilinen_kelime(t: Token) -> bool:
    from nlu.aciklama import _bilinen             # döngüsel içe aktarma: aciklama bu modülün kümelerini kullanır
    return _bilinen(t)


def _istenen_grafik(tokenler: list[Token], iki_olcu: bool) -> Grafik | None:
    """'pasta grafikte', 'çizgi ile', 'sütun grafik', 'tablo olarak'. 'sütun', 'tablo' gibi genel kelimeler
    ancak ardından 'grafik/olarak/şeklinde' gelirse ya da bulunma eki alırsa ('tabloda') grafik sayılır."""
    for i, t in enumerate(tokenler):
        kok, sonraki = _kok(t), _kok(_al(tokenler, i + 1))
        if kok in GRAFIK_GUCLU:
            return GRAFIK_GUCLU[kok]
        if kok in GRAFIK_ZAYIF and (sonraki in GRAFIK_ARDINDAN or BULUNMA in t.ek_turleri):
            return GRAFIK_ZAYIF[kok]
        if kok == "dagilim" and sonraki in ("grafik", "cizelge") and iki_olcu:
            return Grafik.DAGILIM
    return None
