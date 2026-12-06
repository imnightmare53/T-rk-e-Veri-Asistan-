"""nlu/case_roles.py testleri (Faz 1c, Katkı 1)."""
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.case_roles import (
    BOYUT, DEGER_FILTRESI, KARSILASTIRMA, OLCU, PERIYOT_ROLU, SAYILAN, ZAMAN_FILTRESI,
    olcu_sutunlari, rolleri_cikar,
)
from nlu.column_matcher import eslestir
from nlu.normalizer import normalize
from nlu.roles import rolleri_belirle
from nlu.sozluk import veri_sozlugu
from nlu.zaman import zaman_ifadeleri

KOK = Path(__file__).resolve().parent.parent


def _veri(df):
    profil = profille(df)
    return profil, veri_sozlugu(profil)


@pytest.fixture(scope="module")
def satis():
    return _veri(yukle(KOK / "eval" / "datasets" / "satis.csv").df)


@pytest.fixture(scope="module")
def muze():
    """Geniş tablo: uzun biçime çevrilince tek ölçü sütunu 'Değer' olur."""
    return _veri(duzenle(yukle(KOK / "eval" / "datasets" / "ibb_muze_ziyaretci.xlsx").df).df)


def roller(komut, veri, ekler=True):
    profil, sozluk = veri
    t = normalize(komut, sozluk).tokenler
    return rolleri_cikar(t, eslestir(t, sozluk), zaman_ifadeleri(t), rolleri_belirle(profil.sutunlar),
                         ekler_kullanilsin=ekler)


def rol(komut, veri, ifade, ekler=True):
    bulunan = [r for r in roller(komut, veri, ekler) if r.ifade == ifade]
    assert bulunan, f"{ifade!r} için ipucu yok: {[(r.ifade, r.rol) for r in roller(komut, veri, ekler)]}"
    return bulunan[0]


# --- ölçü sütunları (Faz 1d'den) -----------------------------------------------
def test_olcu_sutunlari_satis(satis):
    assert olcu_sutunlari(rolleri_belirle(satis[0].sutunlar)) == {"Satış Adedi", "Satış Tutarı"}


def test_olcu_sutunlari_yil_haric(muze):
    assert olcu_sutunlari(rolleri_belirle(muze[0].sutunlar)) == {"Değer"}


# --- boyut: yönelme + göre ---------------------------------------------------------
def test_gore_boyut(satis):
    r = rol("bölgelere göre toplam satış", satis, "bölgelere")
    assert (r.rol, r.sutun, r.puan) == (BOYUT, "Bölge", 0.9)


def test_gore_eksiz_daha_zayif(satis):
    assert rol("bölge göre satış", satis, "bölge").puan < rol("bölgeye göre satış", satis, "bölgeye").puan


def test_bazinda_boyut(satis):
    assert rol("şehir bazında satış tutarı", satis, "şehir").rol == BOYUT


# --- değer filtresi ----------------------------------------------------------------
@pytest.mark.parametrize("komut,ifade,puan", [
    ("İstanbul'daki satışlar", "istanbul'daki", 0.95),
    ("İstanbul'da satışlar", "istanbul'da", 0.9),
    ("İstanbul'un satış tutarı", "istanbul'un", 0.85),
    ("İstanbul satışları", "istanbul", 0.75),
])
def test_deger_filtresi_ek_gucu(satis, komut, ifade, puan):
    r = rol(komut, satis, ifade)
    assert (r.rol, r.sutun, r.deger, r.puan) == (DEGER_FILTRESI, "Şehir", "İstanbul", puan)


def test_deger_ve_sutun_adi_tek_filtre(satis):
    r = rol("Marmara bölgesindeki satışlar", satis, "marmara bölgesindeki")
    assert (r.rol, r.sutun, r.deger) == (DEGER_FILTRESI, "Bölge", "Marmara")


# --- ilgi tamlaması: iki kelimeye de bakılır (Karar 2a / 3a) ----------------------
def test_tamlayan_sayisal_olcu(satis):
    r = rol("satışların toplamı", satis, "satışların")
    assert (r.rol, r.sutun) == (OLCU, "Satış Tutarı")
    assert "tamlayan sayısal" in r.kanit


def test_tamlayan_kategorik_boyut_tamlanan_olcu(satis):
    rs = {r.ifade: r for r in roller("bölgelerin satış tutarı", satis)}
    assert (rs["bölgelerin"].rol, rs["bölgelerin"].sutun) == (BOYUT, "Bölge")
    assert (rs["satış tutarı"].rol, rs["satış tutarı"].sutun) == (OLCU, "Satış Tutarı")
    assert rs["satış tutarı"].puan == 0.9


def test_tamlamanin_arasina_islem_kelimesi_girebilir(satis):
    rs = {r.ifade: r for r in roller("şehirlerin ortalama satış tutarı", satis)}
    assert (rs["şehirlerin"].rol, rs["şehirlerin"].puan) == (BOYUT, 0.8)
    assert (rs["satış tutarı"].rol, rs["satış tutarı"].puan) == (OLCU, 0.9)


def test_tamlayan_kategorik_sayisi_sayilan(satis):
    r = rol("müşterilerin sayısı", satis, "müşterilerin")
    assert r.rol == SAYILAN


def test_islem_kelimesinden_sonra_olcu(satis):
    r = rol("ortalama satış adedi", satis, "satış adedi")
    assert (r.rol, r.puan) == (OLCU, 0.7)


# --- zaman -------------------------------------------------------------------------
@pytest.mark.parametrize("komut,ifade,puan", [
    ("2024'te satışlar", "2024'te", 0.85),
    ("2024'ün satışları", "2024'ün", 0.75),
    ("2024 satışları", "2024", 0.5),
    ("2024 yılında satışlar", "2024 yılında", 0.95),
    ("son 3 ayın satışları", "son 3 ayın", 0.95),
])
def test_zaman_filtresi_ek_gucu(satis, komut, ifade, puan):
    r = rol(komut, satis, ifade)
    assert (r.rol, r.puan) == (ZAMAN_FILTRESI, puan)
    assert r.zaman is not None


@pytest.mark.parametrize("komut,ifade,periyot", [
    ("aylık satışlar", "aylık", "ay"),
    ("yıllara göre satış tutarı", "yıllara göre", "yil"),
])
def test_periyot(satis, komut, ifade, periyot):
    r = rol(komut, satis, ifade)
    assert (r.rol, r.deger) == (PERIYOT_ROLU, periyot)


# --- karşılaştırma: sayı + çıkma + fazla/az ------------------------------------------
def test_karsilastirma_soldaki_sutun(satis):
    r = rol("satış tutarı 1000'den fazla olan şehirler", satis, "1000'den fazla")
    assert (r.rol, r.sutun, r.op, r.deger) == (KARSILASTIRMA, "Satış Tutarı", ">", 1000)


def test_karsilastirma_sagdaki_sutun_ve_daha(satis):
    r = rol("5'ten daha az satış adedi olan şehirler", satis, "5'ten daha az")
    assert (r.sutun, r.op, r.deger) == ("Satış Adedi", "<", 5)


def test_yil_sayisi_karsilastirma_olabilir(satis):
    """'2024'ten fazla' bir yıl değil, eşik: zaman filtresi ipucu üretilmez."""
    rs = roller("satış tutarı 2024'ten fazla olanlar", satis)
    r = next(r for r in rs if r.ifade.startswith("2024"))
    assert (r.rol, r.op, r.deger) == (KARSILASTIRMA, ">", 2024)
    assert not any(r.rol == ZAMAN_FILTRESI for r in rs)


def test_cikma_ekli_sayi_fazla_olmadan_karsilastirma_degil(satis):
    assert not any(r.rol == KARSILASTIRMA for r in roller("2024'ten beri satışlar", satis))


# --- tek ölçü kuralı (Karar 4a) ----------------------------------------------------
def test_tek_olcu_tamlayan(muze):
    r = rol("müzelere göre ziyaretçilerin toplamı", muze, "ziyaretçilerin")
    assert (r.rol, r.sutun) == (OLCU, "Değer")
    assert "tek ölçü" in r.kanit


def test_tek_olcu_islem_kelimesinden_sonra_ve_karsilastirma(muze):
    rs = {r.ifade: r for r in roller("toplam ziyaretçi 5000'den az olan müzeler", muze)}
    assert rs["ziyaretçi"].sutun == "Değer"
    assert (rs["5000'den az"].sutun, rs["5000'den az"].op) == ("Değer", "<")


def test_tek_olcu_iki_olcu_varken_calismaz(satis):
    assert not any(r.ifade == "ziyaretçilerin" for r in roller("ziyaretçilerin toplamı", satis))


def test_tek_olcu_ilgisiz_kelimeye_baglanmaz(muze):
    assert not any(r.ifade == "lütfen" for r in roller("lütfen müzeleri göster", muze))


# --- ablasyon: --no-case-roles -------------------------------------------------------
def test_ablasyon_yalniz_sutun_turu(satis):
    komut = "2024'te İstanbul'daki satışların bölgelere göre toplamı"
    rs = roller(komut, satis, ekler=False)
    assert {r.rol for r in rs} <= {OLCU, BOYUT, DEGER_FILTRESI, ZAMAN_FILTRESI}
    assert all(r.puan <= 0.75 for r in rs)
    # zaman ifadesi (1a) kalır ama ek ayrımı yoktur
    assert next(r for r in rs if r.ifade == "2024'te").puan == 0.5


def test_ablasyon_karsilastirmayi_ayirt_etmez(satis):
    """Ek olmadan '2024'ten fazla' da zaman sayılır: 1c'nin katkısı bu ayrımdır."""
    rs = roller("satış tutarı 2024'ten fazla olanlar", satis, ekler=False)
    assert not any(r.rol == KARSILASTIRMA for r in rs)
    assert any(r.rol == ZAMAN_FILTRESI for r in rs)


def test_ekli_ipucu_turden_guclu(satis):
    komut = "bölgelere göre satışların toplamı"
    ekli = {r.ifade: r.puan for r in roller(komut, satis)}
    eksiz = {r.ifade: r.puan for r in roller(komut, satis, ekler=False)}
    assert all(ekli[k] > eksiz[k] for k in eksiz)


def test_komut_sirasi_ve_belirlilik(satis):
    komut = "2024'te İstanbul'daki satışların bölgelere göre aylık toplamı"
    a, b = roller(komut, satis), roller(komut, satis)
    assert [(r.ifade, r.rol, r.puan) for r in a] == [(r.ifade, r.rol, r.puan) for r in b]
    assert [r.bas for r in a] == sorted(r.bas for r in a)
