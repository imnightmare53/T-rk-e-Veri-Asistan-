"""Grup 3: iki sütunda aynı tür değer; yönü hâl eki belirler (karar 2026-12-07, karar 2b).

Yama testi: kural veri kümesi ya da sütun adı anmadan yazıldı; kargo tablosu ve İngilizce adlı bir uçuş
tablosunda (kalkış / varış) sınanır.
"""
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Ayarlar, Planlayici

KOK = Path(__file__).resolve().parent.parent
SEHIRLER = ["İstanbul", "Ankara", "İzmir", "Trabzon", "Antalya"]


@pytest.fixture(scope="module")
def kargo():
    return Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / "gorulmemis_kargo.csv").df).df),
                      Ayarlar(anlam=False))


@pytest.fixture(scope="module")
def ucus():
    n = 40
    df = pd.DataFrame({"origin": [SEHIRLER[i % 5] for i in range(n)],
                       "destination": [SEHIRLER[(i * 3 + 1) % 5] for i in range(n)],
                       "airline": ["THY", "Pegasus"] * (n // 2), "price": range(100, 100 + n)})
    return Planlayici(profille(df), Ayarlar(anlam=False))


def _f(pl, komut):
    return sorted((f.sutun, f.op, f.deger) for f in pl.planla(komut).plan.filtreler)


def test_yon_cifti_profilden(kargo, ucus):
    assert kargo.yon_sutunlari == {"cikis_sehri": ("kaynak", "varis_sehri"), "varis_sehri": ("hedef", "cikis_sehri")}
    assert ucus.yon_sutunlari["origin"] == ("kaynak", "destination")


@pytest.mark.parametrize("fixture,komut,kaynak,hedef", [
    ("kargo", "İstanbul'dan Trabzon'a giden kargolar", "cikis_sehri", "varis_sehri"),
    ("ucus", "İstanbul'dan Trabzon'a uçuşların ortalama fiyatı", "origin", "destination"),
])
def test_cikma_kaynak_yonelme_hedef(request, fixture, komut, kaynak, hedef):
    f = _f(request.getfixturevalue(fixture), komut)
    assert (kaynak, "==", "İstanbul") in f and (hedef, "==", "Trabzon") in f


@pytest.mark.parametrize("fixture,komut,sutun", [
    ("kargo", "Ankara'ya gönderilen kargoların ortalama ücreti", "varis_sehri"),
    ("ucus", "Ankara'ya uçuşların ortalama fiyatı", "destination"),
    ("kargo", "İzmir'den çıkan kargo sayısı", "cikis_sehri"),
    ("ucus", "İzmir'den kalkan uçuş sayısı", "origin"),
])
def test_tek_yon(request, fixture, komut, sutun):
    f = _f(request.getfixturevalue(fixture), komut)
    assert [x[0] for x in f if x[2] in SEHIRLER] == [sutun]


@pytest.mark.parametrize("fixture,komut,kaynak,hedef", [
    ("kargo", "istanbul-trabzon arası en az ücret alan firma", "cikis_sehri", "varis_sehri"),
    ("ucus", "İstanbul-Antalya arası ortalama fiyat", "origin", "destination"),
])
def test_arasi_ilk_yon_ve_ters_secenek(request, fixture, komut, kaynak, hedef):
    pl = request.getfixturevalue(fixture)
    s = pl.planla(komut)
    f = {(x.sutun, x.deger) for x in s.plan.filtreler}
    assert (kaynak, "İstanbul") in f
    ters = [a for a in s.alternatifler if a.etiket.startswith("ters yön")]
    assert len(ters) == 1 and (hedef, "İstanbul") in {(x.sutun, x.deger) for x in ters[0].plan.filtreler}


def test_ekli_acik_yonde_ters_secenek_yok(kargo):
    s = kargo.planla("İstanbul'dan Trabzon'a giden kargoların ortalama ücreti")
    assert not any(a.etiket.startswith("ters yön") for a in s.alternatifler)


@pytest.mark.parametrize("fixture,komut", [
    ("kargo", "İstanbul ile Trabzon arasında her iki yönde giden kargolar"),
    ("ucus", "İstanbul Antalya gidiş dönüş uçuşların ortalama fiyatı"),
])
def test_her_iki_yon_kismen_anlasildi(request, fixture, komut):
    s = request.getfixturevalue(fixture).planla(komut)
    assert s.plan is None and s.anlasilmayan_kisim


def test_yon_cifti_yoksa_dokunulmaz():
    """Değerleri örtüşen ama adı yön söylemeyen iki sütun (ev / iş şehri) yön çifti değildir."""
    df = pd.DataFrame({"ev_sehri": SEHIRLER * 4, "is_sehri": SEHIRLER[::-1] * 4, "maas": range(20)})
    pl = Planlayici(profille(df), Ayarlar(anlam=False))
    assert pl.yon_sutunlari == {}
    assert pl.planla("İstanbul'dan gelenlerin ortalama maaşı").plan is not None
