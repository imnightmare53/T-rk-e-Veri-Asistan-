"""Ret, açma ve uyarı kartlarının içeriği (ui/kartlar.py)."""
from __future__ import annotations

from pathlib import Path

import pytest

from data.executor import calistir
from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Planlayici
from nlu.schema import AnalizPlani, Filtre, Islem, Periyot, Siralama, Zaman
from nlu.secim import RET, RP, Aday, Karar
from ui import kartlar as K

VERI = Path(__file__).resolve().parents[1] / "eval" / "datasets"


@pytest.fixture(scope="module")
def pl():
    return Planlayici(profille(duzenle(yukle(VERI / "satis.csv").df).df))


def P(**k) -> AnalizPlani:
    return AnalizPlani(**k)


# --- ret ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("neden, baslik", [
    ("tahmin", "Bu bir tahmin isteği"), ("tabloda_yok", "İstenen bilgi bu tabloda yok"),
    ("veri_degistirme", "Veriyi değiştiremem"), ("anlamsiz", "Komuttan bir analiz isteği çıkaramadım"),
    ("", "Bu komutu bu tabloyla yapamıyorum"), ("bilinmeyen", "Bu komutu bu tabloyla yapamıyorum")])
def test_ret_nedenleri_turkce(pl, neden, baslik):
    r = K.ret_icerigi(Karar("ret", ret_nedeni=neden), pl)
    assert r.baslik == baslik and r.neden and len(r.ornekler) == 2


def test_ret_tahminde_zaman_ornegi_once(pl):
    assert " göre " in K.ret_icerigi(Karar("ret", ret_nedeni="tahmin"), pl).ornekler[0]


def test_ret_tabloda_yok_sutunlari_listeler(pl):
    r = K.ret_icerigi(Karar("ret", ret_nedeni="tabloda_yok"), pl)
    assert r.sutunlar == list(pl.profil.df.columns)
    assert K.ret_icerigi(Karar("ret", ret_nedeni="tahmin"), pl).sutunlar == []


def test_ret_kullanici_secti(pl):
    r = K.ret_icerigi(Karar("ret", sorulan=[RP], cevaplar={RP: RET}), pl)
    assert r.neden == "Sorduğumda bu komutu yapmamamı seçtiniz."


def test_ret_ornekleri_kurallarla_anlasilir(pl):
    for o in K.ret_icerigi(Karar("ret"), pl).ornekler:
        assert pl.planla(o).plan is not None


# --- plandan komut ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("plan", [
    P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"),
    P(islem=Islem.ORTALAMA, olcu="Satış Adedi"),
    P(islem=Islem.MEDYAN, olcu="Satış Tutarı", boyut="Şehir"),
    P(islem=Islem.SAYIM, boyut="Bölge"),
    P(islem=Islem.SAYIM),
    P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", zaman=Zaman("Tarih", Periyot.AY)),
    P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", filtreler=[Filtre("Ürün Kategorisi", "==", "Gıda")]),
    P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", siralama=Siralama("azalan", 3)),
    P(islem=Islem.ILISKI, olcu="Satış Tutarı", olcu2="Satış Adedi"),
])
def test_plandan_komut_ayni_plana_doner(pl, plan):
    metin = K.plandan_komut(plan, pl)
    assert metin is not None
    assert K._ayni(pl.planla(metin).plan, plan)


def test_plandan_komut_donmeyen_kalipta_none(pl):
    # "Bölge bazında en büyük Satış Tutarı" kurallarca sıralama + ilk 1 okunur: önerilmez
    assert K.plandan_komut(P(islem=Islem.MAKS, olcu="Satış Tutarı", boyut="Bölge"), pl) is None


# --- açma --------------------------------------------------------------------------------------------------------
def _acma(pl):
    planlar = {"kural": P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"),
               "L250": P(islem=Islem.ORTALAMA, olcu="Satış Adedi", boyut="Şehir"),
               "Y": P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Şehir")}
    ad = {m: Aday(m, pl._bitir(p, None)) for m, p in planlar.items()}
    return Karar("acma", sorulan=["işlem", "ölçü", "grup"], adaylar=ad)


def test_acma_parcalari_ve_ornek(pl):
    a = K.acma_icerigi(_acma(pl), pl)
    assert [x[0] for x in a.parcalar] == ["hesap", "sütun", "gruplama"]
    assert dict(a.parcalar)["hesap"] == ["toplam", "ortalama"]
    assert a.ornek == "Şehir bazında toplam Satış Tutarı"          # her parçada çoğunluk
    assert pl.planla(a.ornek).plan.boyut == "Şehir"


def test_acma_ornegi_yoksa_panel_ornegi(pl):
    ad = {"kural": Aday("kural", None), "L250": Aday("L250", None, bozuk=True)}
    a = K.acma_icerigi(Karar("cevapsiz", adaylar=ad), pl)
    assert a.ornek == "Bölge bazında toplam Satış Adedi"


# --- sonuç kontrolü uyarısı ---------------------------------------------------------------------------------
def _uyari(pl, plan):
    plan = pl._bitir(plan, None)
    return K.supheli_uyari(plan, pl, calistir(pl.profil.df, plan).tablo)


def test_bos_sonuc_yazim_hatasinda_yakin_deger(pl):
    u = _uyari(pl, P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge",
                     filtreler=[Filtre("Ürün Kategorisi", "==", "gida")]))
    assert u.baslik == "Uyarı: sonuç boş"
    assert "“Ürün Kategorisi: gida” koşuluna uyan satır yok" in u.neden
    assert u.oneri_etiketi == "“Gıda” ile dene"
    assert not calistir(pl.profil.df, u.oneri_plani).tablo.empty


def test_bos_sonuc_benzer_deger_yoksa_filtreyi_kaldir(pl):
    u = _uyari(pl, P(islem=Islem.TOPLAM, olcu="Satış Tutarı", filtreler=[Filtre("Satış Tutarı", ">", 10**9)]))
    assert u.baslik == "Uyarı: sonuç boş" and u.oneri_etiketi == "Bu filtreyi kaldır"
    assert u.oneri_plani.filtreler == []


def test_etkisiz_filtre(pl):
    u = _uyari(pl, P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge",
                     filtreler=[Filtre("Bölge", "!=", "Karadenz")]))
    assert u.baslik == "Uyarı: filtre etkisiz" and "300 satırın hepsi" in u.neden
    assert u.oneri_etiketi == "Bu filtreyi kaldır"                    # başka değer önerilmez
    assert u.oneri_plani.filtreler == [] and "Karadeniz" not in u.neden


def test_uyari_asil_plani_degistirmez(pl):
    plan = pl._bitir(P(islem=Islem.TOPLAM, olcu="Satış Tutarı", filtreler=[Filtre("Bölge", "==", "ege")]), None)
    once = plan.to_json()
    K.supheli_uyari(plan, pl, calistir(pl.profil.df, plan).tablo)
    assert plan.to_json() == once
