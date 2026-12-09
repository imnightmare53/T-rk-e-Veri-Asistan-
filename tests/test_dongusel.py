"""Döngüsel zaman geleneği (karar 2026-12-09): takvim serisi varsayılan, döngüsel okuma yalnız açık işaretle."""
import pytest

from nlu.dongusel import isaretler
from nlu.normalizer import normalize
from nlu.schema import Periyot


@pytest.mark.parametrize("komut,periyot", [
    ("Haftanın günlerine göre toplam tutar", Periyot.HAFTANIN_GUNU),
    ("Hangi gün en çok gönderi çıkıyor", Periyot.HAFTANIN_GUNU),
    ("gün adlarına göre sipariş sayısı", Periyot.HAFTANIN_GUNU),
    ("Saatlere göre sipariş sayısı", Periyot.SAAT),
    ("günün saatlerine göre ortalama tutar", Periyot.SAAT),
    ("hangi saatte en çok sipariş var", Periyot.SAAT),
    ("Hangi ayda en çok satış tutarı elde edilmiş", Periyot.AY_ADI),
    ("ay adlarına göre toplam satış", Periyot.AY_ADI),
])
def test_acik_isaret(komut, periyot):
    assert [d.periyot for d in isaretler(normalize(komut).tokenler)] == [periyot]


@pytest.mark.parametrize("komut", [
    "Aylara göre toplam satış tutarı", "Aylık toplam satış", "Günlük sipariş sayısı", "günlere göre ciro",
    "Haftalık toplam ciro", "Saat 12'den önce çıkan gönderilerin sayısı", "Hafta sonu yapılan siparişler",
    "Mart ayında toplam satış",
])
def test_takvim_serisi_isaret_degil(komut):
    assert isaretler(normalize(komut).tokenler) == []


def test_isaret_plana_girmezse_uygulanamadi():
    from pathlib import Path
    from data.loader import yukle
    from data.profiler import profille
    from data.reshape import duzenle
    from nlu.planner import Ayarlar, Planlayici
    yol = Path(__file__).resolve().parent.parent / "eval" / "datasets" / "gorulmemis_kafe.csv"
    pl = Planlayici(profille(duzenle(yukle(yol).df).df), Ayarlar(anlam=False))
    s = pl.planla("Haftanın günlerine göre toplam tutar")
    assert any(u.startswith("Uygulayamadım: 'haftanın günlerine'") for u in s.plan.uyarilar)
    assert not any(u.startswith("Uygulayamadım") for u in pl.planla("Aylara göre toplam tutar").plan.uyarilar)
