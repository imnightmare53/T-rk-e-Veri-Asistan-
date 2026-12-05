"""Anlam katmanı: Türkçe kelime vektörleriyle sütun eşleştirmeye ek kanıt (ROADMAP 1b+, karma sistem).

Model: KeNet (Türkçe WordNet) ile uyarlanmış (retrofitting) Türkçe kelime vektörleri; 82 bin kelime, float16,
~38 MB. Sütun eşleştirme deneyinde seçildi (eval/SUTUN_DENEYI_KARARLAR.md, karar kuralıyla "K+R küçük").
Dosya git dışıdır: models/anlam_tr.npz. Üretmek için:  python -m eval.anlam.kur
Dosya yoksa anlam_modeli() None döner; sistem yalnız kurallarla çalışır.

Model yalnız kuralların çözemediği yerde devreye girer (column_matcher): sözlükte karşılığı olmayan kelimeler
ve zayıf eşleşmeler. Anlam kanıtının puanı (0,7 × benzerlik) sözlük kanıtlarının altındadır.

Türkçeleştirme de buradadır: modelin kelime listesi KeNet'in kelime listesidir; ASCII yazılmış sütun adı
kelimeleri ona bakılarak Türkçe yazılır (maas -> maaş). Bu olmadan model "brut maas"ı tanımaz.
"""
from __future__ import annotations

import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

from ortak.metin import ascii_katla, tr_kucuk_harf

MODEL_DOSYASI = Path(__file__).resolve().parents[1] / "models" / "anlam_tr.npz"

ANLAM_KATSAYI = 0.7     # anlam kanıtı = katsayı × benzerlik (deneyde dondurulan değer)
ANLAM_ESIK = 0.65       # benzerlik bundan küçükse kanıt sayılmaz (ayar kümesinde seçildi)

_UNLULER = set("aeıioöuü")
_SAPKALI = str.maketrans("âîû", "aiu")
_TURKCE_HARF = re.compile(r"[çğıöşüÇĞİÖŞÜâîû]")


class AnlamModeli:
    def __init__(self, kelimeler: list[str], vektorler: np.ndarray, anlam_sayilari: np.ndarray):
        self.tablo = {k: v.astype(np.float32) for k, v in zip(kelimeler, vektorler)}
        self.anlam_sayisi = dict(zip(kelimeler, (int(n) for n in anlam_sayilari)))
        adaylar: dict[str, set[str]] = defaultdict(set)
        for k in kelimeler:
            if " " not in k:
                adaylar[ascii_katla(k)].add(k)
        self._ascii_adaylari = {a: frozenset(k) for a, k in adaylar.items()}
        self._sifir = np.zeros(vektorler.shape[1], dtype=np.float32)

    # --- vektörler -----------------------------------------------------------
    def vektor(self, ifade: str) -> np.ndarray:
        """Çok kelimeli sözlük girdisiyse ("ara sınav") kendi vektörü; değilse bilinen kelimelerin ortalaması.
        Hiçbir kelime bilinmiyorsa sıfır vektör (benzerlik 0: kanıt yok)."""
        ifade = " ".join(ifade.split())
        if ifade in self.tablo:
            return self.tablo[ifade]
        bilinen = [self.tablo[k] for k in ifade.split() if k in self.tablo]
        if not bilinen:
            return self._sifir
        v = np.mean(bilinen, axis=0)
        n = np.linalg.norm(v)
        return v / n if n else self._sifir

    def benzerlik(self, a: str, b: str) -> float:
        return float(self.vektor(a) @ self.vektor(b))

    # --- Türkçeleştirme ------------------------------------------------------
    def turkcelestir(self, kelime: str, ascii_kaynak: bool = False) -> str:
        """ASCII yazılmış kelimeyi sözlüğe bakarak Türkçe karakterli yazar: maas -> maaş.

        ascii_kaynak: metnin Türkçe karakterleri bilerek düşürülmüş (sütun adı `CalismaSekli`); adaylardan en
        çok anlamı olan (en yaygın) yazım seçilir: sekil -> şekil, yas -> yaş, tip -> tip (tıp değil).
        Aksi hâlde yalnız sözlükte hiç geçmeyen yazımlar çevrilir. Belirsizse dokunulmaz.
        Düşen ünlü geri konur (şekl -> şekil), en az 4 harfli kelimelerde ("ogr" kısaltması tahmin edilmez)."""
        kelime = tr_kucuk_harf(kelime)
        if (bulunan := self._cevir(kelime, ascii_kaynak)) is not None:
            return bulunan
        if len(kelime) >= 4:
            for aday in _dusen_unlu_adaylari(kelime):
                if (bulunan := self._cevir(aday, ascii_kaynak)) is not None:
                    return bulunan
        return kelime

    def _cevir(self, kelime: str, ascii_kaynak: bool) -> str | None:
        if kelime != ascii_katla(kelime):
            return kelime if kelime in self.anlam_sayisi else None
        adaylar = set(self._ascii_adaylari.get(kelime, ()))
        adaylar = {a for a in adaylar if a.translate(_SAPKALI) == a or a.translate(_SAPKALI) not in adaylar}
        if not adaylar:
            return None
        if not ascii_kaynak:
            if kelime in adaylar:
                return kelime
            return next(iter(adaylar)) if len(adaylar) == 1 else None
        sirali = sorted(adaylar, key=lambda a: (-self.anlam_sayisi.get(a, 0), a))
        if len(sirali) == 1 or self.anlam_sayisi.get(sirali[0], 0) > self.anlam_sayisi.get(sirali[1], 0):
            return sirali[0]
        return kelime if kelime in adaylar else None

    def sutun_temsili(self, kelimeler: tuple[str, ...], sutun_adi: str) -> str:
        """Sütun adı kelimelerini modele verilecek metne çevirir: ('calisma', 'sekl') -> 'çalışma şekil'."""
        ascii_kaynak = not _TURKCE_HARF.search(sutun_adi)
        return " ".join(self.turkcelestir(k, ascii_kaynak) for k in kelimeler)


def _dusen_unlu_adaylari(kelime: str) -> list[str]:
    """Ünlü düşmesini geri alır ("şekil" -> "şekl-i"): iki ünsüzle biten kelimeye dar ünlü konur."""
    if len(kelime) < 3 or kelime[-1] in _UNLULER or kelime[-2] in _UNLULER:
        return []
    onceki = [h for h in kelime if h in _UNLULER]
    if not onceki:
        return []
    dar = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}.get(onceki[-1], "i")
    return [kelime[:-1] + u + kelime[-1] for u in dict.fromkeys([dar, ascii_katla(dar)])]


@lru_cache(maxsize=1)
def anlam_modeli() -> AnlamModeli | None:
    """models/anlam_tr.npz'yi yükler; dosya yoksa None (sistem yalnız kurallarla çalışır)."""
    if not MODEL_DOSYASI.exists():
        return None
    veri = np.load(MODEL_DOSYASI, allow_pickle=False)
    return AnlamModeli(list(veri["kelimeler"]), veri["vektorler"], veri["anlam_sayilari"])
