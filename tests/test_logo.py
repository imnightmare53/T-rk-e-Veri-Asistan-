"""Logo tek kaynaktan (ui/varliklar/logo.svg): üst şerit, avatar ve sekme simgesi (64×64 / 192×192 PNG, saydam)."""
from __future__ import annotations

from PIL import Image

from ui import tema
from ui.varliklar.png_uret import BOYUTLAR, ciz


def test_serit_ve_avatar_dosyadan():
    govde = tema.LOGO_DOSYASI.read_text(encoding="utf-8").split(">", 1)[1]
    assert govde.strip()[:20] in tema.LOGO_SVG and govde.strip()[:20] in tema.AVATAR_SVG
    assert 'width="30"' in tema.LOGO_SVG and 'width="28"' in tema.AVATAR_SVG
    assert tema.LOGO_SVG in tema.ust_serit()


def test_png_boyutlari_saydam_ve_guncel():
    for b in BOYUTLAR:
        png = Image.open(tema.VARLIKLAR / f"logo_{b}.png")
        assert png.size == (b, b) and png.mode == "RGBA"
        assert png.getpixel((0, 0))[3] == 0                          # köşe saydam
        assert png.getpixel((b // 2, int(b * 4 / 28)))[:3] == (0x1F, 0x7A, 0x4D)   # balon yeşil
        assert list(png.getdata()) == list(ciz(b).getdata())          # SVG'den yeniden üretilmiş hali
    assert tema.SEKME_SIMGESI.name == "logo_64.png"
