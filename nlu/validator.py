"""Plan geçerlilik denetimi (Faz 1f, İG-10).

Örnek kurallar:
- kategorik/kimlik sütunun ortalaması/toplamı alınamaz -> sayım öner
- eğilim istendi ama zaman sütunu yok -> uyarı
- pasta + 12'den fazla kategori -> sütun grafiğe düşür
"""
from __future__ import annotations

from nlu.roles import Rol
from nlu.schema import AnalizPlani


def denetle(plan: AnalizPlani, roller: dict[str, Rol]) -> AnalizPlani:
    """Gerekirse düzeltilmiş plan döndürür; uyarıları plan.uyarilar'a ekler."""
    raise NotImplementedError("nlu.validator.denetle henüz yazılmadı (Faz 1f)")
