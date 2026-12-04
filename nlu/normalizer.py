"""Türkçe metin normalizasyonu (Faz 1a).

- Türkçe küçük harf (I->ı, İ->i); str.lower() bu kuralı bilmez
- Noktalama ve kesme işareti temizliği (2024'te -> 2024 + te)
- Sayı ve tarih ifadelerinin ayrıştırılması ("son 3 ay", "ilk beş")
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class NormalMetin:
    ham: str
    tokenler: list[str]
    sayilar: list[int | float] = field(default_factory=list)
    tarih_ifadeleri: list[dict[str, Any]] = field(default_factory=list)


def tr_kucuk_harf(metin: str) -> str:
    """Türkçe kurala uygun küçük harfe çevirme."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def normalize(metin: str) -> NormalMetin:
    raise NotImplementedError("nlu.normalizer.normalize henüz yazılmadı (Faz 1a)")
