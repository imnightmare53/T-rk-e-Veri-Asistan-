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
def test_islem_yoksa_toplam_soru_yok(satis):
    """Karar 1b (değişti 2026-12-07): işlem söylenmemişse toplanabilir ölçü toplanır, soru sorulmaz."""
    s = satis.planla("Bölgelere göre satışlar")
    assert s.plan.islem is Islem.TOPLAM
    assert s.alternatifler == []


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


def test_tek_olcu_toplam(muze):
    s = muze.planla("2023'te en çok ziyaret edilen 5 müze")
    assert (s.plan.islem, s.plan.olcu, s.plan.siralama) == (Islem.TOPLAM, "Değer", Siralama("azalan", 5))
    assert s.alternatifler == []                                   # Karar 1b (2026-12-07)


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


# --- eşik filtreleri ve olumsuzluk (düzeltme 2) ------------------------------------------------
def _filtreler(pl, komut):
    return [(f.sutun, f.op, f.deger) for f in pl.planla(komut).plan.filtreler]


@pytest.mark.parametrize("komut,beklenen", [
    ("80 yaş üstü hastaların ortalama maliyeti", ("Yaş", ">", 80)),            # birim araya girer, ek gerekmez
    ("12 yaşından küçük hasta sayısı", ("Yaş", "<", 12)),                     # çıkma eki birimde
    ("yatış süresi 3 ve üzeri olan hasta sayısı", ("Yatış Süresi (gün)", ">=", 3)),
    ("yatış süresi en fazla 2 gün olan hasta sayısı", ("Yatış Süresi (gün)", "<=", 2)),
    ("tedavi maliyeti 20 bini aşan hasta sayısı", ("Tedavi Maliyeti (TL)", ">", 20000)),
])
def test_esik_filtreleri(hastane, komut, beklenen):
    assert beklenen in _filtreler(hastane, komut)


def test_en_az_sayi_esik(satis):
    assert ("Satış Adedi", ">=", 10) in _filtreler(satis, "en az 10 adet satılan satışların toplam tutarı")


def test_hesaplanan_ifade_sayi_birlestirme():
    from nlu.normalizer import normalize
    t = normalize("maaşı 150 binden fazla").tokenler
    assert [(x.deger, x.ek_turleri) for x in t if x.deger] == [(150000.0, ("cikma",))]


@pytest.mark.parametrize("komut,beklenen", [
    ("Gıda hariç toplam satış tutarı", ("Ürün Kategorisi", "!=", "Gıda")),
    ("Ankara dışındaki satışların toplam adedi", ("Şehir", "!=", "Ankara")),
])
def test_haric_tutma(satis, komut, beklenen):
    assert _filtreler(satis, komut) == [beklenen]


def test_olumsuz_fiil_degeri_haric_tutar(hastane):
    """Karar a (D2): olumsuz fiilin önündeki kelime iki kelimelik bir değerin başıysa o değer hariç tutulur."""
    pl = _planlayici(yukle(VERI / "gorulmemis_kargo.csv").df)
    assert _filtreler(pl, "teslim edilmeyen gönderilerin sayısı") == [("durum", "!=", "Teslim Edildi")]


# --- sütun adının parçası (düzeltme 3, Karar a) ----------------------------------------------------
@pytest.fixture(scope="module")
def ayakkabi():
    return _planlayici(yukle(VERI / "gorulmemis_ayakkabi.csv").df)


def test_tek_basina_niteleyici_gruplama_olmaz(ayakkabi):
    p = ayakkabi.planla("beyaz ayakkabıların ortalama fiyatı").plan
    assert (p.boyut, p.zaman, p.olcu) == (None, None, "Fiyat")


def test_tek_basina_niteleyici_tarih_gruplamasi_olmaz():
    pl = _planlayici(yukle(VERI / "gorulmemis_kafe.csv").df)
    p = pl.planla("nakitle ödenen siparişlerin ortalama tutarı").plan
    assert p.zaman is None and p.boyut is None


def test_gore_kalibinda_niteleyici_sutundur(ayakkabi):
    assert ayakkabi.planla("ayakkabı numaralarına göre ortalama fiyat").plan.boyut == "Ayakkabı Numarası"


def test_zaman_ifadesindeki_kelime_sutun_rolu_almaz():
    pl = _planlayici(yukle(VERI / "ibb_dogalgaz_aylik.xlsx").df)
    p = pl.planla("mart ayında ortalama doğalgaz tüketimi").plan
    assert p.boyut is None and ("Ay No", "==", 3) in [(f.sutun, f.op, f.deger) for f in p.filtreler]


def test_belirsiz_bas_kelimeyi_komsu_niteleyici_cozer():
    pl = _planlayici(yukle(VERI / "ibb_dogalgaz_musteri.csv").df)
    assert pl.planla("kullanıcı sayısının toplamı").plan.olcu == "gaz_kullanici_sayisi"


# --- İngilizce sütun adları (düzeltme 4) ---------------------------------------------------------
@pytest.mark.parametrize("ad,beklenen", [
    ("passanger_cnt", ["yolcu", "sayı"]),        # kısaltma açılır, yazım hatası yakın yazımla bulunur
    ("station_name", ["istasyon", "ad"]),
    ("CustomerId", ["müşteri", "kimlik"]),
    ("BrutMaas", None),                            # karışık/Türkçe ad çevrilmez
    ("Satış Tutarı", None),
])
def test_ingilizce_sutun_cevirisi(ad, beklenen):
    from nlu.sozluk import sutun_adi_cevirisi
    assert sutun_adi_cevirisi(ad) == beklenen


def test_ingilizce_sutunlu_tablo():
    df = pd.DataFrame({"district": ["Kadıköy", "Şişli", "Kadıköy"], "unit_price": [10.0, 20.0, 30.0],
                       "order_qty": [1, 2, 3]})
    pl = _planlayici(df)
    p = pl.planla("ilçelere göre ortalama birim fiyat").plan
    assert (p.islem, p.olcu, p.boyut) == (Islem.ORTALAMA, "unit_price", "district")
    p = pl.planla("Kadıköy'deki toplam sipariş miktarı").plan
    assert (p.olcu, [(f.sutun, f.deger) for f in p.filtreler]) == ("order_qty", [("district", "Kadıköy")])
    kapali = Planlayici(profille(df), Ayarlar(anlam=False, ingilizce_sozluk=False))
    assert kapali.planla("ilçelere göre ortalama birim fiyat").plan is None or \
        kapali.planla("ilçelere göre ortalama birim fiyat").plan.boyut != "district"


# --- eş anlamlılar ve "kaç" (düzeltme 5) ----------------------------------------------------------
@pytest.fixture(scope="module")
def kafe():
    return _planlayici(yukle(VERI / "gorulmemis_kafe.csv").df)


def test_iki_yonlu_esanlam(kafe):
    p = kafe.planla("ödeme yöntemlerine göre ortalama ciro").plan          # ciro -> satış tutarı -> tutar (₺)
    assert (p.islem, p.olcu, p.boyut) == (Islem.ORTALAMA, "tutar (₺)", "ödeme yöntemi")


def test_esanlam_basligi_butun_aranir(kafe):
    assert kafe.planla("Moda şubesinin satış adedi toplamı").plan.olcu == "adet"   # 'satış' tek başına değil


def test_kac_sayilabilir_olcu_toplanir(ayakkabi):
    p = ayakkabi.planla("beyaz renkte kaç çift satılmış").plan
    assert (p.islem, p.olcu) == (Islem.TOPLAM, "Adet")


def test_satilan_fiili_adet_olcusu(kafe):
    p = kafe.planla("şubelere göre satılan ürün miktarı").plan
    assert p.olcu == "adet"


def test_kac_satis_sayimdir(satis):
    assert satis.planla("Ankara'da kaç satış yapılmış").plan.islem is Islem.SAYIM


def test_kac_kisi_tek_adsiz_olcu(muze):
    p = muze.planla("2022'de kaç kişi ziyaret etmiş").plan
    assert (p.islem, p.olcu) == (Islem.TOPLAM, "Değer")


# --- kapsam dışı istekler (düzeltme 6, Karar 6b) -------------------------------------------------
@pytest.mark.parametrize("komut", ["İstanbul'daki satışları silebilir misin", "fiyatları güncelle",
                                   "önümüzdeki hafta kaç satış olur", "gelecek yıl toplam ciro ne olacak"])
def test_kapsam_disi_durdurulur(satis, komut):
    s = satis.planla(komut)
    assert s.plan is None and s.anlasilmadi


@pytest.mark.parametrize("komut", ["kaç kayıt silindi", "İçecek kategorisinin toplam satış tutarı"])
def test_analiz_sorusu_durdurulmaz(satis, komut):
    assert satis.planla(komut).plan is not None


def test_bilinmeyen_ozel_ad_uyari_ile_yanitlanir():
    pl = _planlayici(yukle(VERI / "sentetik_ik.xlsx").df)
    p = pl.planla("Zeynep Karadağlıoğlu'nun brüt maaşı ne kadar").plan
    assert p is not None and any("Zeynep Karadağlıoğlu" in u and "bulunamadı" in u for u in p.uyarilar)


def test_ozel_ad_veride_varsa_filtre():
    df = pd.DataFrame({"AdSoyad": ["Ali Kaya", "Ayşe Demir"], "Maas": [100.0, 200.0]})
    p = _planlayici(df).planla("Ayşe Demir'in maaşı ne kadar").plan
    assert ("AdSoyad", "==", "Ayşe Demir") in [(f.sutun, f.op, f.deger) for f in p.filtreler]


# --- sayıyla değer filtresi (düzeltme 7) ---------------------------------------------------------
@pytest.mark.parametrize("veri,komut,beklenen", [
    ("sentetik_okul.csv", "11. sınıfların ortalama final notu", ("sinif", "==", 11)),
    ("sentetik_okul.csv", "sınıfı 9 olan öğrenci sayısı", ("sinif", "==", 9)),
    ("sentetik_ik.xlsx", "1985 doğumlu personelin ortalama brüt maaşı", ("DogumYili", "yil==", 1985)),
    ("gorulmemis_ayakkabi.csv", "40 numara ayakkabılardan kaç çift satılmış", ("Ayakkabı Numarası", "==", 40)),
])
def test_sayi_deger_filtresi(veri, komut, beklenen):
    df = yukle(VERI / veri).df
    p = _planlayici(df).planla(komut).plan
    assert beklenen in [(f.sutun, f.op, f.deger) for f in p.filtreler] and p.boyut != beklenen[0]


def test_veride_olmayan_sayi_filtre_olmaz(satis):
    p = satis.planla("en çok satış yapılan 5 şehir").plan          # "5 şehir": sıralama, Şehir == 5 değil
    assert p.filtreler == [] and p.siralama.n == 5


def test_hangi_ile_gelen_niteleyici_boyuttur():
    pl = _planlayici(yukle(VERI / "ibb_dogalgaz_aylik.xlsx").df)
    assert pl.planla("Adalar'da hangi ay en çok gaz tüketilmiş").plan.boyut == "Ay No"


# --- dış paketten taşınan son parçalar (düzeltme 8-11) -------------------------------------------
def _f(p):
    return [(f.sutun, f.op, f.deger) for f in p.filtreler]


@pytest.mark.parametrize("komut,beklenen", [
    ("ocak-mart arası toplam satış", ("Tarih", "ay_in", [1, 2, 3])),
    ("ikinci çeyrekte bölgelere göre satış", ("Tarih", "ay_in", [4, 5, 6])),
])
def test_yil_ici_donem(satis, komut, beklenen):
    assert beklenen in _f(satis.planla(komut).plan)


def test_olay_tarih_sutunu_ve_dolu():
    pl = _planlayici(yukle(VERI / "sentetik_ik.xlsx").df)
    assert _f(pl.planla("2023'te işe alınan personel sayısı").plan) == [("IseGirisTarihi", "yil==", 2023)]
    p = pl.planla("işten ayrılan personel sayısı").plan
    assert p.zaman is None and _f(p) == [("AyrilisTarihi", "dolu", None)]


def test_baska_sutun_adindaki_olay_kelimesi(hastane):
    assert _f(hastane.planla("Taburcu şekline göre hasta sayısı").plan) == []


def test_deger_takma_adi_ve_iyeliksiz_deger():
    okul = _planlayici(yukle(VERI / "sentetik_okul.csv").df)
    assert ("cinsiyet", "==", "K") in _f(okul.planla("Kız öğrencilerin ortalama final notu").plan)
    kafe = _planlayici(yukle(VERI / "gorulmemis_kafe.csv").df)
    assert _f(kafe.planla("Yemek kartıyla ödenen sipariş sayısı").plan) == [("ödeme yöntemi", "==", "Yemek Kartı")]
    assert _f(kafe.planla("Latte ve Çay dışındaki ürünlerin toplam tutarı").plan) == [
        ("ürün", "not in", ["Latte", "Çay"])]


def test_iliski_iki_sayisal_yoksa_cokmez(satis):
    s = satis.planla("şehir ile kategori arasındaki ilişki")
    assert s.plan is not None and s.plan.islem is not Islem.ILISKI


def test_yogun_olcu_ortalama(hastane):
    p = hastane.planla("kliniklere göre yaş").plan
    assert p.islem is Islem.ORTALAMA


# --- hata analizi 2. tur (düzeltme 12) ------------------------------------------------------------
def test_esik_ve_islem_yok_satir_listesi():
    pl = _planlayici(yukle(VERI / "sentetik_ik.xlsx").df)
    p = pl.planla("brüt maaşı 90 binden az olan çalışanlar").plan
    assert (p.islem, p.olcu, _f(p)) == (Islem.LISTE, None, [("BrutMaas", "<", 90000)])


def test_ustunluk_sifati_olcuyu_soyler(hastane):
    p = hastane.planla("en yaşlı 3 hasta").plan
    assert (p.islem, p.olcu, p.siralama) == (Islem.LISTE, "Yaş", Siralama("azalan", 3))


def test_yil_ve_ardisik_aylar_tarih_araligi(satis):
    assert _f(satis.planla("2023 ikinci yarısında toplam satış").plan) == [
        ("Tarih", "arasi", ["2023-07-01", "2023-12-31"])]


def test_mevsim_ay_listesi(satis):
    assert _f(satis.planla("yaz aylarında toplam satış tutarı").plan) == [("Tarih", "ay_in", [6, 7, 8])]


def test_desteklenmeyen_hesap_anlasilmadi(satis):
    assert satis.planla("kaç farklı şehir var").plan is None


def test_yuzde_reddedilmez_modele_gider(satis):
    """Oran / yüzde şemada var (pay, karar 2026-12-09): reddedilmez; kurallar pay kurmaz, kelime plana yerleşmez,
    komut modele gider ve kural planı uyarıyla gelir."""
    from nlu.kademeli import modele_gider
    s = satis.planla("Ankara'daki satışların yüzdesi")
    assert s.plan is not None and modele_gider(s)
    assert any("Şu kısmı uygulayamadım: 'yüzdesi'" in u for u in s.plan.uyarilar)


def test_toplam_kac_sayimdir(satis):
    assert satis.planla("toplam kaç satış yapılmış").plan.islem is Islem.SAYIM


def test_arttikca_iliski(hastane):
    p = hastane.planla("yaş arttıkça tedavi maliyeti artıyor mu").plan
    assert p.islem is Islem.ILISKI and {p.olcu, p.olcu2} == {"Yaş", "Tedavi Maliyeti (TL)"}
