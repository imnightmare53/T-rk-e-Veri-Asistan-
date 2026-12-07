"""Açıklanamayan kelime sayacı (nlu/aciklama.py)."""
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Ayarlar, Planlayici

KOK = Path(__file__).resolve().parent.parent


def _pl(ad):
    return Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / ad).df).df), Ayarlar(anlam=False))


@pytest.fixture(scope="module")
def kargo():
    return _pl("gorulmemis_kargo.csv")


@pytest.fixture(scope="module")
def satis():
    return _pl("satis.csv")


def test_tam_anlasilan_komutta_yok(satis):
    assert satis.planla("bölgelere göre toplam satış tutarı").aciklanamayan == []
    assert satis.planla("2023'te en çok satan 5 şehri göster").aciklanamayan == []


def test_bilinmeyen_durum_fiili_yakalanir(kargo):
    assert "ulaştırılamamış" in kargo.planla("kargosu ulaştırılamamış gönderi kayıtlarını listele").aciklanamayan


def test_hariç_filtresine_donusen_olumsuz_fiil_aciklanmistir(kargo):
    s = kargo.planla("teslim edilmemiş kargoları listele")
    assert [(f.sutun, f.op) for f in s.plan.filtreler] == [("durum", "!=")]
    assert "edilmemiş" not in s.aciklanamayan


def test_yazim_hatasi_yakalanir(kargo):
    assert "kaargo" in kargo.planla("teslim süresi belli olmayan kaargo kayıtlarını listele").aciklanamayan


def test_konu_disi_kelime_yakalanir(satis):
    # "bugün" zaman ifadesine bağlandığı için kurallar plan kuruyor; sayaç konu dışı kelimeyi yakalar
    assert "hava" in satis.planla("bugün hava nasıl").aciklanamayan
