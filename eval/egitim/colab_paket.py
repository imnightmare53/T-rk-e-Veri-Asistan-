"""Colab'a gidecek kod paketi (doğrulama için): proje kodu + yalnız doğrulama satırlarının kullandığı tablolar.

    python -m eval.egitim.colab_paket <dogrulama.jsonl> --cikti <klasör>/kod.zip

Pakette: data/, nlu/, ortak/, resources/, eval/__init__.py, eval/metrics.py, eval/egitim/ ve eval/datasets altında
doğrulama tabloları. Komut dosyaları, sonuçlar, modeller girmez; adında kilitli ya da taze geçen hiçbir şey girmez
(karar 2026-12-08: Colab'a kullanıcı komutu, tur 1, taze tur ve kilitli küme gitmez).
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
KLASORLER = ("data", "nlu", "ortak", "resources", "eval/egitim")
DOSYALAR = ("eval/__init__.py", "eval/metrics.py")
YASAK = ("kilitli", "taze", "tur1", "kullanici")


def dosyalar(veriler: set[str]) -> list[Path]:
    secilen = [KOK / d for d in DOSYALAR]
    for k in KLASORLER:
        secilen += [p for p in (KOK / k).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    secilen += [KOK / "eval" / "datasets" / v for v in sorted(veriler)]
    for p in secilen:
        goreli = p.relative_to(KOK).as_posix().lower()
        if any(y in goreli for y in YASAK):
            raise SystemExit(f"pakete giremez: {goreli}")
        if not p.exists():
            raise SystemExit(f"bulunamadı: {goreli}")
    return secilen


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dogrulama", nargs="+", type=Path)
    p.add_argument("--cikti", type=Path, required=True)
    a = p.parse_args(argv)
    veriler = {json.loads(s)["veri"] for d in a.dogrulama for s in d.read_text(encoding="utf-8").splitlines() if s.strip()}
    secilen = dosyalar(veriler)
    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(a.cikti, "w", zipfile.ZIP_DEFLATED) as z:
        for f in secilen:
            z.write(f, f.relative_to(KOK).as_posix())
    print(f"{len(secilen)} dosya ({', '.join(sorted(veriler))}) -> {a.cikti}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
