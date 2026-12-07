"""Değerin bir kısmının yazılması (Grup 2, karar 2026-12-07).

Komut çoğu zaman değerin tamamını yazmaz ya da noktalamasını farklı ayırır:

    "Ar-Ge departmanı"       Ar-Ge                   komutta "ar", "-", "ge"
    "M2 hattı"               M2-YENIKAPI-HACIOSMAN   komutta "m", "2"
    "2+1 daireler"           2+1                     komutta "2", "1"
    "ısınma türü doğalgaz"   Doğalgaz (Kombi)
    "Güz döneminde"          2024-2025 Güz
    "Gazhane binaları"       Müze Gazhane, Müze Gazhane C Binası, ... (4 değer)

Dizin: her kategorik değer parçalara ayrılır (boşluk, noktalama, harf-rakam sınırı), parçaların kökü alınır
("Binası" -> "bina"), Türkçe karaktersiz küçük harf. Komutta tabloya bağlanmamış ardışık kelimeler (kökleriyle)
bir değerin parça dizisinde ART ARDA geçiyorsa eşleşir; "21 yaş" [21] ile "2+1" [2, 1] eşleşmez.

Yanlış eşleşmeye karşı:
  - yalnız rakamlı dizi ancak değerin tamamıysa eşleşir ("2024" yıl ifadesidir; "2+1" değerin tamamı)
  - dizide en az iki harf olmalı ya da harf ve rakam birlikte geçmeli (Gazhane'deki "C" tek başına eşleşmez,
    "M2" eşleşir)
  - tek kelimelik dizi işlev ya da işlem kelimesiyse eşleşmez ("en", "ve", "göre", "toplam", "sayısı")
  - sütun değerlerinin yarısından fazlasında (ve 2'den çok değerde) geçen dizi ayırt edici değildir ("müze")
Birden çok değere uyarsa hepsi (in) ilk plan olur, tek tek değerler seçenektir (planlayıcı).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from nlu.stemmer import govde
from ortak.metin import ascii_katla, tr_kucuk_harf

DEGER_SINIRI = 1000        # bundan çok farklı değeri olan sütun dizine girmez (serbest metin, kimlik)
EN_UZUN_DIZI = 4
_PARCA_RE = re.compile(r"[^\W\d_]+|\d+")


@lru_cache(maxsize=4096)
def _kok(parca: str) -> str:
    if parca.isdigit():
        return parca
    return ascii_katla(govde(tr_kucuk_harf(parca)))


def parcalar(deger: str) -> tuple[str, ...]:
    """'Müze Gazhane C Binası' -> ('muze', 'gazhane', 'c', 'bina'); 'M2-YENIKAPI' -> ('m', '2', 'yenikapi')."""
    return tuple(_kok(p) for p in _PARCA_RE.findall(tr_kucuk_harf(str(deger))))


@dataclass
class ParcaEslesmesi:
    sutun: str
    degerler: list[str]           # dizinin geçtiği değerler (verideki yazılışı)


class DegerDizini:
    def __init__(self, sutun_degerleri: dict[str, list[str]]) -> None:
        self._degerler = {s: [(str(d), parcalar(str(d))) for d in v] for s, v in sutun_degerleri.items()
                          if len(v) <= DEGER_SINIRI}

    def ara(self, dizi: tuple[str, ...]) -> list[ParcaEslesmesi]:
        """Dizinin art arda geçtiği değerler, sütun sütun (ayırt edici olmayanlar elenmiş)."""
        harf = sum(len(p) for p in dizi if not p.isdigit())
        karisik = harf and any(p.isdigit() for p in dizi)          # "m 2" -> M2-...
        if not dizi or (harf < 2 and not karisik and harf):
            return []
        sonuc = []
        for sutun, degerler in self._degerler.items():
            uyan = [d for d, p in degerler if _art_arda(dizi, p)
                    and (not all(x.isdigit() for x in dizi) or p == dizi)]
            if uyan and not (len(uyan) > 2 and len(uyan) > len(degerler) / 2):
                sonuc.append(ParcaEslesmesi(sutun, uyan))
        return sonuc


def _art_arda(dizi: tuple[str, ...], parca: tuple[str, ...]) -> bool:
    n = len(dizi)
    return any(parca[i:i + n] == dizi for i in range(len(parca) - n + 1))
