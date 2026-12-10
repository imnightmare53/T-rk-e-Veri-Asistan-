"""Ölçüm ölçütü (karar 2026-12-10): ilişki simetrik + sonuç eşdeğerliği; tam_plan_ayni (sistemin kullandığı) değişmez."""
import pandas as pd

from eval.metrics import Degerlendirici, Ornek, iliski_simetrik_ayni, tam_plan_ayni
from nlu.schema import AnalizPlani

DF = pd.DataFrame({"id": [1, 2, 3, 4], "grup": ["a", "a", "b", "b"], "x": [1.0, 2.0, 3.0, 4.0],
                   "y": [2.0, 4.0, 5.0, 9.0]})


def P(**d):
    return AnalizPlani.from_dict(d)


def ornek(plan):
    return Ornek("t.csv", "komut", plan)


def test_iliski_sirasi_onemsiz_ama_tam_plan_ayni_degismez():
    a, b = P(islem="iliski", olcu="x", olcu2="y"), P(islem="iliski", olcu="y", olcu2="x")
    assert iliski_simetrik_ayni(a, b)
    assert not tam_plan_ayni(a, b)
    assert Degerlendirici().dogru(ornek(a), b)
    assert not Degerlendirici.kati(ornek(a), b)
    assert not iliski_simetrik_ayni(a, P(islem="iliski", olcu="x", olcu2="id"))


def test_ayni_sonuc_tablosu_dogru_sayilir():
    beklenen = P(islem="sayim", boyut="grup")
    bulunan = P(islem="sayim", boyut="grup", filtreler=[{"sutun": "grup", "op": "in", "deger": ["a", "b"]}])
    d = Degerlendirici(lambda v: DF)
    assert d.dogru(ornek(beklenen), bulunan)
    assert not Degerlendirici().dogru(ornek(beklenen), bulunan)       # tablo yoksa yalnız kural 1
    assert not d.dogru(ornek(beklenen), P(islem="sayim", boyut="id"))


def test_bos_beklenen_tablo_esdegerlik_sayilmaz():
    beklenen = P(islem="liste", filtreler=[{"sutun": "x", "op": ">", "deger": 100}])
    bulunan = P(islem="liste", filtreler=[{"sutun": "x", "op": ">", "deger": 200}])
    assert not Degerlendirici(lambda v: DF).dogru(ornek(beklenen), bulunan)


def test_calismayan_plan_yanlis():
    beklenen = P(islem="toplam", olcu="x", boyut="grup")
    assert not Degerlendirici(lambda v: DF).dogru(ornek(beklenen), P(islem="toplam", olcu="yok", boyut="grup"))
    assert not Degerlendirici(lambda v: DF).dogru(ornek(beklenen), None)
