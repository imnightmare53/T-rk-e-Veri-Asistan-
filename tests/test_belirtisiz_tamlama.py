"""Belirtisiz isim tamlaması (karar 2026-12-09): "[ölçü] ortalaması" ile "[ölçü]nün ortalaması" aynı güveni alır.

Plan güveni modeli çağırmaz, soru sordurmaz; kullanıcıya gösterilir ve birden çok sayısal sütun aday olduğunda
ölçüyü seçer (en yüksek puanlı rol ipucu).
"""
import pandas as pd
import pytest

from data.profiler import profille
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import Islem


@pytest.fixture(scope="module")
def pl():
    df = pd.DataFrame({
        "Klinik": ["A", "A", "B", "B"],
        "Yaş": [30, 40, 50, 60],
        "Tedavi Maliyeti": [100.0, 200.0, 300.0, 400.0],
        "Yatış Süresi": [1, 2, 3, 4],
    })
    return Planlayici(profille(df), Ayarlar(anlam=False))


@pytest.mark.parametrize("eksiz, ilgili, islem", [
    ("Kliniklere göre yaş ortalaması", "Kliniklere göre yaşın ortalaması", Islem.ORTALAMA),
    ("Kliniklere göre tedavi maliyeti toplamı", "Kliniklere göre tedavi maliyetinin toplamı", Islem.TOPLAM),
    ("Kliniklere göre yaş medyanı", "Kliniklere göre yaşın medyanı", Islem.MEDYAN),
    ("Kliniklere göre yatış süresi standart sapması", "Kliniklere göre yatış süresinin standart sapması",
     Islem.STD_SAPMA),
])
def test_eksiz_ve_ilgili_ayni_guven(pl, eksiz, ilgili, islem):
    a, b = pl.planla(eksiz).plan, pl.planla(ilgili).plan
    assert a.islem is b.islem is islem
    assert a.olcu == b.olcu
    assert a.guven == b.guven >= 0.9


def test_ortalama_yas_bozulmaz(pl):
    p = pl.planla("Kliniklere göre ortalama yaş").plan
    assert (p.islem, p.olcu, p.boyut) == (Islem.ORTALAMA, "Yaş", "Klinik")

