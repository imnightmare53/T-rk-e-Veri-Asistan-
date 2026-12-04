"""Komuttaki ifadeleri veri sütunlarıyla eşleştirme (Faz 1b, İG-9).

Puan = karakter 3-gram benzerliği + eşanlam sözlüğü + tam kök eşleşmesi.
Kategorik değer eşleştirme ("İstanbul'daki" -> sehir == "İstanbul") burada yapılır.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SutunEslesmesi:
    ifade: str          # komuttaki ifade ("satışları")
    sutun: str          # eşleşen sütun ("satis_tutari")
    puan: float
    alternatifler: list[tuple[str, float]]


def eslestir(tokenler: list[str], sutunlar: list[str]) -> list[SutunEslesmesi]:
    raise NotImplementedError("nlu.column_matcher.eslestir henüz yazılmadı (Faz 1b)")
