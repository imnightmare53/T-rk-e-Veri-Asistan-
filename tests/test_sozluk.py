"""nlu/sozluk.py testleri."""
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from nlu.sozluk import ALAN, DEGER, ESANLAM, ISLEV, SUTUN, Kayit, alan_sozlugu, sutun_adi_kelimeleri, veri_sozlugu
from nlu.stemmer import govde
from ortak.metin import ascii_katla, tr_kucuk_harf

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def sozluk():
    return veri_sozlugu(profille(yukle(KOK / "eval" / "datasets" / "satis.csv").df))


def hedefler(sozluk, kelime, tur):
    return {k.hedef for k in sozluk.kayitlar(kelime) if k.tur == tur}


# --- ortak metin araçları ----------------------------------------------------
def test_ascii_katla():
    assert ascii_katla("Şehir İçi Ürün Ağırlığı") == "sehir ici urun agirligi"


def test_tr_kucuk_harf_ayrik_isaretler():
    assert tr_kucuk_harf("şehir") == "şehir"     # ayrık çengel (ör. macOS'tan kopyalanan metin)


# --- sütun adları ------------------------------------------------------------
@pytest.mark.parametrize("ad, kelimeler", [
    ("Satış Tutarı", ["satış", "tutar"]),
    ("Satış Adedi", ["satış", "adet"]),               # yumuşama: adedi -> adet
    ("Ürün Kategorisi", ["ürün", "kategori"]),
    ("Müşteri No", ["müşteri", "no"]),                # ilk kelime bölünmez: "müşter + i" değil
    ("Müşteri", ["müşteri"]),                         # tek kelime bölünmez
    ("Kayıt Sayısı", ["kayıt", "sayı"]),
    ("Ürün Grubu", ["ürün", "grup"]),
    ("satis_tutari", ["satis", "tutar"]),             # Türkçe karaktersiz + alt çizgi
    ("SatisTutari", ["satis", "tutar"]),              # bitişik büyük harfle
    ("ogrenci_notu", ["ogrenci", "not"]),
    ("  Satış   Tutarı ", ["satış", "tutar"]),
    ("Dogalgaz Tüketim Miktarı (m3)", ["dogalgaz", "tüketim", "miktar"]),   # birim atılır
    ("Tutar [TL]", ["tutar"]),
    ("(m3)", ["m3"]),                                 # yalnızca parantez: olduğu gibi
])
def test_sutun_adi_kelimeleri(ad, kelimeler):
    assert sutun_adi_kelimeleri(ad, alan_sozlugu()) == kelimeler


# --- veriden sözlük ----------------------------------------------------------
def test_sutun_kayitlari(sozluk):
    assert hedefler(sozluk, "bölge", SUTUN) == {"Bölge"}
    assert hedefler(sozluk, "tutar", SUTUN) == {"Satış Tutarı"}
    assert hedefler(sozluk, "adet", SUTUN) == {"Satış Adedi"}
    assert hedefler(sozluk, "kategori", SUTUN) == {"Ürün Kategorisi"}


def test_belirsiz_kelime_iki_sutuna_isaret_eder(sozluk):
    assert hedefler(sozluk, "satış", SUTUN) == {"Satış Tutarı", "Satış Adedi"}


def test_deger_kayitlari(sozluk):
    assert hedefler(sozluk, "rize", DEGER) == {"Şehir"}
    assert hedefler(sozluk, "ege", DEGER) == {"Bölge"}
    assert hedefler(sozluk, "elektronik", DEGER) == {"Ürün Kategorisi"}


def test_cok_kelimeli_degerler_ifade_olarak(sozluk):
    assert Kayit(DEGER, "Bölge", "İç Anadolu") in sozluk.ifadeler[("ic", "anadolu")]   # özgün yazılış filtre için
    assert not hedefler(sozluk, "iç", DEGER)            # parçası tek başına değer değil


def test_cok_kelimeli_sutun_adlari_ifade_olarak(sozluk):
    assert Kayit(SUTUN, "Satış Tutarı") in sozluk.ifadeler[("satis", "tutar")]


def test_kod_sutunu_alinmaz(sozluk):
    assert not sozluk.kayitlar("m1061")


def test_turkce_karaktersiz_arama(sozluk):
    assert hedefler(sozluk, "sehir", SUTUN) == {"Şehir"}
    assert hedefler(sozluk, "istanbul", DEGER) == {"Şehir"}
    assert "musteri" in sozluk


def test_cok_degerli_metin_sutunu_alinmaz():
    df = pd.DataFrame({"Açıklama": [f"not {i}" for i in range(600)], "Şehir": ["Rize", "Ordu"] * 300})
    s = veri_sozlugu(profille(df))
    assert not s.ifadeler.get(("not", "1"))
    assert hedefler(s, "ordu", DEGER) == {"Şehir"}


# --- alan sözlüğü ------------------------------------------------------------
def test_alan_sozlugu():
    s = alan_sozlugu()
    assert {k.hedef for k in s.kayitlar("ortalama")} == {"islem"}
    assert Kayit(ISLEV, "islev") in s.kayitlar("göre")
    assert Kayit(ALAN, "ay_adi") in s.kayitlar("kasım")
    assert Kayit(ALAN, "fiil") in s.kayitlar("göster")
    assert Kayit(ESANLAM, "satış tutarı") in s.kayitlar("ciro")


def test_esanlam_ifadeleri_koke_indirilir():
    assert Kayit(ESANLAM, "satış adedi") in alan_sozlugu().ifadeler[("satilan", "urun", "sayi")]


# --- çözümleyici + sözlük ----------------------------------------------------
@pytest.mark.parametrize("kelime, kok", [
    ("şehre", "şehir"), ("rizedeki", "rize"), ("ciroya", "ciro"), ("ortalaması", "ortalama"),
    ("kasımda", "kasım"), ("ankara'dan", "ankara"), ("mersinde", "mersin"), ("göster", "göster"),
])
def test_cozumleyici_veri_sozluguyle(sozluk, kelime, kok):
    assert govde(kelime, sozluk) == kok
