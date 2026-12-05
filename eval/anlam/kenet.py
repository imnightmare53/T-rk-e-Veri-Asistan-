"""KeNet (Türkçe WordNet) okuyucu: eş anlam kümeleri, üst kavramlar, Türkçeleştirme.

KeNet git dışıdır: harici/kenet/kenet.xml (indirme: eval/datasets/KAYNAKLAR.md).
İlk okumada ayrıştırılan yapı harici/kenet/kenet.pkl olarak saklanır (sonraki okumalar hızlı).
"""
from __future__ import annotations

import pickle
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from ortak.metin import ascii_katla, tr_kucuk_harf

KOK = Path(__file__).resolve().parents[2]
XML = KOK / "harici" / "kenet" / "kenet.xml"
ONBELLEK = KOK / "harici" / "kenet" / "kenet.pkl"


@dataclass
class KeNet:
    kumeler: dict[str, set[str]] = field(default_factory=dict)           # küme id -> kelimeler
    kelime_kumeleri: dict[str, set[str]] = field(default_factory=dict)   # kelime -> küme id'leri
    ustler: dict[str, set[str]] = field(default_factory=dict)            # küme id -> üst kavram küme id'leri

    def esanlamlar(self, kelime: str) -> set[str]:
        return set().union(*(self.kumeler.get(k, set()) for k in self.kelime_kumeleri.get(kelime, ()))) - {kelime}

    def anlam_sayisi(self, kelime: str) -> int:
        return len(self.kelime_kumeleri.get(kelime, ()))

    def kardesler(self, kelime: str) -> set[str]:
        """Aynı üst kavramı paylaşan kelimeler: ücret, maaş -> düzenli ödeme."""
        altlar = _altlar(self)
        sonuc: set[str] = set()
        for k in self.kelime_kumeleri.get(kelime, ()):
            for ust in self.ustler.get(k, ()):
                for alt in altlar.get(ust, ()):
                    sonuc |= self.kumeler.get(alt, set())
        return sonuc - {kelime} - self.esanlamlar(kelime)


_ALTLAR: dict[int, dict[str, list[str]]] = {}


def _altlar(kn: KeNet) -> dict[str, list[str]]:
    """üst kavram küme id -> alt kümeler (bir kez hesaplanır)."""
    if id(kn) not in _ALTLAR:
        altlar: dict[str, list[str]] = defaultdict(list)
        for k, ustler in kn.ustler.items():
            for u in ustler:
                altlar[u].append(k)
        _ALTLAR[id(kn)] = dict(altlar)
    return _ALTLAR[id(kn)]


def _ayristir() -> KeNet:
    kok = ET.parse(XML).getroot()
    kelime_kumeleri: dict[str, set[str]] = defaultdict(set)
    for e in kok.iter("LexicalEntry"):
        lemma = " ".join(tr_kucuk_harf(e.find("Lemma").get("writtenForm")).split())
        if lemma.startswith("("):                 # "(özel isim)", "(zaman)": yer tutucu kayıtlar
            continue
        for s in e.iter("Sense"):
            kelime_kumeleri[lemma].add(s.get("synset"))
    kumeler: dict[str, set[str]] = defaultdict(set)
    for k, ids in kelime_kumeleri.items():
        for i in ids:
            kumeler[i].add(k)
    ustler: dict[str, set[str]] = defaultdict(set)
    for s in kok.iter("Synset"):
        for r in s.iter("SynsetRelation"):
            if r.get("relType") == "hypernym":
                ustler[s.get("id")].add(r.get("target"))
    return KeNet(dict(kumeler), dict(kelime_kumeleri), dict(ustler))


@lru_cache(maxsize=1)
def kenet() -> KeNet:
    if ONBELLEK.exists() and ONBELLEK.stat().st_mtime > XML.stat().st_mtime:
        with open(ONBELLEK, "rb") as f:
            return pickle.load(f)
    if not XML.exists():
        raise FileNotFoundError(f"KeNet bulunamadı: {XML} (indirme: eval/datasets/KAYNAKLAR.md)")
    k = _ayristir()
    with open(ONBELLEK, "wb") as f:
        pickle.dump(k, f)
    return k


@lru_cache(maxsize=1)
def _ascii_adaylari() -> dict[str, frozenset[str]]:
    """ascii yazım -> o yazıma katlanan KeNet kelimeleri: "kar" -> {kar, kâr}, "sekil" -> {sekil, şekil}."""
    adaylar: dict[str, set[str]] = defaultdict(set)
    for kelime in kenet().kelime_kumeleri:
        if " " not in kelime:
            adaylar[ascii_katla(kelime)].add(kelime)
    return {a: frozenset(k) for a, k in adaylar.items()}


_SAPKALI = str.maketrans("âîû", "aiu")


def _cevir(kelime: str, ascii_kaynak: bool) -> str | None:
    if kelime != ascii_katla(kelime):                 # zaten Türkçe karakterli: yalnız sözlükte var mı
        return kelime if kelime in kenet().kelime_kumeleri else None
    adaylar = set(_ascii_adaylari().get(kelime, ()))
    adaylar = {a for a in adaylar if a.translate(_SAPKALI) == a or a.translate(_SAPKALI) not in adaylar}  # sâat
    if not adaylar:
        return None
    if not ascii_kaynak:
        if kelime in adaylar:
            return kelime
        return next(iter(adaylar)) if len(adaylar) == 1 else None
    # Türkçe karakterler bilerek düşürülmüş: en çok anlamı olan (en yaygın) yazım seçilir; eşitlikte dokunulmaz.
    sirali = sorted(adaylar, key=lambda a: -kenet().anlam_sayisi(a))
    if len(sirali) == 1 or kenet().anlam_sayisi(sirali[0]) > kenet().anlam_sayisi(sirali[1]):
        return sirali[0]
    return kelime if kelime in adaylar else None


def turkcelestir(kelime: str, ascii_kaynak: bool = False) -> str:
    """ASCII yazılmış kelimeyi KeNet sözlüğüne bakarak Türkçe karakterli yazar: maas -> maaş.

    ascii_kaynak: metnin Türkçe karakterleri bilerek düşürülmüş (ör. sütun adı `CalismaSekli`). O zaman
    adaylardan KeNet'te en çok anlamı olan (en yaygın) yazım seçilir: sekil -> şekil, yas -> yaş, tip -> tip.
    Aksi hâlde yalnız sözlükte hiç geçmeyen yazımlar çevrilir. Belirsizse (birden çok karşılık) dokunulmaz.
    Düşen ünlü geri konur (şekl -> şekil), en az 4 harfli kelimelerde ("ogr" kısaltması "öğür" olmasın)."""
    kelime = tr_kucuk_harf(kelime)
    if (bulunan := _cevir(kelime, ascii_kaynak)) is not None:
        return bulunan
    if len(kelime) >= 4:
        for aday in _dusen_unlu_adaylari(kelime):
            if (bulunan := _cevir(aday, ascii_kaynak)) is not None:
                return bulunan
    return kelime


_UNLULER = set("aeıioöuü")


def _dusen_unlu_adaylari(kelime: str) -> list[str]:
    """Ünlü düşmesini geri alır: iyelik ekiyle düşen son hece ünlüsü ("şekil" -> "şekl-i").

    Yalnız iki ünsüzle biten kelimelerde denenir; araya ünlü uyumuna uygun dar ünlüler konur."""
    if len(kelime) < 3 or kelime[-1] in _UNLULER or kelime[-2] in _UNLULER:
        return []
    onceki = [h for h in kelime if h in _UNLULER]
    if not onceki:
        return []
    dar = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}.get(onceki[-1], "i")
    return [kelime[:-1] + u + kelime[-1] for u in dict.fromkeys([dar, ascii_katla(dar)])]
