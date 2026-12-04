"""Anlamsal sütun rolü tespiti (Faz 1d): ölçü, boyut, zaman, kimlik."""
from __future__ import annotations

from enum import Enum

from data.profiler import SutunProfili


class Rol(str, Enum):
    OLCU = "olcu"
    BOYUT = "boyut"
    ZAMAN = "zaman"
    KIMLIK = "kimlik"


def rolleri_belirle(profiller: dict[str, SutunProfili]) -> dict[str, Rol]:
    raise NotImplementedError("nlu.roles.rolleri_belirle henüz yazılmadı (Faz 1d)")
