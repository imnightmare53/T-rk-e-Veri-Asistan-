"""Kareli defter teması: CSS'i ekler, logo ve küçük HTML parçalarını üretir."""
from __future__ import annotations

import html
from pathlib import Path

TEMA_CSS = Path(__file__).with_name("tema.css")

VARLIKLAR = Path(__file__).with_name("varliklar")
LOGO_DOSYASI = VARLIKLAR / "logo.svg"          # tek kaynak: üst şerit, avatar ve sekme simgesi (PNG'ler bundan)
SEKME_SIMGESI = VARLIKLAR / "logo_64.png"     # st.set_page_config(page_icon=...); üretim: ui/varliklar/png_uret.py


def logo_svg(boyut: int) -> str:
    """logo.svg, verilen piksel boyutunda (satır içi SVG)."""
    svg = LOGO_DOSYASI.read_text(encoding="utf-8").strip()
    return svg.replace("<svg ", f'<svg width="{boyut}" height="{boyut}" ', 1)


LOGO_SVG = logo_svg(30)
# st.chat_message avatarı için: Streamlit SVG metnini kendisi data URI'ye çevirir.
AVATAR_SVG = logo_svg(28)

# Sayfa dili: Streamlit'in index.html'i lang="en" ile gelir ve Chrome sayfayı İngilizce sanıp çeviri önerir.
# st.html(..., unsafe_allow_javascript=True) ana belgede çalışır: <html lang="tr" translate="no"> ve
# <meta name="google" content="notranslate"> eklenir (yeniden çalıştırmalarda yinelenmez).
DIL_BETIGI = (
    "<script>(()=>{const h=document.documentElement;h.lang='tr';h.setAttribute('translate','no');"
    "h.classList.add('notranslate');if(!document.querySelector('meta[name=google]')){"
    "const m=document.createElement('meta');m.name='google';m.content='notranslate';document.head.appendChild(m);}"
    "})();</script>"
)

ROL_ETIKETI = {"olcu": "ölçü", "kategori": "kategori", "zaman": "zaman", "kimlik": "kimlik", "belirsiz": "belirsiz"}


def tema_css() -> str:
    return TEMA_CSS.read_text(encoding="utf-8")


def ust_serit(alt_baslik: str = "Tablonuzu yükleyin, Türkçe sorun") -> str:
    return (
        '<div class="tva tva-serit" role="banner">'
        f"{LOGO_SVG}"
        '<div><div class="tva-serit-ad">Türkçe Veri Asistanı</div>'
        f'<div class="tva-serit-alt">{html.escape(alt_baslik)}</div></div></div>'
    )


def rozet(rol: str) -> str:
    """Rol rozeti; renk yanında rolün adı her zaman yazılı."""
    return f'<span class="tva-rozet tva-rozet-{rol}">{ROL_ETIKETI[rol]}</span>'


def adim_gostergesi(simdi: int) -> str:
    adimlar = ("Dosya yükle", "Sütunları kontrol et", "Analiz")
    parcalar = []
    for no, ad in enumerate(adimlar, 1):
        durum = "bitti" if no < simdi else "simdi" if no == simdi else "sonra"
        if no == 1 and durum == "bitti":
            ad = "Dosya yüklendi"
        okunan = {"bitti": "tamamlandı", "simdi": "şu anki adım", "sonra": "sonraki adım"}[durum]
        parcalar.append(
            f'<div class="tva-adim tva-adim-{durum}" aria-label="Adım {no}: {ad}, {okunan}">'
            f'<span class="tva-adim-no">{"✓" if durum == "bitti" else no}</span>{ad}</div>'
        )
    return f'<div class="tva tva-adimlar">{"".join(parcalar)}</div>'
