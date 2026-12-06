"""nlu/intent.py testleri (Faz 1e): işlem, sıralama, istenen grafik."""
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from nlu.case_roles import olcu_sutunlari, rolleri_cikar
from nlu.column_matcher import eslestir
from nlu.intent import niyet_bul
from nlu.normalizer import normalize
from nlu.roles import rolleri_belirle
from nlu.schema import Grafik, Islem
from nlu.sozluk import veri_sozlugu
from nlu.zaman import zaman_ifadeleri

VERI = Path(__file__).resolve().parent.parent / "eval" / "datasets"


def _hazirla(dosya):
    p = profille(yukle(VERI / dosya).df)
    return veri_sozlugu(p), rolleri_belirle(p.sutunlar)


@pytest.fixture(scope="module")
def satis():
    return _hazirla("satis.csv")


@pytest.fixture(scope="module")
def gaz():
    return _hazirla("ibb_dogalgaz_musteri.csv")


@pytest.fixture(scope="module")
def hastane():
    return _hazirla("sentetik_hastane.csv")


def niyet(komut, veri):
    sozluk, roller = veri
    t = normalize(komut, sozluk).tokenler
    e, z = eslestir(t, sozluk), zaman_ifadeleri(t)
    return niyet_bul(t, e, rolleri_cikar(t, e, z, roller), z, olcu_sutunlari(roller))


# --- açık işlem kelimeleri -------------------------------------------------------------
@pytest.mark.parametrize("komut,islem", [
    ("bölgelere göre toplam satışlar", Islem.TOPLAM),
    ("satışların toplamı", Islem.TOPLAM),
    ("2024 yılında aylık ortalama ciro", Islem.ORTALAMA),
    ("en düşük satış tutarı minimum", Islem.MIN),
    ("satış tutarının dağılımı", Islem.DAGILIM),
    ("satışların zamanla değişimi", Islem.EGILIM),
    ("satış trendi", Islem.EGILIM),
    ("satış tutarı ile satış adedi arasındaki ilişki", Islem.ILISKI),
    ("İstanbul'daki satışları listele", Islem.LISTE),
    ("ürün kategorilerinin satış payı", Islem.TOPLAM),
])
def test_islem_kelimeleri(satis, komut, islem):
    n = niyet(komut, satis)
    assert n.islem == islem and not n.belirsiz


def test_zamanla_tek_basina_egilim(satis):
    assert niyet("satışlar zamanla nasıl", satis).islem == Islem.EGILIM


def test_iki_olcu_ile_iliski(satis):
    assert niyet("satış tutarı ile satış adedi", satis).islem == Islem.ILISKI


# --- Karar 1b: işlem yoksa seçenek sunulur ------------------------------------------------
def test_islem_yoksa_secenekler(satis):
    n = niyet("Bölgelere göre satışlar", satis)
    assert (n.islem, n.belirsiz, n.kaynak) == (Islem.TOPLAM, True, "varsayilan")
    assert n.alternatifler == [Islem.ORTALAMA, Islem.SAYIM]


def test_olcu_yoksa_yalniz_sayim(satis):
    n = niyet("şehirlere göre göster", satis)
    assert (n.islem, n.belirsiz, n.alternatifler) == (Islem.SAYIM, False, [])


# --- Karar 4a: "aylık" eğilim değildir -----------------------------------------------------
def test_aylik_egilim_degil(satis):
    assert niyet("aylık ortalama ciro", satis).islem == Islem.ORTALAMA
    n = niyet("aylık satışlar", satis)
    assert n.islem == Islem.TOPLAM and n.belirsiz


# --- Karar 2a: en çok / en az ---------------------------------------------------------------
def test_en_cok_boyutla_siralama(satis):
    n = niyet("En çok satış yapılan 5 şehir", satis)
    assert n.islem != Islem.MAKS
    assert (n.siralama.yon, n.siralama.n) == ("azalan", 5)


def test_en_az_boyutla_artan(satis):
    n = niyet("bölgelere göre en az satış", satis)
    assert n.siralama.yon == "artan"


def test_en_yuksek_boyutsuz_maks(satis):
    assert niyet("en yüksek satış tutarı", satis).islem == Islem.MAKS
    assert niyet("en düşük satış tutarı", satis).islem == Islem.MIN


# --- Karar 3a: sayım mı ölçü mü ----------------------------------------------------------------
def test_kac_sayim(satis):
    assert niyet("Hangi şehirde kaç satış yapılmış", satis).islem == Islem.SAYIM


def test_sutun_olmayan_sayisi_sayim(gaz, hastane):
    assert niyet("ilçelere göre kayıt sayısı", gaz).islem == Islem.SAYIM
    assert niyet("kliniklere göre hasta sayısı", hastane).islem == Islem.SAYIM


def test_sutun_adi_olan_sayisi_olcu(gaz):
    """'abone sayısı' = gaz_abone_sayisi sütunu: satır sayımı değil (işlem söylenmediği için seçenekli)."""
    n = niyet("ilçelere göre abone sayısı", gaz)
    assert n.islem == Islem.TOPLAM and n.belirsiz
    assert niyet("ilçelere göre toplam abone sayısı", gaz).alternatifler == []


def test_sayilan_rolu_sayim(satis):
    assert niyet("müşterilerin sayısı", satis).islem == Islem.SAYIM


# --- sıralama ---------------------------------------------------------------------------------
def test_ilk_n(satis):
    n = niyet("satış tutarı en yüksek ilk 10 şehir", satis)
    assert (n.siralama.yon, n.siralama.n) == ("azalan", 10)


def test_son_n_zaman_degilse_artan(satis):
    n = niyet("satışa göre son 3 şehir", satis)
    assert (n.siralama.yon, n.siralama.n) == ("artan", 3)


def test_son_3_ay_siralama_degil(satis):
    assert niyet("son 3 ayın toplam satışı", satis).siralama is None


def test_karsilastirma_sayisi_n_olmaz(satis):
    n = niyet("satış tutarı 1000'den fazla olan şehirler en çok", satis)
    assert n.siralama is not None and n.siralama.n is None


def test_azalan_kelimesi(satis):
    assert niyet("şehirlere göre toplam satış azalan", satis).siralama.yon == "azalan"


# --- istenen grafik -------------------------------------------------------------------------
@pytest.mark.parametrize("komut,grafik", [
    ("Bölgelere göre toplam satışları sütun grafikte göster", Grafik.SUTUN),
    ("kategorilerin payını pasta grafikte göster", Grafik.PASTA),
    ("aylık toplam satış çizgi ile", Grafik.CIZGI),
    ("satış tutarı histogramı", Grafik.HISTOGRAM),
    ("bölgelere göre toplam satış tablo olarak", Grafik.TABLO),
    ("satış tutarı ile satış adedi dağılım grafiği", Grafik.DAGILIM),
])
def test_istenen_grafik(satis, komut, grafik):
    assert niyet(komut, satis).istenen_grafik == grafik


def test_dagilim_grafigi_goreli_iki_olcu_iliski(satis):
    n = niyet("Satış tutarını satış adedine göre dağılım grafiğinde çiz", satis)
    assert (n.islem, n.istenen_grafik) == (Islem.ILISKI, Grafik.DAGILIM)


def test_grafik_istenmemis(satis):
    assert niyet("bölgelere göre toplam satış", satis).istenen_grafik is None


def test_tek_olcu_dagilim_grafigi_istenmis_sayilmaz(satis):
    """'dağılım grafiği' tek ölçüde serpme değil, değer dağılımıdır: grafik türünü 1f seçer."""
    n = niyet("satış tutarının dağılım grafiği", satis)
    assert n.islem == Islem.DAGILIM and n.istenen_grafik is None


# --- sıralama: tekil/çoğul, "hangi", ilk N satır (düzeltme 1, Karar a) -------------------------------
@pytest.mark.parametrize("komut,n", [
    ("hangi şehirde ortalama satış tutarı en yüksek", 1),     # 'hangi' sorusu
    ("en az satış adedi olan şehir", 1),                      # tekil boyut
    ("şehirlere göre en çok satış tutarı", None),             # 'göre': hepsi sıralı
    ("en çok satış tutarı olan şehirler", None),              # çoğul: hepsi sıralı
    ("en çok satış tutarı olan 4 şehir", 4),                  # sayı verilmiş
])
def test_tekil_cogul_ilk_n(satis, komut, n):
    s = niyet(komut, satis).siralama
    assert s is not None and s.n == n


def test_daha_cok_hangi_ile_siralama(hastane):
    s = niyet("hastalar daha çok hangi klinikte yatmış", hastane).siralama
    assert (s.yon, s.n) == ("azalan", 1)


def test_daha_cok_hangi_olmadan_siralama_degil(satis):
    assert niyet("ege bölgesinde daha çok satış tutarı", satis).siralama is None


def test_en_pahali_n_gruplamasiz_satir_listesi(satis):
    n = niyet("satış tutarı en yüksek 7 kayıt", satis)
    assert n.islem is Islem.LISTE and (n.siralama.yon, n.siralama.n) == ("azalan", 7)


def test_en_az_sayi_esiktir_ilk_n_degil(satis):
    n = niyet("en az 12 satış adedi olan satışlar", satis)
    assert n.islem is not Islem.LISTE or n.siralama is None or n.siralama.n != 12


def test_kok_bulucu_uzun_kelimesini_bozsa_da_siralama(hastane):
    s = niyet("ortalama yatış süresi en uzun 2 klinik", hastane).siralama
    assert (s.yon, s.n) == ("azalan", 2)


def test_listele_gruplamayla_islem_degil(satis):
    n = niyet("en çok satış tutarı olan bölgeyi listele", satis)
    assert n.islem is not Islem.LISTE and n.siralama.n == 1
