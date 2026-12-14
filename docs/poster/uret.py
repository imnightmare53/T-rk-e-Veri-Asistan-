"""A1 posterin PNG çıktısı ve taşma denetimi (Microsoft Edge, başsız).

    .venv/Scripts/python.exe docs/poster/uret.py [--cikti docs/poster/poster.png]

1. poster.html'i 2245 × 3179 pencerede açar, sayfadaki betiğin yazdığı denetim sonucunu (<body data-denetim>) okur.
2. Ekran görüntüsünü alır, boyutu denetler. Denetimde "bilgi:" ile başlamayan satır varsa çıkış kodu 1.
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
EN, BOY = 2245, 3179


def edge(*args: str) -> str:
    with tempfile.TemporaryDirectory() as profil:
        r = subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            "--force-device-scale-factor=1", f"--window-size={EN},{BOY}", f"--user-data-dir={profil}",
                            "--allow-file-access-from-files", "--virtual-time-budget=5000", *args],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    return r.stdout


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--cikti", type=Path, default=KLASOR / "poster.png")
    a = p.parse_args()
    url = (KLASOR / "poster.html").as_uri()

    dom = edge("--dump-dom", url)
    m = re.search(r'data-denetim="([^"]*)"', dom)
    if not m:
        print("denetim sonucu okunamadı (sayfa betiği çalışmadı)")
        return 1
    satirlar = [html.unescape(s) for s in m.group(1).split(" | ")]
    for s in satirlar:
        print(s)

    edge(f"--screenshot={a.cikti.resolve()}", url)
    from PIL import Image
    with Image.open(a.cikti) as im:
        print(f"PNG: {a.cikti} {im.size[0]} × {im.size[1]}")
        boyut_dogru = im.size == (EN, BOY)
    sorunlar = [s for s in satirlar if not s.startswith("bilgi:")]
    if not boyut_dogru:
        sorunlar.append("PNG boyutu yanlış")
    print("TAŞMA YOK" if not sorunlar else f"SORUN: {len(sorunlar)}")
    return 1 if sorunlar else 0


if __name__ == "__main__":
    sys.exit(main())
