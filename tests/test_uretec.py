"""Eğitim üreteci: alan kuralı, Türkçe ek, pay dağıtımı, bozuk yazım ve süzgeç."""
import random

from eval.egitim.uretec import (DOGRULAMA_TABLOLARI, TABLOLAR, TURLER, YASAK_VERI, Ornek, bozuk_yaz, bulunma,
                                destekler, paylastir, suz)

TAZE_DOGRULAMA = ("sarj", "kultur", "hava", "hal_fiyat", "ayakkabi", "muze", "arac_kiralama", "kiralama")


def test_alan_kurali():
    for t in TABLOLAR:
        ad = t.veri.lower()
        assert not any(y in ad for y in YASAK_VERI + TAZE_DOGRULAMA), ad


def test_bulunma_eki():
    assert bulunma("Ankara") == "Ankara'da"
    assert bulunma("İzmir") == "İzmir'de"
    assert bulunma("Kadıköy") == "Kadıköy'de"
    assert bulunma("Beşiktaş") == "Beşiktaş'ta"


def test_paylastir_tablo_hedefini_tutar_ve_desteklemeyene_vermez():
    tablolar = [t for t in TABLOLAR if t.veri not in DOGRULAMA_TABLOLARI]
    hedef = {t.veri: 100 for t in tablolar}
    d = paylastir(tablolar, hedef, 100 * len(tablolar), 100 * len(tablolar) + 300)
    for t in tablolar:
        assert sum(d[t.veri].values()) == 100
        for tur, n in d[t.veri].items():
            assert n == 0 or destekler(t, tur), (t.veri, tur)
    assert set(TURLER) >= {x for v in d.values() for x in v}


def test_bozuk_yaz_tekrarlanabilir():
    a = bozuk_yaz("Şehirlere göre ortalama gecelik fiyat", random.Random(5))
    b = bozuk_yaz("Şehirlere göre ortalama gecelik fiyat", random.Random(5))
    assert a == b


def test_suzgec_bos_filtreyi_atar():
    from eval.run_experiments import Calistirici
    from nlu.planner import Ayarlar
    c = Calistirici(Ayarlar())
    plan = {"islem": "sayim", "olcu": None, "olcu2": None, "boyut": None, "zaman": None, "siralama": None,
            "filtreler": [{"sutun": "Şehir", "op": "==", "deger": "Olmayan Şehir"}]}
    _, neden = suz(c, Ornek("satis.csv", "x", plan, "sayim"))
    assert neden == "filtre_sonrasi_bos"
    plan["filtreler"] = []
    p, neden = suz(c, Ornek("satis.csv", "x", plan, "sayim"))
    assert neden == "" and p is not None
