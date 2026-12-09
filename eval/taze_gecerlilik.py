"""Taze komut dosyalarının geçerlilik denetimi (karar 2026-12-09). Yalnız dosya adı, satır numarası ve hata türü
yazdırır; komut, değer ya da plan içeriği yazdırmaz. Testler taze klasörünü okumaz; denetim bununla yapılır.

    python -m eval.taze_gecerlilik
"""
from __future__ import annotations

import sys

from eval.komut_denetimi import UYARI_TURLERI, satir_hatalari
from eval.taze_klasoru import TAZE_KLASORU, taze_dosyalari


def main() -> int:
    dosyalar = {ad: y for ad, y in taze_dosyalari().items() if y.suffix == ".jsonl"}
    if not dosyalar:
        print(f"{TAZE_KLASORU} altında taze komut dosyası yok.")
        return 0
    toplam = 0
    for ad, yol in dosyalar.items():
        hatalar = satir_hatalari(yol)
        n_hata = sum(t not in UYARI_TURLERI for _, t in hatalar)
        toplam += n_hata
        print(f"{yol.name}: {n_hata} hata, {len(hatalar) - n_hata} uyarı")
        for no, tur in hatalar:
            print(f"  satır {no}: {'uyarı' if tur in UYARI_TURLERI else 'HATA '} {tur}")
    return 1 if toplam else 0


if __name__ == "__main__":
    sys.exit(main())
