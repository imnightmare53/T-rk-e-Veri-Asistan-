"""B1 karşılaştırma yöntemi (anahtar kelime): tasarlandığı gibi davrandığını, zayıflıklarının da yerinde olduğunu sınar."""
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from eval.baselines.b1 import B1Planlayici, kelimeler
from nlu.schema import Islem

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def b1():
    return B1Planlayici(profille(yukle(KOK / "eval" / "datasets" / "satis.csv").df))


def test_kelimeler_kesme_isaretinden_boler():
    assert kelimeler("İstanbul'daki SATIŞ") == ["istanbul", "daki", "satış"]


def test_anahtar_kelime_ve_sutun_adi(b1):
    p = b1.planla("bölgelere göre toplam satış tutarı").plan
    assert (p.islem, p.olcu, p.boyut) == (Islem.TOPLAM, "Satış Tutarı", "Bölge")


def test_ortalama(b1):
    assert b1.planla("bölgelere göre ortalama satış adedi").plan.islem is Islem.ORTALAMA


def test_deger_filtresi_ve_periyot(b1):
    p = b1.planla("İstanbul'daki satış tutarı aylara göre").plan
    assert [(f.sutun, f.op, f.deger) for f in p.filtreler] == [("Şehir", "==", "İstanbul")]
    assert p.zaman.periyot.value == "ay"


def test_iki_deger_in_olur(b1):
    p = b1.planla("İstanbul ve Ankara satış tutarı").plan
    assert p.filtreler[0].op == "in" and set(p.filtreler[0].deger) == {"İstanbul", "Ankara"}


def test_yil_ve_ilk_n(b1):
    p = b1.planla("2023 yılında en çok satış tutarı olan 5 şehir").plan
    assert [(f.op, f.deger) for f in p.filtreler] == [("yil==", 2023)]
    assert (p.siralama.yon, p.siralama.n) == ("azalan", 5)


def test_en_az_artan_ve_n_1(b1):
    p = b1.planla("en az satış tutarı olan bölge").plan
    assert (p.siralama.yon, p.siralama.n) == ("artan", 1)


def test_olcu_yoksa_sayim(b1):
    p = b1.planla("bölgelere göre kayıtlar").plan
    assert p.islem is Islem.SAYIM and p.olcu is None


def test_hicbir_sey_yoksa_anlamadi(b1):
    assert b1.planla("bugün hava nasıl").anlasilmadi


# Zayıflıklar (önerilen yöntemin kapattığı boşluklar): B1 değişirse bu testler haber verir.
def test_zayiflik_es_anlam_yok(b1):
    assert b1.planla("Hangi bölge en çok ciro yapmış?").plan.olcu is None


def test_zayiflik_ekli_sutun_adi(b1):
    assert b1.planla("ürün kategorilerine göre toplam satış tutarı").plan.boyut is None
