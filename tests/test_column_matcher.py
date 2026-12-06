"""nlu/column_matcher.py testleri (Faz 1b)."""
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from nlu.column_matcher import (
    BAS, BULANIK, DEGER_SUTUN, ESANLAMLI, NITELEYICI, TAM_AD, eslestir, trigram_benzerligi,
)
from nlu.normalizer import normalize
from nlu.sozluk import veri_sozlugu
from nlu.stemmer import BULUNMA, COGUL, ILGI, IYELIK, KI

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def sozluk():
    return veri_sozlugu(profille(yukle(KOK / "eval" / "datasets" / "satis.csv").df))


@pytest.fixture(scope="module")
def ascii_sozluk():
    """Türkçe karaktersiz, alt çizgili ve bitişik yazılmış sütun adları."""
    df = pd.DataFrame({
        "satis_tutari": [100.0, 250.0, 80.0, 120.0],
        "SatisAdedi": [1, 3, 2, 5],
        "sehir": ["İstanbul", "Ankara", "İzmir", "Ankara"],
        "dogum_yeri": ["Ankara", "Sivas", "İstanbul", "Rize"],
    })
    return veri_sozlugu(profille(df))


def esles(komut, sozluk):
    return eslestir(normalize(komut, sozluk).tokenler, sozluk)


def ozet(komut, sozluk):
    """[(ifade, sütun, değer)]"""
    return [(e.ifade, e.sutun, e.deger) for e in esles(komut, sozluk)]


def kanit_turleri(eslesme):
    return {k.tur for k in eslesme.secilen.kanitlar}


# --- tam ad, baş kelime, niteleyici ----------------------------------------------
def test_tam_sutun_adi_cekimli(sozluk):
    [e] = esles("satış tutarlarının", sozluk)
    assert (e.sutun, e.puan) == ("Satış Tutarı", 1.0)
    assert TAM_AD in kanit_turleri(e)
    assert e.ekler[-1].tur == ILGI                    # ekler 1c için aktarılır


def test_tek_kelimelik_sutun_adi(sozluk):
    [e] = esles("bölgelere", sozluk)
    assert (e.sutun, e.puan) == ("Bölge", 1.0)


def test_bas_kelime_guclu(sozluk):
    # "tutar" Satış Tutarı'nın baş kelimesi: tek aday, belirsizlik yok
    [e] = esles("ortalama tutar", sozluk)
    assert e.sutun == "Satış Tutarı" and BAS in kanit_turleri(e) and not e.alternatifler


def test_niteleyici_zayif(sozluk):
    # "ürün" yalnızca Ürün Kategorisi'nin niteleyicisi
    [e] = esles("ürünlerden", sozluk)
    assert (e.sutun, e.puan) == ("Ürün Kategorisi", 0.5)
    assert kanit_turleri(e) == {NITELEYICI}


# --- Karar 1a: "satış" tek başına -> Satış Tutarı, Satış Adedi alternatif ------------
def test_satis_varsayilan_tutar(sozluk):
    [e] = esles("satışların", sozluk)
    assert e.sutun == "Satış Tutarı" and e.puan == 0.9
    assert [a.sutun for a in e.alternatifler] == ["Satış Adedi"]
    assert not e.belirsiz                             # fark 0.4 > 0.15


# --- eş anlamlılar ---------------------------------------------------------------
@pytest.mark.parametrize("komut, sutun", [
    ("cirolar", "Satış Tutarı"), ("hasılat", "Satış Tutarı"), ("illere", "Şehir"),
    ("miktarı", "Satış Adedi"), ("kategoriye", "Ürün Kategorisi"),
])
def test_esanlam(sozluk, komut, sutun):
    [e] = esles(komut, sozluk)
    assert e.sutun == sutun and ESANLAMLI in kanit_turleri(e)


def test_cok_kelimeli_esanlam_parcalarini_yutar(sozluk):
    # "satılan ürün sayısı" tek ifade: "ürün" Ürün Kategorisi'ne gitmez ("satılan" = sat + ıl + an)
    assert ozet("şehirlere göre satılan ürün sayısı", sozluk) == [
        ("şehirlere", "Şehir", None), ("satılan ürün sayısı", "Satış Adedi", None)]


def test_esanlam_hedefi_veride_yoksa_kullanilmaz(ascii_sozluk):
    # Karar 5b: "müşteri" -> "müşteri no" eşanlamı, bu veride Müşteri No sütunu olmadığı için boşa düşer
    assert esles("müşteriler", ascii_sozluk) == []


# --- değerler ve çok kelimeli ifadeler ------------------------------------------------
def test_deger_eslesmesi_ozgun_yazilis(sozluk):
    [e] = esles("Antalya'daki", sozluk)
    assert (e.sutun, e.deger, e.puan) == ("Şehir", "Antalya", 1.0)
    assert [x.tur for x in e.ekler] == [BULUNMA, KI]


def test_cok_kelimeli_deger(sozluk):
    [e, f] = esles("İç Anadolu'daki cirolar", sozluk)
    assert (e.ifade, e.sutun, e.deger) == ("iç anadolu'daki", "Bölge", "İç Anadolu")
    assert [x.tur for x in e.ekler] == [BULUNMA, KI]  # ifadenin ekleri son kelimenin ekleri
    assert f.sutun == "Satış Tutarı"


def test_ilk_kelime_ek_alabilir(sozluk):
    # Karar 3b: esnek; "satışların adedi" de Satış Adedi tam adıdır
    [e] = esles("satışların adedi", sozluk)
    assert (e.sutun, e.puan) == ("Satış Adedi", 1.0)


def test_iki_sutunda_gecen_deger_belirsiz(ascii_sozluk):
    [e] = esles("Ankara'daki", ascii_sozluk)
    assert e.belirsiz
    assert {(a.sutun, a.deger) for a in [e.secilen, *e.alternatifler]} == {
        ("sehir", "Ankara"), ("dogum_yeri", "Ankara")}


# --- Karar 2a: değer + sütun adı tek filtre ---------------------------------------------
def test_deger_ve_sutun_adi_birlesir(sozluk):
    [e, f] = esles("Marmara bölgesindeki müşteri sayısı", sozluk)
    assert (e.ifade, e.sutun, e.deger) == ("marmara bölgesindeki", "Bölge", "Marmara")
    assert DEGER_SUTUN in kanit_turleri(e)
    assert [x.tur for x in e.ekler] == [IYELIK, BULUNMA, KI]
    assert f.sutun == "Müşteri No"


def test_sutun_adi_belirsizligi_cozer(ascii_sozluk):
    # Ankara iki sütunda var; ardından gelen "şehrindeki" sehir sütununu seçtirir
    [e] = esles("Ankara şehrindeki", ascii_sozluk)
    assert (e.sutun, e.deger) == ("sehir", "Ankara") and not e.belirsiz


def test_farkli_sutunun_adi_birlesmez(sozluk):
    # "Ege" Bölge değeri, "şehirlerinde" Şehir sütunu: ikisi ayrı kalır
    assert ozet("Ege şehirlerinde", sozluk) == [("ege", "Bölge", "Ege"), ("şehirlerinde", "Şehir", None)]


# --- Türkçe karaktersiz yazım --------------------------------------------------------
def test_karaktersiz_komut(sozluk):
    assert ozet("Istanbuldaki satis adetleri", sozluk) == [
        ("ıstanbuldaki", "Şehir", "İstanbul"), ("satis adetleri", "Satış Adedi", None)]


@pytest.mark.parametrize("komut, sutun", [
    ("satış tutarları", "satis_tutari"),      # Türkçe komut, ASCII sütun
    ("satis tutarlari", "satis_tutari"),
    ("satış adetleri", "SatisAdedi"),         # bitişik yazılmış sütun adı
    ("şehirlere", "sehir"),
    ("doğum yerine", "dogum_yeri"),
])
def test_ascii_sutun_adlari(ascii_sozluk, komut, sutun):
    [e] = esles(komut, ascii_sozluk)
    assert (e.sutun, e.puan) == (sutun, 1.0)


# --- Karar 4a: bulanık eşleştirme ------------------------------------------------------
def test_trigram_benzerligi():
    assert trigram_benzerligi("kategori", "kategori") == 1.0
    assert 0.6 < trigram_benzerligi("katagori", "kategori") < 0.65
    assert trigram_benzerligi("tablo", "bolge") < 0.5


def test_yazim_hatasi_sutun(sozluk):
    [e, _] = esles("katagorilere göre satış tutarı", sozluk)
    assert e.sutun == "Ürün Kategorisi" and kanit_turleri(e) == {BULANIK}
    assert e.puan < 0.5                               # bulanık eşleşme hep düşük güvenle döner


def test_yazim_hatasi_deger_sutun_adiyla_guclenir(sozluk):
    [e, _] = esles("Istanbl ilindeki satışlar", sozluk)
    assert (e.sutun, e.deger) == ("Şehir", "İstanbul")
    assert {BULANIK, DEGER_SUTUN} <= kanit_turleri(e) and e.puan == 0.9


@pytest.mark.parametrize("komut", [
    "bana tablo halinde göster",
    "yıllara göre en yüksek değerleri hesapla",
    "geçen ay ne kadar",
])
def test_bulanik_yanlis_alarm_vermez(sozluk, komut):
    assert esles(komut, sozluk) == []


# --- uçtan uca -----------------------------------------------------------------------
def test_sifat_fiilli_komut(sozluk):
    # "yapıldığı" artık bilinmeyen kelime değil (yap + ıl + dığ + ı): bulanık eşleşmeye girmez
    assert ozet("En çok satışın yapıldığı il", sozluk) == [
        ("satışın", "Satış Tutarı", None), ("il", "Şehir", None)]


def test_deterministik(sozluk):
    komut = "Ankara'daki satışların kategorilere göre toplamı"
    assert ozet(komut, sozluk) == ozet(komut, sozluk)


# ---------------------------------------------------------------------------
# Sütun eşleştirme deneyinde bulunan kural hataları (ROADMAP 1b+)
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def zaman_sozlugu():
    df = pd.DataFrame({"yil": [2020, 2021, 2022], "ilce": ["Fatih", "Kadıköy", "Üsküdar"],
                       "tuketim": [1.0, 2.0, 3.0]})
    return veri_sozlugu(profille(df))


@pytest.mark.parametrize("komut", ["yıllara göre", "yıllar", "sene"])
def test_zaman_kelimesi_ascii_sutunu_bulur(zaman_sozlugu, komut):
    # "yıl" alan sözlüğünde zaman kelimesi; Türkçe karaktersiz `yil` sütunu da bulunmalı
    assert [e.sutun for e in esles(komut, zaman_sozlugu)] == ["yil"]


def test_satis_sayisi_adet_degil(sozluk):
    # 2026-12-06 etiket kuralı (eval/commands/README.md): "satış sayısı" satırların sayımıdır, Satış Adedi değil
    # (eskiden esanlam.json'da Satış Adedi'nin eş anlamlısıydı)
    assert "Satış Adedi" not in [e.sutun for e in esles("satış sayısı", sozluk)]


@pytest.mark.parametrize("komut", ["satıcı adı", "fatura"])
def test_gercek_kelime_bulanik_eslesmez(sozluk, komut):
    # "satıcı" yazım hatası değil, başka bir kelime: "satış"a bulanık eşleşmez
    assert esles(komut, sozluk) == []


def test_unlu_dusmesi_sutun_adi():
    # "Taburcu Şekli": sütun kelimesi "şekil" (şekl değil), komuttaki "şekil" de "şekli" de bulur
    s = veri_sozlugu(profille(pd.DataFrame({"Taburcu Şekli": ["Şifa", "Sevk", "Şifa"]})))
    assert s.sutun_kelimeleri["Taburcu Şekli"] == ("taburcu", "şekil")
    assert [e.sutun for e in esles("taburcu şekline göre", s)] == ["Taburcu Şekli"]
