"""Döngüsel zaman geleneği (karar 2026-12-09).

"aylara göre", "aylık", "günlük", "günlere göre", "haftalık" TAKVİM SERİSİDİR (ay / gun / hafta periyodu: 2024-01,
2024-02 …). Döngüsel okuma (yıllar birleşik: ay adı, haftanın günü, günün saati) yalnız AÇIK bir işaretle gelir:

    haftanin_gunu : "haftanın günleri(ne göre)", "hangi gün", "gün adlarına göre"
    saat          : "saatlere göre", "günün saatleri", "hangi saat(te)", "saat dilimleri", "saatlik"
    ay_adi        : "hangi ay(da)", "ay adlarına göre"

İşaretler yalnız tabloda gerçek bir tarih sütunu varken geçerlidir ("Ay No" gibi sayısal ay sütununda "hangi ay"
o sütunla gruplamadır). Kurallar döngüsel okumayı kendileri kurmaz (karar (a): model öğrenir); işaret varken
planda o periyot yoksa parça "uygulanamadı" sayılır ve model denenir. Uzun istem ve eğitim verisi aynı geleneği
izler (nlu/yerel_model.py, SEMA.md).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from nlu.normalizer import Token
from nlu.schema import Periyot
from ortak.metin import ascii_katla


@dataclass
class DonguselIsaret:
    bas: int
    bit: int
    periyot: Periyot


_GUN = re.compile(r"^gun(u|ler|leri|lerine|lerinde|unde|de|den)?$")
_SAAT = re.compile(r"^saat(ler|leri|lere|lerine|lerinde|te|i)?$")
_AY = re.compile(r"^ay(i|da|lar|lari)?$")
_ADLARI = re.compile(r"^ad(i|lari|larina|ina|larinda)$")


def _y(t: Token) -> str:
    return ascii_katla(t.yuzey).lower().replace("'", "").replace("’", "")


def isaretler(tokenler: list[Token]) -> list[DonguselIsaret]:
    y = [_y(t) for t in tokenler]
    sonuc: list[DonguselIsaret] = []
    for i, k in enumerate(y):
        if sonuc and i < sonuc[-1].bit:                 # "günün saatlerine": tek işaret
            continue
        s = y[i + 1] if i + 1 < len(y) else ""
        if k == "haftanin" and _GUN.match(s):
            sonuc.append(DonguselIsaret(i, i + 2, Periyot.HAFTANIN_GUNU))
        elif k == "hangi" and _GUN.match(s):
            sonuc.append(DonguselIsaret(i, i + 2, Periyot.HAFTANIN_GUNU))
        elif k == "gun" and _ADLARI.match(s):
            sonuc.append(DonguselIsaret(i, i + 2, Periyot.HAFTANIN_GUNU))
        elif k == "hangi" and _SAAT.match(s):
            sonuc.append(DonguselIsaret(i, i + 2, Periyot.SAAT))
        elif k == "gunun" and _SAAT.match(s):
            sonuc.append(DonguselIsaret(i, i + 2, Periyot.SAAT))
        elif k in ("saatlere", "saatlerine", "saatlik") or (k == "saat" and s.startswith("dilim")):
            sonuc.append(DonguselIsaret(i, i + (2 if k == "saat" else 1), Periyot.SAAT))
        elif k == "hangi" and _AY.match(s):
            sonuc.append(DonguselIsaret(i, i + 2, Periyot.AY_ADI))
        elif k == "ay" and _ADLARI.match(s):
            sonuc.append(DonguselIsaret(i, i + 2, Periyot.AY_ADI))
    return sonuc
