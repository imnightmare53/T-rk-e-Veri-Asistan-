"""Yerel model bağlantısı: veriden şema, girdi biçimleri (sunucu gerekmez)."""
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import AnalizPlani
from nlu.yerel_model import YerelModel, cozumleme_metni, ham_girdi, plan_semasi, zengin_girdi

KOK = Path(__file__).resolve().parent.parent


def _pl(ad):
    return Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / ad).df).df), Ayarlar(anlam=False))


@pytest.fixture(scope="module")
def kargo():
    return _pl("gorulmemis_kargo.csv")


def test_sema_olcu_boyut_ve_degerleri_veriden(kargo):
    s = plan_semasi(kargo)["properties"]
    olculer = s["olcu"]["anyOf"][0]["enum"]
    assert "ucret_tl" in olculer and "firma" not in olculer
    assert "firma" in s["boyut"]["anyOf"][0]["enum"] and "ucret_tl" not in s["boyut"]["anyOf"][0]["enum"]
    durum = next(f for f in s["filtreler"]["items"]["anyOf"] if f["properties"]["sutun"]["const"] == "durum")
    assert set(durum["properties"]["deger"]["anyOf"][0]["enum"]) == {"Kayıp", "Teslim Edildi", "Yolda", "İade"}


def test_cok_degerli_sutunun_degerleri_semaya_girmez(kargo):
    s = plan_semasi(kargo)["properties"]["filtreler"]["items"]["anyOf"]
    no = next(f for f in s if f["properties"]["sutun"]["const"] == "gonderi_no")
    assert "enum" not in no["properties"]["deger"]["anyOf"][0]


def test_sema_ornekleri_kendi_semasina_uyar():
    """Az örnekli istemdeki planlar AnalizPlani olarak kurulabilir (şema alanlarıyla aynı)."""
    from nlu.yerel_model import ORNEKLER
    for _, plan in ORNEKLER:
        AnalizPlani.from_dict(plan)


def test_zengin_girdi_ek_ve_secenek_tasir(kargo):
    metin = cozumleme_metni(kargo, "İstanbul'dan Trabzon'a giden kargolar")
    assert "cikma(-dan)" in metin and "yonelme(-a)" in metin
    assert "varis_sehri" in metin                      # iki sütunda geçen değer: başka olasılık gösterilir
    assert "bağlayamadığı kelimeler: giden" in metin


def test_ham_girdide_cozumleme_yok(kargo):
    ham = ham_girdi(kargo, "en ucuz firma", "kargo")[-1]["content"]
    zengin = zengin_girdi(kargo, "en ucuz firma", "kargo")[-1]["content"]
    assert "Kuralların çözümlemesi" not in ham and "Kuralların çözümlemesi" in zengin
    assert zengin.startswith(ham)


def test_sunucu_yoksa_hata_doner_cokmez(kargo):
    m = YerelModel("http://127.0.0.1:9", zaman_asimi=1)
    assert not m.hazir_mi()
    c = m.plan_uret(ham_girdi(kargo, "en ucuz firma"), plan_semasi(kargo))
    assert c.plan is None and c.hata.startswith("sunucu")


# --- biçim düzeltici: anlamı değiştirmeyen kesin kurallar ------------------
def _plan(**d):
    temel = {"islem": "toplam", "olcu": None, "olcu2": None, "boyut": None, "zaman": None, "filtreler": [],
             "siralama": None}
    return AnalizPlani.from_dict({**temel, **d})


def test_bicim_ayni_sutuna_iki_esitlik_in_olur():
    from nlu.yerel_model import bicim_duzelt
    p = bicim_duzelt(_plan(filtreler=[{"sutun": "Şehir", "op": "==", "deger": "İstanbul"},
                                      {"sutun": "Şehir", "op": "==", "deger": "Ankara"}]))
    assert [(f.sutun, f.op, f.deger) for f in p.filtreler] == [("Şehir", "in", ["İstanbul", "Ankara"])]


def test_bicim_tek_yil_ardisik_aylar_arasi():
    from nlu.yerel_model import bicim_duzelt
    p = bicim_duzelt(_plan(filtreler=[{"sutun": "Tarih", "op": "ay==", "deger": m} for m in (1, 2, 3)]
                           + [{"sutun": "Tarih", "op": "yil==", "deger": 2024}]), tarih_sutunlari=["Tarih"])
    assert [(f.op, f.deger) for f in p.filtreler] == [("arasi", ["2024-01-01", "2024-03-31"])]


def test_bicim_iliski_ekseni_anilma_sirasi():
    from nlu.yerel_model import bicim_duzelt
    p = bicim_duzelt(_plan(islem="iliski", olcu="vize", olcu2="final"), sira={"vize": 0, "final": 2})
    assert (p.olcu2, p.olcu) == ("vize", "final")


def test_bicim_siralamasiz_listede_olcu_yok():
    from nlu.yerel_model import bicim_duzelt
    assert bicim_duzelt(_plan(islem="liste", olcu="fiyat")).olcu is None
    assert bicim_duzelt(_plan(islem="liste", olcu="fiyat", siralama={"yon": "azalan", "n": 3})).olcu == "fiyat"


def test_bicim_farkli_sutunlar_dokunulmaz():
    from nlu.yerel_model import bicim_duzelt
    f = [{"sutun": "Bölge", "op": "==", "deger": "Ege"}, {"sutun": "Şehir", "op": "!=", "deger": "İzmir"}]
    assert len(bicim_duzelt(_plan(filtreler=f)).filtreler) == 2
