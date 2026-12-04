"""Niyet / işlem çıkarımı (Faz 1e).

Önce kurallar, kural yoksa karakter n-gram TF-IDF + LogisticRegression sınıflandırıcı.
Açıkça istenen grafik türü ("pasta grafikte") da burada yakalanır.
"""
from __future__ import annotations

from dataclasses import dataclass

from nlu.schema import Grafik, Islem


@dataclass
class Niyet:
    islem: Islem
    guven: float
    kaynak: str                     # "kural" | "siniflandirici"
    istenen_grafik: Grafik | None = None


def niyet_bul(tokenler: list[str]) -> Niyet:
    raise NotImplementedError("nlu.intent.niyet_bul henüz yazılmadı (Faz 1e)")
