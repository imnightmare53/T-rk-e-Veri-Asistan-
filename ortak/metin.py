"""Katmanlar arası ortak Türkçe metin araçları (veri katmanı ve komut anlama birlikte kullanır)."""
from __future__ import annotations

import unicodedata

_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def tr_kucuk_harf(metin: str) -> str:
    """Türkçe kurala uygun küçük harf: I -> ı, İ -> i (str.lower() bu kuralı bilmez)."""
    metin = unicodedata.normalize("NFC", metin)
    return metin.replace("I", "ı").replace("İ", "i").lower()


def ascii_katla(metin: str) -> str:
    """Türkçe karakterleri sadeleştirir: 'Şehir' -> 'sehir', 'Satış Tutarı' -> 'satis tutari'."""
    return tr_kucuk_harf(metin).translate(_ASCII)
