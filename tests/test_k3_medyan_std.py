"""K3 kuralları (karar 2026-12-09): medyan ve örneklem standart sapması komuttan bulunur, açıklanır, gösterilir.

    medyan, ortanca                       medyan
    standart sapma, std sapma, std        std_sapma (her zaman)
    sapma (tek başına)                    std_sapma, yalnız tablodaki hiçbir sütunun adında "sapma" yoksa
"""
import math

import pandas as pd
import pytest

from data.executor import BOS_GOSTERIM, calistir
from data.profiler import profille
from nlu.__main__ import _sonuc_yazdir
from nlu.explain import acikla
from nlu.kademeli import ortalama_istendi
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import AnalizPlani, Islem


@pytest.fixture(scope="module")
def okul():
    df = pd.DataFrame({
        "Şube": ["A", "A", "B", "B", "C", "C", "D"],
        "Vize Notu": [50.0, 70.0, 80.0, 60.0, 90.0, 40.0, 75.0],
        "Final Notu": [60.0, 80.0, 70.0, 50.0, 100.0, 30.0, 65.0],
        "Bütçe": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0],
    })
    return Planlayici(profille(df), Ayarlar(anlam=False))


@pytest.fixture(scope="module")
def butce():
    """Adında 'sapma' geçen sütun: tek başına 'sapma' işlem değildir."""
    df = pd.DataFrame({
        "Proje": ["X", "X", "Y", "Y"],
        "Bütçe Sapması": [5.0, -3.0, 8.0, 1.0],
        "Harcama": [100.0, 120.0, 90.0, 95.0],
    })
    return Planlayici(profille(df), Ayarlar(anlam=False))


def islem(pl: Planlayici, komut: str) -> Islem:
    s = pl.planla(komut)
    assert not s.anlasilmadi, s.mesaj
    return s.plan.islem


@pytest.mark.parametrize("komut, beklenen", [
    ("Şubelere göre vize notunun medyanı", Islem.MEDYAN),
    ("Şubelere göre vize notlarının ortancası", Islem.MEDYAN),
    ("Vize notunun ortanca değeri", Islem.MEDYAN),
    ("Medyan final notu en yüksek şube", Islem.MEDYAN),
    ("Şubelere göre final notunun standart sapması", Islem.STD_SAPMA),
    ("Vize notunun std sapması", Islem.STD_SAPMA),
    ("Şubelere göre vize notu std", Islem.STD_SAPMA),
    ("Vize notunun sapması", Islem.STD_SAPMA),          # 'sapma' hiçbir sütunda yok
])
def test_islem_kelimeleri(okul, komut, beklenen):
    assert islem(okul, komut) is beklenen


def test_medyan_sutun_ve_siralama_korunur(okul):
    p = okul.planla("Medyan final notu en yüksek şube").plan
    assert (p.olcu, p.boyut, p.siralama.yon, p.siralama.n) == ("Final Notu", "Şube", "azalan", 1)


def test_sapma_sutun_adindaysa_islem_degil(butce):
    p = butce.planla("Projelere göre bütçe sapması").plan
    assert p.islem is not Islem.STD_SAPMA
    assert p.olcu == "Bütçe Sapması"


def test_standart_sapma_sutun_adinda_sapma_olsa_da_gecerli(butce):
    p = butce.planla("Projelere göre harcamanın standart sapması").plan
    assert (p.islem, p.olcu, p.boyut) == (Islem.STD_SAPMA, "Harcama", "Proje")


def test_std_her_zaman_gecerli(butce):
    assert islem(butce, "Projelere göre harcama std") is Islem.STD_SAPMA


def test_bilinen_kelime_modeli_gereksiz_cagirmaz(okul):
    s = okul.planla("Şubelere göre final notunun standart sapması")
    assert s.adimlar["aciklanamayan"] == []


# ---------------------------------------------------------------------------
# Açıklama: özgün sütun adı, örneklem sapması
# ---------------------------------------------------------------------------
def test_aciklama_medyan():
    p = AnalizPlani(islem=Islem.MEDYAN, olcu="Fiyat (TL)", boyut="İlçe")
    assert acikla(p) == "İlçe sütununa göre Fiyat (TL) medyanı alındı."


def test_aciklama_std_orneklem():
    p = AnalizPlani(islem=Islem.STD_SAPMA, olcu="vize_notu", boyut="ders")
    assert acikla(p) == "Ders sütununa göre vize_notu örneklem standart sapması (n−1) hesaplandı."


# ---------------------------------------------------------------------------
# Tek kayıtlı grup: std tanımsız -> boş değer, '—' ve uyarı
# ---------------------------------------------------------------------------
def test_tek_kayitli_grupta_std_bos_ve_uyari(okul, capsys):
    df = okul.profil.df
    s = calistir(df, AnalizPlani(islem=Islem.STD_SAPMA, olcu="Vize Notu", boyut="Şube"))
    deger = dict(zip(s.tablo["Şube"], s.tablo[s.y]))
    assert math.isnan(deger["D"])
    assert deger["A"] == pytest.approx(pd.Series([50.0, 70.0]).std())     # n-1
    assert any(BOS_GOSTERIM in u and "D" in u and "1 grupta" in u for u in s.uyarilar)
    _sonuc_yazdir(s)
    cikti = capsys.readouterr().out
    satir_d = next(sat for sat in cikti.splitlines() if sat.split() and sat.split()[1:2] == ["D"])
    assert satir_d.rstrip().endswith(BOS_GOSTERIM) and "nan" not in cikti.lower()


def test_tek_kayitta_std_sayi_sonucu(okul, capsys):
    df = okul.profil.df
    s = calistir(df.iloc[:1], AnalizPlani(islem=Islem.STD_SAPMA, olcu="Vize Notu"))
    assert s.tur == "sayi" and math.isnan(s.deger)
    assert any("1 kayıt" in u for u in s.uyarilar)
    _sonuc_yazdir(s)
    assert f": {BOS_GOSTERIM}" in capsys.readouterr().out


def test_iki_kayitli_gruplarda_uyari_yok(okul):
    df = okul.profil.df
    s = calistir(df[df["Şube"] != "D"], AnalizPlani(islem=Islem.STD_SAPMA, olcu="Vize Notu", boyut="Şube"))
    assert not s.uyarilar


# ---------------------------------------------------------------------------
# Kategorik sütunda medyan: sayıma çevrilir, uyarı kullanıcıya gösterilir
# ---------------------------------------------------------------------------
def test_kategorik_medyan_uyarisi_gosterilir(capsys):
    from nlu.__main__ import main
    main(["eval/datasets/sentetik_hastane.csv", "Kliniklerin medyanı"])
    cikti = capsys.readouterr().out
    assert "[Uyarı] Klinik sayısal bir sütun değil; medyan yerine kayıtlar sayıldı." in cikti
    assert '"islem": "sayim"' in cikti


# ---------------------------------------------------------------------------
# Kademeli yol: ortalama kelimesi açık listeyle tanınır (önek değil)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("komut", [
    "Ortahisar'daki satışlar", "Ortaköy şubesinin cirosu", "ortaokul öğrencileri", "ortak alan sayısı",
    "teslim süresinin ortanca değeri", "Ortadoğu bölgesi"])
def test_ortalama_onek_degil(komut):
    assert not ortalama_istendi(komut)


@pytest.mark.parametrize("komut", [
    "fiyatların ortalaması", "ortalama fiyat", "ortalamada en yüksek şube", "ort. fiyat", "ort fiyat",
    "Ortalamasını göster", "şubelerin ortalamaları"])
def test_ortalama_kelimeleri(komut):
    assert ortalama_istendi(komut)


def test_standart_sapma_adli_sutun_kazanir():
    df = pd.DataFrame({"Ürün": ["a", "a", "b"], "Standart Sapma": [1.0, 2.0, 3.0]})
    pl = Planlayici(profille(df), Ayarlar(anlam=False))
    p = pl.planla("Ürünlere göre ortalama standart sapma").plan
    assert (p.islem, p.olcu) == (Islem.ORTALAMA, "Standart Sapma")


def test_sapma_sutununun_standart_sapmasi(butce):
    p = butce.planla("bütçe sapmasının standart sapması").plan
    assert (p.islem, p.olcu) == (Islem.STD_SAPMA, "Bütçe Sapması")
