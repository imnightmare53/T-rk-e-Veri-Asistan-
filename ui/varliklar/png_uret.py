"""logo.svg'den saydam zeminli PNG'ler (64×64 sekme simgesi, 192×192): SVG'deki <rect> ve <path d="M L L Z">
şekilleri 8 kat büyük çizilip küçültülür (kenar yumuşatma). Logo değişince yeniden çalıştırın:

    python -m ui.varliklar.png_uret
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw

KLASOR = Path(__file__).resolve().parent
SVG = KLASOR / "logo.svg"
BOYUTLAR = (64, 192)
OLCEK = 8


def ciz(boyut: int) -> Image.Image:
    kok = ET.parse(SVG).getroot()
    _, _, gen, _ = (float(x) for x in kok.get("viewBox").split())
    k = boyut * OLCEK / gen
    resim = Image.new("RGBA", (boyut * OLCEK,) * 2, (0, 0, 0, 0))
    d = ImageDraw.Draw(resim)
    for el in kok:
        ad = el.tag.split("}")[-1]
        renk = el.get("fill")
        if ad == "rect":
            x, y, w, h = (float(el.get(a)) * k for a in ("x", "y", "width", "height"))
            d.rounded_rectangle((x, y, x + w, y + h), radius=float(el.get("rx", 0)) * k, fill=renk)
        elif ad == "path":
            sayilar = [float(s) * k for s in re.findall(r"-?\d+(?:\.\d+)?", el.get("d"))]
            d.polygon(list(zip(sayilar[::2], sayilar[1::2])), fill=renk)
    return resim.resize((boyut, boyut), Image.LANCZOS)


def main() -> None:
    for b in BOYUTLAR:
        ciz(b).save(KLASOR / f"logo_{b}.png")


if __name__ == "__main__":
    main()
