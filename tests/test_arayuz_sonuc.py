"""Sonuç kartı: grafik kuralları ve görünümü (viz/charts.py), parça değiştirme (ui/duzenleme.py), toplam satırı,
CSV ve dosya adı (ui/sonuc.py)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from data.executor import calistir
from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Planlayici
from nlu.schema import AnalizPlani, Filtre, Grafik, Islem, Pay, Periyot, Siralama, Zaman
from nlu.secim import Yurutucu
from ui import duzenleme as DZ
from ui import sonuc as R
from viz.charts import VURGU, ciz

VERI = Path(__file__).resolve().parents[1] / "eval" / "datasets"


@pytest.fixture(scope="module")
def pl():
    return Planlayici(profille(duzenle(yukle(VERI / "satis.csv").df).df))


@pytest.fixture()
def yurutucu(pl):
    return Yurutucu(pl.profil.df)


def bitir(pl, **k) -> AnalizPlani:
    return pl._bitir(AnalizPlani(**k), None)


def grafik(pl, **k):
    p = bitir(pl, **k)
    return p, ciz(calistir(pl.profil.df, p), p)


# --- grafik kuralları ----------------------------------------------------------------------------------------
def test_gruplu_sonuc_buyukten_kucuge_yatay_cubuk(pl):
    p, fig = grafik(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    (cubuk,) = fig.data
    assert cubuk.type == "bar" and cubuk.orientation == "h"
    assert list(cubuk.x) == sorted(cubuk.x, reverse=True)          # ilk satır en büyük; y ekseni ters: en üstte
    assert fig.layout.yaxis.autorange == "reversed"
    assert cubuk.marker.color == VURGU and cubuk.marker.cornerradius == 4
    assert cubuk.textposition == "outside" and "%{x:" in cubuk.texttemplate   # değer çubuğun ucunda


def test_artan_siralamada_kucukten_buyuge(pl):
    _, fig = grafik(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", siralama=Siralama("artan", 3))
    assert list(fig.data[0].x) == sorted(fig.data[0].x)


def test_zaman_cizgi(pl):
    p, fig = grafik(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY))
    assert p.grafik is Grafik.CIZGI and fig.data[0].type == "scatter" and "lines" in fig.data[0].mode
    assert list(fig.layout.xaxis.ticktext[:3]) == ["Oca 2023", "Mar 2023", "May 2023"]   # 24 ay, ikişer adım
    assert fig.data[0].customdata[0] == "Oca 2023" and "%{customdata}" in fig.data[0].hovertemplate


@pytest.mark.parametrize("periyot, kalip", [(Periyot.YIL, r"20\d\d"), (Periyot.GUN, r"\d\d\.\d\d\.20\d\d"),
                                            (Periyot.CEYREK, r"20\d\d Ç[1-4]")])
def test_zaman_etiketleri(pl, periyot, kalip):
    import re
    _, fig = grafik(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", periyot))
    assert all(re.fullmatch(kalip, x) for x in fig.layout.xaxis.ticktext)
    assert len(fig.layout.xaxis.ticktext) <= 12


def test_eksende_ondalik_yok_degerde_var(pl):
    _, fig = grafik(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    assert fig.layout.xaxis.tickformat == ",.0f"                       # 200.000
    assert "%{x:,.2f}" in fig.data[0].texttemplate                     # çubuk ucunda 1.269.024,42
    assert "%{x:,.2f}" in fig.data[0].hovertemplate
    _, fig = grafik(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY))
    assert fig.layout.yaxis.tickformat == ",.0f"                       # 8.000


def test_kucuk_aralikta_eksen():
    from viz.charts import _eksen
    assert _eksen(pd.Series([0.2, 1.5, 3.7])) == {"tickformat": ",.2~f"}
    assert _eksen(pd.Series([1, 2, 5])) == {"tickformat": ",d", "dtick": 1}
    assert _eksen(pd.Series([12.5, 300.25])) == {"tickformat": ",.0f"}


def test_zaman_ve_grup_seri_basina_cizgi(pl):
    _, fig = grafik(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", zaman=Zaman("Tarih", Periyot.YIL))
    assert len(fig.data) == pl.profil.df["Bölge"].nunique() and fig.layout.showlegend


def test_dagilim_histogram(pl):
    _, fig = grafik(pl, islem=Islem.DAGILIM, olcu="Satış Tutarı")
    assert fig.data[0].type == "histogram"


def test_iliski_nokta(pl):
    _, fig = grafik(pl, islem=Islem.ILISKI, olcu="Satış Adedi", olcu2="Satış Tutarı")
    assert fig.data[0].type == "scatter" and fig.data[0].mode == "markers"


@pytest.mark.parametrize("k", [dict(islem=Islem.ORTALAMA, olcu="Satış Tutarı"),
                               dict(islem=Islem.LISTE, olcu="Satış Tutarı", siralama=Siralama("azalan", 5))])
def test_tek_sayi_ve_liste_grafiksiz(pl, k):
    assert grafik(pl, **k)[1] is None


def test_turkce_ve_saydam_gorunum(pl):
    for k in (dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"),
              dict(islem=Islem.ILISKI, olcu="Satış Adedi", olcu2="Satış Tutarı")):
        lay = grafik(pl, **k)[1].layout
        assert lay.separators == ",."
        assert lay.paper_bgcolor == lay.plot_bgcolor == "rgba(0,0,0,0)"
        assert lay.font.family.startswith("Figtree")
        assert lay.xaxis.gridcolor == lay.yaxis.gridcolor == "#E4EAE3"
        assert "~s" not in (lay.yaxis.tickformat or "") and "~s" not in (lay.xaxis.tickformat or "")  # "150k" yok


# --- parça değiştirme (modeller çağrılmaz) ----------------------------------------------------------------------
def test_olcu_secenekleri_simdikini_icermez(pl):
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    etiketler = [s.etiket for s in DZ.secenekler("olcu", p, pl)]
    assert "Satış Adedi" in etiketler and "Satış Tutarı" not in etiketler


def test_grup_secenekleri(pl):
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    sec = {s.etiket: s.plan for s in DZ.secenekler("boyut", p, pl)}
    assert sec["gruplama yok"].boyut is None and sec["Şehir"].boyut == "Şehir" and "Bölge" not in sec
    assert "Tarih" not in sec                                         # tarih "zaman" parçasından değişir


def test_degistirme_asil_plani_bozmaz(pl):
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", filtreler=[Filtre("Bölge", "!=", "Ege")])
    once = p.to_json()
    for alan in ("olcu", "islem", "boyut", "filtre:0"):
        DZ.secenekler(alan, p, pl)
    assert p.to_json() == once


def test_islem_degisince_yeniden_calisir(pl, yurutucu):
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    ort = next(s.plan for s in DZ.secenekler("islem", p, pl) if s.etiket == "ortalaması")
    d = DZ.uygula(pl, yurutucu, ort)
    assert not d.hata and d.plan.islem is Islem.ORTALAMA and d.plan.grafik is Grafik.SUTUN
    beklenen = pl.profil.df.groupby("Bölge")["Satış Tutarı"].mean()
    assert dict(zip(d.tablo["Bölge"], d.tablo.iloc[:, 1])) == pytest.approx(beklenen.to_dict())


def test_sayim_secenegi_olcuyu_birakir(pl):
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    say = next(s.plan for s in DZ.secenekler("islem", p, pl) if s.etiket == "satır sayısı")
    assert say.islem is Islem.SAYIM and say.olcu is None and say.boyut == "Bölge"


def test_periyot_ve_siralama_secenekleri(pl):
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY),
              siralama=Siralama("azalan", 5))
    assert {s.plan.zaman.periyot for s in DZ.secenekler("periyot", p, pl)} >= {Periyot.YIL, Periyot.CEYREK}
    n = {s.etiket: s.plan.siralama for s in DZ.secenekler("siralama_n", p, pl)}
    assert n["10"].n == 10 and n["hepsi"].n is None and "5" not in n
    yon = {s.etiket: s.plan.siralama for s in DZ.secenekler("siralama_yon", p, pl)}
    assert yon["sıralama yok"] is None and any(v and v.yon == "artan" for v in yon.values())


def test_filtre_kaldir_ve_ekle(pl, yurutucu):
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", filtreler=[Filtre("Bölge", "==", "Ege")])
    (kaldir,) = DZ.secenekler("filtre:0", p, pl)
    assert kaldir.plan.filtreler == []
    yeni = DZ.filtre_ekle(p, "Ürün Kategorisi", "==", "Gıda")
    d = DZ.uygula(pl, yurutucu, yeni)
    assert not d.hata and len(d.plan.filtreler) == 2 and len(d.tablo) == 1
    assert DZ.filtre_ekle(p, "Bölge", "~", "x") is None              # geçersiz işleç


def test_siralama_ekle(pl, yurutucu):
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Şehir")
    d = DZ.uygula(pl, yurutucu, DZ.siralama_ekle(p, "azalan", 3))
    assert not d.hata and len(d.tablo) == 3
    assert DZ.siralama_ekle(p, "artan", 0).siralama.n is None         # 0: hepsi


def test_calismayan_plan_hata_doner(pl, yurutucu):
    assert DZ.uygula(pl, yurutucu, None).hata
    bozuk = AnalizPlani(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Böyle Bir Sütun Yok")
    d = DZ.uygula(pl, yurutucu, bozuk)
    assert d.hata and d.plan is None


def test_uygula_model_cagirmaz(pl, yurutucu, monkeypatch):
    import nlu.secim as secim
    monkeypatch.setattr(secim.Secici, "anla", lambda *a, **k: pytest.fail("model çağrıldı"))
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    assert not DZ.uygula(pl, yurutucu, DZ.secenekler("olcu", p, pl)[0].plan).hata


# --- toplam satırı, CSV, dosya adı ------------------------------------------------------------------------------
def test_toplam_satiri_toplamda_var(pl):
    p = bitir(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    t = calistir(pl.profil.df, p).tablo
    ((ad, deger),) = R.toplam_satiri(t, p)
    assert ad == "Toplam Satış Tutarı" and deger == "5.329.196,36"


@pytest.mark.parametrize("k", [dict(islem=Islem.ORTALAMA, olcu="Satış Tutarı", boyut="Bölge"),
                               dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", pay=Pay()),
                               dict(islem=Islem.TOPLAM, olcu="Satış Tutarı")])
def test_toplam_satiri_anlamsizsa_yok(pl, k):
    p = bitir(pl, **k)
    assert R.toplam_satiri(calistir(pl.profil.df, p).tablo, p) == []


def test_csv_turkce_excel_bicimi():
    t = pd.DataFrame({"Bölge": ["Ege"], "Tutar": [1234.5], "Tarih": pd.to_datetime(["2024-03-05"])})
    b = R.csv_baytlari(t)
    assert b.startswith(b"\xef\xbb\xbf")
    assert b.decode("utf-8-sig").splitlines() == ["Bölge;Tutar;Tarih", "Ege;1234,5;05.03.2024"]


def test_csv_formul_enjeksiyonu():
    t = pd.DataFrame({"Ad": ["=SUM(A1:A9)", "+90 555", "-kar", "@cmd", "\tsekme", "\rsatir", "Ege"],
                      "Tutar": [-5, -2.5, 0, 1, 2, 3, 4],
                      "=Sütun": [-3, "-3", None, "a=b", "x", "y", "z"]})
    import csv
    import io
    satirlar = list(csv.reader(io.StringIO(R.csv_baytlari(t).decode("utf-8-sig")), delimiter=";"))
    assert satirlar[0] == ["Ad", "Tutar", "'=Sütun"]
    assert [s[0] for s in satirlar[1:]] == ["'=SUM(A1:A9)", "'+90 555", "'-kar", "'@cmd", "'\tsekme", "'\rsatir", "Ege"]
    assert [s[1] for s in satirlar[1:]] == ["-5,0", "-2,5", "0,0", "1,0", "2,0", "3,0", "4,0"]   # sayı: dokunulmaz
    assert [s[2] for s in satirlar[1:4]] == ["-3", "'-3", ""]       # metin "-3" korunur, sayı -3 korunmaz
    assert satirlar[4][2] == "a=b"                                 # ortada = olan metin değişmez
    assert list(t["Ad"])[0] == "=SUM(A1:A9)"                       # özgün tablo değişmez


def test_dosya_adi():
    assert R.dosya_adi("Bölge bazında toplam Satış Tutarı, ilk 5") == "bolge_bazinda_toplam_satis_tutari_ilk_5"
    assert R.dosya_adi("???") == "sonuc"


def test_degisen_notu():
    assert R.degisen_notu([]) == ""
    assert R.degisen_notu(["olcu"]) == "1 parçayı siz değiştirdiniz (ölçü)"
    assert R.degisen_notu(["siralama_yon", "siralama_n", "filtre"]) == "2 parçayı siz değiştirdiniz (sıralama, filtre)"


def test_yil_ve_kimlik_ayiricisiz():
    from ui import bicim
    t = pd.DataFrame({"Yıl": [2015, 2016], "Protokol No": [202400001, 202400002], "Toplam": [5719602101.449, 1.5]})
    html = bicim.tablo(t, duz={"Yıl", "Protokol No"}).to_html()
    assert "2015" in html and "2.015" not in html and "202400001" in html
    assert "5.719.602.101,45" in html


def test_sayisal_yil_ekseni():
    pl = Planlayici(profille(duzenle(yukle(VERI / "ibb_dogalgaz_aylik.xlsx").df).df))
    p = pl._bitir(AnalizPlani(islem=Islem.TOPLAM, olcu="Dogalgaz Tüketim Miktarı (m3)", boyut="Yıl"), None)
    fig = ciz(calistir(pl.profil.df, p), p)
    assert p.grafik is Grafik.CIZGI and fig.layout.xaxis.tickformat == "d"
    assert R.duz_sutunlar(pl) >= {"Yıl", "Ay No"}
