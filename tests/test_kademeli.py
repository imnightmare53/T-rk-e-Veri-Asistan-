"""Kademeli planlama: model seçeneği, elenme denetimleri, sunucu yokken yalnız kurallar (sunucu gerekmez)."""
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.kademeli import MODEL_ETIKETI, KademeAyarlari, KademeliPlanlayici, elenme_nedenleri
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import AnalizPlani
from nlu.yerel_model import ModelCevabi, YerelModel

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def pl():
    onbellek = {}

    def al(ad):
        if ad not in onbellek:
            onbellek[ad] = Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / ad).df).df),
                                      Ayarlar(anlam=False))
        return onbellek[ad]
    return al


class SahteModel:
    def __init__(self, plan: dict | None, hata: str = ""):
        self.plan, self.hata, self.cagri = plan, hata, 0

    def plan_uret(self, mesajlar, sema):
        self.cagri += 1
        temel = {"islem": "sayim", "olcu": None, "olcu2": None, "boyut": None, "zaman": None, "filtreler": [],
                 "siralama": None}
        p = AnalizPlani.from_dict({**temel, **self.plan}) if self.plan is not None else None
        return ModelCevabi(p, "", 1.0, self.hata)


def _model_plani(pl, veri, komut, plan, ayar=None):
    p = pl(veri)
    kural = p.planla(komut)
    temel = {"islem": "sayim", "olcu": None, "olcu2": None, "boyut": None, "zaman": None, "filtreler": [],
             "siralama": None}
    return elenme_nedenleri(p, kural, AnalizPlani.from_dict({**temel, **plan}), komut, ayar)


# --- kural planı yoksa modele gidilmez (karar 2026-12-07) --------------------
@pytest.mark.parametrize("veri,komut", [
    ("satis.csv", "merhaba"), ("satis.csv", "asdfgh"), ("satis.csv", "bana bir şiir yaz"),
    ("sentetik_okul.csv", "merhaba"), ("sentetik_okul.csv", "hava nasıl"),
])
def test_kural_plani_yoksa_model_cagrilmaz(pl, veri, komut):
    m = SahteModel({"islem": "sayim"})
    s = KademeliPlanlayici(pl(veri), m).planla(komut)
    assert m.cagri == 0 and s.plan is None and s.alternatifler == []
    assert s.adimlar["kademe"].yol == "yalniz_kural"


@pytest.mark.parametrize("komut,model_plani", [
    ("Kadın ve erkek çalışanların ortalama maaşı", {"islem": "ortalama", "olcu": "BrutMaas", "boyut": "Cinsiyet"}),
    ("Yıllara göre işe alınan personel sayısı", {"zaman": {"sutun": "IseGirisTarihi", "periyot": "yil"}}),
])
def test_kural_plani_varsa_yararli_model_secenegi_korunur(pl, komut, model_plani):
    m = SahteModel(model_plani)
    s = KademeliPlanlayici(pl("sentetik_ik.xlsx"), m).planla(komut)
    assert m.cagri == 1 and s.alternatifler[0].etiket == MODEL_ETIKETI
    beklenen = AnalizPlani.from_dict({"islem": "sayim", **model_plani})
    assert (s.alternatifler[0].plan.islem, s.alternatifler[0].plan.boyut, s.alternatifler[0].plan.zaman) == (
        beklenen.islem, beklenen.boyut, beklenen.zaman)


# --- sunucu yoksa yalnız kurallar ------------------------------------------
def test_sunucu_kapaliysa_kurallar_doner(pl):
    k = KademeliPlanlayici(pl("sentetik_hastane.csv"), YerelModel("http://127.0.0.1:9", zaman_asimi=1))
    s = k.planla("Mart ayında taburcu edilen hasta sayısı")
    kural = pl("sentetik_hastane.csv").planla("Mart ayında taburcu edilen hasta sayısı")
    assert s.plan == kural.plan and s.adimlar["kademe"].yol == "model_yok"


def test_aciklanamayan_yoksa_model_cagrilmaz(pl):
    m = SahteModel({"islem": "toplam"})
    s = KademeliPlanlayici(pl("satis.csv"), m).planla("bölgelere göre toplam satış tutarı")
    assert m.cagri == 0 and s.adimlar["kademe"].yol == "yalniz_kural"


def test_farkli_gecerli_plan_secenek_olur(pl):
    # "Kadın ve erkek çalışanların ortalama maaşı": model cinsiyete göre gruplar (kurallar filtre kurar)
    p = pl("sentetik_ik.xlsx")
    cins = next(a for a in p.roller if "cinsiyet" in a.lower())
    maas = next(a for a in p.olculer if "brut" in a.lower())
    m = SahteModel({"islem": "ortalama", "olcu": maas, "boyut": cins})
    s = KademeliPlanlayici(p, m).planla("Kadın ve erkek çalışanların ortalama maaşı")
    assert s.alternatifler[0].etiket == MODEL_ETIKETI and s.alternatifler[0].plan.boyut == cins


# --- toplanabilirlik ---------------------------------------------------------
@pytest.mark.parametrize("veri,komut", [
    ("ibb_dogalgaz_aylik.xlsx", "En az doğalgaz kullanan ilçe"),
    ("ibb_muze_ziyaretci.xlsx", "En az ziyaretçi alan müze"),
])
def test_toplanabilir_olcunun_ortalamasi_elenir(pl, veri, komut):
    kural = pl(veri).planla(komut).plan
    n = _model_plani(pl, veri, komut, {"islem": "ortalama", "olcu": kural.olcu, "boyut": kural.boyut,
                                       "siralama": {"yon": "artan", "n": 1}})
    assert "toplanabilirlik" in n


def test_komutta_ortalama_varsa_elenmez(pl):
    n = _model_plani(pl, "satis.csv", "bölgelerin ortalama sepet büyüklüğü",
                     {"islem": "ortalama", "olcu": "Satış Tutarı", "boyut": "Bölge"})
    assert "toplanabilirlik" not in n


def test_yogun_olcunun_ortalamasi_elenmez(pl):
    n = _model_plani(pl, "sentetik_hastane.csv", "kliniklere göre hasta yaşı",
                     {"islem": "ortalama", "olcu": "Yaş", "boyut": "Klinik"})
    assert "toplanabilirlik" not in n


# --- hâl eki: bulunma ekli zaman ifadesi filtredir ---------------------------
@pytest.mark.parametrize("veri,komut,tarih", [
    ("sentetik_hastane.csv", "Mart ayında taburcu edilen hasta sayısı", "Taburcu Tarihi"),
    ("satis.csv", "2023 yılında satış sayısı", "Tarih"),
])
def test_bulunma_ekli_zaman_gruplanmaz(pl, veri, komut, tarih):
    kural = pl(veri).planla(komut).plan
    plan = {"filtreler": kural.to_dict()["filtreler"], "zaman": {"sutun": tarih, "periyot": "ay"}}
    assert "hal_eki_zaman" in _model_plani(pl, veri, komut, plan)
    assert "hal_eki_zaman" not in _model_plani(pl, veri, komut, plan, KademeAyarlari(hal_eki=False))


def test_aylik_varsa_gruplama_elenmez(pl):
    n = _model_plani(pl, "satis.csv", "2023 yılında aylık satış sayısı",
                     {"filtreler": [{"sutun": "Tarih", "op": "yil==", "deger": 2023}],
                      "zaman": {"sutun": "Tarih", "periyot": "ay"}})
    assert "hal_eki_zaman" not in n


# --- hâl eki: "-den sonra" eşiktir ------------------------------------------
@pytest.mark.parametrize("veri,komut,tarih,yil", [
    ("sentetik_ik.xlsx", "2020'den sonra işe girenlerin sayısı", "IseGirisTarihi", 2020),
    ("satis.csv", "2023'ten sonra yapılan satış sayısı", "Tarih", 2023),
])
def test_esik_esitlige_donusmez(pl, veri, komut, tarih, yil):
    n = _model_plani(pl, veri, komut, {"filtreler": [{"sutun": tarih, "op": "yil==", "deger": yil}]})
    assert "hal_eki_esik" in n
    n = _model_plani(pl, veri, komut, {"filtreler": [{"sutun": tarih, "op": ">=", "deger": f"{yil + 1}-01-01"}]})
    assert "hal_eki_esik" not in n
