"""Streamlit arayüzü. Çalıştırma (proje kökünden):

    streamlit run app/streamlit_app.py

Adım 1: tema ve boş iskelet (üst şerit, yan panel, sohbet alanı). Yükleme, sütun onayı ve P5 sohbeti sonraki
adımlarda eklenir.
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

KOK = Path(__file__).resolve().parents[1]
if str(KOK) not in sys.path:                 # streamlit betiğin klasörünü (app/) ekler, proje kökünü eklemez
    sys.path.insert(0, str(KOK))

from ui.tema import AVATAR_SVG, adim_gostergesi, tema_css, ust_serit  # noqa: E402

st.set_page_config(page_title="Türkçe Veri Asistanı", page_icon="📊", layout="centered",
                   initial_sidebar_state="expanded")
st.html(f"<style>{tema_css()}</style>")


def yan_panel() -> None:
    with st.sidebar:
        st.html('<div class="tva tva-panel-baslik">Dosya</div>'
                '<div class="tva tva-panel-bos">Henüz dosya yüklenmedi.</div>')
        st.html('<hr class="tva-ayirici">')
        st.html('<div class="tva tva-panel-baslik">Özet</div>'
                '<div class="tva tva-ozet-izgara">'
                + "".join(f'<div class="tva-ozet-kutu"><div class="tva-ozet-deger">–</div>'
                          f'<div class="tva-ozet-etiket">{e}</div></div>'
                          for e in ("kayıt", "dönem", "ölçü 1", "ölçü 2"))
                + "</div>")
        st.html('<hr class="tva-ayirici">')
        st.html('<div class="tva tva-panel-baslik">Sütun rolleri</div>'
                '<div class="tva tva-panel-bos">Dosya yüklenince burada görünecek.</div>')
        st.html('<hr class="tva-ayirici">')
        st.html('<div class="tva tva-panel-baslik">Örnek komutlar</div>'
                '<div class="tva tva-panel-bos">Dosya yüklenince tablonuza göre önerilecek.</div>')


def sohbet_alani() -> None:
    with st.chat_message("assistant", avatar=AVATAR_SVG):
        st.markdown("Merhaba! Bir CSV ya da Excel tablosu yükleyin, sonra ne görmek istediğinizi Türkçe yazın. "
                    "Örneğin: *bölgelere göre toplam satış*.")
    with st.chat_message("user"):
        st.markdown("bölgelere göre toplam satış")          # iskelet: balon görünümü için örnek
    st.chat_input("Önce bir dosya yükleyin", disabled=True)


st.html(ust_serit())
st.html(adim_gostergesi(1))
yan_panel()
sohbet_alani()
