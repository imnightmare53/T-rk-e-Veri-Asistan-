"""data/profiler.py testleri."""
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import MANTIKSAL, METIN, SAYISAL, TARIH, profille

KOK = Path(__file__).resolve().parent.parent


def _tek_sutun(degerler, ad="S"):
    return profille(pd.DataFrame({ad: degerler}))


# --- tarih -----------------------------------------------------------------
@pytest.mark.parametrize("degerler, bicim", [
    (["2024-03-15", "2024-04-01"], "%Y-%m-%d"),
    (["15.03.2024", "01.04.2024"], "%d.%m.%Y"),
    (["15/03/2024", "01/04/2024"], "%d/%m/%Y"),
    (["15.03.2024 14:30", "01.04.2024 09:00"], "%d.%m.%Y %H:%M"),
    (["15 Mart 2024", "1 Nisan 2024"], "%d %B %Y (Türkçe ay adı)"),
    (["15 MART 2024", "1 nisan 2024"], "%d %B %Y (Türkçe ay adı)"),
])
def test_tarih_bicimleri(degerler, bicim):
    p = _tek_sutun(degerler)
    s = p.sutunlar["S"]
    assert s.tip == TARIH
    assert s.tarih_bicimi == bicim
    assert p.df["S"].iloc[0].date() == datetime(2024, 3, 15).date()


def test_turkce_ay_ve_yil():
    p = _tek_sutun(["Ocak 2024", "Şubat 2024", "Aralık 2024"])
    assert p.sutunlar["S"].tip == TARIH
    assert p.df["S"].dt.month.tolist() == [1, 2, 12]


def test_gun_ay_belirsizse_gun_once():
    p = _tek_sutun(["03.04.2024", "05.06.2024"])
    assert p.sutunlar["S"].tarih_bicimi == "%d.%m.%Y"
    assert (p.df["S"].iloc[0].day, p.df["S"].iloc[0].month) == (3, 4)  # 3 Nisan


def test_ay_gun_bicimi_kanitlanirsa_secilir():
    p = _tek_sutun(["03.04.2024", "03.15.2024"])  # 15. ay olamaz -> ay.gün.yıl
    assert p.sutunlar["S"].tarih_bicimi == "%m.%d.%Y"
    assert (p.df["S"].iloc[0].month, p.df["S"].iloc[0].day) == (3, 4)  # 4 Mart


def test_cogu_tarih_ama_esik_alti_tarih_sayilmaz_ipucu_alir():
    degerler = [f"{g:02d}.01.2024" for g in range(1, 19)] + ["bilinmiyor", "sorulacak"]  # %90
    s = _tek_sutun(degerler).sutunlar["S"]
    assert s.tip == METIN
    assert "tarih_olabilir" in s.ipuclari
    assert s.istatistik["tarih_bicimleri"] == {"%d.%m.%Y": 0.9}


def test_karisik_bicimler_tarih_olabilir():
    degerler = ["2024-03-15", "2024-03-16", "2024-03-17", "18.03.2024", "19.03.2024", "20.03.2024"]
    p = _tek_sutun(degerler, ad="Tarih")
    s = p.sutunlar["Tarih"]
    assert s.tip == METIN
    assert s.ipuclari[0] == "tarih_olabilir"
    assert s.istatistik["tarih_bicimleri"] == {"%Y-%m-%d": 0.5, "%d.%m.%Y": 0.5}
    assert "kod_olabilir" not in s.ipuclari   # aynı uzunlukta tarihler kod sanılmamalı
    assert len(p.uyarilar) == 1
    assert "'Tarih' sütunu tarihe benziyor" in p.uyarilar[0]
    assert "%50 '2024-03-15' gibi, %50 '15.03.2024' gibi" in p.uyarilar[0]


def test_belirsiz_gun_ay_iki_kez_listelenmez():
    # 03.04.2024 hem gün.ay hem ay.gün'e uyar; uyarıda yalnızca gün.ay görünmeli
    degerler = ["03.04.2024", "05.06.2024", "2024-01-01", "2024-01-02"]
    s = _tek_sutun(degerler).sutunlar["S"]
    assert set(s.istatistik["tarih_bicimleri"]) == {"%d.%m.%Y", "%Y-%m-%d"}


def test_excel_karisik_tarih_ve_metin():
    degerler = [datetime(2024, 1, 1), datetime(2024, 1, 2), datetime(2024, 1, 3), "2024/01/04", "05.01.2024"]
    s = _tek_sutun(degerler).sutunlar["S"]
    assert s.tip == METIN
    assert "tarih_olabilir" in s.ipuclari
    assert s.istatistik["tarih_bicimleri"] == {"Excel tarihi": 0.6, "%Y/%m/%d": 0.2, "%d.%m.%Y": 0.2}


def test_az_tarih_iceren_metin_ipucu_almaz():
    p = _tek_sutun(["Ankara", "Rize", "Konya", "15.03.2024"])
    assert "tarih_olabilir" not in p.sutunlar["S"].ipuclari
    assert p.uyarilar == []


def test_esik_ustu_tarihte_cevrilemeyen_sayilir():
    degerler = [f"{g:02d}.01.2024" for g in range(1, 21)] + ["bilinmiyor"]  # %95,2
    s = _tek_sutun(degerler).sutunlar["S"]
    assert s.tip == TARIH
    assert s.istatistik["cevrilemeyen"] == 1
    assert s.eksik_sayi == 1


def test_excel_tarihleri():
    p = _tek_sutun([datetime(2024, 1, 1), datetime(2024, 2, 1)])
    assert p.sutunlar["S"].tip == TARIH


def test_tarih_istatistikleri():
    aylik = pd.date_range("2022-01-01", periods=24, freq="MS").strftime("%d.%m.%Y").tolist()
    s = _tek_sutun(aylik).sutunlar["S"]
    assert s.istatistik["siklik"] == "ay"
    assert s.istatistik["onerilen_periyot"] == "ay"
    assert s.istatistik["ilk"] == pd.Timestamp("2022-01-01")

    gunluk = pd.date_range("2024-01-01", periods=20, freq="D").strftime("%Y-%m-%d").tolist()
    s = _tek_sutun(gunluk).sutunlar["S"]
    assert (s.istatistik["siklik"], s.istatistik["onerilen_periyot"]) == ("gun", "gun")

    yillik = [f"{y}-01-01" for y in range(2010, 2024)]
    assert _tek_sutun(yillik).sutunlar["S"].istatistik["onerilen_periyot"] == "yil"


# --- sayısal ve ipuçları ---------------------------------------------------
def test_yil_sutunu_sayisal_kalir_ipucu_alir():
    s = _tek_sutun(pd.array([2019, 2020, 2021, 2024], dtype="Int64")).sutunlar["S"]
    assert s.tip == SAYISAL
    assert "yil_olabilir" in s.ipuclari


def test_sifir_bir_sutunu_sayisal_kalir_ipucu_alir():
    s = _tek_sutun([0, 1, 1, 0]).sutunlar["S"]
    assert s.tip == SAYISAL
    assert "ikili_olabilir" in s.ipuclari


def test_ay_ipucu():
    assert "ay_olabilir" in _tek_sutun([1, 5, 12, 3]).sutunlar["S"].ipuclari


def test_sayisal_istatistikler():
    s = _tek_sutun(pd.array([1, 2, 3, 4, None], dtype="Int64")).sutunlar["S"]
    assert s.istatistik == {
        "min": 1, "maks": 4, "ortalama": 2.5, "medyan": 2.5,
        "std": pytest.approx(1.29099, rel=1e-4), "toplam": 10, "tam_sayi": True,
    }


# --- mantıksal ------------------------------------------------------------
@pytest.mark.parametrize("degerler", [
    ["Evet", "Hayır", "evet", "EVET"],
    ["var", "yok", "var", "var"],
    ["DOĞRU", "YANLIŞ", "doğru", "doğru"],
])
def test_mantiksal(degerler):
    p = _tek_sutun(degerler)
    s = p.sutunlar["S"]
    assert s.tip == MANTIKSAL
    assert s.istatistik["dogru_orani"] == 0.75
    assert str(p.df["S"].dtype) == "boolean"


def test_tek_degerli_evet_sutunu_mantiksal():
    assert _tek_sutun(["Evet", "Evet"]).sutunlar["S"].tip == MANTIKSAL


# --- metin ve sayımlar -----------------------------------------------------
def test_sayimlar_ve_metin_istatistikleri():
    s = _tek_sutun(["Ankara", "Rize", "Ankara", None]).sutunlar["S"]
    assert s.tip == METIN
    assert (s.eksik_sayi, s.eksik_oran) == (1, 0.25)
    assert (s.benzersiz_sayi, s.benzersiz_oran) == (2, pytest.approx(2 / 3))
    assert s.istatistik["en_sik"] == [("Ankara", 2), ("Rize", 1)]
    assert s.ornek_degerler == ["Ankara", "Rize"]


def test_kod_ipucu():
    s = _tek_sutun(["M1001", "M1002", "M1003"]).sutunlar["S"]
    assert "kod_olabilir" in s.ipuclari and "hepsi_benzersiz" in s.ipuclari


def test_ay_adi_iceren_metin_tarih_sayilmaz():
    assert _tek_sutun(["Mart Kampanyası", "Ara Ödeme"]).sutunlar["S"].tip == METIN


def test_bos_sutun():
    s = _tek_sutun([None, None]).sutunlar["S"]
    assert s.eksik_oran == 1.0 and "tamamen_bos" in s.ipuclari


def test_orijinal_df_degismez():
    df = pd.DataFrame({"T": ["15.03.2024", "16.03.2024"], "E": ["evet", "hayır"]})
    kopya = df.copy()
    profille(df)
    pd.testing.assert_frame_equal(df, kopya)


# --- gerçek örnek veri -----------------------------------------------------
def test_ornek_satis_verisi():
    p = profille(yukle(KOK / "eval" / "datasets" / "satis.csv").df)
    tipler = {ad: s.tip for ad, s in p.sutunlar.items()}
    assert tipler == {
        "Tarih": TARIH, "Bölge": METIN, "Şehir": METIN, "Ürün Kategorisi": METIN,
        "Satış Adedi": SAYISAL, "Satış Tutarı": SAYISAL, "Müşteri No": METIN,
    }
    assert p.satir_sayisi == 300
    assert p.sutunlar["Bölge"].benzersiz_sayi == 5
    assert "kod_olabilir" in p.sutunlar["Müşteri No"].ipuclari
    assert p.sutunlar["Tarih"].istatistik["onerilen_periyot"] == "ay"


# --- birim (data.loader'ın değerlerden ayıkladığı) ------------------------------
def test_birim_profile_gecer(tmp_path):
    yol = tmp_path / "v.csv"
    yol.write_text("urun;fiyat;indirim;adet\nA;₺1.250,00;%10;3\nB;₺980,50;%25;5\nC;₺75,00;%0;8\n", encoding="utf-8")
    p = profille(yukle(yol).df)
    assert p.sutunlar["fiyat"].tip == SAYISAL and p.sutunlar["fiyat"].birim == "TL"
    assert p.sutunlar["indirim"].tip == SAYISAL and p.sutunlar["indirim"].birim == "%"
    assert p.sutunlar["adet"].birim is None
    assert p.sutunlar["urun"].birim is None


def test_birim_yoksa_bos():
    assert _tek_sutun([1, 2, 3]).sutunlar["S"].birim is None
