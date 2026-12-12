"""Grafik çeşitlendirmesi (viz/gorunum.py, viz/charts.py): sonuç türüne göre sunulan türler, yıl karşılaştırması
koşulu, r'nin sözlü karşılığı, grafik verisi = tablo verisi, palet."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from data.executor import calistir
from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Planlayici
from nlu.schema import AnalizPlani, Filtre, Islem, Pay, Periyot, Siralama, Zaman
from ui import sonuc as R
from viz import gorunum as G
from viz.charts import ISI_SKALASI, SERI_RENKLERI, VURGU, ciz
from viz.gorunum import Tur

VERI = Path(__file__).resolve().parents[1] / "eval" / "datasets"


@pytest.fixture(scope="module")
def pl():
    return Planlayici(profille(duzenle(yukle(VERI / "satis.csv").df).df))


def kur(pl, **k):
    p = pl._bitir(AnalizPlani(**k), None)
    return p, calistir(pl.profil.df, p)


TOPLAM_BOLGE = dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
ORT_BOLGE = dict(islem=Islem.ORTALAMA, olcu="Satış Tutarı", boyut="Bölge")
AYLIK = dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY))
ORAN = dict(islem=Islem.SAYIM, pay=Pay([Filtre("Bölge", "==", "Ege")]))


# --- sunulan türler ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("k, beklenen", [
    (ORAN, [Tur.SAYI, Tur.YUZDE, Tur.HALKA]),
    (TOPLAM_BOLGE, [Tur.YATAY, Tur.DIKEY, Tur.HALKA, Tur.TREEMAP]),
    (dict(islem=Islem.SAYIM, boyut="Bölge"), [Tur.YATAY, Tur.DIKEY, Tur.HALKA, Tur.TREEMAP]),
    (ORT_BOLGE, [Tur.YATAY, Tur.DIKEY, Tur.LOLLIPOP]),
    (dict(islem=Islem.MEDYAN, olcu="Satış Tutarı", boyut="Bölge"), [Tur.YATAY, Tur.DIKEY, Tur.LOLLIPOP]),
    (dict(islem=Islem.STD_SAPMA, olcu="Satış Tutarı", boyut="Bölge"), [Tur.YATAY, Tur.DIKEY, Tur.LOLLIPOP]),
    (AYLIK, [Tur.CIZGI, Tur.ALAN, Tur.DIKEY, Tur.YIL]),
    (dict(islem=Islem.ORTALAMA, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY)), [Tur.CIZGI, Tur.YIL]),
    (dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.CEYREK)),
     [Tur.CIZGI, Tur.ALAN, Tur.DIKEY]),
    (dict(islem=Islem.SAYIM, zaman=Zaman("Tarih", Periyot.CEYREK)), [Tur.CIZGI, Tur.ALAN, Tur.DIKEY]),
    (dict(islem=Islem.MEDYAN, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.CEYREK)), [Tur.CIZGI]),
    (dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", zaman=Zaman("Tarih", Periyot.CEYREK)),
     [Tur.COK_CIZGI, Tur.ISI]),
    (dict(islem=Islem.DAGILIM, olcu="Satış Tutarı"), [Tur.HISTOGRAM, Tur.KUTU]),
    (dict(islem=Islem.ILISKI, olcu="Satış Tutarı", olcu2="Satış Adedi"), [Tur.NOKTA]),
    (dict(islem=Islem.ORTALAMA, olcu="Satış Tutarı"), [Tur.SAYI]),
    (dict(islem=Islem.LISTE), []),
])
def test_sunulan_turler(pl, k, beklenen):
    p, s = kur(pl, **k)
    assert G.secenekler(p, s) == beklenen
    assert G.varsayilan(p, s) == (beklenen[0] if beklenen else None)


def test_ortalamada_halka_ve_treemap_yok(pl):
    for islem in (Islem.ORTALAMA, Islem.MEDYAN, Islem.MIN, Islem.MAKS, Islem.STD_SAPMA):
        t = G.secenekler(*kur(pl, islem=islem, olcu="Satış Tutarı", boyut="Bölge"))
        assert Tur.HALKA not in t and Tur.TREEMAP not in t


def test_halka_alti_grupla_sinirli_treemap_degil(pl):
    p, s = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Şehir")
    assert len(s.tablo) > 6
    t = G.secenekler(p, s)
    assert Tur.HALKA not in t and Tur.TREEMAP in t


def test_negatif_degerde_halka_ve_treemap_yok(pl):
    p, s = kur(pl, **TOPLAM_BOLGE)
    s.tablo.loc[0, s.y] = -5.0
    t = G.secenekler(p, s)
    assert Tur.HALKA not in t and Tur.TREEMAP not in t


def test_grup_zamanda_altidan_cok_grupta_cok_cizgi_yok(pl):
    p, s = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Şehir", zaman=Zaman("Tarih", Periyot.YIL))
    assert G.secenekler(p, s) == [Tur.ISI]


# --- yıl karşılaştırması koşulu -------------------------------------------------------------------------------------
def test_yil_karsilastirmasi_iki_yil_ve_aylik_ister(pl):
    p, s = kur(pl, **AYLIK)
    assert G.yil_karsilastirilabilir(p, s)
    tek_yil = dict(AYLIK, filtreler=[Filtre("Tarih", "yil==", 2023)])
    assert not G.yil_karsilastirilabilir(*kur(pl, **tek_yil))
    assert not G.yil_karsilastirilabilir(*kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı",
                                              zaman=Zaman("Tarih", Periyot.HAFTA)))


def test_yil_karsilastirmasi_cizimi(pl):
    p, s = kur(pl, **AYLIK)
    fig = ciz(s, p, Tur.YIL)
    assert [tr.name for tr in fig.data] == ["2023", "2024"]
    assert list(fig.layout.xaxis.ticktext) == ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki",
                                               "Kas", "Ara"]
    assert {a.text.split("</span> ")[-1] for a in fig.layout.annotations} == {"2023", "2024"}   # uçta yıl etiketi
    for tr in fig.data:                                         # grafik verisi = tablo verisi
        yil = s.tablo[s.tablo["Tarih"].dt.year == int(tr.name)]
        assert list(tr.y) == yil[s.y].tolist() and list(tr.x) == yil["Tarih"].dt.month.tolist()


# --- r'nin sözlü karşılığı ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("r, metin", [(0.1, "zayıf pozitif ilişki"), (-0.29, "zayıf negatif ilişki"),
                                      (0.3, "orta pozitif ilişki"), (-0.69, "orta negatif ilişki"),
                                      (0.7, "güçlü pozitif ilişki"), (-0.95, "güçlü negatif ilişki"),
                                      (0.0, "zayıf yönsüz ilişki")])
def test_r_sozlu(r, metin):
    assert G.r_sozlu(r) == metin


def test_nokta_r_ve_egilim(pl):
    p, s = kur(pl, islem=Islem.ILISKI, olcu="Satış Tutarı", olcu2="Satış Adedi")
    fig = ciz(s, p, Tur.NOKTA)
    r = s.ek["korelasyon"]
    assert len(fig.data) == 1 and fig.layout.annotations[0].text.startswith("r = ")
    assert G.r_sozlu(r) in fig.layout.annotations[0].text
    fig = ciz(s, p, Tur.NOKTA, egilim=True)
    assert len(fig.data) == 2 and fig.data[1].name == "eğilim"


# --- grafik verisi = tablo verisi ---------------------------------------------------------------------------------
def test_cubuk_halka_treemap_lollipop_verisi_tablo(pl):
    p, s = kur(pl, **TOPLAM_BOLGE)
    tablo = dict(zip(s.tablo["Bölge"], s.tablo[s.y]))
    for tur in (Tur.YATAY, Tur.DIKEY):
        tr = ciz(s, p, tur).data[0]
        x, y = (tr.y, tr.x) if tur is Tur.YATAY else (tr.x, tr.y)
        assert dict(zip(x, y)) == tablo
    assert dict(zip(ciz(s, p, Tur.DIKEY).data[0].x, ciz(s, p, Tur.DIKEY).data[0].y)) == tablo
    halka = ciz(s, p, Tur.HALKA).data[0]
    assert halka.type == "pie" and halka.hole == 0.55 and dict(zip(halka.labels, halka.values)) == tablo
    tm = ciz(s, p, Tur.TREEMAP).data[0]
    assert tm.type == "treemap" and dict(zip(tm.labels, tm.values)) == tablo
    p2, s2 = kur(pl, **ORT_BOLGE)
    lol = ciz(s2, p2, Tur.LOLLIPOP).data[1]
    assert dict(zip(lol.y, lol.x)) == dict(zip(s2.tablo["Bölge"], s2.tablo[s2.y]))


def test_alan_ve_cizgi_verisi_tablo(pl):
    p, s = kur(pl, **AYLIK)
    for tur in (Tur.CIZGI, Tur.ALAN):
        tr = ciz(s, p, tur).data[0]
        assert list(tr.y) == s.tablo[s.y].tolist()
    assert ciz(s, p, Tur.ALAN).data[0].fill == "tozeroy"


def test_isi_haritasi_verisi_ve_skala(pl):
    p, s = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", zaman=Zaman("Tarih", Periyot.CEYREK))
    hm = ciz(s, p, Tur.ISI).data[0]
    assert hm.type == "heatmap" and [list(c) for c in hm.colorscale] == ISI_SKALASI
    assert list(hm.y) == sorted(s.tablo["Bölge"].unique().tolist(), key=list(hm.y).index)
    for i, bolge in enumerate(hm.y):
        satir = s.tablo[s.tablo["Bölge"] == bolge].sort_values("Tarih")
        assert list(hm.z[i]) == pytest.approx(satir[s.y].tolist())
    assert "%{z:" in hm.texttemplate                     # hücrelerde değer


def test_kutu_ve_histogram_ham_degerler(pl):
    p, s = kur(pl, islem=Islem.DAGILIM, olcu="Satış Tutarı")
    assert list(ciz(s, p, Tur.KUTU).data[0].x) == s.tablo["Satış Tutarı"].tolist()
    assert list(ciz(s, p, Tur.HISTOGRAM).data[0].x) == s.tablo["Satış Tutarı"].tolist()


def test_oran_yuzde_cubugu_ve_halka(pl):
    p, s = kur(pl, **ORAN)
    oran = R.oran_parcalari(pl.profil.df, p)
    assert oran == (45.0, 300.0) and s.deger == pytest.approx(oran[0] / oran[1] * 100)
    fig = ciz(s, p, Tur.YUZDE, oran=oran)
    assert [tr.x[0] for tr in fig.data] == pytest.approx([15.0, 85.0])
    assert "45 / 300" in fig.layout.annotations[0].text and "%15" in fig.layout.annotations[0].text
    h = ciz(s, p, Tur.HALKA, kosul_adi=R.kosul_adi(p)).data[0]
    assert list(h.labels) == ["Bölge = Ege", "diğer"] and list(h.values) == pytest.approx([15.0, 85.0])
    assert ciz(s, p) is None                                # varsayılan: tek sayı


def test_baglam_satiri(pl):
    p, s = kur(pl, islem=Islem.ORTALAMA, olcu="Satış Tutarı")
    assert R.baglam_satiri(p, s) == "300 kaydın ortalaması"
    p, s = kur(pl, islem=Islem.ORTALAMA, olcu="Satış Tutarı", filtreler=[Filtre("Bölge", "==", "Ege")])
    assert R.baglam_satiri(p, s) == "45 kayıt üzerinden"


def test_her_turde_ipucu(pl):
    durumlar = [(TOPLAM_BOLGE, [Tur.YATAY, Tur.DIKEY, Tur.HALKA, Tur.TREEMAP]), (ORT_BOLGE, [Tur.LOLLIPOP]),
                (AYLIK, [Tur.CIZGI, Tur.ALAN, Tur.DIKEY, Tur.YIL]),
                (dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", zaman=Zaman("Tarih", Periyot.CEYREK)),
                 [Tur.COK_CIZGI, Tur.ISI]),
                (dict(islem=Islem.DAGILIM, olcu="Satış Tutarı"), [Tur.HISTOGRAM, Tur.KUTU]),
                (dict(islem=Islem.ILISKI, olcu="Satış Tutarı", olcu2="Satış Adedi"), [Tur.NOKTA]), (ORAN, [Tur.YUZDE])]
    for k, turler in durumlar:
        p, s = kur(pl, **k)
        for tur in turler:
            fig = ciz(s, p, tur)
            assert fig.layout.separators == ",."
            assert any(tr.hovertemplate for tr in fig.data), tur


def test_palet_sabit_sirali_ve_cok_cizgi_dogrudan_etiketli(pl):
    assert SERI_RENKLERI[0] == VURGU == "#1F7A4D" and len(SERI_RENKLERI) == 6
    p, s = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", zaman=Zaman("Tarih", Periyot.CEYREK))
    fig = ciz(s, p, Tur.COK_CIZGI)
    assert [tr.line.color for tr in fig.data] == list(SERI_RENKLERI[:len(fig.data)])
    assert len(fig.layout.annotations) == len(fig.data)           # her seri ucunda adıyla


def test_sirali_gruplu_sonuc_varsayilan_bugunku_gibi(pl):
    p, s = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", siralama=Siralama("azalan", 3))
    assert G.varsayilan(p, s) is Tur.YATAY
    assert ciz(s, p).data[0].orientation == "h"


def test_yuzdeler_turkce_bicimde(pl):
    p, s = kur(pl, **TOPLAM_BOLGE)
    for tur in (Tur.HALKA, Tur.TREEMAP):
        tr = ciz(s, p, tur).data[0]
        assert all(re.fullmatch(r"%\d+,\d", m) for m in tr.text)         # hep tek ondalık: "%23,8", "%21,0"
        assert "%{text}" in tr.texttemplate and "percent" not in tr.texttemplate


# --- zamanda dikey çubuk ------------------------------------------------------------------------------------------
def test_zamanda_dikey_cubuk_donem_sirasinda(pl):
    p, s = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.CEYREK))
    tr = ciz(s, p, Tur.DIKEY).data[0]
    assert tr.type == "bar" and tr.orientation != "h"
    assert list(tr.x)[:3] == ["2023 Ç1", "2023 Ç2", "2023 Ç3"]            # değere göre değil, dönem sırasıyla
    assert list(tr.y) == s.tablo[s.y].tolist()


# --- birden çok ölçü: tek eksen ya da yan yana paneller ------------------------------------------------------------
IKI_OLCU = dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", ek_olculer=["Satış Adedi"], boyut="Bölge")


def _eksenler(fig) -> list[str]:
    return [k for k in fig.layout.to_plotly_json() if k.startswith(("xaxis", "yaxis"))]


def test_ayni_olcek_kurali():
    t = pd.DataFrame({"a": [100.0, 50.0], "b": [20.0, 5.0], "c": [9.0, 1.0]})
    assert G.ayni_olcek(t, ["a", "b"])                     # 100 / 20 = 5 < 10
    assert not G.ayni_olcek(t, ["a", "c"])                 # 100 / 9 > 10
    assert G.ayni_olcek(t, ["a"])


def test_farkli_olcekte_yan_yana_paneller(pl):
    p, s = kur(pl, **IKI_OLCU)
    assert not G.ayni_olcek(s.tablo, G.degerler(s))
    for tur in (Tur.YATAY, Tur.DIKEY):
        fig = ciz(s, p, tur)
        assert len(fig.data) == 2 and {"xaxis2", "yaxis2"} <= set(_eksenler(fig))
        assert all(getattr(fig.layout[e], "overlaying", None) is None for e in _eksenler(fig))   # ikinci y ekseni yok
        assert [a.text for a in fig.layout.annotations] == G.degerler(s)                         # panel başlıkları
        grup = lambda tr: list(tr.y if tur is Tur.YATAY else tr.x)          # noqa: E731
        assert grup(fig.data[0]) == grup(fig.data[1])                       # aynı grup sırası
        for tr, y in zip(fig.data, G.degerler(s)):                          # panel verisi = tablo sütunu
            assert dict(zip(grup(tr), tr.x if tur is Tur.YATAY else tr.y)) == dict(zip(s.tablo["Bölge"], s.tablo[y]))


def test_ayni_olcekte_tek_eksen(pl):
    p, s = kur(pl, **IKI_OLCU)
    s.tablo["Toplam Satış Adedi"] = s.tablo["Toplam Satış Adedi"] * 1000      # ölçekler yaklaşır
    assert G.ayni_olcek(s.tablo, G.degerler(s))
    fig = ciz(s, p, Tur.YATAY)
    assert len(fig.data) == 2 and "xaxis2" not in _eksenler(fig) and fig.layout.barmode == "group"


def test_zamanda_farkli_olcekte_cizgi_panelleri(pl):
    p, s = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", ek_olculer=["Satış Adedi"],
               zaman=Zaman("Tarih", Periyot.CEYREK))
    fig = ciz(s, p, Tur.CIZGI)
    assert len(fig.data) == 2 and "yaxis2" in _eksenler(fig)
    assert all(getattr(fig.layout[e], "overlaying", None) is None for e in _eksenler(fig))
    assert [list(tr.y) for tr in fig.data] == [s.tablo[y].tolist() for y in G.degerler(s)]


def test_halkanin_ortasinda_toplam(pl):
    p, s = kur(pl, **TOPLAM_BOLGE)
    (orta,) = ciz(s, p, Tur.HALKA).layout.annotations
    assert "5.329.196" in orta.text and "toplam Satış Tutarı" in orta.text
    assert (orta.x, orta.y) == (0.5, 0.5)
    p, s = kur(pl, islem=Islem.SAYIM, boyut="Bölge")
    assert "300" in ciz(s, p, Tur.HALKA).layout.annotations[0].text
    assert "toplam kayıt" in ciz(s, p, Tur.HALKA).layout.annotations[0].text


def test_oran_halkasinin_ortasinda_yuzde_ve_parcalar(pl):
    p, s = kur(pl, **ORAN)
    (orta,) = ciz(s, p, Tur.HALKA, oran=(45.0, 300.0), kosul_adi="Bölge = Ege").layout.annotations
    assert "%15,0" in orta.text and "45 / 300" in orta.text


def test_zamanda_dikey_cubukta_en_cok_8_isaret(pl):
    p, s = kur(pl, **AYLIK)
    fig = ciz(s, p, Tur.DIKEY)
    assert len(fig.data[0].x) == 24 and len(fig.layout.xaxis.tickvals) <= 8
    assert fig.layout.xaxis.tickangle == 0 and list(fig.layout.xaxis.ticktext[:2]) == ["Oca 2023", "Nis 2023"]
