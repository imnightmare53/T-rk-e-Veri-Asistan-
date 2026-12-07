"""1. grup: "en / hangi" soruları (karar 2026-12-07: 1a süre/saat yoğun, 2a "en çok + ad" sayım, 3a/3b etiket).

Yama testi: her kural veri kümesi ya da sütun adı anmadan yazıldı ve en az iki veri kümesinde sınanır.
"""
from pathlib import Path

import pandas as pd
import pytest

from data.executor import calistir
from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import AnalizPlani, Islem

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def pl():
    onbellek = {}

    def al(ad):
        if ad not in onbellek:
            onbellek[ad] = Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / ad).df).df),
                                      Ayarlar(anlam=False))
        return onbellek[ad]
    return al


def _p(pl, veri, komut):
    return pl(veri).planla(komut)


# --- A: süre ve saat yoğun ölçü (karar 1a) ------------------------------
@pytest.mark.parametrize("veri,komut,olcu,boyut", [
    ("sentetik_okul.csv", "Haftalık ders saati en fazla olan ders", "haftalik_saat", "ders"),
    ("gorulmemis_kargo.csv", "teslim süresi en uzun olan firma", "teslim_suresi_saat", "firma"),
])
def test_a_sure_saat_ortalama(pl, veri, komut, olcu, boyut):
    p = _p(pl, veri, komut).plan
    assert (p.islem, p.olcu, p.boyut, p.siralama.n) == (Islem.ORTALAMA, olcu, boyut, 1)


def test_a_acik_toplam_toplam_kalir(pl):
    assert _p(pl, "sentetik_hastane.csv", "kliniklere göre toplam yatış süresi").plan.islem is Islem.TOPLAM


# --- B: hedef satırın kendisi --------------------------------------------
def test_b_tek_seferde_satir(pl):
    p = _p(pl, "gorulmemis_kafe.csv", "tek seferde maksimum satılan çay sayısı ve hangi şubede satıldığını bul").plan
    assert (p.islem, p.olcu, p.boyut, p.siralama.yon, p.siralama.n) == (Islem.LISTE, "adet", None, "azalan", 1)


def test_b_tek_sipariste_ikinci_veri(pl):
    p = _p(pl, "satis.csv", "tek siparişte en yüksek satış tutarı hangi şehirde").plan
    assert (p.islem, p.boyut, p.siralama.n) == (Islem.LISTE, None, 1)


@pytest.mark.parametrize("veri,komut", [
    ("gorulmemis_emlak.csv", "en pahalı beş evin ilçe ve ısınma türünü listele"),
    ("gorulmemis_kargo.csv", "en pahalı 3 gönderinin firma ve durumunu listele"),
])
def test_b_gosterilecek_sutun_gruplama_degil(pl, veri, komut):
    p = _p(pl, veri, komut).plan
    assert p.islem is Islem.LISTE and p.boyut is None


# --- C: "en çok + sütun olmayan ad" sayımdır (karar 2a) ------------------
@pytest.mark.parametrize("veri,komut,boyut", [
    ("sentetik_hastane.csv", "Hangi klinikte en çok hasta yatmış", "Klinik"),
    ("gorulmemis_kafe.csv", "en çok müşteri gelen şube", "şube"),
])
def test_c_sayim(pl, veri, komut, boyut):
    p = _p(pl, veri, komut).plan
    assert (p.islem, p.olcu, p.boyut) == (Islem.SAYIM, None, boyut)


@pytest.mark.parametrize("veri,komut", [
    ("ibb_muze_ziyaretci.xlsx", "2024'te en çok ziyaret edilen 5 müze"),     # birleşik fiil
    ("ibb_muze_ziyaretci.xlsx", "En az ziyaretçi alan müze"),                 # tek genel ölçü
    ("ibb_dogalgaz_aylik.xlsx", "2023'te en çok gaz tüketen 10 ilçe"),        # sayılabilir ölçü anıldı
])
def test_c_uygulanmaz(pl, veri, komut):
    assert _p(pl, veri, komut).plan.islem is not Islem.SAYIM


# --- D: yer / kurum adı -> tablonun yer sütunu ----------------------------
@pytest.mark.parametrize("veri,komut,boyut", [
    ("gorulmemis_kafe.csv", "Çay fiyatı en ucuz olan kafeyi listele", "şube"),
    ("gorulmemis_kafe.csv", "en çok satan pastane", "şube"),
    ("gorulmemis_kargo.csv", "en ucuz kargo şirketi", "firma"),
])
def test_d_yer_sutunu(pl, veri, komut, boyut):
    s = _p(pl, veri, komut)
    assert s.plan.boyut == boyut
    assert s.aciklanamayan == []


def test_d_diger_kategoriler_secenek(pl):
    s = _p(pl, "gorulmemis_kafe.csv", "en ucuz kafe")
    assert any(a.plan.boyut == "ürün" for a in s.alternatifler)


def test_d_yer_sutunu_yoksa_baglanmaz(pl):
    s = _p(pl, "satis.csv", "en çok satış yapan mağaza")
    assert "mağaza" in s.aciklanamayan


def test_d_ilgi_ekli_yer_adi_hedef_degil(pl):
    s = _p(pl, "sentetik_okul.csv", "Okulun en başarılı öğretmeni kim")
    assert not any(e.ifade.startswith("okul") for e in s.adimlar.get("eslesmeler", []))


# --- E: ilk N'de eşitlik ---------------------------------------------------
def test_e_esitler_gosterilir_gruplu():
    df = pd.DataFrame({"şube": ["A", "B", "C", "D"], "fiyat": [25, 25, 30, 25]})
    s = calistir(df, AnalizPlani.from_dict({"islem": "ortalama", "olcu": "fiyat", "boyut": "şube",
                                            "siralama": {"yon": "artan", "n": 1}}))
    assert sorted(s.tablo["şube"]) == ["A", "B", "D"] and any("Eşitlik" in u for u in s.uyarilar)


def test_e_esitler_gosterilir_liste():
    df = pd.DataFrame({"ev": ["x", "y", "z"], "fiyat": [9, 9, 3]})
    s = calistir(df, AnalizPlani.from_dict({"islem": "liste", "olcu": "fiyat",
                                            "siralama": {"yon": "azalan", "n": 1}}))
    assert sorted(s.tablo["ev"]) == ["x", "y"]


def test_e_esitlik_yoksa_n_satir():
    df = pd.DataFrame({"şube": ["A", "B"], "fiyat": [1, 2]})
    s = calistir(df, AnalizPlani.from_dict({"islem": "toplam", "olcu": "fiyat", "boyut": "şube",
                                            "siralama": {"yon": "azalan", "n": 1}}))
    assert list(s.tablo["şube"]) == ["B"] and not s.uyarilar
