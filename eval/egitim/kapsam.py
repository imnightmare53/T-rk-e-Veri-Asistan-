"""Sözlük kapsamı (karar 2026-12-10): bir komutun hedef sütunlarının kavramı eğitim sözlüğünde
(eval/egitim/kavramlar.yaml) var mı? Ölçüm raporunda insan yazımı setler bu ayrımla ayrıca verilir
(eval/taze_tur.py); yeni eğitim verisinin kazancı sözlükteki kavramlarda mı, genellemede mi, görülsün.

Kural (önceden tanımlı, sonuca bakılmadan):
  hedef sütunlar: beklenen planın olcu, olcu2, ek_olculer, boyut ve filtre sütunları (zaman sütunu hariç).
  Bir sütun sözlükte VAR: adının ya da sütun karşılıklarının (anlamlandırma, Türkçe) normal biçimi, sözlükteki
  bir kavramın ad biçimlerinden (tr / en / kisa / ascii, tüm seçenekler) ya da ifadelerinden (yalın) birinin normal
  biçimine EŞİT. Normal biçim: parantezli birim atılır, küçük harf, Türkçe karaktersiz, harf/rakam dışı -> boşluk.
  Komut: tüm hedef sütunlar var -> "var"; hiçbiri -> "yok"; arada -> "kısmen"; hedef sütunu olmayan (ret,
  anlamamalı, salt sayım) -> "hedef sütun yok".
"""
from __future__ import annotations

import re
from functools import lru_cache

from ortak.metin import ascii_katla


def normal(s: str) -> str:
    s = re.sub(r"\([^)]*\)", " ", str(s))
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)                 # DailyUsage -> Daily Usage
    s = ascii_katla(s.lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


@lru_cache(maxsize=1)
def sozluk_bicimleri() -> frozenset[str]:
    from eval.egitim.kavram_uretec import sozluk_oku
    b = set()
    for a in sozluk_oku().values():
        for kv in a["kavramlar"].values():
            if kv["rol"] in ("kimlik", "tarih"):
                continue
            for ad in kv["ad"].values():
                b.update(normal(x) for x in (ad if isinstance(ad, list) else [ad]))
            b.update(normal(f["yalin"]) for f in kv.get("ifade", []))
    return frozenset(b - {""})


def hedef_sutunlar(plan: dict | None) -> list[str]:
    if not plan:
        return []
    s = [plan.get("olcu"), plan.get("olcu2"), plan.get("boyut"), *(plan.get("ek_olculer") or [])]
    s += [f.get("sutun") for f in plan.get("filtreler") or []]
    zaman = (plan.get("zaman") or {}).get("sutun")
    return list(dict.fromkeys(x for x in s if x and x != zaman))


def sutun_var(ad: str, karsiliklar: list[str] = ()) -> bool:
    b = sozluk_bicimleri()
    return any(normal(x) in b for x in [ad, *karsiliklar])


def kapsam(plan: dict | None, karsilik: dict[str, list[str]] | None = None) -> str:
    hs = hedef_sutunlar(plan)
    if not hs:
        return "hedef sütun yok"
    var = [sutun_var(h, (karsilik or {}).get(h, [])) for h in hs]
    return "var" if all(var) else "yok" if not any(var) else "kısmen"
