"""K5 kuralları (karar 2026-12-08): "adında X geçen", "X içeren / içermeyen" -> icerir / icermez."""
import pandas as pd
import pytest

from data.executor import calistir
from data.profiler import profille
from nlu.explain import acikla
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import AnalizPlani, Filtre, Islem


@pytest.fixture(scope="module")
def kafe():
    df = pd.DataFrame({
        "Tarih": pd.to_datetime(["2024-01-05", "2024-02-10", "2024-03-15", "2025-01-20", "2025-02-25", "2025-03-30"]),
        "Ürün": ["Türk Kahvesi", "Soğuk Kahve", "Çay", "Bitki Çayı", "Limonata", "Su"],
        "Şube": ["Merkez", "Sahil", "Merkez", "Sahil", "Merkez", "Sahil"],
        "Unvan": ["Uzman", "Uzman Yardımcısı", "Müdür", "Müdür Yardımcısı", "Stajyer", "Uzman"],
        "Adet": [3, 2, 5, 1, 4, 6],
        "Tutar": [300.0, 200.0, 150.0, 80.0, 120.0, 30.0],
    })
    return Planlayici(profille(df), Ayarlar(anlam=False))


def plan(pl, komut):
    s = pl.planla(komut)
    assert not s.anlasilmadi, s.mesaj
    return s.plan


def filtre(p):
    return [(f.sutun, f.op, f.deger) for f in p.filtreler]


@pytest.mark.parametrize("komut, beklenen", [
    ("Adında kahve geçen ürünlerin toplam adedi", ("Ürün", "icerir", "kahve")),
    ("İçinde çay geçen ürünlerin toplam adedi", ("Ürün", "icerir", "çay")),
    ("İçinde ÇAY geçen ürünlerin toplam adedi", ("Ürün", "icerir", "çay")),
    ("Ürün adında kahve geçen satışların toplam tutarı", ("Ürün", "icerir", "kahve")),
    ("Unvanında yardımcısı geçen kayıtların toplam tutarı", ("Unvan", "icerir", "yardımcısı")),
    ("Unvanı uzman içermeyen kayıtların sayısı", ("Unvan", "icermez", "uzman")),
    ("Kahve içeren ürünlerin toplam adedi", ("Ürün", "icerir", "kahve")),
    ("Adında kahve geçmeyen ürünlerin toplam adedi", ("Ürün", "icermez", "kahve")),
])
def test_kaliplar(kafe, komut, beklenen):
    p = plan(kafe, komut)
    assert filtre(p) == [beklenen]
    assert p.boyut is None                       # "ürünlerin": filtrenin sütunu, gruplama değil


def test_sonuc_dogru(kafe):
    p = plan(kafe, "Adında kahve geçen ürünlerin toplam adedi")
    assert calistir(kafe.profil.df, p).deger == 5            # Türk Kahvesi 3 + Soğuk Kahve 2


def test_icermez_sonuc(kafe):
    p = plan(kafe, "Unvanı uzman içermeyen kayıtların sayısı")
    assert calistir(kafe.profil.df, p).deger == 3            # Müdür, Müdür Yardımcısı, Stajyer


def test_gruplama_korunur(kafe):
    p = plan(kafe, "Şubelere göre adında kahve geçen ürünlerin toplam adedi")
    assert p.boyut == "Şube" and filtre(p) == [("Ürün", "icerir", "kahve")]


@pytest.mark.parametrize("komut", [
    "Geçen yıl toplam adet",                      # zaman
    "Adedi 3'ü geçen ürünlerin toplam tutarı",    # eşik
    "Merkez şubesindeki toplam adet",             # değer
])
def test_kalip_olmayanlar(kafe, komut):
    p = plan(kafe, komut)
    assert all(f.op not in ("icerir", "icermez") for f in p.filtreler)


def test_aciklama():
    p = AnalizPlani(islem=Islem.SAYIM, filtreler=[Filtre("Unvan", "icermez", "uzman")])
    assert acikla(p) == "Unvan içinde 'uzman' geçmeyenler filtrelendi; kayıtlar sayıldı."
    p = AnalizPlani(islem=Islem.TOPLAM, olcu="Adet", filtreler=[Filtre("Ürün", "icerir", "kahve")])
    assert acikla(p) == "Ürün içinde 'kahve' geçenler filtrelendi; Adet toplandı."


def test_kalip_kelimeleri_aciklanmis_sayilir(kafe):
    s = kafe.planla("Adında kahve geçen ürünlerin toplam adedi")
    assert s.adimlar["aciklanamayan"] == []
