"""K satırının (anlam modeli yok) kural planlarının referans izi (kullanıcı kararı K2, 2026-12-13).

Bilge uyarlayıcısı ve column_matcher'daki eşik değişikliği K satırını etkilememeli: model yokken 116 geliştirme
komutunun (tur1 + taze_tur3; canlı provanın ve P5 eşdeğerliğinin kümesi) kural sonuçları değişiklikten önce ve sonra
birebir aynı olmalı. İz, komut başına kural sonucunun (plan, ikinci seçenek, soru, yol, uyarı, not) kanonik JSON'unun
SHA-256'sıdır: komut ya da plan metni dosyaya yazılmaz (taze_tur3 içeriği açılmaz).

    python -m eval.k_kural_referansi --yaz      # referansı yazar (değişiklikten ÖNCE, bir kez)
    python -m eval.k_kural_referansi            # karşılaştırır: aynı/farklı sayısı

Test: tests/test_k_kural_referansi.py (taze_tur3 dosyası yoksa atlanır).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
REFERANS = KOK / "eval" / "k_kural_planlari_sha256.json"
KUMELER = (("tur1", Path("eval/commands/gelistirme_tur1.jsonl"), date(2026, 12, 6)),
           ("taze_tur3", Path("taze_tur3.jsonl"), date(2026, 12, 10)))   # canli_prova ile aynı "bugün"ler


def dosya_sha(yol: Path) -> str:
    return hashlib.sha256(yol.read_bytes()).hexdigest()


def kumeler() -> list[tuple[str, Path, date]]:
    from eval.taze_klasoru import komut_yolu
    return [(ad, komut_yolu(KOK / y if not y.is_absolute() and (KOK / y).exists() else y), g)
            for ad, y, g in KUMELER]


def _plan(p) -> object:
    return None if p is None else p.to_dict()


def iz(sonuc) -> str:
    """Kural sonucunun kanonik JSON'u -> SHA-256."""
    d = {"plan": _plan(sonuc.plan), "ikinci": _plan(sonuc.ikinci), "soru": sonuc.soru, "yol": sonuc.yol,
         "uyarili": sonuc.uyarili, "notlu": sonuc.notlu}
    return hashlib.sha256(json.dumps(d, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def kural_izleri(anlam=None, yalniz: tuple[str, ...] | None = None) -> tuple[dict[str, str], list[str]]:
    """(dosya SHA'ları, komut başına iz). anlam: None = K satırı (model yok). yalniz: yalnız bu kümeler (testler
    taze klasörünü görmez: pytest'te yalnız tur1)."""
    from eval.run_experiments import ornekleri_oku
    from eval.taze_tur import Olcum, _sonuc
    dosyalar, izler = {}, []
    for ad, yol, bugun in kumeler():
        if yalniz is not None and ad not in yalniz:
            continue
        dosyalar[ad] = dosya_sha(yol)
        orn = ornekleri_oku(yol)
        c = Olcum(orn, None, bugun).calistirici()
        if anlam is not None:
            raise ValueError("referans yalnız model yokken alınır")
        izler += [iz(_sonuc(c.planlayici(o.veri).planla(o.komut))) for o in orn]
    return dosyalar, izler


def karsilastir(dosyalar: dict[str, str], izler: list[str], ref: dict) -> tuple[int, int, list[str]]:
    """(aynı, farklı, sorunlar)."""
    sorunlar = [f"{ad} dosyasının SHA-256'sı referanstakinden farklı" for ad, h in dosyalar.items()
                if ref["dosyalar"].get(ad) != h]
    if len(izler) != len(ref["izler"]):
        sorunlar.append(f"komut sayısı {len(izler)}, referansta {len(ref['izler'])}")
    ayni = sum(a == b for a, b in zip(izler, ref["izler"]))
    return ayni, len(ref["izler"]) - ayni, sorunlar


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yaz", action="store_true", help="referansı yaz (column_matcher değişikliğinden önce)")
    a = ap.parse_args(argv)
    dosyalar, izler = kural_izleri()
    if a.yaz:
        if REFERANS.exists():
            print(f"Referans zaten var: {REFERANS}", file=sys.stderr)
            return 2
        from eval.egitim.canli_prova import surum
        REFERANS.write_text(json.dumps({"olusturma": date.today().isoformat(), "kod": surum(),
                                        "dosyalar": dosyalar, "komut": len(izler), "izler": izler},
                                       ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"yazıldı: {REFERANS} ({len(izler)} komut)")
        return 0
    ref = json.loads(REFERANS.read_text(encoding="utf-8"))
    ayni, farkli, sorunlar = karsilastir(dosyalar, izler, ref)
    for s in sorunlar:
        print(f"SORUN: {s}")
    print(f"K kural planları: {ayni}/{len(ref['izler'])} aynı, {farkli} farklı (referans kodu {ref['kod']})")
    return 0 if not sorunlar and farkli == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
