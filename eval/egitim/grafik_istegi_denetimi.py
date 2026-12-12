"""Grafik isteği katmanının güvencesi (ui/grafik_istegi.py): P5 eşdeğerlik kümesindeki 116 komut (tur1 47 +
taze_tur3 69) katmandan geçirilir. Hiçbirinden grafik ifadesi ayıklanmamalı: P5'in girdisi birebir aynı kalır, P5
eşdeğerliği (eval/egitim/p5_esdegerlik.py) bu yüzden değişmez. Komutlar ekrana yazılmaz; yalnız sayı ve neden.

    python -m eval.egitim.grafik_istegi_denetimi
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import date
from pathlib import Path

from eval.egitim.tavan_analizi import GEL_DOSYALARI
from eval.run_experiments import ornekleri_oku
from eval.taze_klasoru import komut_yolu
from eval.taze_tur import Olcum
from ui.grafik_istegi import ayikla


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    t1, t3 = ornekleri_oku(GEL_DOSYALARI[3]), ornekleri_oku(komut_yolu(Path("taze_tur3.jsonl")))
    toplam, ayiklanan, degisen, nedenler = 0, 0, 0, Counter()
    for orn, bugun in ((t1, date(2026, 12, 6)), (t3, date(2026, 12, 10))):
        c_ = Olcum(orn, None, bugun).calistirici()
        for o in orn:
            toplam += 1
            sutunlar = c_.planlayici(o.veri).profil.df.columns
            kalan, istek = ayikla(o.komut, sutunlar)
            if istek is not None:
                ayiklanan += 1
                nedenler[f"'{istek.tur}' kalıbı ({istek.kelime})"] += 1
            if kalan != o.komut:
                degisen += 1
    print(f"komut: {toplam} | ayıklanan: {ayiklanan} | P5 girdisi değişen: {degisen} | "
          f"P5 girdisi aynı: {toplam - degisen}/{toplam}")
    print("nedenler: " + (", ".join(f"{n} {k}" for n, k in sorted(nedenler.items())) or "yok"))
    return 0 if ayiklanan == 0 and degisen == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
