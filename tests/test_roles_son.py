"""Sütun rolü, son kural seti (2026-12-11; eval/rol_deneme/RAPOR.md, SEMA.md "Sütun rolleri").

Sayı kalıbı ölçüdür, günün saati kategoridir, adı ad/isim diyen sütunu kod biçimli değerler kimlik yapmaz;
bugünkü tarih ve sayısal zaman kuralları kimlikten önce gelir. Belirsiz işareti rolü değiştirmez."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from data.profiler import profille
from nlu.planner import Ayarlar, Planlayici
from nlu.roles import Rol, bas_kelime, rolleri_belirle, sayi_kalibi

N = 150
rng = np.random.default_rng(7)


def roller(df):
    return rolleri_belirle(profille(df).sutunlar)


@pytest.fixture(scope="module")
def kenar():
    saat = rng.integers(0, 24, size=N).astype(float)
    saat[:8] = np.nan
    saat[8:32] = np.arange(24)
    return roller(pd.DataFrame({
        "number_of_trips": rng.integers(1, 14, size=N),
        "No_of_Reviews": rng.integers(0, 60, size=N),
        "Count of Order ID": rng.integers(1, 21, size=N),
        "Kod Sayısı": rng.integers(1, 30, size=N),
        "customer_number": rng.choice(np.arange(100000, 999999), size=N, replace=False),
        "total_customer_id": rng.integers(1, 41, size=N),
        "hour_id": rng.integers(0, 24, size=N),
        "trip_hour": np.tile(np.arange(24), 7)[:N],
        "Saat": pd.array(saat, dtype="Int64"),
        "Ders Saati": rng.integers(2, 7, size=N),
        "Çalışma Saati": np.tile(np.arange(13), 12)[:N],
        "haftalik_saat": rng.integers(20, 61, size=N),
        "flight_hours": rng.integers(0, 5001, size=N),
        "Kod": np.round(rng.uniform(10, 99, size=N), 2),
        "row_index": np.arange(N, dtype=float),
        "key": rng.integers(0, 12, size=N),
        "route_name": [f"Hat {'ABCDE'[i % 5]}{i % 2 + 1}" for i in range(N)],
        "Ürün Adı": [f"{'ABCDEF'[i % 6]}{i % 9 + 1}" for i in range(N)],
        "Ürün Kodu": [f"{i % 60 + 1:03d}" for i in range(N)],
        "ad_id": rng.integers(1, 31, size=N),
        "Ay No": np.tile(np.arange(1, 13), 13)[:N],
    }))


@pytest.mark.parametrize("ad, ana, belirsiz", [
    ("number_of_trips", Rol.OLCU, False),
    ("No_of_Reviews", Rol.OLCU, False),
    ("Count of Order ID", Rol.OLCU, False),
    ("Kod Sayısı", Rol.OLCU, False),
    ("customer_number", Rol.KIMLIK, False),
    ("total_customer_id", Rol.KIMLIK, True),
    ("hour_id", Rol.KIMLIK, True),
    ("trip_hour", Rol.BOYUT, False),
    ("Saat", Rol.BOYUT, False),
    ("Ders Saati", Rol.OLCU, True),
    ("Çalışma Saati", Rol.OLCU, False),
    ("haftalik_saat", Rol.OLCU, False),
    ("flight_hours", Rol.OLCU, False),
    ("Kod", Rol.KIMLIK, True),
    ("row_index", Rol.OLCU, False),
    ("route_name", Rol.BOYUT, True),
    ("Ürün Adı", Rol.BOYUT, True),
    ("Ürün Kodu", Rol.KIMLIK, False),
    ("ad_id", Rol.KIMLIK, False),
    ("Ay No", Rol.ZAMAN, False),
])
def test_rol_ve_belirsiz(kenar, ad, ana, belirsiz):
    assert kenar[ad].ana is ana, kenar[ad].gerekce
    assert (kenar[ad].belirsiz is not None) is belirsiz, kenar[ad].belirsiz


def test_key_kimlik_degil(kenar):
    assert kenar["key"].ana is not Rol.KIMLIK


def test_gunun_saati_isareti(kenar):
    assert kenar["trip_hour"].gunun_saati and kenar["Saat"].gunun_saati
    assert not kenar["Ders Saati"].gunun_saati and not kenar["hour_id"].gunun_saati


@pytest.mark.parametrize("ad, bas", [("Der(km)", "der"), ("Saat (0-23)", "saat"), ("hour_of_day", "hour"),
                                     ("OrderID", "id"), ("Müşteri Numarası", "numarasi")])
def test_bas_kelime(ad, bas):
    assert bas_kelime(ad) == bas


@pytest.mark.parametrize("ad, beklenen", [("number_of_customer_ids", True), ("num_orders", True),
                                          ("customer_number", False), ("Holiday", False), ("Toplam Tutar", True)])
def test_sayi_kalibi(ad, beklenen):
    assert sayi_kalibi(ad) is beklenen


def _ulasim(saatli: bool) -> Planlayici:
    gunler = pd.date_range("2026-03-01", periods=20, freq="D")
    tarih = [gunler[i % 20] + (pd.Timedelta(hours=i % 24) if saatli else pd.Timedelta(0)) for i in range(240)]
    df = pd.DataFrame({"trip_date": tarih, "trip_hour": np.tile(np.arange(24), 10),
                       "number_of_riders": rng.integers(50, 900, size=240)})
    return Planlayici(profille(df), Ayarlar(anlam=False), bugun=date(2026, 12, 11))


def test_saatlere_gore_tarihte_saat_yoksa_saat_sutunu():
    p = _ulasim(saatli=False).planla("saatlere göre toplam yolcu").plan
    assert p.boyut == "trip_hour" and p.zaman is None


def _periyot_gruplamasi(pl: Planlayici, tarih: str | None):
    from nlu.planner import _Kurulum
    k = _Kurulum.__new__(_Kurulum)
    k.pl, k.uyarilar = pl, []
    return k._periyot_gruplamasi("saat", tarih, None)


def test_periyot_gruplamasi_saatsiz_tarih_saat_sutunu():
    assert _periyot_gruplamasi(_ulasim(saatli=False), "trip_date") == (None, "trip_hour", None)


def test_periyot_gruplamasi_saatli_tarih_kullanilir():
    zaman, boyut, secenek = _periyot_gruplamasi(_ulasim(saatli=True), "trip_date")
    assert zaman.sutun == "trip_date" and zaman.periyot.value == "saat" and boyut is None and secenek is None
