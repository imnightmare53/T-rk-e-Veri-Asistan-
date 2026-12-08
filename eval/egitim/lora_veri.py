"""İnce ayar (LoRA) eğitim verisi: "kısa istem (şema + çözümleme + komut) -> plan JSON" çiftleri.

Karar 2026-12-08: tur 1 (gelistirme_tur1) ve kullanıcının 27 komutu (gelistirme_kullanici) eğitime GİRMEZ;
anlamamalı komutlar girmez (reddetme kurallarda kalır). Uçtan uca deneme için:

    python -m eval.egitim.lora_veri eval/commands/gelistirme_elle.jsonl --en-cok 50 --cikti <klasör>/deneme.jsonl
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date
from pathlib import Path

from eval.run_experiments import Calistirici, ornekleri_oku
from nlu.planner import Ayarlar
from nlu.yerel_model import hedef_metni, kisa_girdi

YASAK = ("gelistirme_tur1", "gelistirme_kullanici", "taze", "kilitli")   # ara kontrol / sınav: eğitime girmez


def ornek_uret(dosyalar: list[Path], bugun: date, en_cok: int | None, tohum: int) -> list[dict]:
    c = Calistirici(Ayarlar(), bugun=bugun)
    cikti = []
    for yol in dosyalar:
        if any(y in yol.name for y in YASAK):
            raise SystemExit(f"{yol.name} eğitime giremez (karar 2026-12-08)")
        for o in ornekleri_oku(yol):
            if o.anlamamali or o.beklenen is None:
                continue
            pl = c.planlayici(o.veri)
            mesajlar = kisa_girdi(pl, o.komut, Path(o.veri).name)
            mesajlar.append({"role": "assistant", "content": hedef_metni(o.beklenen)})
            cikti.append({"veri": o.veri, "kaynak": f"{yol.name}:{o.satir}", "messages": mesajlar})
    random.Random(tohum).shuffle(cikti)
    return cikti[:en_cok] if en_cok else cikti


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dosyalar", nargs="+", type=Path)
    p.add_argument("--cikti", type=Path, required=True)
    p.add_argument("--en-cok", type=int, default=None)
    p.add_argument("--tohum", type=int, default=0)
    p.add_argument("--bugun", type=date.fromisoformat, default=date(2026, 12, 6))
    a = p.parse_args(argv)
    ornekler = ornek_uret(a.dosyalar, a.bugun, a.en_cok, a.tohum)
    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    with a.cikti.open("w", encoding="utf-8") as f:
        for o in ornekler:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    print(f"{len(ornekler)} örnek -> {a.cikti}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
