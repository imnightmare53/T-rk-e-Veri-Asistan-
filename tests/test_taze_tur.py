

def test_uc_sinif_on_kaydi():
    """Ön kayıt (karar 2026-12-09): doğru / uyarılı / sessiz yanlış; birincil ölçüt değişmez."""
    from eval.metrics import Ornek
    from eval.taze_tur import Sonuc, sinif
    from nlu.schema import AnalizPlani
    p = lambda islem: AnalizPlani.from_dict({"islem": islem, "olcu": None, "olcu2": None, "boyut": None, "zaman": None,
                                             "filtreler": [], "siralama": None})
    o = Ornek.from_dict({"veri": "v.csv", "komut": "k", "beklenen_plan": p("sayim").to_dict()})
    an = Ornek.from_dict({"veri": "v.csv", "komut": "k", "anlamamali": True})
    assert sinif(o, Sonuc(p("sayim"))) == "dogru"
    assert sinif(o, Sonuc(p("sayim"), uyarili=True)) == "dogru"         # birincil ölçütle aynı
    assert sinif(o, Sonuc(p("liste"), uyarili=True)) == "uyarili"       # kısmi cevap: yanlış ama işaretli
    assert sinif(o, Sonuc(None)) == "uyarili"                           # "anlayamadım" / "kısmen anlaşıldı"
    assert sinif(o, Sonuc(p("liste"), soru=True)) == "uyarili"
    assert sinif(o, Sonuc(p("liste"))) == "sessiz_yanlis"
    assert sinif(an, Sonuc(None)) == "dogru"
    assert sinif(an, Sonuc(p("liste"), uyarili=True)) == "uyarili"
    assert sinif(an, Sonuc(p("liste"))) == "sessiz_yanlis"


def test_suzgecli_ve_suzgecsiz_sinif():
    from eval.metrics import Ornek
    from eval.taze_tur import Sonuc, sinif
    from nlu.schema import AnalizPlani
    p = lambda islem: AnalizPlani.from_dict({"islem": islem, "olcu": None, "olcu2": None, "boyut": None, "zaman": None,
                                             "filtreler": [], "siralama": None})
    o = Ornek.from_dict({"veri": "v.csv", "komut": "k", "beklenen_plan": p("sayim").to_dict()})
    s = Sonuc(p("liste"), notlu=True)                  # model de aynı yanlış planı buldu: not
    assert sinif(o, s) == "sessiz_yanlis" and sinif(o, s, suzgecsiz=True) == "uyarili"
