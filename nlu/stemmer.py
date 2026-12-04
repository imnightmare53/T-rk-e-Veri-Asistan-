"""Kurallı basit Türkçe ek ayırıcı / gövdeleyici (Faz 1a).

Hedef: "satışların" -> "satış", "bölgeye" -> "bölge", "aylara" -> "ay"
Ekler: çoğul, iyelik, hâl ekleri, -ki; ünlü uyumu ve kaynaştırma harfleri (y, n, s).
"""
from __future__ import annotations


def govde(kelime: str) -> str:
    raise NotImplementedError("nlu.stemmer.govde henüz yazılmadı (Faz 1a)")
