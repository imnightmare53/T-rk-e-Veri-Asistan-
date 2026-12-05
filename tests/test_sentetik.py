"""Sentetik veri setleri (eval/datasets/uret.py): yeniden üretilebilirlik, yükleme ve sütun eşleştirme."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from nlu.column_matcher import eslestir
from nlu.normalizer import normalize
from nlu.sozluk import veri_sozlugu

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "eval" / "datasets"

_spec = importlib.util.spec_from_file_location("uret", VERI / "uret.py")
uret = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(uret)


@pytest.fixture(scope="module")
def uretilen(tmp_path_factory):
    hedef = tmp_path_factory.mktemp("sentetik")
    uret.main(hedef)
    return hedef


@pytest.mark.parametrize("ad", ["sentetik_hastane.csv", "sentetik_okul.csv"])
def test_csv_bayt_bayt_ayni(uretilen, ad):
    assert (uretilen / ad).read_bytes() == (VERI / ad).read_bytes()


def test_xlsx_icerik_ayni(uretilen):
    # xlsx bir zip: içindeki dosya zaman damgaları her kayıtta değişir, bu yüzden içerik karşılaştırılır.
    yeni = pd.read_excel(uretilen / "sentetik_ik.xlsx")
    eski = pd.read_excel(VERI / "sentetik_ik.xlsx")
    pd.testing.assert_frame_equal(yeni, eski)


# ---------------------------------------------------------------------------
# Yükleme ve profil
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def profiller():
    return {ad: profille(yukle(VERI / ad).df)
            for ad in ("sentetik_hastane.csv", "sentetik_okul.csv", "sentetik_ik.xlsx")}


def test_hastane_turk_excel_bicimi():
    r = yukle(VERI / "sentetik_hastane.csv")
    assert (r.kodlama, r.ayrac, r.ondalik) == ("cp1254", ";", ",")
    assert r.uyarilar == []
    assert "Yatış Süresi (gün)" in r.df.columns
    assert r.df["Tedavi Maliyeti (TL)"].dtype == float


@pytest.mark.parametrize("ad, sutun, tip", [
    ("sentetik_hastane.csv", "Yatış Tarihi", "tarih"),
    ("sentetik_hastane.csv", "Taburcu Tarihi", "tarih"),
    ("sentetik_hastane.csv", "SGK", "mantiksal"),
    ("sentetik_hastane.csv", "Klinik", "metin"),
    ("sentetik_okul.csv", "final_notu", "sayisal"),
    ("sentetik_okul.csv", "ders", "metin"),
    ("sentetik_ik.xlsx", "IseGirisTarihi", "tarih"),
    ("sentetik_ik.xlsx", "BrutMaas", "sayisal"),
])
def test_sutun_tipleri(profiller, ad, sutun, tip):
    assert profiller[ad].sutunlar[sutun].tip == tip


def test_mantiksal_tutarlilik(profiller):
    h = profiller["sentetik_hastane.csv"].df
    assert (h["Taburcu Tarihi"].dropna() >= h.loc[h["Taburcu Tarihi"].notna(), "Yatış Tarihi"]).all()
    assert (h.loc[h["Klinik"] == "Kadın Hastalıkları ve Doğum", "Cinsiyet"] == "Kadın").all()
    assert h.loc[h["Klinik"] == "Çocuk Sağlığı ve Hastalıkları", "Yaş"].max() < 18
    i = profiller["sentetik_ik.xlsx"].df
    ayrilan = i[i["AyrilisTarihi"].notna()]
    assert (ayrilan["AyrilisTarihi"] > ayrilan["IseGirisTarihi"]).all()
    assert (i["AyrilisTarihi"].dropna() <= pd.Timestamp(2025, 12, 31)).all()
    o = profiller["sentetik_okul.csv"].df
    assert o[["vize_notu", "final_notu"]].stack().between(0, 100).all()


# ---------------------------------------------------------------------------
# Sütun eşleştirme: farklı sütun adı biçimleri
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("ad, komut, beklenen", [
    ("sentetik_hastane.csv", "kliniklere göre ortalama tedavi maliyeti", ["Klinik", "Tedavi Maliyeti (TL)"]),
    ("sentetik_hastane.csv", "ilçelere göre yatış süresi", ["İlçe", "Yatış Süresi (gün)"]),
    ("sentetik_hastane.csv", "yaşa göre maliyet", ["Yaş", "Tedavi Maliyeti (TL)"]),
    ("sentetik_okul.csv", "derslere göre ortalama final notu", ["ders", "final_notu"]),
    ("sentetik_okul.csv", "şubelere göre vize notu", ["sube", "vize_notu"]),
    ("sentetik_ik.xlsx", "departmanlara göre ortalama brüt maaş", ["Departman", "BrutMaas"]),
    ("sentetik_ik.xlsx", "unvana göre performans puanı", ["Unvan", "PerformansPuani"]),
    ("sentetik_ik.xlsx", "işe giriş tarihine göre", ["IseGirisTarihi"]),
    ("sentetik_ik.xlsx", "şehirlere göre maaş", ["Sehir", "BrutMaas"]),
])
def test_sutun_eslesme(profiller, ad, komut, beklenen):
    s = veri_sozlugu(profiller[ad])
    eslesmeler = eslestir(normalize(komut, s).tokenler, s)
    assert [e.sutun for e in eslesmeler] == beklenen
    assert not any(e.belirsiz for e in eslesmeler)


@pytest.mark.parametrize("ad, komut, sutun, deger", [
    ("sentetik_hastane.csv", "Kardiyoloji kliniğindeki", "Klinik", "Kardiyoloji"),
    ("sentetik_okul.csv", "Matematik dersinde", "ders", "Matematik"),
])
def test_deger_ve_sutun_adi(profiller, ad, komut, sutun, deger):
    s = veri_sozlugu(profiller[ad])
    [e] = eslestir(normalize(komut, s).tokenler, s)
    assert (e.sutun, e.deger) == (sutun, deger)
