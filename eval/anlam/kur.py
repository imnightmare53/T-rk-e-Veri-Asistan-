"""Ürünün anlam modelini üretir: models/anlam_tr.npz (nlu/anlam.py bunu okur).

Sütun eşleştirme deneyinde seçilen "K+R küçük" modeli (eval/SUTUN_DENEYI_KARARLAR.md): KeNet ile uyarlanmış
Türkçe kelime vektörleri, float16; Türkçeleştirme için kelimelerin KeNet'teki anlam sayıları da eklenir.

Gerekenler (bir kez): KeNet (harici/kenet/kenet.xml) ve hazır model (ilk çalıştırmada indirilir, ~507 MB).
Kullanım:  python -m eval.anlam.kur
"""
from __future__ import annotations

import numpy as np

from eval.anlam.kenet import kenet
from eval.anlam.model import kucuk_model, temel_model
from nlu.anlam import MODEL_DOSYASI


def main() -> None:
    model = kucuk_model(temel_model())
    kelimeler = list(model.tablo)
    MODEL_DOSYASI.parent.mkdir(exist_ok=True)
    np.savez_compressed(
        MODEL_DOSYASI,
        kelimeler=np.array(kelimeler),
        vektorler=np.stack([model.tablo[k] for k in kelimeler]).astype(np.float16),
        anlam_sayilari=np.array([kenet().anlam_sayisi(k) for k in kelimeler], dtype=np.int16),
    )
    print(f"{MODEL_DOSYASI} ({MODEL_DOSYASI.stat().st_size / 2**20:.1f} MB, {len(kelimeler)} kelime)")


if __name__ == "__main__":
    main()
