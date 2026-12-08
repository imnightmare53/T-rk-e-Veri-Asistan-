"""İşlem sınıflandırıcısı ve melez yol (kural önce, sınıflandırıcı yedek; B3)."""
import json
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import Islem
from nlu.siniflandirici import EGITIM, islem_tahmini
from ortak.metin import tr_kucuk_harf

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def satis_df():
    return yukle(KOK / "eval" / "datasets" / "satis.csv").df


def _pl(df, **ayar):
    return Planlayici(profille(df), Ayarlar(anlam=False, **ayar))


def test_egitimde_gelistirme_komutu_yok():
    egitim = {tr_kucuk_harf(json.loads(s)["komut"]).strip(" .?")
              for s in EGITIM.read_text(encoding="utf-8").splitlines() if s.strip()}
    for yol in (KOK / "eval" / "commands").glob("gelistirme_*.jsonl"):
        for s in yol.read_text(encoding="utf-8").splitlines():
            if s.strip() and not s.lstrip().startswith("//"):
                assert tr_kucuk_harf(json.loads(s)["komut"]).strip(" .?") not in egitim


@pytest.mark.parametrize("komut,islem", [
    ("müşterilerin harcama ortalaması", Islem.ORTALAMA),
    ("kaç sipariş gelmiş", Islem.SAYIM),
    ("satışların seyri nasıl", Islem.EGILIM),
])
def test_tahmin(komut, islem):
    tahmin, guven = islem_tahmini(komut)
    assert tahmin is islem and 0 < guven <= 1


def test_ayni_girdi_ayni_cikti():
    assert islem_tahmini("fiyatın tepe değeri") == islem_tahmini("fiyatın tepe değeri")


@pytest.mark.parametrize("komut,islem", [
    ("Satış tutarının tepe değeri", Islem.MAKS),
    ("Satış tutarının en alt değeri", Islem.MIN),
])
def test_kural_bilmiyorsa_siniflandirici(satis_df, komut, islem):
    r = _pl(satis_df).planla(komut)
    assert r.plan.islem is islem
    assert r.adimlar["niyet"].kaynak == "siniflandirici"
    assert Islem.TOPLAM in r.adimlar["niyet"].alternatifler      # kuralın varsayılanı seçenekte kalır


def test_yedek_kapaliyken_kural_varsayilani(satis_df):
    r = _pl(satis_df, siniflandirici=False).planla("Satış tutarının tepe değeri")
    assert r.plan.islem is Islem.TOPLAM and r.adimlar["niyet"].kaynak == "varsayilan"


@pytest.mark.parametrize("komut", ["En çok satış yapılan 5 şehir", "En az satış yapılan 3 şehir"])
def test_siralama_siniflandiriciya_gitmez(satis_df, komut):
    """'en çok' sıralamadır, maks değil: sıralama bulunduysa yedek devreye girmez."""
    assert _pl(satis_df).planla(komut).adimlar["niyet"].kaynak != "siniflandirici"


def test_kural_islemi_degismez(satis_df):
    r = _pl(satis_df).planla("Bölgelere göre ortalama satış tutarı")
    assert r.plan.islem is Islem.ORTALAMA and r.adimlar["niyet"].kaynak == "kural"


def test_b3_islemi_her_zaman_siniflandirici(satis_df):
    r = _pl(satis_df, yalniz_siniflandirici=True).planla("Bölgelere göre ortalama satış tutarı")
    assert r.adimlar["niyet"].kaynak == "siniflandirici"
