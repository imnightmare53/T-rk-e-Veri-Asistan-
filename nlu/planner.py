"""Komut anlama hattını birleştirir: komut + veri -> AnalizPlani.

Her bileşen ablasyon için ayrı ayrı kapatılabilir (Ayarlar).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from nlu.schema import AnalizPlani


@dataclass
class Ayarlar:
    normalizasyon: bool = True
    hal_eki_rolleri: bool = True      # Katkı 1 (nlu/case_roles.py)
    rol_tespiti: bool = True
    gecerlilik_denetimi: bool = True


@dataclass
class PlanSonucu:
    """Plan + ara adımlar (CLI'de ve hata analizinde gösterilir)."""
    plan: AnalizPlani
    adimlar: dict[str, Any] = field(default_factory=dict)
    alternatifler: list[AnalizPlani] = field(default_factory=list)


def planla(komut: str, df: pd.DataFrame, ayarlar: Ayarlar | None = None) -> PlanSonucu:
    raise NotImplementedError("nlu.planner.planla henüz yazılmadı (Faz 1f)")
