"""Tanınıp plana yerleşmeyen parçalar (karar 2026-12-09): hiçbir kelime sessizce yok sayılmaz."""
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.kademeli import KURAL_ETIKETI, KademeliPlanlayici, modele_gider
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import AnalizPlani
from nlu.yerel_model import ModelCevabi

KOK = Path(__file__).resolve().parent.parent


def _pl(ad: str) -> Planlayici:
    return Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / ad).df).df), Ayarlar(anlam=False))


@pytest.fixture(scope="module")
def satis():
    return _pl("satis.csv")


def _ifadeler(s) -> list[str]:
    return [y.ifade for y in s.adimlar["yerlesmeyen"]]


@pytest.mark.parametrize("komut,ifade", [
    ("pazartesi günleri toplam satış", "pazartesi günleri"),        # K2: gün adı, plan tarih kullanmıyor
    ("satış adedi ve satış tutarı ortalaması", "satış adedi"),      # K1: ikinci ölçü düştü
    ("Giyim satışlarının toplam içindeki payı", "payı"),            # K4: pay kurulmadı
    ("saat 9 ile 12 arası satış adedi", "saat"),                    # K2: saat
])
def test_yerlesmeyen_parca_modele_gider_ve_uyarilir(satis, komut, ifade):
    s = satis.planla(komut)
    assert ifade in _ifadeler(s)
    assert ifade in s.aciklanamayan and modele_gider(s)
    assert any(u.startswith("Uygulayamadım") and f"'{ifade}'" in u for u in s.plan.uyarilar)


@pytest.mark.parametrize("komut", [
    "Her bölgede kaç satış var",              # sayılan şey satırın kendisi
    "Şehirlere göre satış sayısı",
    "Toplam kaç satış var",                   # "toplam kaç" sayımdır
    "Bölgelere göre toplam satış tutarı",
    "yaz aylarında toplam satış tutarı",      # zaman ifadesi filtreye yerleşti
    "Ege bölgesinde aylara göre ortalama satış adedi",
])
def test_yerlesen_komutta_uyari_yok(satis, komut):
    s = satis.planla(komut)
    assert s.adimlar["yerlesmeyen"] == []
    assert not any("uygulayamadım" in u for u in s.plan.uyarilar)


def test_sutun_adindaki_oran_kelimesi_pay_sayilmaz():
    df = pd.DataFrame({"Ürün": ["a", "b", "c", "a"], "İndirim Oranı": [0.1, 0.2, 0.15, 0.3]})
    pl = Planlayici(profille(df), Ayarlar(anlam=False))
    s = pl.planla("ürünlere göre ortalama indirim oranı")
    assert s.adimlar["yerlesmeyen"] == [] and s.plan.pay is None


def test_bilinmeyen_kelime_de_sessiz_atlanmaz(satis):
    s = satis.planla("fiyat ve adet ortalaması")
    assert "Tanımadığım kelime: 'fiyat'. Sonuç bu kelime dikkate alınmadan hesaplandı." in s.plan.uyarilar


class _Model:
    def __init__(self, plan: dict):
        self.plan, self.cagri = plan, 0

    def plan_uret(self, mesajlar, sema):
        self.cagri += 1
        temel = {"islem": "sayim", "olcu": None, "olcu2": None, "boyut": None, "zaman": None, "filtreler": [],
                 "siralama": None}
        return ModelCevabi(AnalizPlani.from_dict({**temel, **self.plan}), "", 1.0, "")


def test_model_yerlestirirse_modelin_plani_ilk():
    pl = _pl("satis.csv")
    m = _Model({"islem": "ortalama", "olcu": "Satış Tutarı", "ek_olculer": ["Satış Adedi"]})
    s = KademeliPlanlayici(pl, m).planla("satış adedi ve satış tutarı ortalaması")
    assert m.cagri == 1 and s.adimlar["kademe"].yol == "model_ilk"
    assert s.plan.ek_olculer == ["Satış Adedi"]
    assert s.alternatifler[0].etiket == KURAL_ETIKETI


def test_model_de_yerlestiremezse_kismi_cevap_uyariyla():
    pl = _pl("satis.csv")
    m = _Model({"islem": "toplam", "olcu": "Satış Tutarı", "boyut": "Bölge"})     # pazartesi yine yok
    s = KademeliPlanlayici(pl, m).planla("pazartesi günleri toplam satış")
    assert s.adimlar["kademe"].yol != "model_ilk"
    assert s.plan.boyut is None and any(u.startswith("Uygulayamadım") for u in s.plan.uyarilar)


# --- eşik ayrımı (karar 2026-12-09): eşiğe yalnız bilinmeyen kelimeler sayılır ----------------------------------
KOMUT_47 = "GPA i 3 üzeri olan kullanıcıların ortalama sosyal medya kullanım süresini hesapla."   # 3 bilinmeyen +
                                                                                               # 1 yerleşmeyen


@pytest.fixture(scope="module")
def sosyal():
    from eval.run_experiments import Calistirici          # ölçümdeki gibi: sütun anlamlandırma önbelleğiyle (Ö1)
    return Calistirici(Ayarlar(anlam=False)).planlayici("tur1/Social_media_impact_on_life.csv")


def test_yerlesmeyen_parca_esige_sayilmaz_modeli_tetikler(sosyal):
    ham = sosyal.planla(KOMUT_47, son_karar=False)
    assert len(ham.adimlar["bilinmeyen"]) == 3 and ham.plan is not None and modele_gider(ham)


def test_model_de_yapamazsa_esik_asilinca_kismen_anlasildi(sosyal):
    m = _Model({"islem": "ortalama", "olcu": "Academic_Performance_GPA"})   # kullanım süresi yine yok
    s = KademeliPlanlayici(sosyal, m).planla(KOMUT_47)
    assert m.cagri == 1 and s.plan is None and s.anlasilmadi and s.kismi_plan is not None
    assert "kullanım süresini" in s.anlasilmayan_kisim
    assert sosyal.planla(KOMUT_47).plan is None                         # yalnız kurallar: aynı son karar


def test_model_yerlestirirse_esik_asilmaz(sosyal):
    olcu = next(a for a in sosyal.profil.sutunlar if "Usage" in a)
    m = _Model({"islem": "ortalama", "olcu": olcu, "filtreler": [{"sutun": "Academic_Performance_GPA", "op": ">", "deger": 3}]})
    s = KademeliPlanlayici(sosyal, m).planla(KOMUT_47)
    assert s.adimlar["kademe"].yol == "model_ilk" and s.plan is not None and s.plan.olcu == olcu


# --- bilinmeyen kelime uyarısı (karar 2026-12-09, seçenek b) ------------------------------------------------------
def test_model_ayni_plani_bulursa_bilinmeyen_uyarisi_kalkar():
    pl = _pl("satis.csv")
    kural = pl.planla("şehirlere göre toplam sepet tutarı")
    assert any(u.startswith("Tanımadığım kelime") for u in kural.plan.uyarilar)
    m = _Model(kural.plan.to_dict())                                          # model aynı planı buluyor
    s = KademeliPlanlayici(pl, m).planla("şehirlere göre toplam sepet tutarı")
    assert m.cagri == 1 and s.adimlar["kademe"].yol == "model_ayni"
    assert not any(u.startswith("Tanımadığım kelime") for u in s.plan.uyarilar)
    assert s.notlar == ["Tanımadığım kelime: 'sepet'. Sonuç bu kelime dikkate alınmadan hesaplandı."]   # bilgi kalır


def test_model_farkli_plan_bulursa_bilinmeyen_uyarisi_kalir():
    pl = _pl("satis.csv")
    m = _Model({"islem": "ortalama", "olcu": "Satış Adedi", "boyut": "Bölge"})
    s = KademeliPlanlayici(pl, m).planla("şehirlere göre toplam sepet tutarı")
    assert s.adimlar["kademe"].yol != "model_ayni"
    assert any(u.startswith("Tanımadığım kelime") for u in s.plan.uyarilar)
    assert all(any(u.startswith("Tanımadığım kelime") for u in a.plan.uyarilar) for a in s.alternatifler[:1])
