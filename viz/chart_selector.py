"""Kurallı grafik türü seçimi (İG-11), işlem türü + sütun rollerine göre."""
from __future__ import annotations

from nlu.roles import Rol
from nlu.schema import AnalizPlani, Grafik


def grafik_sec(plan: AnalizPlani, roller: dict[str, Rol], kategori_sayisi: int | None = None) -> Grafik:
    raise NotImplementedError("viz.chart_selector.grafik_sec henüz yazılmadı (Faz 1f)")
