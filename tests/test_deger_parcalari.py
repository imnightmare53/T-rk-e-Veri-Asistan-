"""Grup 2: değerin bir kısmının yazılması (nlu/deger_parcalari.py, karar 2026-12-07).

Yama testi: kurallar veri kümesi ya da sütun adı anmadan yazıldı; her biri en az iki veri kümesinde sınanır.
"""
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.deger_parcalari import DegerDizini, parcalar
from nlu.planner import Ayarlar, Planlayici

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


def _pl_df(df):
    return Planlayici(profille(df), Ayarlar(anlam=False))


def _filtreler(pl, veri, komut):
    p = pl(veri).planla(komut).plan
    return [(f.sutun, f.op, f.deger) for f in p.filtreler]


# --- dizin ---------------------------------------------------------------
def test_parcalar_kok_ve_harf_rakam_siniri():
    assert parcalar("Müze Gazhane C Binası") == ("muze", "gazhane", "c", "bina")      # iki tarafta da kök
    assert parcalar("M2-YENIKAPI-HACIOSMAN")[:2] == ("m", "2")
    assert parcalar("2+1") == ("2", "1")


def test_art_arda_ve_ayirt_edicilik():
    d = DegerDizini({"oda": ["1+1", "2+1", "3+1"], "ad": ["Müze A", "Müze B", "Müze C", "Saray"]})
    assert [u.degerler for u in d.ara(("2", "1"))] == [["2+1"]]
    assert d.ara(("21",)) == []                                    # "21 yaş" 2+1 değil
    assert d.ara(("1",)) == []                                     # yalnız rakam: değerin tamamı olmalı
    assert d.ara(("muze",)) == []                                  # değerlerin yarısından fazlasında: ayırt etmez
    assert d.ara(("c",)) == []                                     # tek harf


# --- değerin parçası ------------------------------------------------------
@pytest.mark.parametrize("veri,komut,beklenen", [
    ("sentetik_ik.xlsx", "Ar-Ge departmanının toplam maaş gideri", ("Departman", "==", "Ar-Ge")),
    ("ibb_rayli_sistem_2023.csv", "M2 hattının aylık yolcu sayısı", ("line", "==", "M2-YENIKAPI-HACIOSMAN")),
    ("gorulmemis_emlak.csv", "Of da bulunan 2+1 dairelerin ortalama fiyatı", ("Oda Sayısı", "==", "2+1")),
    ("gorulmemis_emlak.csv", "ısınma türü doğalgaz olan evlerin ortalama fiyatı", ("Isınma", "==", "Doğalgaz (Kombi)")),
    ("sentetik_okul.csv", "Güz döneminde ortalama vize notu", ("donem", "==", "2024-2025 Güz")),
    ("ibb_rayli_sistem_2023.csv", "T1 hattının toplam yolcu sayısı", ("line", "==", "T1-KABATAS-BAGCILAR")),
    ("sentetik_okul.csv", "Bahar dönemindeki ortalama final notu", ("donem", "==", "2024-2025 Bahar")),
])
def test_deger_parcasi_filtre(pl, veri, komut, beklenen):
    assert beklenen in _filtreler(pl, veri, komut)


def test_sutun_adi_ifadeye_katilir_boyut_olmaz(pl):
    """'Ar-Ge departmanının', 'M2 hattının': değer + sütun adı tek filtredir, sütun ayrıca gruplanmaz."""
    assert pl("sentetik_ik.xlsx").planla("Ar-Ge departmanının toplam maaş gideri").plan.boyut is None
    assert pl("ibb_rayli_sistem_2023.csv").planla("M2 hattının toplam yolcu sayısı").plan.boyut is None


def test_birden_cok_degere_uyarsa_hepsi_ve_tek_tek_secenek():
    df = pd.DataFrame({"isinma": ["Doğalgaz (Kombi)", "Doğalgaz (Merkezi)", "Soba", "Klima"] * 5,
                       "fiyat": range(20)})
    s = _pl_df(df).planla("doğalgaz ile ısınan evlerin ortalama fiyatı")
    assert ("isinma", "in", ["Doğalgaz (Kombi)", "Doğalgaz (Merkezi)"]) in [
        (f.sutun, f.op, f.deger) for f in s.plan.filtreler]
    tekler = [a for a in s.alternatifler if a.etiket.startswith("'doğalgaz'")]
    assert {a.plan.filtreler[0].deger for a in tekler} == {"Doğalgaz (Kombi)", "Doğalgaz (Merkezi)"}


def test_muze_adi_parcasi_ikinci_veri(pl):
    s = pl("ibb_muze_ziyaretci.xlsx").planla("Gazhane binalarının toplam ziyaretçisi")
    f = next(f for f in s.plan.filtreler if f.sutun == "Müze Adı")
    assert f.op == "in" and "Müze Gazhane C Binası" in f.deger and s.alternatifler


# --- korumalar -------------------------------------------------------------
@pytest.mark.parametrize("veri,komut", [
    ("ibb_muze_ziyaretci.xlsx", "Ziyaretçi sayısının müzelere göre toplamı"),   # sayılan varlık: ölçü
    ("ibb_muze_ziyaretci.xlsx", "En az ziyaretçi alan müze"),
    ("ibb_rayli_sistem_2023.csv", "hatlara göre toplam yolcu sayısı"),
    ("gorulmemis_kargo.csv", "kargosu ulaştırılamamış gönderi kayıtlarını listele"),   # iyelik: tür adı
    ("gorulmemis_kargo.csv", "en ucuz kargo şirketi"),                     # üstünlükten sonraki ad: hedef
])
def test_olcu_ve_tur_adi_deger_olmaz(pl, veri, komut):
    s = pl(veri).planla(komut)
    assert not any(k.tur == "deger_parcasi" for e in s.adimlar["eslesmeler"] for k in e.secilen.kanitlar)


@pytest.mark.parametrize("komut,beklenen", [
    ("kombi sayısı", 302),                                  # Isınma = Doğalgaz (Kombi): değerin parçası
    ("soba sayısı", 57),
])
def test_ad_sayisi_deger_ise_kayitlar_sayilir(pl, komut, beklenen):
    """"[ad] sayısı": ad bir kurum/yer türü değilse ("kargo sayısı" değil) değerdir ve o kayıtlar sayılır."""
    from data.executor import calistir
    p = pl("gorulmemis_emlak.csv").planla(komut).plan
    assert p.islem.value == "sayim" and len(p.filtreler) == 1
    assert int(calistir(pl("gorulmemis_emlak.csv").profil.df, p).deger) == beklenen


def test_ad_sayisi_tam_deger_ikinci_veri():
    df = pd.DataFrame({"isinma": ["Kombi", "Soba", "Klima", "Merkezi"] * 5, "ilce": ["A", "B"] * 10,
                       "fiyat": range(20)})
    p = _pl_df(df).planla("ilçelere göre kombi sayısı").plan
    assert [(f.sutun, f.deger) for f in p.filtreler] == [("isinma", "Kombi")] and p.boyut == "ilce"


def test_islev_ve_islem_kelimeleri_deger_olmaz():
    df = pd.DataFrame({"ad": ["En İyi Kafe", "Ve Ortakları", "Göre Ltd", "Toplam Yapı", "Ortalama A.Ş.",
                              "Sayısı Bilinmez", "Merkez"] * 3, "tutar": range(21)})
    s = _pl_df(df).planla("ada göre toplam tutar ve ortalama tutar sayısı en çok")
    assert not any(k.tur == "deger_parcasi" for e in s.adimlar["eslesmeler"] for k in e.secilen.kanitlar)


@pytest.mark.parametrize("veri,komut,beklenen", [
    ("gorulmemis_emlak.csv", "21 yaş üzeri evlerin ortalama fiyatı", ("Bina Yaşı", ">", 21)),
    ("satis.csv", "2024'te Marmara'daki toplam satış tutarı", ("Bölge", "==", "Marmara")),
    ("satis.csv", "2024'te Marmara'daki toplam satış tutarı", ("Tarih", "yil==", 2024)),
])
def test_sayi_yil_ve_tam_deger_bozulmaz(pl, veri, komut, beklenen):
    assert beklenen in _filtreler(pl, veri, komut)
