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


# --- B: ölçek rolü -------------------------------------------------------------
def _saglik():
    n = 60
    return pd.DataFrame({
        "Meslek": (["Doktor", "Hemşire", "Mühendis"] * 20),
        "Yaş": [25 + (i * 7) % 40 for i in range(n)],
        "Stres Seviyesi": [3 + i % 6 for i in range(n)],          # 6 farklı tam sayı, adında grup kelimesi
        "Uyku Kalitesi": [4 + i % 5 for i in range(n)],           # 5 farklı tam sayı
        "Uyku Süresi": [5.5 + (i % 7) * 0.4 for i in range(n)],
    })


def test_b_olcek_rolleri_ve_istem_ana_rolu_yazar():
    from nlu.roles import Rol
    from nlu.yerel_model import sema_ozeti
    pl = _pl(_saglik())
    stres, kalite, sure = pl.roller["Stres Seviyesi"], pl.roller["Uyku Kalitesi"], pl.roller["Uyku Süresi"]
    assert stres.olcek and stres.ana is Rol.BOYUT and stres.olabilir(Rol.OLCU)
    assert kalite.olcek and kalite.ana is Rol.OLCU and kalite.olabilir(Rol.BOYUT)
    assert not sure.olcek
    ozet = sema_ozeti(pl)                                     # istem ana rolü yazar (ölçek etiketi modeli bozdu)
    assert "Stres Seviyesi (sayı, kategori)" in ozet and "Uyku Kalitesi (sayı, ölçü)" in ozet


def test_b_islem_kelimesinden_sonra_olcek_olcu_olur():
    p = _pl(_saglik()).planla("mesleklere göre ortalama stres seviyesi").plan
    assert p is not None and p.islem is Islem.ORTALAMA and p.olcu == "Stres Seviyesi" and p.boyut == "Meslek"


def test_b_ipucusuz_grup_adli_olcek_grup_kalir():
    p = _pl(_saglik()).planla("stres seviyelerine göre ortalama uyku süresi").plan
    assert p is not None and p.boyut == "Stres Seviyesi" and p.olcu == "Uyku Süresi"


def test_b_karsilastirmada_olcek_olcu_olur():
    p = _pl(_saglik()).planla("stres seviyesi 6'dan büyük olanların ortalama uyku süresi").plan
    assert p is not None and any(f.sutun == "Stres Seviyesi" and f.op == ">" for f in p.filtreler)
