"""Grup 5: şemanın ifade edemediği yapılar kısmen anlaşıldı olur; açıklanamayan kelime eşiği (karar 2026-12-07).

Yama testi: her yapı veri kümesi ya da sütun adı anmadan yazıldı, en az iki veri kümesinde sınanır; desteklenen
benzer kalıplar (satır düzeyinde olumsuzluk, süre sütunu olan tablo) bozulmaz.
"""
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.kademeli import KademeliPlanlayici
from nlu.planner import Ayarlar, Planlayici
from nlu.yerel_model import ModelCevabi

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def pl():
    onbellek = {}

    def al(ad, **ayar):
        anahtar = (ad, tuple(sorted(ayar.items())))
        if anahtar not in onbellek:
            onbellek[anahtar] = Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / ad).df).df),
                                           Ayarlar(anlam=False, **ayar))
        return onbellek[anahtar]
    return al


def _kisim(pl, veri, komut):
    s = pl(veri).planla(komut)
    return s.anlasilmayan_kisim if s.kismi_plan is not None else None


@pytest.mark.parametrize("veri,komut,kisim", [
    ("sentetik_hastane.csv", "aynı klinikte yatan hastaların sayısı", "aynı klinikte"),
    ("gorulmemis_emlak.csv", "her ilçedeki aynı yaştaki 3+1 evlerin kaydını listele", "aynı yaştaki"),  # Grup 2: 3+1
    ("gorulmemis_kargo.csv", "aynı şehre giden kargoların ortalama ücreti", "aynı şehre"),
    ("satis.csv", "tekrar eden müşterilerin sayısı", "tekrar eden"),
    ("gorulmemis_kafe.csv", "100 tl altında tatlı bulunmayan kafeleri listele", "tatlı bulunmayan"),
    ("gorulmemis_kargo.csv", "Kayıp gönderisi bulunmayan firmalar", "Kayıp gönderisi bulunmayan"),
    ("satis.csv", "Giyim satışı olmayan şehirler", "Giyim satışı olmayan"),
    ("gorulmemis_kutuphane.xlsx", "ortalama en kısa sürede iade edilen kitap türü", "sürede"),
    ("sentetik_ik.xlsx", "en kısa sürede ayrılan departman", "sürede"),
])
def test_desteklenmeyen_kisim(pl, veri, komut, kisim):
    s = pl(veri).planla(komut)
    assert s.plan is None and s.kismi_plan is not None          # kısmi plan kendiliğinden çalıştırılmaz
    assert s.anlasilmayan_kisim.lower() == kisim.lower()
    assert "Şunu anladım" in s.mesaj and "sorunuzun tamamı" in s.mesaj


@pytest.mark.parametrize("veri,komut", [
    ("sentetik_okul.csv", "aynı yaştaki öğrencileri listele"),
    ("sentetik_hastane.csv", "aynı yaştaki hastaları listele"),
])
def test_anlasilan_kisim_bossa_kismi_sunulmaz(pl, veri, komut):
    """Anlaşılan kısım bütün tabloyu listelemekse kısmi sonuç yok: anlayamadım + örnek komutlar."""
    s = pl(veri).planla(komut)
    assert s.plan is None and s.kismi_plan is None and s.anlasilmayan_kisim
    assert "anlayamadım" in s.mesaj.lower() and "Şunu anladım" not in s.mesaj


@pytest.mark.parametrize("veri,komut", [
    ("gorulmemis_kafe.csv", "tatlı olmayan satışlar"),                       # satır düzeyinde olumsuzluk
    ("gorulmemis_kafe.csv", "tatlı olmayan satışların şubelere göre toplamı"),
    ("sentetik_hastane.csv", "Ortopedi olmayan hastaların sayısı"),
    ("gorulmemis_kargo.csv", "teslim edilmemiş kargolar"),
    ("sentetik_hastane.csv", "kliniklere göre ortalama yatış süresi"),       # süre bir sütun
])
def test_desteklenen_benzer_kaliplar_bozulmaz(pl, veri, komut):
    assert pl(veri).planla(komut).plan is not None


def test_esik_kapaliyken_plan_esik_asilinca_kismi(pl):
    komut = "Hangi klinikte en çok hasta yatmış ve iyileşmiş"
    assert pl("sentetik_hastane.csv").planla(komut).aciklanamayan
    s = pl("sentetik_hastane.csv", red_esigi=0).planla(komut)
    assert s.plan is None and s.kismi_plan is not None and "tabloya bağlayamadım" in s.mesaj
    assert pl("sentetik_hastane.csv", red_esigi=5).planla(komut).plan is not None


class _SahteModel:
    cagri = 0

    def plan_uret(self, mesajlar, sema):
        _SahteModel.cagri += 1
        return ModelCevabi(None, "", 1.0, "çağrılmamalıydı")


@pytest.mark.parametrize("veri,komut", [
    ("satis.csv", "satışları sil"),                                          # kapsam reddi
    ("gorulmemis_emlak.csv", "her ilçedeki aynı yaştaki 3+1 evlerin kaydını listele"),   # desteklenmeyen kısım
])
def test_kapsam_reddinde_model_cagrilmaz(pl, veri, komut):
    _SahteModel.cagri = 0
    s = KademeliPlanlayici(pl(veri), _SahteModel()).planla(komut)
    assert _SahteModel.cagri == 0 and s.plan is None and not s.alternatifler


# --- sabit eşik (dondurma 2026-12-07) ----------------------------------------
def test_varsayilan_red_esigi_3():
    from nlu.planner import RED_ESIGI
    assert RED_ESIGI == 3 and Ayarlar().red_esigi == 3


@pytest.mark.parametrize("veri,komut,reddedilir", [
    # 4 açıklanamayan kelime ("müşteriler", "dah", "bırakma", "eğilimindedir"): eşik 3'ü geçer
    ("gorulmemis_kafe.csv", "müşteriler hangi ödeme yönteminde dah çok bahşiş bırakma eğilimindedir.", True),
    # 3 açıklanamayan kelime ("kişi", "ziyaret", "etmiş"): eşikte kalır, cevaplanır
    ("ibb_muze_ziyaretci.xlsx", "Kemal Sunal Müzesini kaç kişi ziyaret etmiş", False),
])
def test_esik_3_siniri(veri, komut, reddedilir):
    p = Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / veri).df).df), Ayarlar(anlam=False))
    s = p.planla(komut)
    assert (s.plan is None) is reddedilir
    kapali = Planlayici(p.profil, Ayarlar(anlam=False, red_esigi=None)).planla(komut)
    assert kapali.plan is not None                       # eşik kapalıyken (eğri için) ikisi de cevaplanır
