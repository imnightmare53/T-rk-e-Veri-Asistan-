"""Tek tıkla çalıştırma: kurulum/kaynaklar.json ve arayüzün "model sunucusu kapalı" şeridi (RISKLER 13)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from nlu import model_sunucu
from ui import oturum as O

KOK = Path(__file__).resolve().parents[1]
KAYNAKLAR = json.loads((KOK / "kurulum" / "kaynaklar.json").read_text(encoding="utf-8"))
SHA = re.compile(r"^[0-9a-f]{64}$")


def _dosyalar():
    yield KAYNAKLAR["temel_model"]
    yield from KAYNAKLAR["adaptorler"]
    yield from KAYNAKLAR["llama_cpp"]["cuda"]
    yield from KAYNAKLAR["llama_cpp"]["cpu"]
    yield from KAYNAKLAR["uv"]["dosyalar"].values()


@pytest.mark.parametrize("d", list(_dosyalar()), ids=lambda d: d["url"].rsplit("/", 1)[-1])
def test_her_indirmenin_https_adresi_boyutu_ve_sha256_ozeti_var(d):
    assert d["url"].startswith("https://")
    assert isinstance(d["boyut"], int) and d["boyut"] > 0
    assert SHA.match(d["sha256"])


def test_dosya_adlari_model_sunucusunun_bekledigi_adlarla_ayni():
    # Başlatıcı yolları nlu/model_sunucu.py'den okur; kaynaklar.json yalnız adresleri verir. Adlar ayrışmamalı.
    assert KAYNAKLAR["temel_model"]["dosya"] == model_sunucu.MODELLER["gemma"]
    assert [a["dosya"] for a in KAYNAKLAR["adaptorler"]] == list(model_sunucu.ADAPTORLER["gemma"])
    assert KAYNAKLAR["temel_model"]["url"].endswith("/" + KAYNAKLAR["temel_model"]["dosya"])
    for a in KAYNAKLAR["adaptorler"]:
        assert a["url"].endswith("/" + a["dosya"])


def test_ozetler_dondurma_kaydiyla_ayni():
    # DONDURMA.md "Model ve adaptör dosyalarının SHA256 kaydı" (2026-12-17)
    dondurma = (KOK / "DONDURMA.md").read_text(encoding="utf-8")
    for d in (KAYNAKLAR["temel_model"], *KAYNAKLAR["adaptorler"]):
        assert d["sha256"] in dondurma, d["dosya"]


def test_baslatici_utf8_bom_ile_kaydedilmis():
    # Windows PowerShell 5.1 BOM'suz betiği ANSI okur; Türkçe mesajlar bozulur.
    assert (KOK / "kurulum" / "baslat.ps1").read_bytes()[:3] == b"\xef\xbb\xbf"
    assert b"\xef\xbb\xbf" not in (KOK / "Baslat.bat").read_bytes()[:3]       # cmd BOM'lu .bat'i okuyamaz


def test_serit_sunucu_hazirken_bos():
    assert O.sunucu_serit_html("hazir") == ""


@pytest.mark.parametrize("durum", ["kapali", "ayar"])
def test_serit_sunucu_hazir_degilken_uyarir_ve_ne_yapilacagini_soyler(durum):
    h = O.sunucu_serit_html(durum)
    assert 'role="alert"' in h and "tva-sunucu-serit" in h
    assert "Baslat.bat" in h
    assert O.SUNUCU_MESAJI[durum][0] in h


def test_serit_durumu_kisa_sure_saklanir(monkeypatch):
    monkeypatch.setitem(O._serit_onbellegi, "durum", None)
    sayac = []

    def denetle():
        sayac.append(1)
        return "kapali"

    assert O.sunucu_durumu_onbellekli(100.0, denetle) == "kapali"
    assert O.sunucu_durumu_onbellekli(100.0 + O.SERIT_SURESI - 1, denetle) == "kapali"
    assert len(sayac) == 1
    O.sunucu_durumu_onbellekli(100.0 + O.SERIT_SURESI, denetle)
    assert len(sayac) == 2


@pytest.mark.parametrize("durum,var", [("kapali", True), ("hazir", False)])
def test_uygulama_acilista_seridi_gosterir(monkeypatch, tmp_path, durum, var):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("TVA_UYGULAMA_KLASORU", str(tmp_path))
    monkeypatch.setattr(O, "sunucu_durumu", lambda: durum)
    monkeypatch.setitem(O._serit_onbellegi, "durum", None)
    at = AppTest.from_file(str(KOK / "app" / "streamlit_app.py"), default_timeout=60).run()
    assert not at.exception
    govde = " ".join(str(getattr(e, "body", "")) for e in at.get("html"))
    assert ('class="tva tva-sunucu-serit" role="alert"' in govde) is var


def test_arayuz_disariya_istek_atmaz_ve_istatistik_gondermez():
    # Yazı tipi app/static'ten gelir (Google Fonts yok); Streamlit kullanım istatistiği kapalı.
    import tomllib
    ayar = tomllib.loads((KOK / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert ayar["browser"]["gatherUsageStats"] is False
    assert ayar["server"]["enableStaticServing"] is True
    for f in ayar["theme"]["fontFaces"]:
        assert (KOK / f["url"]).is_file(), f["url"]
    css = (KOK / "ui" / "tema.css").read_text(encoding="utf-8")
    assert not re.search(r"url\(\s*[\"']?https?://", css)
    assert "http" not in ayar["theme"]["font"]
    ps1 = (KOK / "kurulum" / "baslat.ps1").read_text(encoding="utf-8-sig")
    assert "'--browser.gatherUsageStats', 'false'" in ps1 and "'--server.address', '127.0.0.1'" in ps1
