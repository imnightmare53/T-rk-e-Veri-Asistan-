"""Gereksiz soruların azaltılması (karar 2026-12-07).

- Karar 1b (değişti): işlem söylenmemişse soru sorulmaz; toplanabilir ölçü toplanır, yoğun ölçünün ortalaması
  alınır ve uyarılır.
- Tarih sütunu: kullanıcı bir tabloda seçince hatırlanır, aynı soru o tabloda bir daha sorulmaz.
Her kural iki veri kümesinde sınanır.
"""
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import Islem

KOK = Path(__file__).resolve().parent.parent


def _pl(ad):
    return Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / ad).df).df), Ayarlar(anlam=False))


@pytest.fixture(scope="module")
def pl():
    onbellek = {}

    def al(ad):
        if ad not in onbellek:
            onbellek[ad] = _pl(ad)
        return onbellek[ad]
    return al


def _islem_secenegi(s):
    return [a.etiket for a in s.alternatifler if a.etiket in {i.value for i in Islem}]


# --- Karar 1b -------------------------------------------------------------
@pytest.mark.parametrize("veri,komut,olcu", [
    ("satis.csv", "Bölgelere göre satış tutarı", "Satış Tutarı"),
    ("gorulmemis_ayakkabi.csv", "Renklere göre satış adedi", "Adet"),
])
def test_toplanabilir_olcu_toplanir_soru_yok(pl, veri, komut, olcu):
    s = pl(veri).planla(komut)
    assert (s.plan.islem, s.plan.olcu) == (Islem.TOPLAM, olcu)
    assert _islem_secenegi(s) == [] and not s.plan.uyarilar


@pytest.mark.parametrize("veri,komut,olcu", [
    ("sentetik_ik.xlsx", "Unvana göre maaş", "BrutMaas"),
    ("gorulmemis_emlak.csv", "ilçelere göre fiyat", "Fiyat (TL)"),
])
def test_yogun_olcu_ortalama_uyari_soru_yok(pl, veri, komut, olcu):
    s = pl(veri).planla(komut)
    assert (s.plan.islem, s.plan.olcu) == (Islem.ORTALAMA, olcu)
    assert _islem_secenegi(s) == [] and any("ortalaması alındı" in u for u in s.plan.uyarilar)


@pytest.mark.parametrize("veri,komut,islem", [
    ("satis.csv", "Bölgelere göre ortalama satış tutarı", Islem.ORTALAMA),
    ("sentetik_ik.xlsx", "Unvana göre toplam maaş", Islem.TOPLAM),     # söylenen işlem korunur
])
def test_soylenen_islem_degismez(pl, veri, komut, islem):
    assert pl(veri).planla(komut).plan.islem is islem


# --- tarih sütunu tercihi --------------------------------------------------
@pytest.mark.parametrize("veri,komut,ikinci", [
    ("sentetik_hastane.csv", "Aylık toplam yatış süresi", "Taburcu Tarihi"),
    ("sentetik_ik.xlsx", "aylık toplam maaş", "AyrilisTarihi"),
])
def test_tarih_secimi_hatirlanir(veri, komut, ikinci):
    pl = _pl(veri)                                     # tercih planlayıcıda tutulur: her test kendi tablosu
    s = pl.planla(komut)
    secenek = next(a for a in s.alternatifler if a.etiket == f"tarih sütunu: {ikinci}")
    pl.secenek_secildi(secenek)
    s2 = pl.planla(komut)
    assert s2.plan.zaman.sutun == ikinci
    assert not any(a.etiket.startswith("tarih sütunu") for a in s2.alternatifler)


def test_tercih_tabloya_bagli_ve_adi_gecen_sutun_onde():
    pl = _pl("sentetik_hastane.csv")
    pl.tarih_sutunu_sec("Taburcu Tarihi")
    assert pl.planla("yatış tarihine göre aylık hasta sayısı").plan.zaman.sutun == "Yatış Tarihi"
    baska = _pl("sentetik_hastane.csv")                # yeni oturum / yeni tablo: tercih yok, soru var
    assert any(a.etiket.startswith("tarih sütunu") for a in baska.planla("Aylık toplam yatış süresi").alternatifler)
    with pytest.raises(ValueError):
        pl.tarih_sutunu_sec("Klinik")


# --- Karar 1b görünümü: soru değil, sonucun altında tek tıklık başka görünüm ------------------
@pytest.mark.parametrize("veri,komut,etiket,islem", [
    ("satis.csv", "Bölgelere göre satışlar", "Satır sayısına göre gör", Islem.SAYIM),
    ("gorulmemis_ayakkabi.csv", "En çok satılan numara", "Satır sayısına göre gör", Islem.SAYIM),
    ("sentetik_ik.xlsx", "Unvana göre maaş", "Toplamına göre gör", Islem.TOPLAM),
    ("gorulmemis_emlak.csv", "ilçelere göre fiyat", "Toplamına göre gör", Islem.TOPLAM),
])
def test_varsayilan_islemde_gorunum(pl, veri, komut, etiket, islem):
    s = pl(veri).planla(komut)
    assert s.alternatifler == [] or _islem_secenegi(s) == []
    assert [(g.etiket, g.plan.islem) for g in s.gorunumler] == [(etiket, islem)]
    assert g_boyut_ayni(s)


def g_boyut_ayni(s):
    return all(g.plan.boyut == s.plan.boyut and g.plan.filtreler == s.plan.filtreler for g in s.gorunumler)


@pytest.mark.parametrize("veri,komut", [
    ("satis.csv", "Bölgelere göre toplam satış tutarı"),          # işlem söylendi: görünüm yok
    ("sentetik_ik.xlsx", "Unvana göre ortalama maaş"),
])
def test_soylenen_islemde_gorunum_yok(pl, veri, komut):
    assert pl(veri).planla(komut).gorunumler == []
