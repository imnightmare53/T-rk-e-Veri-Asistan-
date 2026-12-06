"""nlu/zaman.py testleri. Bugün sabit: 4 Aralık 2026 (Cuma)."""
from datetime import date

import pytest

from nlu.normalizer import TARIH, normalize
from nlu.stemmer import BULUNMA, CIKMA, LIK
from nlu.zaman import (ARALIK, AY, AY_ARALIGI, GORELI, PERIYOT, SINIR, TAKVIM, TAM_TARIH, YIL, YIL_AY,
                       zaman_ifadeleri)

BUGUN = date(2026, 12, 4)


def bul(metin):
    return zaman_ifadeleri(normalize(metin).tokenler, BUGUN)


def tek(metin):
    z = bul(metin)
    assert len(z) == 1, [(x.tur, x.kosullar) for x in z]
    return z[0]


# --- yıl, ay, tarih ----------------------------------------------------------
@pytest.mark.parametrize("metin, tur, kosullar, kesin", [
    ("2024'te", YIL, [("yil==", 2024)], False),           # yıl adayı: rolüne Katkı 1 karar verir
    ("2024", YIL, [("yil==", 2024)], False),
    ("2024 yılında", YIL, [("yil==", 2024)], True),       # "yıl" kelimesi: kesin
    ("2024 senesinde", YIL, [("yil==", 2024)], True),
    ("ocak 2024", YIL_AY, [("yil==", 2024), ("ay==", 1)], True),
    ("2024 ocak ayında", YIL_AY, [("yil==", 2024), ("ay==", 1)], True),
    ("15.03.2024", TAM_TARIH, [("==", "2024-03-15")], True),
    ("2024-03-15", TAM_TARIH, [("==", "2024-03-15")], True),
    ("15 mart 2024'te", TAM_TARIH, [("==", "2024-03-15")], True),
    ("15 mart", TAM_TARIH, [("==", "2026-03-15")], False),   # yılsız: bu yıl, kesin değil
])
def test_noktalar(metin, tur, kosullar, kesin):
    z = tek(metin)
    assert (z.tur, z.kosullar, z.kesin) == (tur, kosullar, kesin)


def test_ayni_sayi_farkli_ek_aday_olarak_kalir():
    """Karar 2: "2024'te" ve "2024'ten fazla" ayrımı burada yapılmaz; ekler korunur, rol modülü karar verir."""
    assert tek("2024'te satışlar").ekler[0].tur == BULUNMA
    z = tek("2024'ten fazla satış")
    assert (z.kesin, z.ekler[0].tur) == (False, CIKMA)


def test_gecersiz_tarih_zaman_degil():
    assert bul("31.02.2024") == []


def test_yil_disi_sayilar_zaman_degil():
    assert bul("5 şehir") == bul("1.000'den fazla") == bul("3000 adet") == []


# --- ay adları (Karar 3) -----------------------------------------------------
@pytest.mark.parametrize("metin, ay", [
    ("şubat", 2), ("şubatta", 2), ("temmuz ayında", 7),     # tek anlamlı: her zaman ay
    ("ocakta", 1), ("ocak ayında", 1), ("aralıkta", 12), ("mayıs ayı", 5),
    ("ekim 2024", 10),
])
def test_ay(metin, ay):
    z = bul(metin)
    assert [k for x in z for k in x.kosullar if k[0] == "ay=="] == [("ay==", ay)]


@pytest.mark.parametrize("metin", ["ocak", "ekim", "fiyat aralığında", "sobanın ocağı", "aralık"])
def test_cok_anlamli_ay_ipucusuz_ay_degil(metin):
    assert bul(metin) == []


def test_komsu_ay_ipucudur():
    assert [z.kosullar for z in bul("ocak ve mart")] == [[("ay==", 1)], [("ay==", 3)]]


def test_ay_araligi_ay_in_filtresi():
    """Hata analizi (2026-12-06): ay aralığı artık şemadaki ay_in işlemine çevrilir (eskiden tanınıp atılıyordu)."""
    z = tek("ocak-mart arası")
    assert (z.tur, z.kosullar) == (AY_ARALIGI, [("ay_in", [1, 2, 3])])


# --- göreli: verideki son tarihe göre ---------------------------------------
@pytest.mark.parametrize("metin, kosul", [
    ("son 3 ay", ("son_n_ay", 3)), ("son 10 gün", ("son_n_gun", 10)), ("son 2 hafta", ("son_n_gun", 14)),
    ("son iki yıl", ("son_n_ay", 24)), ("son bir ay", ("son_n_ay", 1)), ("son ay", ("son_n_ay", 1)),
    ("son çeyrek", ("son_n_ay", 3)), ("son 3 aylık", ("son_n_ay", 3)), ("son 2 sene", ("son_n_ay", 24)),
])
def test_son_n(metin, kosul):
    z = tek(metin)
    assert (z.tur, z.kosullar) == (GORELI, [kosul])
    assert "verideki son tarihe göre" in z.aciklama


def test_son_n_birimsiz_zaman_degil():
    assert bul("son 5 şehir") == bul("son kayıtlar") == []


# --- takvim: bugünün tarihine göre (Karar 1) ---------------------------------
@pytest.mark.parametrize("metin, kosul", [
    ("geçen yıl", ("yil==", 2025)), ("bu yıl", ("yil==", 2026)), ("geçen sene", ("yil==", 2025)),
    ("bir önceki yıl", ("yil==", 2025)),
    ("geçen ay", ("arasi", ["2026-11-01", "2026-11-30"])),
    ("bu ay", ("arasi", ["2026-12-01", "2026-12-31"])),
    ("geçen hafta", ("arasi", ["2026-11-23", "2026-11-29"])),     # pazartesi - pazar
    ("geçen çeyrek", ("arasi", ["2026-07-01", "2026-09-30"])),
    ("bu çeyrek", ("arasi", ["2026-10-01", "2026-12-31"])),
    ("dün", ("arasi", ["2026-12-03", "2026-12-03"])),
    ("bugün", ("arasi", ["2026-12-04", "2026-12-04"])),
])
def test_takvim(metin, kosul):
    z = [x for x in bul(metin) if x.tur == TAKVIM]
    assert len(z) == 1 and z[0].kosullar == [kosul]
    assert "bugün" in z[0].aciklama or "=" in z[0].aciklama


def test_takvim_yil_donumu():
    z = zaman_ifadeleri(normalize("geçen ay").tokenler, date(2027, 1, 15))
    assert z[0].kosullar == [("arasi", ["2026-12-01", "2026-12-31"])]


def test_turkce_karaktersiz_takvim():
    assert tek("gecen yil").kosullar == [("yil==", 2025)]


# --- aralık ve sınır ---------------------------------------------------------
@pytest.mark.parametrize("metin, kosul, kesin", [
    ("2023-2024 arası", ("arasi", ["2023-01-01", "2024-12-31"]), False),    # sayı aralığı da olabilir
    ("2023 ile 2024 arasında", ("arasi", ["2023-01-01", "2024-12-31"]), False),
    ("2023'ten 2024'e kadar", ("arasi", ["2023-01-01", "2024-12-31"]), False),
    ("2023 yılından 2024 yılına kadar", ("arasi", ["2023-01-01", "2024-12-31"]), True),
    ("01.01.2024 - 31.03.2024 arasındaki", ("arasi", ["2024-01-01", "2024-03-31"]), True),
    ("ocak 2024 ile mart 2024 arasında", ("arasi", ["2024-01-01", "2024-03-31"]), True),
])
def test_aralik(metin, kosul, kesin):
    z = tek(metin)
    assert (z.tur, z.kosullar, z.kesin) == (ARALIK, [kosul], kesin)


def test_iki_ayri_yil_aralik_degil():
    assert [z.tur for z in bul("2023 ve 2024")] == [YIL, YIL]


@pytest.mark.parametrize("metin, kosul", [
    ("2024'ten beri", (">=", "2024-01-01")),
    ("2024 yılından itibaren", (">=", "2024-01-01")),
    ("2024'ten sonra", (">=", "2025-01-01")),
    ("2024 sonrası", (">=", "2025-01-01")),
    ("2024'ten önce", ("<", "2024-01-01")),
    ("2024 öncesi", ("<", "2024-01-01")),
    ("2024'e kadar", ("<=", "2024-12-31")),
    ("15.03.2024 tarihinden sonra", (">=", "2024-03-16")),
    ("mart 2024'ten itibaren", (">=", "2024-03-01")),
])
def test_sinir(metin, kosul):
    z = tek(metin)
    assert (z.tur, z.kosullar) == (SINIR, [kosul])


# --- periyot -----------------------------------------------------------------
@pytest.mark.parametrize("metin, periyot", [
    ("aylık", "ay"), ("yıllık", "yil"), ("günlük", "gun"), ("haftalık", "hafta"), ("çeyreklik", "ceyrek"),
    ("aylara göre", "ay"), ("yıllara göre", "yil"), ("her hafta", "hafta"), ("ay bazında", "ay"),
    ("3 aylık", "ceyrek"), ("12 aylık", "yil"), ("aylik", "ay"),
])
def test_periyot(metin, periyot):
    z = tek(metin)
    assert (z.tur, z.periyot) == (PERIYOT, periyot)


def test_periyot_eki_korunur():
    assert LIK in [e.tur for e in tek("aylık").ekler]


# --- tam komutlar ------------------------------------------------------------
def test_tam_komut():
    z = bul("2024'te aylık satışların bölgelere göre ortalaması")
    assert [(x.tur, x.bas, x.bit) for x in z] == [(YIL, 0, 1), (PERIYOT, 1, 2)]


def test_birden_fazla_ifade():
    z = bul("son 6 ayda haftalık satışlar ve geçen yılın ocak ayı")
    assert [x.tur for x in z] == [GORELI, PERIYOT, TAKVIM, AY]


def test_tarih_tokeni():
    t = normalize("15.03.2024'ten sonra").tokenler[0]
    assert (t.tur, t.kok, t.ekler[0].tur) == (TARIH, "2024-03-15", CIKMA)
