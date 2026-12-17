"""A1 posterin çıktıları ve taşma denetimi (Microsoft Edge, başsız).

    .venv/Scripts/python.exe docs/poster/uret.py [--klasor docs/poster]

Üretir (klasöre):
  poster.png        ekran: 2245 × 3179 piksel (A1, ~96 dpi)
  poster_baski.png  baskı: 3 kat ölçek, 6735 × 9537 piksel (A1, ~288 dpi)
  poster.pdf        baskı: vektör PDF, A1 (594 × 841 mm), tek sayfa; yazılar ve şekiller vektör, gömülü
                    görseller kendi çözünürlüğünde

Denetim: sayfadaki betik (<body data-denetim>) taşmaları ve gömülü raster görsellerin baskıdaki dpi değerini yazar.
"bilgi:" ile başlamayan satır ya da boyutu/sayfa sayısı yanlış çıktı varsa çıkış kodu 1.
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
EN, BOY = 2245, 3179                # CSS pikseli; A1 594 × 841 mm @ 96 dpi = 2245,0 × 3178,6
BASKI_OLCEK = 3


def edge(*args: str, olcek: int = 1) -> str:
    with tempfile.TemporaryDirectory() as profil:
        r = subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            f"--force-device-scale-factor={olcek}", f"--window-size={EN},{BOY}",
                            f"--user-data-dir={profil}", "--allow-file-access-from-files",
                            "--virtual-time-budget=5000", *args],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return r.stdout


def png_denetle(yol: Path, beklenen: tuple[int, int]) -> list[str]:
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(yol) as im:
        print(f"PNG: {yol.name} {im.size[0]} × {im.size[1]}")
        return [] if im.size == beklenen else [f"{yol.name} boyutu {im.size}, beklenen {beklenen}"]


def pdf_denetle(yol: Path) -> list[str]:
    try:
        from pypdf import PdfReader
    except ImportError:
        print(f"PDF: {yol.name} (pypdf yok; sayfa sayısı denetlenmedi)")
        return []
    r = PdfReader(yol)
    sorun = []
    if len(r.pages) != 1:
        sorun.append(f"PDF {len(r.pages)} sayfa, beklenen 1")
    s = r.pages[0].mediabox
    mm = (float(s.width) / 72 * 25.4, float(s.height) / 72 * 25.4)
    yazi_tipi = sorted({str(f.get("/BaseFont")) for p in r.pages
                        for f in (p["/Resources"].get("/Font") or {}).values()
                        for f in [f.get_object()]})
    print(f"PDF: {yol.name} {len(r.pages)} sayfa, {mm[0]:.1f} × {mm[1]:.1f} mm; yazı tipleri {yazi_tipi}")
    if abs(mm[0] - 594) > 1 or abs(mm[1] - 841) > 1:
        sorun.append(f"PDF sayfası {mm[0]:.1f} × {mm[1]:.1f} mm, beklenen 594 × 841")
    if not yazi_tipi:
        sorun.append("PDF'te gömülü yazı tipi yok (yazılar vektör değil)")
    return sorun


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--klasor", type=Path, default=KLASOR, help="çıktı klasörü")
    a = p.parse_args()
    a.klasor.mkdir(parents=True, exist_ok=True)
    url = (KLASOR / "poster.html").as_uri()

    dom = edge("--dump-dom", url)
    m = re.search(r'data-denetim="([^"]*)"', dom)
    if not m:
        print("denetim sonucu okunamadı (sayfa betiği çalışmadı)")
        return 1
    satirlar = [html.unescape(s) for s in m.group(1).split(" | ")]
    for s in satirlar:
        print(s)
    sorunlar = [s for s in satirlar if not s.startswith("bilgi:")]

    ekran, baski, pdf = (a.klasor / ad for ad in ("poster.png", "poster_baski.png", "poster.pdf"))
    # Eski çıktı silinir: Edge yazamazsa eski dosya yerinde kalıp yeni sanılmasın (2026-12-17'de PDF böyle eski kaldı).
    for yol in (ekran, baski, pdf):
        yol.unlink(missing_ok=True)
    edge(f"--screenshot={ekran.resolve()}", url)
    sorunlar += png_denetle(ekran, (EN, BOY)) if ekran.is_file() else [f"{ekran.name} üretilmedi"]
    edge(f"--screenshot={baski.resolve()}", url, olcek=BASKI_OLCEK)
    sorunlar += (png_denetle(baski, (EN * BASKI_OLCEK, BOY * BASKI_OLCEK)) if baski.is_file()
                 else [f"{baski.name} üretilmedi"])
    for _ in range(3):              # Edge'in PDF yazdırması ara sıra dosya yazmadan bitiyor; en çok 3 deneme
        edge(f"--print-to-pdf={pdf.resolve()}", "--no-pdf-header-footer", "--print-to-pdf-no-header", url)
        if pdf.is_file() and pdf.stat().st_size > 0:
            break
    sorunlar += pdf_denetle(pdf) if pdf.is_file() else [f"{pdf.name} üretilmedi"]

    print("TAŞMA YOK, ÇIKTILAR TAMAM" if not sorunlar else f"SORUN: {len(sorunlar)}\n" + "\n".join(sorunlar))
    return 1 if sorunlar else 0


if __name__ == "__main__":
    sys.exit(main())
