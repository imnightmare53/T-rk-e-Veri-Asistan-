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
