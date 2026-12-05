"""nlu/normalizer.py testleri."""
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from nlu.normalizer import ISARET, ISLEV, KELIME, SAYI, normalize, sayi_coz, tr_kucuk_harf
from nlu.sozluk import DEGER, SUTUN, Kayit, veri_sozlugu
from nlu.stemmer import BULUNMA, COGUL, ILGI, IYELIK, KI, YONELME

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def sozluk():
    return veri_sozlugu(profille(yukle(KOK / "eval" / "datasets" / "satis.csv").df))


def ozet(metin, sozluk=None):
    return [(t.kok, t.ek_turleri, t.tur) for t in normalize(metin, sozluk).tokenler]


def test_turkce_kucuk_harf():
    assert tr_kucuk_harf("IĞDIR") == "ığdır"
    assert tr_kucuk_harf("İSTANBUL") == "istanbul"
    assert tr_kucuk_harf("Satış Tutarı") == "satış tutarı"


def test_ornek_komut(sozluk):
    assert ozet("2024'te İstanbul'daki satışların bölgelere göre ortalaması", sozluk) == [
        ("2024", (BULUNMA,), SAYI),
        ("istanbul", (BULUNMA, KI), KELIME),
        ("satış", (COGUL, ILGI), KELIME),
        ("bölge", (COGUL, YONELME), KELIME),
        ("göre", (), ISLEV),                 # işlev kelimesi: "gör + e" olarak bölünmez
        ("ortalama", (IYELIK,), KELIME),
    ]


def test_kayitlar_tokena_eklenir(sozluk):
    t = normalize("İstanbul'daki satışlar bölgelere göre", sozluk).tokenler
    assert Kayit(DEGER, "Şehir", "İstanbul") in t[0].kayitlar
    assert {k.hedef for k in t[1].kayitlar if k.tur == SUTUN} == {"Satış Tutarı", "Satış Adedi"}
    assert Kayit(SUTUN, "Bölge") in t[2].kayitlar


def test_kesmeli_ve_kesmesiz_ayni(sozluk):
    assert ozet("İstanbul'daki satışlar 2024'te", sozluk) == ozet("istanbuldaki satışlar 2024te", sozluk)
    assert ozet("İstanbul’daki", sozluk) == ozet("İstanbul'daki", sozluk)    # tipografik kesme


def test_turkce_karaktersiz_komut(sozluk):
    t = normalize("sehirlere gore satis adedi", sozluk).tokenler
    assert [(x.kok, x.tur) for x in t] == [("sehir", KELIME), ("göre", ISLEV), ("satis", KELIME), ("adet", KELIME)]
    assert Kayit(SUTUN, "Şehir") in t[0].kayitlar


def test_turkce_karaktersiz_islev_ve_sayi(sozluk):
    t = normalize("en cok satis yapan bes sehir", sozluk).tokenler
    assert [(x.kok, x.tur) for x in t[:2]] == [("en", ISLEV), ("çok", ISLEV)]
    assert normalize("en cok satis yapan bes sehir", sozluk).sayilar == [5]


def test_karaktersiz_islev_veri_kelimesini_ezmez():
    import pandas as pd
    s = veri_sozlugu(profille(pd.DataFrame({"Su Tüketimi": [1.0, 2.0], "Kaynak": ["su", "gaz"]})))
    t = normalize("su tüketimi", s).tokenler          # "su" bir değer ve sütun kelimesi: "şu" sayılmamalı
    assert t[0].tur == KELIME
    assert normalize("şu tablo", s).tokenler[0].tur == ISLEV


# --- sayılar -----------------------------------------------------------------
@pytest.mark.parametrize("metin, deger", [
    ("5", 5), ("2024", 2024), ("1.000", 1000), ("1.234.567", 1234567), ("1.234,5", 1234.5),
    ("2,5", 2.5), ("2.5", 2.5), ("12.75", 12.75),
])
def test_sayi_coz(metin, deger):
    assert sayi_coz(metin) == deger


@pytest.mark.parametrize("metin, deger, ekler", [
    ("ilk 5 şehir", 5, ()),
    ("1.000'den fazla", 1000, ("cikma",)),
    ("2024te", 2024, (BULUNMA,)),
    ("beş şehir", 5, ()),
    ("on iki ay", 12, ()),
    ("on bir ay", 11, ()),
    ("yüz elli", 150, ()),
    ("iki bin yirmi dört yılında", 2024, ()),
    ("bin", 1000, ()),
    ("on ikiye kadar", 12, (YONELME,)),
])
def test_sayilar(metin, deger, ekler):
    sayilar = [t for t in normalize(metin).tokenler if t.tur == SAYI]
    assert len(sayilar) == 1
    assert (sayilar[0].deger, sayilar[0].ek_turleri) == (deger, ekler)


def test_sayi_kelimeleri_tek_token():
    t = normalize("on iki şehir").tokenler
    assert [(x.yuzey, x.kok) for x in t] == [("on iki", "12"), ("şehir", "şehir")]


def test_tek_basina_bir_sayi_degil():
    t = normalize("bir grafik çiz").tokenler
    assert t[0].tur == ISLEV and normalize("bir grafik çiz").sayilar == []


def test_yuzde_sayi_kelimesi_degil():
    t = normalize("yüzde 10 artış").tokenler
    assert (t[0].tur, t[1].deger) == (ISLEV, 10)


# --- işaretler ve temizlik ---------------------------------------------------
def test_isaretler():
    t = normalize("2023-2024 arası, %10'dan fazla!").tokenler
    assert [(x.tur, x.kok) for x in t] == [
        (SAYI, "2023"), (ISARET, "-"), (SAYI, "2024"), (ISLEV, "arası"),
        (ISARET, "%"), (SAYI, "10"), (KELIME, "fazla"),     # "fazla": alan sözlüğünde (sıralama)
    ]


def test_buyuk_harf_ve_noktalama():
    assert ozet("BÖLGELERE GÖRE TOPLAM SATIŞ?") == ozet("bölgelere göre toplam satış")


def test_sozluksuz_calisir():
    t = normalize("bölgelere göre").tokenler
    assert (t[0].kok, t[1].tur) == ("bölge", ISLEV)


def test_alternatifler_saklanir(sozluk):
    t = normalize("satışları", sozluk).tokenler[0]
    assert t.alternatifler and all(a.kok for a in t.alternatifler)


def test_etiketli_komutlarin_hepsi_cozumlenir(sozluk):
    """satis.jsonl'deki her komutun her kelimesi çözümlenir; bilinen köklerin oranı yüksek olmalı."""
    import json
    tokenler = []
    for satir in (KOK / "eval" / "commands" / "satis.jsonl").read_text(encoding="utf-8").splitlines():
        tokenler += [t for t in normalize(json.loads(satir)["komut"], sozluk).tokenler if t.tur == KELIME]
    bilinen = sum(t.kaynak == "sozluk" for t in tokenler)
    assert bilinen / len(tokenler) >= 0.8, [t.yuzey for t in tokenler if t.kaynak != "sozluk"]
