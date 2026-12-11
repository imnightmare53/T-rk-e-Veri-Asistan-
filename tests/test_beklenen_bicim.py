"""Beklenen cevap biçimi ve 2026-12-11 ön kaydının puanlama kuralları (eval/BEKLENEN_BICIM.md).
Yalnız uydurma tablolarla; taze dosyalar kullanılmaz."""
import json

import pandas as pd
import pytest

from eval.metrics import Degerlendirici, Ornek, beklenenleri_ac

DF = pd.DataFrame({
    "Tarih": pd.to_datetime(["2024-01-05", "2024-01-20", "2024-02-03", "2024-03-15", "2024-03-20", "2024-04-01"]),
    "Şube": ["A", "A", "B", "B", "C", "C"],
    "Ürün": ["çay", "kahve", "çay", "pasta", "kahve", "su"],
    "Adet": [5, 9, 5, 2, 9, 1],
    "Tutar": [50.0, 90.0, 50.0, 40.0, 95.0, 10.0],
    "İndirimli Tutar": [45.0, 80.0, 45.0, 35.0, 85.0, 9.0],
    "Ödeme Tipi": ["Kart", "Nakit", "Kredi Kartı", "Kart", "Nakit", "Kart"],
})


def orn(satir: dict) -> Ornek:
    return Ornek.from_dict({"veri": "kafe.csv", "komut": "k", **satir})


def D(genis=True):
    return Degerlendirici(lambda v: DF, genis=genis)


def plan(**d):
    from nlu.schema import AnalizPlani
    return AnalizPlani.from_dict(d)


def test_dikey_cizgi_alternatifleri_ve_kacis():
    o = orn({"beklenen_plan": {"islem": "toplam", "olcu": "Tutar|İndirimli Tutar", "boyut": "Şube"}})
    assert len(o.beklenenler()) == 2
    assert D().dogru(o, plan(islem="toplam", olcu="İndirimli Tutar", boyut="Şube"))
    assert not D(genis=False).dogru(o, plan(islem="toplam", olcu="İndirimli Tutar", boyut="Şube"))
    acik = beklenenleri_ac({"beklenen_plan": {"islem": "liste", "olcu": "Fiyat\\|Adet"}})
    assert [p["olcu"] for p, _ in acik] == ["Fiyat|Adet"]


def test_liste_bicimi_ve_birlesim_siniri():
    o = orn({"beklenen_plan": [
        {"islem": "ortalama", "olcu": "Tutar", "filtreler": [{"sutun": "Ödeme Tipi", "op": "==", "deger": "Kart"}]},
        {"islem": "ortalama", "olcu": "Tutar",
         "filtreler": [{"sutun": "Ödeme Tipi", "op": "in", "deger": ["Kart", "Kredi Kartı"]}]}]})
    ikinci = plan(islem="ortalama", olcu="Tutar",
                  filtreler=[{"sutun": "Ödeme Tipi", "op": "in", "deger": ["Kart", "Kredi Kartı"]}])
    assert D().dogru(o, ikinci)
    with pytest.raises(ValueError):
        beklenenleri_ac({"beklenen_plan": {"islem": "toplam", "olcu": "|".join("abcdefgh"),
                                           "boyut": "|".join("abcde")}})


def test_ret_nedenleri():
    o = orn({"anlamamali": True, "ret": "tahmin|tabloda_yok"})
    assert o.anlamamali and o.ret_nedenleri == ["tahmin", "tabloda_yok"] and o.beklenen is None


def test_ilk_n_degerler_karsilastirilir_sinirdaki_esitlik_onemsiz():
    # Adet 9, 9, 5, 5, 2, 1: ilk 3'te sınırda 5 iki satırda; hangisi seçilirse seçilsin değerler 9, 9, 5
    o = orn({"beklenen_plan": {"islem": "liste", "olcu": "Adet", "siralama": {"yon": "azalan", "n": 3}}})
    assert D().dogru(o, plan(islem="liste", olcu="Adet", siralama={"yon": "azalan", "n": 3}))
    # farklı filtreyle aynı ilk 3 değer: değerler aynı olduğu için doğru (satır karşılaştırılmaz)
    assert D().dogru(o, plan(islem="liste", olcu="Adet", siralama={"yon": "azalan", "n": 3},
                             filtreler=[{"sutun": "Ürün", "op": "!=", "deger": "su"}]))
    assert not D().dogru(o, plan(islem="liste", olcu="Adet", siralama={"yon": "artan", "n": 3}))
    assert not D().dogru(o, plan(islem="liste", olcu="Adet", siralama={"yon": "azalan", "n": 2}))


def test_n_serbest():
    o = orn({"beklenen_plan": {"islem": "toplam", "olcu": "Adet", "boyut": "Ürün",
                               "siralama": {"yon": "azalan", "n": "*"}}})
    assert o.n_serbest == [True]
    assert D().dogru(o, plan(islem="toplam", olcu="Adet", boyut="Ürün", siralama={"yon": "azalan", "n": 2}))
    assert D().dogru(o, plan(islem="toplam", olcu="Adet", boyut="Ürün", siralama={"yon": "azalan", "n": 10}))
    assert not D().dogru(o, plan(islem="toplam", olcu="Adet", boyut="Ürün", siralama={"yon": "artan", "n": 2}))
    assert not D().dogru(o, plan(islem="toplam", olcu="Adet", boyut="Ürün"))


def test_egilim_zaman_ayrintisi_serbest():
    o = orn({"beklenen_plan": {"islem": "egilim", "olcu": "Tutar", "zaman": {"sutun": "Tarih", "periyot": "ay"}}})
    assert D().dogru(o, plan(islem="egilim", olcu="Tutar", zaman={"sutun": "Tarih", "periyot": "gun"}))
    assert not D(genis=False).dogru(o, plan(islem="egilim", olcu="Tutar", zaman={"sutun": "Tarih", "periyot": "gun"}))
    assert not D().dogru(o, plan(islem="egilim", olcu="Adet", zaman={"sutun": "Tarih", "periyot": "gun"}))
    assert not D().dogru(o, plan(islem="egilim", olcu="Tutar", zaman={"sutun": "Tarih", "periyot": "gun"},
                                 filtreler=[{"sutun": "Şube", "op": "==", "deger": "A"}]))


def test_dagilim_sutun_ve_filtre():
    o = orn({"beklenen_plan": {"islem": "dagilim", "olcu": "Tutar"}})
    assert D().dogru(o, plan(islem="dagilim", olcu="Tutar", boyut="Şube"))
    assert not D().dogru(o, plan(islem="dagilim", olcu="Adet"))


def test_eski_alanlar_ayni_okunur():
    satir = json.loads('{"veri": "kafe.csv", "komut": "k", "beklenen_plan": {"islem": "sayim"}, '
                       '"alternatif_planlar": [{"islem": "sayim", "boyut": "Şube"}]}')
    o = Ornek.from_dict(satir)
    assert len(o.alternatifler) == 1 and o.n_serbest == [False, False]


def test_dogrulayici_yalniz_sayi_ve_hata_turu_basar(tmp_path, capsys):
    from eval.beklenen_dogrula import main
    gizli = "GİZLİKOMUT"
    satirlar = [
        "// açıklama",
        json.dumps({"veri": "yok.csv", "komut": gizli, "beklenen_plan": {"islem": "toplam", "olcu": "A|B"}}),
        "{bozuk json",
        json.dumps({"veri": "yok.csv", "komut": gizli}),
        json.dumps({"veri": "yok.csv", "komut": gizli, "anlamamali": True, "ret": "tahmin|uydurma"}),
        json.dumps({"veri": "yok.csv", "komut": gizli, "beklenen_plan": {"islem": "olmayan"}}),
        json.dumps({"veri": "yok.csv", "komut": gizli, "beklenen_plan": {"islem": "liste", "olcu": "A",
                                                                          "siralama": {"yon": "azalan", "n": 0}}}),
        json.dumps({"veri": "yok.csv", "komut": gizli, "beklenen_plan": {"islem": "sayim"}, "ret": "tahmin"}),
        json.dumps({"veri": "yok.csv", "komut": gizli, "anlamamali": True, "beklenen_plan": {"islem": "sayim"}}),
    ]
    f = tmp_path / "t.jsonl"
    f.write_text("\n".join(satirlar), encoding="utf-8")
    assert main([str(f), "--veri-yok"]) == 1
    cikti = capsys.readouterr().out
    assert gizli not in cikti and "olmayan" not in cikti and "uydurma" not in cikti
    for beklenen in ("satır 3: json", "satır 4: beklenen_yok", "satır 5: ret_nedeni_gecersiz",
                     "satır 6: plan_gecersiz", "satır 7: n_gecersiz", "satır 8: ret_cevaplanmalida",
                     "satır 9: ikisi_birden"):
        assert beklenen in cikti
    assert "alternatifli komut: 1" in cikti
