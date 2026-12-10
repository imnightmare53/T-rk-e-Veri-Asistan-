"""İyileştirme turu (karar 2026-12-10): A kimlik sütunu, B ölçek rolü, C kalıplar, D eşikte model, E ortak sıralama.
Genel Türkçe kalıplarla, tur 1 cümleleri kullanılmadan."""
from datetime import date

import pandas as pd

from data.profiler import profille
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import Islem

BUGUN = date(2026, 12, 6)


def _pl(df):
    return Planlayici(profille(df), Ayarlar(anlam=False), bugun=BUGUN)


def _ogrenciler():
    n = 40
    return pd.DataFrame({
        "OgrenciNo": list(range(1001, 1001 + n)),
        "Bölüm": (["Fizik", "Kimya", "Biyoloji", "Matematik"] * 10),
        "Devam": [50 + (i * 7) % 50 for i in range(n)],
        "Not": [40 + (i * 13) % 60 for i in range(n)],
    })


# --- A: kimlik sütunu açık gruplama olmadan grup olmaz ---------------------------
def test_a_tekil_kimlik_grup_olmaz():
    pl = _pl(_ogrenciler())
    p = pl.planla("öğrencilerin ortalama notu").plan
    assert p is not None and p.islem is Islem.ORTALAMA and p.olcu == "Not" and p.boyut is None


def test_a_tekil_kimlik_listede_grup_olmaz():
    p = _pl(_ogrenciler()).planla("notu 80 üzeri olan öğrencileri listele").plan
    assert p is not None and p.boyut is None


def test_a_acik_gruplamada_kimlik_grup_olur():
    p = _pl(_ogrenciler()).planla("öğrencilere göre ortalama not").plan
    assert p is not None and p.boyut == "OgrenciNo"
