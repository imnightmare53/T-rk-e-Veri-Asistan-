"""Hâl eki -> plan rolü çıkarımı (Faz 1c) — Katkı 1, projenin ana yöntemsel katkısı.

Türkçede hâl ekleri kelimenin cümledeki görevini taşır; bu görev analiz planındaki role karşılık gelir:

    Kalıp                                  Örnek             Rol
    sayı + bulunma (-de/-da/-te/-ta)        2024'te           zaman filtresi (yil==)
    ad + -daki/-deki                        İstanbul'daki     değer filtresi
    ilgi (-ın/-in/-nın/-nin)                satışların        ölçü
    yönelme (-a/-e) + "göre"                bölgelere göre    boyut
    -lık/-lik (zaman kelimesi)              aylık             zaman periyodu
    çıkma (-den/-dan) + fazla/az/büyük      1000'den fazla    karşılaştırma filtresi

Rol bilgisi tek başına karar vermez; sütun eşleştirme ve niyet çıkarımına ek kanıt olarak verilir.
Ablasyon: --no-case-roles
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RolIpucu:
    ifade: str          # komuttaki ifade ("bölgelere göre")
    kok: str            # "bölge"
    rol: str            # "boyut" | "olcu" | "deger_filtresi" | "zaman_filtresi" | "periyot" | "karsilastirma"
    kanit: str          # hangi ek/kalıp ("yönelme + göre")


def rolleri_cikar(tokenler) -> list[RolIpucu]:
    raise NotImplementedError("nlu.case_roles.rolleri_cikar henüz yazılmadı (Faz 1c)")
