"""Veri okuma kenar durumları (uydurma dosyalar): data.loader.yukle -> data.reshape.duzenle -> data.profiler.profille.

Boş hücre, tamamen boş sütun, yinelenen satır, "1.250,50" ve "1,250.50" sayı biçimleri, 12.03.2024 tarihi, sıfırla
başlayan kimlik, en altta "Genel Toplam" satırı ve "Toplam" kelimesi geçen gerçek bir veri satırı.
"""
from datetime import datetime

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.roles import Rol, rolleri_belirle

TR = ("Kod;Şehir;Tutar;Tarih;Boş\n"
      "00125;Ankara;1.250,50;12.03.2024;\n"
      "00126;İzmir;;13.03.2024;\n"
      "00126;İzmir;;13.03.2024;\n"
      "00127;Toplam Gıda;2.000,00;14.03.2024;\n"
      "00128;Bursa;3.100,25;15.03.2024;\n"
      "Genel Toplam;;6.350,75;;\n")
EN = ('Kod,Şehir,Tutar\n'
      '00125,Ankara,"1,250.50"\n'
      '00126,İzmir,"2,000.00"\n'
      '00127,Bursa,"3,100.25"\n')


def _oku(tmp_path, ad, metin):
    yol = tmp_path / ad
    yol.write_text(metin, encoding="utf-8")
    y = yukle(yol)
    r = duzenle(y.df)
    return y, r, profille(r.df)


@pytest.fixture
def tr(tmp_path):
    return _oku(tmp_path, "tr.csv", TR)


def test_turkce_sayi_bicimi(tr):
    y, r, _ = tr
    assert y.ondalik == ","
    assert r.df["Tutar"].dtype.kind == "f"
    assert r.df.loc[0, "Tutar"] == 1250.50 and r.df.loc[4, "Tutar"] == 3100.25


def test_ingilizce_sayi_bicimi(tmp_path):
    y, r, _ = _oku(tmp_path, "en.csv", EN)
    assert y.ondalik == "."
    assert list(r.df["Tutar"]) == [1250.50, 2000.00, 3100.25]


def test_bos_hucre_eksik_sayilir(tr):
    _, r, p = tr
    assert r.df["Tutar"].isna().sum() == 2
    assert p.sutunlar["Tutar"].eksik_sayi == 2
    assert p.sutunlar["Tutar"].tip == "sayisal"


def test_tamamen_bos_sutun(tr):
    _, r, p = tr
    assert "Boş" in r.df.columns                         # atılmaz, işaretlenir
    assert p.sutunlar["Boş"].eksik_sayi == len(r.df)
    assert "tamamen_bos" in p.sutunlar["Boş"].ipuclari


def test_yinelenen_satir_silinmez(tr):
    _, r, _ = tr
    assert (r.df["Kod"] == "00126").sum() == 2
    assert r.df.duplicated().sum() == 1


def test_gun_ay_yil_tarihi(tr):
    _, _, p = tr
    sp = p.sutunlar["Tarih"]
    assert sp.tip == "tarih"
    assert sp.istatistik["ilk"] == pd.Timestamp(datetime(2024, 3, 12))     # 12 Mart, 3 Aralık değil
    assert sp.istatistik["son"] == pd.Timestamp(datetime(2024, 3, 15))


def test_sifirla_baslayan_kimlik(tr):
    _, r, p = tr
    assert r.df.loc[0, "Kod"] == "00125"                 # sayıya çevrilmez, baştaki sıfırlar kalır
    assert p.sutunlar["Kod"].tip == "metin"
    assert rolleri_belirle(p.sutunlar)["Kod"].ana is Rol.KIMLIK


def test_genel_toplam_atilir_toplam_gecen_veri_kalir(tr):
    _, r, p = tr
    assert "Genel Toplam" not in set(r.df["Kod"])
    assert any("Genel Toplam" in d for d in r.donusumler)
    assert "Toplam Gıda" in set(r.df["Şehir"])           # "Toplam" geçen gerçek veri satırı silinmez
    assert p.satir_sayisi == 5
    assert r.df["Tutar"].sum() == pytest.approx(1250.50 + 2000.00 + 3100.25)
