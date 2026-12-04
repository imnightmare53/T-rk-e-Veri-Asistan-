"""Planı okunabilir Türkçe cümleye çevirir (İG-8).

Örnek: "Bölgeye göre gruplandı, satış tutarı toplandı, 2024 yılı filtrelendi."
"""
from __future__ import annotations

from nlu.schema import AnalizPlani


def acikla(plan: AnalizPlani) -> str:
    raise NotImplementedError("nlu.explain.acikla henüz yazılmadı (Faz 1e)")
