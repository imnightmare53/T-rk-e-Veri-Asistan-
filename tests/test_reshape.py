"""data/reshape.py testleri: toplam satırları ve geniş -> uzun biçim."""
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import AY, CEYREK, YIL, YIL_AY, duzenle, zaman_basligi

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "eval" / "datasets"


def _genis(**yillar) -> pd.DataFrame:
    return pd.DataFrame({"Müze": ["A", "B"], **yillar})


# ---------------------------------------------------------------------------
# Zaman başlıkları
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("ad, beklenen", [
    ("2021", (YIL, 2021)),
    (" 1999 ", (YIL, 1999)),
    ("Ocak", (AY, "Ocak")),
    ("ŞUBAT", (AY, "Şubat")),
    ("Agustos", (AY, "Ağustos")),
    ("Eyl", (AY, "Eylül")),
    ("2023-01", (YIL_AY, pd.Timestamp(2023, 1, 1))),
    ("2023/12", (YIL_AY, pd.Timestamp(2023, 12, 1))),
    ("2023-03-01 00:00:00", (YIL_AY, pd.Timestamp(2023, 3, 1))),    # Excel tarih başlığı
    ("2023 Ç2", (CEYREK, pd.Timestamp(2023, 4, 1))),
    ("2023-Q4", (CEYREK, pd.Timestamp(2023, 10, 1))),
    ("Q1 2024", (CEYREK, pd.Timestamp(2024, 1, 1))),
    ("2023 3. Çeyrek", (CEYREK, pd.Timestamp(2023, 7, 1))),
    ("1. çeyrek 2022", (CEYREK, pd.Timestamp(2022, 1, 1))),
])
def test_zaman_basligi(ad, beklenen):
    assert zaman_basligi(ad) == beklenen


@pytest.mark.parametrize("ad", ["Müze Adı", "Tutar", "3000", "1850", "2023-13", "Mayısta", "2021 Gelir",
                                "Q5 2023", "Kasa"])
def test_zaman_basligi_degil(ad):
    assert zaman_basligi(ad) is None


# ---------------------------------------------------------------------------
# Geniş -> uzun
# ---------------------------------------------------------------------------
def test_yillar_uzun_bicime():
    df = _genis(**{"2021": [1.0, None], "2022": [2.0, 3.0], "2023": [4.0, 5.0]})
    s = duzenle(df)
    assert list(s.df.columns) == ["Müze", "Yıl", "Değer"]
    assert s.df.values.tolist() == [["A", 2021, 1], ["A", 2022, 2], ["A", 2023, 4],
                                    ["B", 2022, 3], ["B", 2023, 5]]        # satır satır, yıl sırasıyla
    assert str(s.df["Yıl"].dtype) == "Int64" and str(s.df["Değer"].dtype) == "Int64"
    assert s.genis_sutunlar == ["2021", "2022", "2023"]
    assert (s.zaman_sutunu, s.deger_sutunu) == ("Yıl", "Değer")
    assert "2 satır → 5 satır" in s.donusumler[0]
    assert "1 boş hücre atlandı" in s.donusumler[0]


def test_ondalikli_degerler_float_kalir():
    s = duzenle(_genis(**{"2021": [1.5, 2.0], "2022": [2.0, 3.0], "2023": [4.0, 5.0]}))
    assert s.df["Değer"].dtype == float


def test_ay_basliklari():
    df = pd.DataFrame({"Yıl": [2023, 2024], "Ocak": [1, 2], "Şubat": [3, 4], "Mart": [5, 6]})
    s = duzenle(df)
    assert list(s.df.columns) == ["Yıl", "Ay", "Değer"]
    assert s.df["Ay"].tolist() == ["Ocak", "Şubat", "Mart"] * 2
    assert s.df["Yıl"].tolist() == [2023] * 3 + [2024] * 3


def test_yil_ay_basliklari_tarih_olur():
    s = duzenle(pd.DataFrame({"Ürün": ["x"], "2023-01": [1], "2023-02": [2], "2023-03": [3]}))
    assert s.zaman_sutunu == "Tarih"
    assert pd.api.types.is_datetime64_any_dtype(s.df["Tarih"])
    assert profille(s.df).sutunlar["Tarih"].tip == "tarih"


def test_ikiden_az_zaman_sutunu_cevrilmez():
    df = _genis(**{"2021": [1, 2], "2022": [3, 4]})
    s = duzenle(df)
    assert s.df is df and s.donusumler == [] and s.genis_sutunlar == []


def test_sayisal_olmayan_zaman_sutunu_cevrilmez():
    df = _genis(**{"2021": [1, 2], "2022": [3, 4], "2023": ["x", "y"]})
    assert duzenle(df).genis_sutunlar == []


def test_genis_cevir_kapali():
    df = _genis(**{"2021": [1, 2], "2022": [3, 4], "2023": [5, 6]})
    assert duzenle(df, genis_cevir=False).df.shape == (2, 4)


def test_toplam_sutunu_atilir():
    df = _genis(**{"2021": [1, 2], "2022": [3, 4], "2023": [5, 6], "Toplam": [9, 12]})
    s = duzenle(df)
    assert list(s.df.columns) == ["Müze", "Yıl", "Değer"]
    assert s.df["Değer"].sum() == 21
    assert any("Toplam sütunu atıldı" in d for d in s.donusumler)


def test_toplam_sutunu_genis_degilse_kalir():
    df = pd.DataFrame({"Ürün": ["a", "b"], "Toplam": [1, 2]})
    assert list(duzenle(df).df.columns) == ["Ürün", "Toplam"]


def test_ad_cakismasi():
    df = pd.DataFrame({"Değer": ["a", "b"], "2021": [1, 2], "2022": [3, 4], "2023": [5, 6]})
    s = duzenle(df)
    assert list(s.df.columns) == ["Değer", "Yıl", "Değer 2"]


def test_diger_kimlik_sutunlari_korunur():
    df = pd.DataFrame({"İlçe": ["x", "y"], "Tür": ["a", "b"], "2021": [1, 2], "2022": [3, 4], "2023": [5, 6]})
    s = duzenle(df)
    assert list(s.df.columns) == ["İlçe", "Tür", "Yıl", "Değer"]
    assert s.df.iloc[3].tolist() == ["y", "b", 2021, 2]


# ---------------------------------------------------------------------------
# Toplam satırları
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("etiket", ["Toplam", "TOPLAM", "Genel Toplam", "genel  toplam", "Toplam:", "Total",
                                    "Ara Toplam"])
def test_toplam_satiri_atilir(etiket):
    df = pd.DataFrame({"İl": ["A", "B", etiket], "Satış": [1, 2, 3]})
    s = duzenle(df)
    assert s.df["İl"].tolist() == ["A", "B"]
    assert "1 toplam satırı atıldı" in s.donusumler[0]


def test_toplam_etiketi_ikinci_sutunda():
    df = pd.DataFrame({"İlçe": ["X", "X", "X"], "Tip": ["Konut", "Ticari", "Toplam"], "Abone": [1, 2, 3]})
    assert duzenle(df).df["Tip"].tolist() == ["Konut", "Ticari"]


@pytest.mark.parametrize("deger", ["Toplama Merkezi", "Toplam Kalite", "Totaliter"])
def test_toplam_iceren_ama_etiket_olmayan_kalir(deger):
    df = pd.DataFrame({"Ad": ["A", deger], "N": [1, 2]})
    s = duzenle(df)
    assert len(s.df) == 2 and s.donusumler == []


def test_toplam_satiri_ve_genis_birlikte():
    df = pd.DataFrame({"Müze": ["A", "B", "Toplam"], "2021": [1, 2, 3], "2022": [3, 4, 7], "2023": [5, 6, 11]})
    s = duzenle(df)
    assert len(s.donusumler) == 2
    assert s.df["Değer"].sum() == 21
    assert "Toplam" not in s.df["Müze"].tolist()


# ---------------------------------------------------------------------------
# Gerçek veri
# ---------------------------------------------------------------------------
def test_gercek_muze_verisi():
    s = duzenle(yukle(VERI / "ibb_muze_ziyaretci.xlsx").df)
    assert list(s.df.columns) == ["Müze Adı", "Yıl", "Değer"]
    assert len(s.df) == 106                                         # 39 × 5 = 195 hücre, 89'u boş
    assert s.df["Yıl"].min() == 2021 and s.df["Yıl"].max() == 2025
    yerebatan = s.df[s.df["Müze Adı"] == "Yerebatan Sarnıcı"]
    assert yerebatan["Yıl"].tolist() == [2023, 2024, 2025]           # açılmadan önceki yıllar 0 değil, yok
    assert yerebatan["Değer"].tolist() == [3004102, 2862348, 4170559]


@pytest.mark.parametrize("dosya", ["satis.csv", "ibb_dogalgaz_aylik.xlsx", "ibb_dogalgaz_musteri.csv"])
def test_gercek_uzun_veriler_degismez(dosya):
    df = yukle(VERI / dosya).df
    s = duzenle(df)
    assert s.donusumler == [] and s.df.equals(df)
