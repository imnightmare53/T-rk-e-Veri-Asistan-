"""Kalan sessiz hataların genel dil kalıpları (karar 2026-12-09). Veri setine özel kelime yok."""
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
def kafe():
    return _pl("gorulmemis_kafe.csv")


@pytest.fixture(scope="module")
def kargo():
    return _pl("gorulmemis_kargo.csv")


def test_birim_araya_girince_filtre_dusmez(kafe, kargo):
    p = kafe.planla("Tutarı 300 TL'den fazla olan siparişleri listele").plan
    assert [(f.sutun, f.op, f.deger) for f in p.filtreler] == [("tutar (₺)", ">", 300)]
    p = kargo.planla("ağırlığı 5 kg'dan az olan gönderilerin sayısı").plan
    assert [(f.sutun, f.op, f.deger) for f in p.filtreler] == [("agirlik_kg", "<", 5)]


def test_sayilarini_listele_sayimdir(kafe):
    from nlu.schema import Islem
    p = kafe.planla("şubelere göre sipariş sayılarını listele").plan
    assert p.islem is Islem.SAYIM and p.boyut == "şube"
    assert kafe.planla("tutarı 300'den fazla olan siparişleri listele").plan.islem is Islem.LISTE


def test_iliski_var_mi_iliskidir():
    from nlu.schema import Islem
    p = _pl("gorulmemis_ayakkabi.csv").planla("Fiyat ile ayakkabı numarası arasında ilişki var mı").plan
    assert (p.islem, p.olcu2, p.olcu) == (Islem.ILISKI, "Fiyat", "Ayakkabı Numarası")   # "A ile B": olcu2 = A


def test_a_ve_b_iliski_degil_iki_olcu_modele(kafe):
    from nlu.kademeli import modele_gider
    from nlu.schema import Islem
    s = kafe.planla("Şubelere göre toplam tutar ve bahşiş")
    assert s.plan.islem is Islem.TOPLAM and modele_gider(s)
    assert any(u.startswith("Uygulayamadım: 'bahşiş'") for u in s.plan.uyarilar)
    assert kafe.planla("tutar ve bahşiş arasındaki ilişki").plan.islem is Islem.ILISKI
    assert _pl("satis.csv").planla("satış adedinin satış tutarına etkisi").plan.islem is Islem.ILISKI


def test_satir_sorusu_ve_sifat_egilim_sessiz_kalmaz():
    from nlu.kademeli import modele_gider
    import pandas as pd
    df = pd.DataFrame({"Kisi No": range(1, 9), "Meslek": ["A", "B"] * 4, "Uyku Suresi": [6, 7, 8, 5, 6, 7, 9, 4],
                       "Renk": ["Mavi", "Kırmızı"] * 4,
                       "Tarih": pd.date_range("2024-01-01", periods=8, freq="MS")})
    pl = Planlayici(profille(df), Ayarlar(anlam=False))
    s = pl.planla("uyku süresi en yüksek olan kişinin mesleğini göster")
    # Karar 2026-12-10 (C): kurallar tek satırı kurar (eskiden yalnız işaretleyip modele bırakıyordu)
    assert s.plan.islem.value == "liste" and s.plan.boyut is None and s.plan.siralama.n == 1
    assert not s.plan.uyarilar
    s = pl.planla("2024 yılının trend renk nedir")
    assert s.plan.islem.value == "egilim"
    assert modele_gider(s) and any("sıfat olarak" in u for u in s.plan.uyarilar)
