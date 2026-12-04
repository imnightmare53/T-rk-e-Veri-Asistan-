"""Otomatik veri profilleme (İG-2).

Her sütun için: tip, eksik değer oranı, benzersiz değer sayısı, temel istatistikler.
Çıktı, nlu.roles (sütun rolü tespiti) tarafından da kullanılır.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class SutunProfili:
    ad: str
    tip: str                      # "sayisal" | "metin" | "tarih" | "mantiksal"
    eksik_oran: float
    benzersiz_sayi: int
    benzersiz_oran: float
    istatistik: dict[str, Any] = field(default_factory=dict)
    ornek_degerler: list[Any] = field(default_factory=list)


def profille(df: pd.DataFrame) -> dict[str, SutunProfili]:
    """Sütun adı -> SutunProfili sözlüğü döndürür."""
    raise NotImplementedError("data.profiler.profille henüz yazılmadı (Faz 0)")
