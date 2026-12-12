"""Kareli defter teması: CSS'i ekler, logo ve küçük HTML parçalarını üretir."""
from __future__ import annotations

import html
from pathlib import Path

TEMA_CSS = Path(__file__).with_name("tema.css")

LOGO_SVG = (
    '<svg width="30" height="30" viewBox="0 0 28 28" role="img" aria-label="Türkçe Veri Asistanı logosu">'
    '<rect x="2" y="3" width="24" height="18" rx="5" fill="#1F7A4D"/>'
    '<path d="M8 21 L8 26 L13 21 Z" fill="#1F7A4D"/>'
    '<rect x="8" y="12" width="3" height="5" rx="1" fill="#fff"/>'
    '<rect x="12.5" y="8" width="3" height="9" rx="1" fill="#fff"/>'
    '<rect x="17" y="10" width="3" height="7" rx="1" fill="#fff"/></svg>'
)

# st.chat_message avatarı için: Streamlit SVG metnini kendisi data URI'ye çevirir.
AVATAR_SVG = LOGO_SVG.replace('width="30" height="30"', 'width="28" height="28"')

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
