import pytest

from nlu.schema import AnalizPlani, Filtre, Grafik, Islem, Siralama


def test_json_gidis_donus():
    d = {
        "islem": "toplam",
        "olcu": "Satış Tutarı",
        "olcu2": None,
        "boyut": "Bölge",
        "zaman": {"sutun": "Tarih", "periyot": "ay"},
        "filtreler": [{"sutun": "Tarih", "op": "yil==", "deger": 2024}],
        "siralama": {"yon": "azalan", "n": 5},
        "grafik": "sutun",
        "guven": 0.9,
        "uyarilar": [],
    }
    plan = AnalizPlani.from_dict(d)
    assert plan.islem is Islem.TOPLAM
    assert plan.grafik is Grafik.SUTUN
    assert AnalizPlani.from_json(plan.to_json()).to_dict() == d


def test_turkce_karakterler_korunur():
    plan = AnalizPlani(islem=Islem.SAYIM, boyut="Şehir")
    assert "Şehir" in plan.to_json()


def test_gecersiz_degerler_reddedilir():
    with pytest.raises(ValueError):
        Filtre("Tarih", "benzer", 1)
    with pytest.raises(ValueError):
        Siralama(yon="yukari")
    with pytest.raises(ValueError):
        AnalizPlani.from_dict({"islem": "carp"})


def test_iliski_iki_olcu_ile_olusturulur():
    plan = AnalizPlani.from_dict(
        {"islem": "iliski", "olcu": "Satış Tutarı", "olcu2": "Satış Adedi", "grafik": "dagilim"}
    )
    assert plan.islem is Islem.ILISKI
    assert (plan.olcu2, plan.olcu) == ("Satış Adedi", "Satış Tutarı")  # (X, Y)
    assert AnalizPlani.from_json(plan.to_json()) == plan


@pytest.mark.parametrize("eksik", [
    {"olcu": "Satış Tutarı"},
    {"olcu2": "Satış Adedi"},
    {},
])
def test_iliski_tek_olcu_ile_reddedilir(eksik):
    with pytest.raises(ValueError, match="olcu2"):
        AnalizPlani(islem=Islem.ILISKI, **eksik)


def test_ay_disi_deger_reddedilir():
    """LoRA modeli ay_in'e yıl yazdı ([2021, ...]); açıklama çökmüştü (2026-12-10)."""
    Filtre("Tarih", "ay==", 3)
    Filtre("Tarih", "ay_in", [1, "2", 12])
    for deger in ([2021, 2022], 0, 13, None, "mart", 2.5):
        with pytest.raises(ValueError, match="ay"):
            Filtre("Tarih", "ay_in" if isinstance(deger, list) else "ay==", deger)
