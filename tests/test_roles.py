"""nlu/roles.py testleri (Faz 1d): sütun rolleri ve tuzaklar."""
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.roles import Rol, rolleri_belirle

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "eval" / "datasets"


def roller(df, ad_ipuclari=True):
    return rolleri_belirle(profille(df).sutunlar, ad_ipuclari_kullanilsin=ad_ipuclari)


@pytest.fixture(scope="module")
def okul():
    return roller(yukle(VERI / "sentetik_okul.csv").df)


@pytest.fixture(scope="module")
def ik():
    return roller(yukle(VERI / "sentetik_ik.xlsx").df)


@pytest.fixture(scope="module")
def hastane():
    return roller(yukle(VERI / "sentetik_hastane.csv").df)


def ana(r, ad):
    return r[ad].ana


# --- Karar 1b: ana rol + yan roller -------------------------------------------------
def test_yil_zaman_ve_boyut():
    r = roller(duzenle(yukle(VERI / "ibb_muze_ziyaretci.xlsx").df).df)
    assert (r["Yıl"].ana, r["Yıl"].yanlar) == (Rol.ZAMAN, (Rol.BOYUT,))
    assert r["Yıl"].olabilir(Rol.BOYUT) and not r["Yıl"].olabilir(Rol.OLCU)
    assert ana(r, "Değer") == Rol.OLCU


def test_gerekce_var(okul):
    assert all(r.gerekce for r in okul.values())


# --- Karar 2a: az değerli sayısal sütun -----------------------------------------------
def test_sinif_boyut_ad_ipucuyla(okul):
    assert (okul["sinif"].ana, okul["sinif"].yanlar) == (Rol.BOYUT, (Rol.OLCU,))


def test_az_degerli_sayisal_olcu_kalir(okul, ik):
    """haftalik_saat 2-6 ve devamsizlik_gun 0-8 ölçüdür; gruplanabilir (yan rol boyut)."""
    for ad in ("haftalik_saat", "devamsizlik_gun"):
        assert (okul[ad].ana, okul[ad].yanlar) == (Rol.OLCU, (Rol.BOYUT,))
    assert ana(ik, "PerformansPuani") == Rol.OLCU


def test_cok_degerli_boyut_kelimeli_sutun_olcu():
    df = pd.DataFrame({"kat_alani": [float(x) * 1.5 for x in range(30)]})
    assert ana(roller(df), "kat_alani") == Rol.OLCU          # 30 farklı değer: "kat" kelimesi yetmez


# --- Karar 3a: kimlik ---------------------------------------------------------------------
def test_kimlik_ad_ipucuyla(okul, ik, hastane):
    assert ana(okul, "ogr_no") == Rol.KIMLIK
    assert ana(ik, "PersonelNo") == Rol.KIMLIK
    assert ana(hastane, "Protokol No") == Rol.KIMLIK


def test_hepsi_farkli_sayisal_kimlik_degil(hastane):
    assert ana(hastane, "Tedavi Maliyeti (TL)") == Rol.OLCU
    r = roller(yukle(VERI / "satis.csv").df)
    assert ana(r, "Satış Tutarı") == Rol.OLCU
    assert ana(r, "Müşteri No") == Rol.KIMLIK


def test_tekrarli_kimlik_gruplanabilir(okul, hastane):
    assert Rol.BOYUT in okul["ogr_no"].yanlar                  # her öğrenci birden çok satırda
    assert hastane["Protokol No"].yanlar == ()                 # her satırda farklı


def test_kod_bicimli_metin_kimlik():
    df = pd.DataFrame({"Hesap": ["M1061", "M2203", "M1061", "M3307"]})
    assert ana(roller(df), "Hesap") == Rol.KIMLIK


def test_kod_sutunu_iyelikli():
    r = roller(yukle(VERI / "ibb_dogalgaz_musteri.csv").df)
    assert ana(r, "ilce_kodu") == Rol.KIMLIK


# --- Karar 4a: sayısal zaman: ad + aralık ---------------------------------------------
def test_sayisal_zaman_sutunlari():
    r = roller(yukle(VERI / "ibb_dogalgaz_aylik.xlsx").df)
    assert ana(r, "Yıl") == Rol.ZAMAN
    assert ana(r, "Ay No") == Rol.ZAMAN                        # "no" var ama önce zaman bakılır


def test_ingilizce_zaman_adlari():
    df = pd.DataFrame({"transaction_year": [2023] * 31, "transaction_month": [m % 12 + 1 for m in range(31)],
                       "transaction_day": list(range(1, 32))})
    r = roller(df)
    assert {ana(r, a) for a in df.columns} == {Rol.ZAMAN}


def test_ay_araligi_ama_adi_ay_degil(okul):
    """sinif 1-4 ve haftalik_saat 2-6 ay aralığına uyuyor ama ay değil."""
    assert ana(okul, "sinif") != Rol.ZAMAN and ana(okul, "haftalik_saat") != Rol.ZAMAN


def test_sure_gunu_zaman_degil(ik):
    """'KullanilanIzinGun' süre: takvim günü değil (ayın günlerinin çoğunu içermiyor)."""
    assert ana(ik, "KullanilanIzinGun") == Rol.OLCU


def test_adi_yil_ama_degerler_yil_degil():
    df = pd.DataFrame({"calisma_yili": [1, 3, 5, 12, 7, 2]})
    assert ana(roller(df), "calisma_yili") == Rol.OLCU


def test_tarih_tipi(hastane):
    assert ana(hastane, "Yatış Tarihi") == Rol.ZAMAN


# --- diğer tipler ---------------------------------------------------------------------------
def test_mantiksal_ve_ikili_boyut(hastane):
    assert ana(hastane, "SGK") == Rol.BOYUT
    assert ana(roller(pd.DataFrame({"Aktif": [0, 1, 1, 0]})), "Aktif") == Rol.BOYUT


def test_metin_boyut(okul):
    assert ana(okul, "ders") == Rol.BOYUT


# --- ablasyon: --no-roles -------------------------------------------------------------------
def test_ablasyon_yalniz_veri_tipi(okul):
    r = roller(yukle(VERI / "sentetik_okul.csv").df, ad_ipuclari=False)
    assert ana(r, "ogr_no") == Rol.OLCU and ana(r, "sinif") == Rol.OLCU   # kimlik/boyut yakalanmaz
    assert ana(r, "ders") == Rol.BOYUT
    assert all(not x.yanlar for x in r.values())
