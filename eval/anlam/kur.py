"""Ürünün anlam modelini üretir: models/anlam_tr.npz (nlu/anlam.py bunu okur).

Sütun eşleştirme deneyinde seçilen "K+R küçük" modeli (eval/SUTUN_DENEYI_KARARLAR.md): KeNet ile uyarlanmış
Türkçe kelime vektörleri, float16; Türkçeleştirme için kelimelerin KeNet'teki anlam sayıları da eklenir.

Gerekenler (bir kez): KeNet (harici/kenet/kenet.xml) ve hazır model (ilk çalıştırmada indirilir, ~507 MB).
Kullanım:  python -m eval.anlam.kur              (model)
           python -m eval.anlam.kur kelimeler    (yalnız resources/genel_kelimeler.txt; yalnız KeNet gerekir)

resources/genel_kelimeler.txt git'tedir: kökbulucu (nlu/stemmer.py) bilinmeyen kelimeyi bölerken gerçek
Türkçe kelimeyi tercih etsin diye ("fatura" -> fatura, "fatur + a" değil). KeNet'in tek kelimelik girdileri;
çoğul girdiler ("yıllar") kökleri de listedeyse atılır. Lisans: KeNet ile aynı (eval/datasets/KAYNAKLAR.md).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np

from eval.anlam.kenet import kenet
from eval.anlam.model import kucuk_model, temel_model
from nlu.anlam import MODEL_DOSYASI

KELIME_DOSYASI = Path(__file__).resolve().parents[2] / "resources" / "genel_kelimeler.txt"


def kelimeler_yaz() -> None:
    kelimeler = set()
    for k in kenet().kelime_kumeleri:
        k = k.strip()
        if re.fullmatch(r"[a-zçğıöşüâîû]{2,}", k):
            kelimeler |= {k, k.translate(str.maketrans("âîû", "aiu"))}
    kelimeler = {k for k in kelimeler if not (k[-3:] in ("lar", "ler") and k[:-3] in kelimeler)}
    baslik = ["# Genel Türkçe kelime listesi: KeNet (Bakay vd., 2021) tek kelimelik girdileri. "
              "Üretim: python -m eval.anlam.kur kelimeler",
              "# Lisans: CC BY-SA 4.0 (KeNet verisi), bkz. eval/datasets/KAYNAKLAR.md"]
    with open(KELIME_DOSYASI, "w", encoding="utf-8", newline="") as f:
        f.writelines(s + "\n" for s in baslik + sorted(kelimeler))
    print(f"{KELIME_DOSYASI} ({len(kelimeler)} kelime)")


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
    kelimeler_yaz() if sys.argv[1:] == ["kelimeler"] else main()
