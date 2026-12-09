"""Metinde geçme filtresi (K5, karar 2026-12-08): "adında X geçen", "X içeren / içermeyen" -> icerir / icermez.

    Kalıp                                              Filtre
    Adında Kabataş geçen hatların ...                 line icerir "kabataş"      (sütun: ardındaki ad)
    Unvanında yardımcısı geçen çalışanların ...       Unvan icerir "yardımcısı"  (sütun: X'ten hemen önce)
    Isınma türünde doğalgaz geçen evlerin ...         Isınma icerir "doğalgaz"
    Unvanı uzman içermeyen çalışanların ...           Unvan icermez "uzman"
    İçinde çay geçen ürünlerin ...                    ürün icerir "çay"
    Kahve içeren ürünlerin ...                        ürün icerir "kahve"

"geçen" başka anlamlarda da kullanılır ("geçen yıl", "1 milyonu geçen"): yalnız bir çerçeveyle kabul edilir
(adında / içinde / isminde, iyelik + bulunma ekli bir ad: "türünde", ya da X'ten hemen önce bir sütun adı) ve X sayı değildir. "içeren / içermeyen"
çerçevesiz de kabul edilir. Sütun sırasıyla: X'ten hemen önceki sütun adı; fiilden sonraki ad ("hatların");
değerlerinde X geçen tek metin sütunu. Hiçbiri yoksa kalıp uygulanmaz (eski yol: değer eşleşmesi).
Değerin kısmının dolaylı anılması ("M2 hattındaki") bu kalıp değildir; Grup 2'de kalır.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nlu.normalizer import KELIME, SAYI
from nlu.schema import Filtre
from nlu.stemmer import BULUNMA, IYELIK
from ortak.metin import ascii_katla, tr_kucuk_harf

if TYPE_CHECKING:
    from nlu.column_matcher import Eslesme
    from nlu.normalizer import Token

FIIL = re.compile(r"^(gec|icer)(en|meyen|mayan)(ler)?(in|i|e|de|den)?$")
CERCEVE = {"adinda", "adi", "isminde", "ismi", "icinde", "adlarinda", "isimlerinde", "adlari"}
EN_UZUN_DEGER = 4


@dataclass
class Icerme:
    bas: int                    # kalıbın token aralığı [bas, bit): çerçeve + X + fiil (+ sütunu söyleyen ad)
    bit: int
    filtre: Filtre
    kanit: str
    ad_tuketildi: bool = False  # fiilden sonraki ad sütunu söylediyse ("hatların"): o eşleşme boyut olmaz


def _y(t: Token) -> str:
    return ascii_katla(tr_kucuk_harf(t.yuzey))


def icermeleri_bul(tokenler: list[Token], eslesmeler: list[Eslesme],
                   metin_sutunlari: dict[str, list[str]]) -> list[Icerme]:
    """metin_sutunlari: metin sütunu -> değerleri (Türkçe karaktersiz, küçük harf)."""
    sonuc: list[Icerme] = []
    sutun_eslesmesi = {e.bit: e for e in eslesmeler if e.deger is None and e.sutun in metin_sutunlari}
    son = 0
    for v, fiil in enumerate(tokenler):
        m = FIIL.match(_y(fiil))
        if m is None or v < 1 or v < son:
            continue
        op = "icermez" if m.group(2) != "en" else "icerir"
        # X: fiilden geriye, çerçeveye ya da sütun adına kadar (en çok EN_UZUN_DEGER kelime)
        cerceve_bas = sutun = None
        x_bas = v
        while x_bas > son and v - x_bas < EN_UZUN_DEGER:
            onceki = tokenler[x_bas - 1]
            e = sutun_eslesmesi.get(x_bas)
            genel = _y(onceki) in CERCEVE and e is not None and e.bas == x_bas - 1   # "adında" tek başına sütun değil
            if e is not None and x_bas < v and not genel and ({k.tur for k in e.ekler} & {IYELIK, BULUNMA}
                                                or m.group(1) == "icer"):
                cerceve_bas, sutun = e.bas, e.sutun          # "Unvanında X geçen", "Unvanı X içermeyen"
                break
            if _y(onceki) in CERCEVE or {IYELIK, BULUNMA} <= {k.tur for k in onceki.ekler}:
                cerceve_bas = x_bas - 1                      # "adında", "içinde", "türünde"
                if (e := sutun_eslesmesi.get(x_bas - 1)) is not None:
                    cerceve_bas, sutun = e.bas, e.sutun      # "Isınma türünde", "Ürün adında"
                break
            if onceki.tur not in (KELIME, SAYI):
                break
            x_bas -= 1
        if x_bas == v:
            continue                                     # X yok
        x = tokenler[x_bas:v]
        if all(t.tur == SAYI for t in x):
            continue                                     # "1 milyonu geçen": eşik
        if cerceve_bas is None:
            if m.group(1) == "gec":
                continue                                 # çerçevesiz "geçen": zaman / eşik olabilir
            x_bas = max(x_bas, v - 2)                    # çerçevesiz "X içeren": X kısa tutulur
            x = tokenler[x_bas:v]
        deger = " ".join(t.yuzey for t in x)
        katli = ascii_katla(tr_kucuk_harf(deger))
        bit, ad_tuketildi, kanit = v + 1, False, ""
        if sutun is not None:
            kanit = f"'{tokenler[cerceve_bas].yuzey} ... {fiil.yuzey}': {sutun} sütununda"
        else:
            ad = next((e for e in eslesmeler if e.bas == v + 1 and e.deger is None and e.sutun in metin_sutunlari),
                      None)
            if ad is not None:
                sutun, bit, ad_tuketildi = ad.sutun, ad.bit, True
                kanit = f"'{fiil.yuzey} {ad.ifade}': {sutun} sütununda"
            else:
                adaylar = [s for s, degerler in metin_sutunlari.items() if any(katli in d for d in degerler)]
                if len(adaylar) != 1:
                    continue
                sutun = adaylar[0]
                kanit = f"'{deger}' yalnız {sutun} sütununun değerlerinde geçiyor"
        bas = cerceve_bas if cerceve_bas is not None else x_bas
        sonuc.append(Icerme(bas, bit, Filtre(sutun, op, deger), kanit, ad_tuketildi))
        son = bit
    return sonuc


def kapsanan(icermeler: list[Icerme]) -> set[int]:
    return {i for c in icermeler for i in range(c.bas, c.bit)}
