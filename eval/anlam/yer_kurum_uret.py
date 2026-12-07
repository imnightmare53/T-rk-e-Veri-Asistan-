"""KeNet'ten yer / kurum adları sözlüğü: resources/yer_kurum.txt (1. grup, kural D, karar 2026-12-07).

    python -m eval.anlam.yer_kurum_uret

Bir ad, KeNet'te üst kavram zinciri (en çok DERINLIK adım) bir ÇAPA kavramına çıkıyorsa yer/kurum adıdır:
kafe, otel, postane -> bina; pastane, eczane, kuaför -> dükkan -> işyeri -> işletme; banka, okul -> kurum.
Uygulama KeNet'i yüklemez; yalnız bu liste kullanılır (genel_kelimeler.txt gibi). Kelime türü ad olmalı, tek kelime.
"""
from __future__ import annotations

import sys
from pathlib import Path

from eval.anlam.kenet import kenet
from ortak.metin import ascii_katla

KOK = Path(__file__).resolve().parent.parent.parent
CIKTI = KOK / "resources" / "yer_kurum.txt"
DERINLIK = 4
CAPALAR = {"işyeri", "işletme", "ticari işletme", "dükkan", "mağaza", "satış yeri", "satış noktası", "kurum",
           "kuruluş", "müessese", "bina", "tesis", "sağlık tesisi", "eğitim kurumu", "finans kuruluşu"}


def yer_kurum_adlari() -> list[str]:
    k = kenet()
    capa_kumeleri = {kume for kume, kelimeler in k.kumeler.items() if kelimeler & CAPALAR}
    sonuc = set()
    for kelime, kumeler in k.kelime_kumeleri.items():
        if " " in kelime or not kelime.isalpha():
            continue
        if not any(kume.endswith("-n") for kume in kumeler):          # ad (isim) anlamı olmalı
            continue
        su_an = {kume for kume in kumeler if kume.endswith("-n")}
        for _ in range(DERINLIK):
            su_an = set().union(*(k.ustler.get(x, set()) for x in su_an))
            if su_an & capa_kumeleri:
                sonuc.add(ascii_katla(kelime))
                break
    return sorted(sonuc)


def main() -> int:
    adlar = yer_kurum_adlari()
    baslik = ("# KeNet'ten üretildi: python -m eval.anlam.yer_kurum_uret (elle düzenlemeyin).\n"
              f"# Üst kavramı {DERINLIK} adım içinde şunlardan birine çıkan adlar: {', '.join(sorted(CAPALAR))}\n")
    CIKTI.write_text(baslik + "\n".join(adlar) + "\n", encoding="utf-8")
    print(f"{len(adlar)} ad -> {CIKTI}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
