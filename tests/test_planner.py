"""Faz 1f testleri: plan kurma (nlu/planner.py), geçerlilik denetimi (nlu/validator.py),
açıklama (nlu/explain.py), grafik seçimi (viz/chart_selector.py)."""
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from data.executor import calistir
from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.explain import acikla
from nlu.planner import Ayarlar, Planlayici
from nlu.roles import rolleri_belirle
from nlu.schema import AnalizPlani, Filtre, Grafik, Islem, Periyot, Siralama, Zaman
from nlu.validator import denetle
from viz.chart_selector import PASTA_EN_COK, grafik_sec

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "eval" / "datasets"
BUGUN = date(2026, 12, 6)


def _planlayici(df, **ayar):
    return Planlayici(profille(df), Ayarlar(anlam=False, **ayar), bugun=BUGUN)


@pytest.fixture(scope="module")
def satis():
    return _planlayici(yukle(VERI / "satis.csv").df)


@pytest.fixture(scope="module")
def hastane():
    return _planlayici(yukle(VERI / "sentetik_hastane.csv").df)


@pytest.fixture(scope="module")
def muze():
    return _planlayici(duzenle(yukle(VERI / "ibb_muze_ziyaretci.xlsx").df).df)


def plan(pl, komut):
    s = pl.planla(komut)
    assert s.plan is not None, s.mesaj
    return s.plan


# --- geliştirici komutları (beklenen tam plan) ----------------------------------------
ALANLAR = ["islem", "olcu", "olcu2", "boyut", "zaman", "filtreler", "siralama", "grafik"]


@pytest.mark.parametrize("satir", (KOK / "eval" / "commands" / "satis.jsonl").read_text(encoding="utf-8").splitlines())
def test_satis_tam_plan(satis, satir):
    d = json.loads(satir)
    beklenen = AnalizPlani.from_dict(d["beklenen_plan"]).to_dict()
    bulunan = plan(satis, d["komut"]).to_dict()
    assert {a: bulunan[a] for a in ALANLAR} == {a: beklenen[a] for a in ALANLAR}


def test_uctan_uca_calisir(satis):
    p = plan(satis, "2024'te İstanbul'daki satışların bölgelere göre aylık toplamı")
    assert (p.olcu, p.boyut, p.zaman.periyot, p.grafik) == ("Satış Tutarı", "Bölge", Periyot.AY, Grafik.CIZGI)
    sonuc = calistir(satis.profil.df, p)
    assert sonuc.satir_sonra > 0


# --- Karar 1b (1e): seçenekler ------------------------------------------------------------
def test_islem_yoksa_secenekler(satis):
    s = satis.planla("Bölgelere göre satışlar")
    assert s.plan.islem is Islem.TOPLAM
    assert [x.etiket for x in s.alternatifler] == ["ortalama", "sayim"]
    assert s.alternatifler[1].plan.olcu is None


def test_belirsiz_olcu_secenegi():
    """'not' hem vize_notu hem final_notu olabilir (1b belirsiz): diğeri seçenek olur."""
    pl = _planlayici(yukle(VERI / "sentetik_okul.csv").df)
    s = pl.planla("derslere göre ortalama not")
    secilen = s.plan.olcu
    assert secilen in ("vize_notu", "final_notu")
    diger = ({"vize_notu", "final_notu"} - {secilen}).pop()
    assert any(x.etiket == f"ölçü: {diger}" for x in s.alternatifler)


def test_belirgin_olcu_secenek_yok(satis):
    s = satis.planla("bölgelere göre toplam satış")
    assert s.plan.olcu == "Satış Tutarı" and s.alternatifler == []


# --- Karar 1a: birden çok tarih sütunu ----------------------------------------------------
def test_tarih_sutunu_adi_gecmezse_ilki_ve_secenek(hastane):
    s = hastane.planla("2024 yılında kliniklere göre hasta sayısı")
    assert s.plan.filtreler == [Filtre("Yatış Tarihi", "yil==", 2024)]
    assert [x.etiket for x in s.alternatifler] == ["tarih sütunu: Taburcu Tarihi"]
    assert s.alternatifler[0].plan.filtreler[0].sutun == "Taburcu Tarihi"


def test_tarih_sutunu_adi_gecen(hastane):
    s = hastane.planla("taburcu tarihine göre aylık hasta sayısı")
    assert s.plan.zaman.sutun == "Taburcu Tarihi"
    assert not any(x.etiket.startswith("tarih sütunu") for x in s.alternatifler)


# --- Karar 2a: otomatik düzeltme + uyarı ---------------------------------------------------
def test_kategorik_ortalama_sayima(hastane):
    p = plan(hastane, "kliniklerin ortalaması")
    assert (p.islem, p.olcu, p.boyut) == (Islem.SAYIM, None, "Klinik")
    assert any("sayısal bir sütun değil" in u for u in p.uyarilar)


def test_denetim_kapali_duzeltmez():
    pl = _planlayici(yukle(VERI / "sentetik_hastane.csv").df, gecerlilik_denetimi=False)
    assert plan(pl, "kliniklerin ortalaması").islem is Islem.ORTALAMA


def test_aralik_disi_uyari(satis):
    p = plan(satis, "geçen yıl toplam satış")
    assert p.filtreler == [Filtre("Tarih", "yil==", 2025)]
    assert any("Verideki tarihler" in u for u in p.uyarilar)


# --- Karar 3a: anlaşılmayan komut ----------------------------------------------------------
@pytest.mark.parametrize("komut", ["hava nasıl", "merhaba", "bana bir şarkı söyle"])
def test_anlasilmadi(satis, komut):
    s = satis.planla(komut)
    assert s.anlasilmadi and s.plan is None
    assert "anlayamadım" in s.mesaj and "Örnek komutlar" in s.mesaj


def test_kac_kayit_anlasilir(satis):
    p = plan(satis, "kaç kayıt var")
    assert (p.islem, p.grafik) == (Islem.SAYIM, Grafik.SAYI)


# --- Karar 4a: tarih sütunu yoksa sayısal Yıl ---------------------------------------------
def test_yillara_gore_sayisal_yil_boyut(muze):
    p = plan(muze, "yıllara göre ziyaretçilerin toplamı")
    assert (p.islem, p.olcu, p.boyut, p.zaman, p.grafik) == (Islem.TOPLAM, "Değer", "Yıl", None, Grafik.CIZGI)


def test_yillik_ve_baska_boyut_secenek(muze):
    s = muze.planla("müzelere göre yıllık toplam ziyaretçi")
    assert s.plan.boyut == "Müze Adı"
    assert any(x.plan.boyut == "Yıl" for x in s.alternatifler)


def test_sayisal_yil_filtresi(muze):
    assert plan(muze, "2023'te toplam ziyaretçi").filtreler == [Filtre("Yıl", "yil==", 2023)]


def test_tarih_araligi_yil_sayisina(muze):
    assert plan(muze, "2022 ile 2024 arasında toplam ziyaretçi").filtreler == [Filtre("Yıl", "arasi", [2022, 2024])]
    assert plan(muze, "2023'ten beri toplam ziyaretçi").filtreler == [Filtre("Yıl", ">=", 2023)]


def test_tek_olcu_secenekli_toplam(muze):
    s = muze.planla("2023'te en çok ziyaret edilen 5 müze")
    assert (s.plan.islem, s.plan.olcu, s.plan.siralama) == (Islem.TOPLAM, "Değer", Siralama("azalan", 5))
    assert [x.etiket for x in s.alternatifler] == ["ortalama", "sayim"]


def test_egilim_tarihsiz_yil(muze):
    p = plan(muze, "ziyaretçilerin zamanla değişimi")
    assert (p.boyut, p.grafik) == ("Yıl", Grafik.CIZGI)


# --- diğer plan kuralları ------------------------------------------------------------------
def test_karsilastirma_ve_deger_filtreleri(satis):
    p = plan(satis, "İstanbul ve Ankara'daki satış tutarı 1000'den fazla olan satışların toplamı")
    assert Filtre("Satış Tutarı", ">", 1000) in p.filtreler
    assert any(f.sutun == "Şehir" for f in p.filtreler)


def test_ilk_n_gruplamasiz_liste(satis):
    p = plan(satis, "satış tutarı en yüksek ilk 10 kayıt")
    assert (p.islem, p.olcu, p.siralama, p.grafik) == (Islem.LISTE, "Satış Tutarı", Siralama("azalan", 10), Grafik.TABLO)


def test_tarihe_gore_zaman_ekseni(satis):
    p = plan(satis, "tarihe göre toplam satış tutarı")
    assert p.zaman is not None and p.zaman.sutun == "Tarih" and p.boyut is None


def test_ablasyon_bayraklari_calisir():
    df = yukle(VERI / "satis.csv").df
    for ayar in ({"hal_eki_rolleri": False}, {"rol_tespiti": False}, {"gecerlilik_denetimi": False}):
        pl = _planlayici(df, **ayar)
        assert pl.planla("2024'te bölgelere göre toplam satış").plan is not None


# --- geçerlilik denetimi (doğrudan) ----------------------------------------------------------
@pytest.fixture(scope="module")
def roller_satis():
    return rolleri_belirle(profille(yukle(VERI / "satis.csv").df).sutunlar)


def test_denetle_kopya_dondurur(roller_satis):
    p = AnalizPlani(Islem.ORTALAMA, olcu="Bölge")
    d = denetle(p, roller_satis)
    assert p.islem is Islem.ORTALAMA and d.islem is Islem.SAYIM and d.boyut == "Bölge"


def test_denetle_iliski_tek_olcu(roller_satis):
    d = denetle(AnalizPlani(Islem.ILISKI, olcu="Satış Tutarı", olcu2="Bölge"), roller_satis)
    assert (d.islem, d.olcu, d.olcu2) == (Islem.DAGILIM, "Satış Tutarı", None)


def test_denetle_egilim_zamansiz(roller_satis):
    d = denetle(AnalizPlani(Islem.EGILIM, olcu="Satış Tutarı", boyut="Bölge"), roller_satis)
    assert d.islem is Islem.TOPLAM and d.uyarilar


def test_denetle_liste_siralama_olcusuz(roller_satis):
    d = denetle(AnalizPlani(Islem.LISTE, siralama=Siralama("azalan", 5)), roller_satis)
    assert d.siralama is None


# --- grafik seçimi ---------------------------------------------------------------------------
@pytest.mark.parametrize("p,grafik", [
    (AnalizPlani(Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"), Grafik.SUTUN),
    (AnalizPlani(Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih")), Grafik.CIZGI),
    (AnalizPlani(Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih"), siralama=Siralama("azalan", 3)), Grafik.SUTUN),
    (AnalizPlani(Islem.TOPLAM, olcu="Satış Tutarı"), Grafik.SAYI),
    (AnalizPlani(Islem.DAGILIM, olcu="Satış Tutarı"), Grafik.HISTOGRAM),
    (AnalizPlani(Islem.DAGILIM, boyut="Bölge"), Grafik.SUTUN),
    (AnalizPlani(Islem.ILISKI, olcu="Satış Tutarı", olcu2="Satış Adedi"), Grafik.DAGILIM),
    (AnalizPlani(Islem.LISTE), Grafik.TABLO),
])
def test_grafik_kurallari(roller_satis, p, grafik):
    assert grafik_sec(p, roller_satis) == (grafik, None)


def test_istenen_grafik_ve_pasta_siniri(roller_satis):
    p = AnalizPlani(Islem.TOPLAM, olcu="Satış Tutarı", boyut="Şehir")
    assert grafik_sec(p, roller_satis, 5, Grafik.PASTA) == (Grafik.PASTA, None)
    g, uyari = grafik_sec(p, roller_satis, PASTA_EN_COK + 7, Grafik.PASTA)
    assert g is Grafik.SUTUN and "Pasta" in uyari


# --- açıklama ----------------------------------------------------------------------------------
def test_aciklama():
    p = AnalizPlani(Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", zaman=Zaman("Tarih", Periyot.AY),
                    filtreler=[Filtre("Tarih", "yil==", 2024), Filtre("Şehir", "==", "İstanbul")])
    assert acikla(p) == ("2024 yılı, Şehir = İstanbul filtrelendi; Bölge sütununa ve aylara göre "
                         "Satış Tutarı toplandı.")


@pytest.mark.parametrize("p,parca", [
    (AnalizPlani(Islem.SAYIM, boyut="Şehir", siralama=Siralama("azalan", 5)), "ilk 5 gösterildi"),
    (AnalizPlani(Islem.ILISKI, olcu="Satış Tutarı", olcu2="Satış Adedi"), "Satış Adedi ile Satış Tutarı"),
    (AnalizPlani(Islem.ORTALAMA, olcu="Yaş", filtreler=[Filtre("Tarih", "ay==", 3)]), "Mart ayı"),
    (AnalizPlani(Islem.TOPLAM, olcu="Tutar", filtreler=[Filtre("Tutar", ">", 1000.0)]), "Tutar > 1.000"),
])
def test_aciklama_parcalari(p, parca):
    assert parca in acikla(p)
