"""eval/metrics.py ve eval/run_experiments.py testleri."""
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from eval.metrics import Ornek, alanlari_karsilastir, ozetle, tablolar_ayni, tam_plan_ayni
from eval.run_experiments import Calistirici, main, ornekleri_oku
from nlu.planner import Ayarlar
from nlu.schema import AnalizPlani, Filtre, Grafik, Islem, Siralama

KOK = Path(__file__).resolve().parent.parent


def P(**k):
    return AnalizPlani(k.pop("islem", Islem.TOPLAM), **k)


# --- karşılaştırma kuralları -------------------------------------------------------
def test_filtre_sirasi_onemsiz():
    a = P(olcu="X", filtreler=[Filtre("Yıl", "yil==", 2024), Filtre("Şehir", "==", "İstanbul")])
    b = P(olcu="X", filtreler=[Filtre("Şehir", "==", "istanbul"), Filtre("Yıl", "yil==", 2024.0)])
    assert alanlari_karsilastir(a, b)["filtreler"]


def test_in_degerleri_sirasi_onemsiz():
    a = P(olcu="X", filtreler=[Filtre("Şehir", "in", ["Ankara", "İzmir"])])
    b = P(olcu="X", filtreler=[Filtre("Şehir", "in", ["İzmir", "Ankara"])])
    assert tam_plan_ayni(a, b)


def test_grafik_tam_plana_girmez():
    a, b = P(olcu="X", grafik=Grafik.SUTUN), P(olcu="X", grafik=Grafik.PASTA)
    assert tam_plan_ayni(a, b) and not alanlari_karsilastir(a, b)["grafik"]


def test_olcu_ve_olcu2_birlikte():
    a = P(islem=Islem.ILISKI, olcu="A", olcu2="B")
    b = P(islem=Islem.ILISKI, olcu="B", olcu2="A")
    assert not alanlari_karsilastir(a, b)["olcu"]


def test_bulunan_yoksa_hepsi_yanlis():
    assert not any(alanlari_karsilastir(P(olcu="X"), None).values())


def test_siralama_farki():
    assert not tam_plan_ayni(P(olcu="X", siralama=Siralama("azalan", 5)), P(olcu="X", siralama=Siralama("azalan", 3)))


def test_tablolar_ayni():
    a = pd.DataFrame({"x": ["a", "b"], "y": [1.0, 2.0000000000001]})
    assert tablolar_ayni(a, pd.DataFrame({"x": ["a", "b"], "y": [1, 2]}))
    assert not tablolar_ayni(a, pd.DataFrame({"x": ["b", "a"], "y": [2.0, 1.0]}))     # sıra önemli
    assert not tablolar_ayni(a, a.rename(columns={"y": "z"}))


# --- uçtan uca -------------------------------------------------------------------------
def _yaz(tmp_path, satirlar):
    yol = tmp_path / "deneme.jsonl"
    yol.write_text("\n".join(json.dumps(s, ensure_ascii=False) for s in satirlar), encoding="utf-8")
    return yol


@pytest.fixture(scope="module")
def calistirici():
    return Calistirici(Ayarlar(anlam=False), bugun=date(2026, 12, 6))


def test_dogru_ve_yanlis_ve_anlamamali(tmp_path, calistirici):
    yol = _yaz(tmp_path, [
        {"veri": "satis.csv", "komut": "Bölgelere göre toplam satış tutarı",
         "beklenen_plan": {"islem": "toplam", "olcu": "Satış Tutarı", "boyut": "Bölge"}},
        {"veri": "satis.csv", "komut": "Bölgelere göre toplam satış tutarı",
         "beklenen_plan": {"islem": "ortalama", "olcu": "Satış Tutarı", "boyut": "Bölge"}},
        {"veri": "satis.csv", "komut": "hava nasıl", "anlamamali": True},
        {"veri": "sentetik_okul.csv", "komut": "derslere göre ortalama not", "belirsiz": True,
         "beklenen_plan": {"islem": "ortalama", "olcu": "vize_notu", "boyut": "ders"}},
    ])
    sonuclar = [calistirici.degerlendir(o) for o in ornekleri_oku(yol)]
    o = ozetle(sonuclar)
    assert (o.toplam, o.tam, o.anlamamali_toplam, o.anlamamali_dogru) == (3, 1, 1, 1)
    assert o.alanlar["islem"] == 2 and o.alanlar["olcu"] == 2      # ikinci: ortalama beklendi; okul: ölçü farklı
    # belirsiz: vize_notu ana plan değil ama seçeneklerde (ölçü belirsizliği; Karar 1b 2026-12-07'den beri
    # işlem söylenmemişse seçenek sunulmuyor)
    assert not sonuclar[3].tam and sonuclar[3].ilk3
    assert (o.belirsiz_toplam, o.belirsiz_tam, o.belirsiz_ilk3) == (1, 0, 1)


def test_yurutme_plan_farkli_sonuc_ayni(tmp_path, calistirici):
    """'2024 yılında' : yil== ile arasi [01.01, 31.12] aynı satırları seçer (Karar 3a)."""
    yol = _yaz(tmp_path, [{"veri": "satis.csv", "komut": "2024 yılında toplam satış tutarı",
                           "beklenen_plan": {"islem": "toplam", "olcu": "Satış Tutarı", "filtreler": [
                               {"sutun": "Tarih", "op": "arasi", "deger": ["2024-01-01", "2024-12-31"]}]}}])
    s = calistirici.degerlendir(ornekleri_oku(yol)[0])
    assert not s.tam and s.yurutme


def test_etiket_hatasi(tmp_path, calistirici):
    yol = _yaz(tmp_path, [{"veri": "satis.csv", "komut": "toplam satış",
                           "beklenen_plan": {"islem": "toplam", "olcu": "Olmayan Sütun"}}])
    s = calistirici.degerlendir(ornekleri_oku(yol)[0])
    assert s.hata.startswith("beklenen plan çalışmıyor")


def test_gelistirici_kumesi_tam(capsys):
    assert main([str(KOK / "eval" / "commands" / "satis.jsonl"), "--no-anlam", "--bugun", "2026-12-06"]) == 0
    assert "11 / 11" in capsys.readouterr().out


def test_kilitli_kume_bayraksiz_calismaz(tmp_path, capsys):
    yol = _yaz(tmp_path, [])
    kilitli = yol.rename(tmp_path / "kilitli_deneme.jsonl")
    assert main([str(kilitli)]) == 2
    assert "--kilitli-olcum" in capsys.readouterr().err


def test_esdeger_filtreler_ayni_sayilir():
    """Ön kayıt (karar 2026-12-09): tek elemanlı in ile ==, tek aylı ay_in ile ay== aynı plandır."""
    from nlu.schema import AnalizPlani
    from eval.metrics import tam_plan_ayni

    def p(*filtreler):
        return AnalizPlani.from_dict({"islem": "toplam", "olcu": "Tutar", "olcu2": None, "boyut": None, "zaman": None,
                                      "filtreler": [dict(zip(("sutun", "op", "deger"), f)) for f in filtreler],
                                      "siralama": None})
    assert tam_plan_ayni(p(("Şehir", "in", ["Ankara"])), p(("Şehir", "==", "Ankara")))
    assert tam_plan_ayni(p(("Şehir", "not in", ["Ankara"])), p(("Şehir", "!=", "Ankara")))
    assert tam_plan_ayni(p(("Tarih", "ay_in", [3])), p(("Tarih", "ay==", 3)))
    assert tam_plan_ayni(p(("Tarih", "yil_in", [2024])), p(("Tarih", "yil==", 2024)))
    assert tam_plan_ayni(p(("Şehir", "in", ["İzmir", "Ankara", "Ankara"])), p(("Şehir", "in", ["Ankara", "İzmir"])))
    assert not tam_plan_ayni(p(("Şehir", "in", ["Ankara", "İzmir"])), p(("Şehir", "==", "Ankara")))
    assert not tam_plan_ayni(p(("Tarih", "ay_in", [3, 4])), p(("Tarih", "ay==", 3)))
