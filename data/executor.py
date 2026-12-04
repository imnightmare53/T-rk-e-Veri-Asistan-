"""Analiz planını pandas işlemlerine dönüştürüp çalıştırır (İG-4).

Sıra: filtreler -> zaman periyodu -> gruplama -> toplama işlemi -> sıralama / ilk N
"""
from __future__ import annotations

import pandas as pd

from nlu.schema import AnalizPlani


def calistir(df: pd.DataFrame, plan: AnalizPlani) -> pd.DataFrame:
    """Planı veri üzerinde çalıştırır; sonuç her zaman DataFrame (tek sayı ise 1x1)."""
    raise NotImplementedError("data.executor.calistir henüz yazılmadı (Faz 0)")
