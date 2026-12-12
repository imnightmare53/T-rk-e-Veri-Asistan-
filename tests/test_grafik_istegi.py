"""Komuttaki grafik isteği (ui/grafik_istegi.py): ayıklama, çakışmalar, kalan komut, uygunsuz istek notları,
"Anladığım" cümlesinin grafik parçası."""
from __future__ import annotations

from pathlib import Path

import pytest

from data.executor import calistir
from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Planlayici
from nlu.schema import AnalizPlani, Filtre, Islem, Pay, Periyot, Zaman
from ui import cumle as C
from ui.grafik_istegi import ayikla, cumle_parcasi, uygula
from viz.gorunum import Tur

VERI = Path(__file__).resolve().parents[1] / "eval" / "datasets"
SATIS = ["Tarih", "Bölge", "Şehir", "Ürün Kategorisi", "Satış Adedi", "Satış Tutarı", "Müşteri No"]


# --- ayıklama: her tür, farklı ekler ----------------------------------------------------------------------------
@pytest.mark.parametrize("komut, kalan, tur", [
    ("bölgelere göre toplam satış pasta grafikle göster", "bölgelere göre toplam satış", "halka"),
    ("bölgelere göre toplam satış pasta grafiğiyle", "bölgelere göre toplam satış", "halka"),
    ("bölgelere göre toplam satış daire grafiğinde göster", "bölgelere göre toplam satış", "halka"),
    ("bölgelere göre toplam satış halka olarak göster", "bölgelere göre toplam satış", "halka"),
    ("bölgelere göre toplam satış pasta olarak", "bölgelere göre toplam satış", "halka"),
    ("BÖLGELERE GÖRE SATIŞ PASTA GRAFİĞİYLE", "BÖLGELERE GÖRE SATIŞ", "halka"),
    ("bölge bazında satış bar grafiğinde gösterir misin", "bölge bazında satış", "yatay"),
    ("şehirlere göre satış çubuk grafiği ile", "şehirlere göre satış", "yatay"),
    ("şehirlere göre satış sütun grafikle", "şehirlere göre satış", "yatay"),
    ("kategorilere göre adet dikey çubuk grafiği ile", "kategorilere göre adet", "dikey"),
    ("kategorilere göre adet dikey bar grafikte", "kategorilere göre adet", "dikey"),
    ("aylara göre satış, çizgi grafiğinde", "aylara göre satış", "cizgi"),
    ("aylara göre satış çizgi olarak çiz", "aylara göre satış", "cizgi"),
    ("alan grafiği ile aylık satış", "aylık satış", "alan"),
    ("satış tutarı histogram grafiği", "satış tutarı", "histogram"),
    ("satış tutarı histogram olarak göster", "satış tutarı", "histogram"),
    ("bölgelere göre satış tutarının dağılımı kutu grafiğiyle", "bölgelere göre satış tutarının dağılımı", "kutu"),
    ("satış adedi ile satış tutarı arasındaki ilişki serpme grafiği", "satış adedi ile satış tutarı arasındaki ilişki",
     "nokta"),
    ("adet ve tutar ilişkisi nokta grafiğinde", "adet ve tutar ilişkisi", "nokta"),
    ("adet ve tutar ilişkisi saçılım grafiği ile göster", "adet ve tutar ilişkisi", "nokta"),
    ("bölge ve çeyreğe göre satış ısı haritası", "bölge ve çeyreğe göre satış", "isi"),
    ("bölge ve çeyreğe göre satış ısı haritasıyla göster", "bölge ve çeyreğe göre satış", "isi"),
    ("bölgelere göre satış ağaç haritasında", "bölgelere göre satış", "treemap"),
    ("bölgelere göre satış treemap grafiği", "bölgelere göre satış", "treemap"),
    ("bölgelere göre satış treemap olarak", "bölgelere göre satış", "treemap"),
    ("aylara göre toplam satış tutarı yıl yıl karşılaştır", "aylara göre toplam satış tutarı", "yil"),
    ("aylara göre satış yıl yıl karşılaştırarak göster", "aylara göre satış", "yil"),
    ("Bölgelere göre satış tablo olarak göster", "Bölgelere göre satış", "tablo"),
    ("bölgelere göre satış, bir pasta grafiğiyle", "bölgelere göre satış", "halka"),
    ("bölgelere göre satışı ve pasta grafiğiyle göster", "bölgelere göre satışı", "halka"),
])
def test_ayiklama(komut, kalan, tur):
    k, istek = ayikla(komut, SATIS)
    assert istek is not None and istek.tur == tur
    assert k == kalan


def test_kelime_ve_ifade():
    _, i = ayikla("bölgelere göre toplam satış pasta grafikle göster", SATIS)
    assert (i.kelime, i.ifade) == ("pasta", "pasta grafikle")
    assert ayikla("bölgelere göre satış ağaç haritasıyla", SATIS)[1].kelime == "ağaç haritası"
    assert ayikla("bölge ve aya göre satış ısı haritasında", SATIS)[1].kelime == "ısı haritası"


# --- ayıklanmaması gerekenler ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("komut", [
    "satışların dağılımı",
    "satış tutarının dağılım grafiği",                     # dağılım: işleme göre (NLU) yorumlanır
    "Bölge sütununa göre toplam satış",
    "sütun adlarını göster",
    "kutu sayısına göre ortalama",                         # tür kelimesi tek başına
    "alan bazında ortalama fiyat",
    "pasta satışlarının toplamı",
    "bölgelere göre nokta atışı satışlar",
    "yıllara göre satış",
    "bu tabloda kaç satır var",
    "pasta grafikle göster",                               # kalan boş kalırdı
    "pasta grafiği",
    "bölgelere göre satış pasta grafiği ile çizgi grafiği",   # iki farklı tür: emin değil
])
def test_ayiklanmaz(komut):
    assert ayikla(komut, SATIS) == (komut, None)


def test_sutun_adiyla_cakisma():
    assert ayikla("odalara göre ortalama fiyat alan grafiği", ["Alan", "Fiyat", "Oda"])[1] is None
    assert ayikla("kategorilere göre pasta grafikle", ["Pasta Satışı", "Kategori"])[1] is None
    assert ayikla("kategorilere göre satış nokta grafiğiyle", ["Satış Noktası", "Kategori"])[1] is None
    assert ayikla("odalara göre ortalama fiyat alan grafiği", ["Fiyat", "Oda"])[1] is not None


# --- uygulama: uygun istek ve notlar ---------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def pl():
    return Planlayici(profille(duzenle(yukle(VERI / "satis.csv").df).df))


def kur(pl, **k):
    p = pl._bitir(AnalizPlani(**k), None)
    return p, calistir(pl.profil.df, p)


def istek(komut):
    return ayikla(komut, SATIS)[1]


def test_uygun_istek_o_turle(pl):
    u = uygula(istek("bölgelere göre toplam satış pasta grafikle göster"),
               *kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"))
    assert (u.tur, u.gorunum, u.not_) == (Tur.HALKA, "Grafik", None)
    u = uygula(istek("aylara göre toplam satış tutarı yıl yıl karşılaştır"),
               *kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY)))
    assert (u.tur, u.not_) == (Tur.YIL, None)
    u = uygula(istek("bölge ve çeyreğe göre satış çizgi grafiğinde"),
               *kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", zaman=Zaman("Tarih", Periyot.CEYREK)))
    assert (u.tur, u.not_) == (Tur.COK_CIZGI, None)


@pytest.mark.parametrize("komut, k, tur, not_", [
    ("x pasta grafikle", dict(islem=Islem.ORTALAMA, olcu="Satış Tutarı", boyut="Bölge"), Tur.YATAY,
     "Ortalamalar bir bütünün parçası olmadığı için pasta yerine çubuk grafik kullandım."),
    ("x halka grafikle", dict(islem=Islem.MEDYAN, olcu="Satış Tutarı", boyut="Bölge"), Tur.YATAY,
     "Medyanlar bir bütünün parçası olmadığı için halka yerine çubuk grafik kullandım."),
    ("x pasta grafikle", dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Şehir"), Tur.YATAY,
     "Pasta en fazla 6 dilimde okunur; {n} grup olduğu için çubuk kullandım."),
    ("x çizgi grafikle", dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"), Tur.YATAY,
     "Çizgi grafik zaman gerektirir; bu sonuçta zaman olmadığı için çubuk kullandım."),
    ("x alan grafikle", dict(islem=Islem.ORTALAMA, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY)),
     Tur.CIZGI, "Alan grafik toplanabilir değerler (toplam, sayım) ve tek seri içindir; çizgi kullandım."),
    ("x yıl yıl karşılaştır", dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.CEYREK)),
     Tur.CIZGI, "Yıl karşılaştırması aylık ve en az iki takvim yılını kapsayan tek seri gerektirir; çizgi kullandım."),
    ("x pasta grafikle", dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY)),
     Tur.CIZGI, "Pasta grafik zaman içindeki değişimi göstermez; çizgi kullandım."),
    ("x ısı haritası", dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"), Tur.YATAY,
     "Isı haritası grup ve dönemi birlikte gerektirir; bu sonuç için çubuk kullandım."),
    ("x histogram grafiği", dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"), Tur.YATAY,
     "Histogram tek tek değerlerin dağılımını gösterir; bu sonuç bir özet olduğu için çubuk kullandım."),
    ("x nokta grafiği", dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"), Tur.YATAY,
     "Nokta grafiği iki sayısal sütunun ilişkisi içindir; çubuk kullandım."),
    ("x pasta grafikle", dict(islem=Islem.ORTALAMA, olcu="Satış Tutarı"), Tur.SAYI,
     "Sonuç tek bir sayı olduğu için grafik yerine sayıyı gösterdim."),
    ("x çizgi grafikle", dict(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Şehir",
                              zaman=Zaman("Tarih", Periyot.YIL)), Tur.ISI,
     "{n} grup olduğu için çizgiler yerine ısı haritası kullandım; çizgi en fazla 6 grupta okunur."),
])
def test_uygunsuz_istek_notu(pl, komut, k, tur, not_):
    p, s = kur(pl, **k)
    u = uygula(istek(komut), p, s)
    n = s.tablo["Şehir"].nunique() if "Şehir" in s.tablo else len(s.tablo)
    assert u.tur is tur and u.gorunum == "Grafik" and u.not_ == not_.format(n=n)


def test_oran_istekleri(pl):
    p, s = kur(pl, islem=Islem.SAYIM, pay=Pay([Filtre("Bölge", "==", "Ege")]))
    assert uygula(istek("x pasta grafikle"), p, s).tur is Tur.HALKA
    assert (uygula(istek("x çubuk grafikle"), p, s).tur, uygula(istek("x çubuk grafikle"), p, s).not_) == (Tur.YUZDE,
                                                                                                          None)


def test_tablo_istegi_ve_liste(pl):
    p, s = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    u = uygula(istek("x tablo olarak"), p, s)
    assert (u.gorunum, u.not_) == ("Tablo", None)
    u = uygula(istek("x pasta grafikle"), *kur(pl, islem=Islem.LISTE))
    assert u.gorunum == "Tablo" and u.tur is None and "grafik çizilmez" in u.not_


# --- "Anladığım" cümlesi ------------------------------------------------------------------------------------------
def test_cumle_grafik_parcasi(pl):
    p, _ = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    duz = C.duz_metin(C.anladigim(p, grafik=cumle_parcasi(Tur.HALKA, "Grafik")))
    assert duz.endswith("[toplamını] aldım, [halka grafikle] gösterdim.")
    assert C.duz_metin(C.anladigim(p)).endswith("[toplamını] aldım.")          # tür yazılmadıysa ek yok
    assert cumle_parcasi(Tur.YATAY, "Tablo") == "tablo olarak"
    parca = [x for x in C.anladigim(p, grafik="halka grafikle") if x.alan == "grafik"][0]
    assert parca.p5_parcasi is None


def test_zamanda_cubuk_istegi(pl):
    p, s = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY))
    u = uygula(istek("aylara göre satış çubuk grafikle"), p, s)
    assert (u.tur, u.not_) == (Tur.DIKEY, None)
    u = uygula(istek("aylara göre satış dikey çubuk grafiği"), p, s)
    assert (u.tur, u.not_) == (Tur.DIKEY, None)
    p, s = kur(pl, islem=Islem.ORTALAMA, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY))
    u = uygula(istek("aylara göre ortalama satış çubuk grafikle"), p, s)
    assert u.tur is Tur.CIZGI and u.not_.startswith("Zaman sonucunda çubuk yerine çizgi")


def test_cumle_sonu_ve_noktalama_bolunmez(pl):
    p, _ = kur(pl, islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    birimler = C.akis_birimleri(C.anladigim(p, grafik="halka grafikle"))
    assert birimler[-1] == [("kelime", "gösterdim.")]                   # son kelime ve nokta tek birim
    assert ("kelime", "aldım,") in [b[0] for b in birimler]
    assert not any(b[0] == ("kelime", ".") or b[0] == ("kelime", ",") for b in birimler)   # noktalama tek başına yok
    p, _ = kur(pl, islem=Islem.SAYIM)
    son = C.akis_birimleri(C.anladigim(p))[-1]                           # parçayla biten cümle: [parça, "."]
    assert [t for t, _ in son] == ["alan", "kelime"] and son[1][1] == "."
