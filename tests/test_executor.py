"""data/executor.py testleri.

Katman 1: 10 satırlık tablo, beklenen sonuçlar ELLE hesaplanmış (yorum satırlarında).
Katman 2: satis.csv üzerinde doğrudan yazılmış pandas koduyla çapraz kontrol (İG-4 kabul ölçütü).
"""
import math
from pathlib import Path

import pandas as pd
import pytest

from data.executor import SAYIM_ADI, PlanHatasi, calistir
from data.loader import yukle
from data.profiler import profille
from nlu.schema import AnalizPlani

KOK = Path(__file__).resolve().parent.parent
NaN = float("nan")


@pytest.fixture
def df():
    return pd.DataFrame({
        "Tarih": pd.to_datetime([
            "2024-01-05", "2024-01-20", "2024-03-10", "2024-01-15", "2024-03-01",
            "2023-12-30", "2024-01-07", "2024-03-25", "2023-11-11", "2024-03-30",
        ]),
        "Bölge": ["Marmara", "Marmara", "Marmara", "Ege", "Ege",
                  "Ege", "İç Anadolu", "İç Anadolu", "Karadeniz", None],
        "Şehir": ["İstanbul", "Bursa", "İstanbul", "İzmir", "İzmir",
                  "Aydın", "Ankara", "Ankara", "Rize", "Konya"],
        "Tutar": [100, 250, 50, 300, 180, 70, 400, 120, NaN, 60],
        "Adet": pd.array([1, 2, 1, 3, 2, 1, 4, 1, 2, 1], dtype="Int64"),
    })


def calis(df, **plan):
    return calistir(df, AnalizPlani.from_dict(plan))


def sozluk(sonuc, anahtar):
    return dict(zip(sonuc.tablo[anahtar], sonuc.tablo[sonuc.y]))


# --- tek sayı ----------------------------------------------------------------
def test_toplam_tek_sayi(df):
    s = calis(df, islem="toplam", olcu="Tutar")
    # 100+250+50+300+180+70+400+120+60 = 1530 (Rize boş)
    assert (s.tur, s.deger, s.y) == ("sayi", 1530, "Toplam Tutar")
    assert "1 satırda Tutar boş, hesaba katılmadı." in s.uyarilar


@pytest.mark.parametrize("islem, beklenen", [("min", 50), ("maks", 400), ("ortalama", 1530 / 9)])
def test_min_maks_ortalama(df, islem, beklenen):
    assert calis(df, islem=islem, olcu="Tutar").deger == pytest.approx(beklenen)


def test_sayim_tek_sayi(df):
    s = calis(df, islem="sayim")
    assert (s.deger, s.y) == (10, SAYIM_ADI)


def test_en_son_tarih(df):
    assert calis(df, islem="maks", olcu="Tarih").deger == pd.Timestamp("2024-03-30")


# --- gruplama ----------------------------------------------------------------
def test_bolgeye_gore_toplam(df):
    s = calis(df, islem="toplam", olcu="Tutar", boyut="Bölge")
    assert (s.tur, s.x, s.y) == ("tablo", "Bölge", "Toplam Tutar")
    # Türkçe alfabe sırası: Ege, İç Anadolu, Karadeniz, Marmara (İ, Z'den sonra DEĞİL)
    assert s.tablo["Bölge"].tolist() == ["Ege", "İç Anadolu", "Karadeniz", "Marmara"]
    assert s.tablo["Toplam Tutar"].tolist()[:2] == [550, 520]     # 300+180+70, 400+120
    assert math.isnan(s.tablo["Toplam Tutar"][2])                 # Karadeniz: tek satırı boş -> 0 değil boş
    assert s.tablo["Toplam Tutar"][3] == 400                      # 100+250+50
    assert "1 satırda Bölge boş, hesaba katılmadı." in s.uyarilar  # Konya


def test_bolgeye_gore_ortalama(df):
    s = calis(df, islem="ortalama", olcu="Tutar", boyut="Bölge")
    assert sozluk(s, "Bölge")["Marmara"] == pytest.approx(400 / 3)
    assert sozluk(s, "Bölge")["İç Anadolu"] == 260


def test_sehre_gore_sayim_turkce_sira(df):
    s = calis(df, islem="sayim", boyut="Şehir")
    assert s.tablo["Şehir"].tolist() == ["Ankara", "Aydın", "Bursa", "İstanbul", "İzmir", "Konya", "Rize"]
    assert s.tablo[SAYIM_ADI].tolist() == [2, 1, 1, 2, 2, 1, 1]
    assert str(s.tablo[SAYIM_ADI].dtype) == "Int64"


def test_kategorik_dagilim_sayimdir(df):
    s = calis(df, islem="dagilim", boyut="Şehir")
    assert sozluk(s, "Şehir") == sozluk(calis(df, islem="sayim", boyut="Şehir"), "Şehir")


# --- sıralama (eski "ilk_n") ------------------------------------------------
def test_toplama_gore_ilk_2(df):
    s = calis(df, islem="toplam", olcu="Tutar", boyut="Şehir", siralama={"yon": "azalan", "n": 2})
    # Ankara 400+120=520, İzmir 300+180=480
    assert s.tablo["Şehir"].tolist() == ["Ankara", "İzmir"]


def test_ortalamaya_gore_ilk_2(df):
    s = calis(df, islem="ortalama", olcu="Tutar", boyut="Şehir", siralama={"yon": "azalan", "n": 2})
    # Ankara 260, Bursa 250 (toplamdaki sıralamadan farklı)
    assert s.tablo["Şehir"].tolist() == ["Ankara", "Bursa"]


def test_artan_siralama_bos_degerler_sonda(df):
    s = calis(df, islem="toplam", olcu="Tutar", boyut="Bölge", siralama={"yon": "artan"})
    assert s.tablo["Bölge"].tolist() == ["Marmara", "İç Anadolu", "Ege", "Karadeniz"]


# --- zaman -------------------------------------------------------------------
def test_aylik_toplam_bos_ay_sifir(df):
    s = calis(df, islem="toplam", olcu="Tutar", zaman={"sutun": "Tarih", "periyot": "ay"})
    assert (s.tur, s.x) == ("seri", "Tarih")
    assert s.tablo["Tarih"].tolist() == list(pd.date_range("2023-11-01", "2024-03-01", freq="MS"))
    degerler = s.tablo["Toplam Tutar"].tolist()
    assert math.isnan(degerler[0])               # Kasım: kayıt var ama tutarı boş -> boş
    assert degerler[1:] == [70, 1050, 0, 410]     # Ara 70; Oca 100+250+300+400; Şub kayıt yok -> 0; Mar 50+180+120+60


def test_aylik_ortalama_bos_ay_bos(df):
    s = calis(df, islem="ortalama", olcu="Tutar", zaman={"sutun": "Tarih", "periyot": "ay"},
              filtreler=[{"sutun": "Tarih", "op": "yil==", "deger": 2024}])
    degerler = s.tablo["Ortalama Tutar"].tolist()
    assert degerler[0] == 262.5 and math.isnan(degerler[1]) and degerler[2] == 102.5


@pytest.mark.parametrize("periyot, beklenen", [
    ("yil", {pd.Timestamp("2023-01-01"): 2, pd.Timestamp("2024-01-01"): 8}),
    ("ceyrek", {pd.Timestamp("2023-10-01"): 2, pd.Timestamp("2024-01-01"): 8}),
])
def test_periyotlar(df, periyot, beklenen):
    s = calis(df, islem="sayim", zaman={"sutun": "Tarih", "periyot": periyot})
    assert sozluk(s, "Tarih") == beklenen


def test_haftalik_donem_pazartesi_baslar(df):
    s = calis(df, islem="sayim", zaman={"sutun": "Tarih", "periyot": "hafta"},
              filtreler=[{"sutun": "Tarih", "op": "ay==", "deger": 1}])
    assert all(t.day_of_week == 0 for t in s.tablo["Tarih"])


def test_egilim_zaman_ve_boyut_cok_serili(df):
    s = calis(df, islem="egilim", olcu="Tutar", boyut="Bölge", zaman={"sutun": "Tarih", "periyot": "ay"},
              filtreler=[{"sutun": "Tarih", "op": "yil==", "deger": 2024}])
    assert (s.tur, s.x, s.y, s.renk) == ("seri", "Tarih", "Toplam Tutar", "Bölge")
    ege = s.tablo[s.tablo["Bölge"] == "Ege"]
    assert ege["Toplam Tutar"].tolist() == [300, 0, 180]   # Şubat'ta Ege kaydı yok -> 0


def test_degere_gore_siralanan_donemler_tablo_olur(df):
    s = calis(df, islem="toplam", olcu="Tutar", zaman={"sutun": "Tarih", "periyot": "ay"},
              siralama={"yon": "azalan", "n": 1})
    assert s.tur == "tablo" and s.tablo["Tarih"].tolist() == [pd.Timestamp("2024-01-01")]


# --- filtreler ---------------------------------------------------------------
@pytest.mark.parametrize("filtre, satir, toplam", [
    ({"sutun": "Tarih", "op": "yil==", "deger": 2024}, 8, 1460),         # 2023'teki Aydın 70 ve Rize hariç
    ({"sutun": "Tarih", "op": "ay==", "deger": 1}, 4, 1050),
    ({"sutun": "Şehir", "op": "==", "deger": "İSTANBUL"}, 2, 150),       # büyük/küçük harf duyarsız
    ({"sutun": "Şehir", "op": "==", "deger": "izmir"}, 2, 480),          # i/İ Türkçe kurala göre
    ({"sutun": "Şehir", "op": "in", "deger": ["Ankara", "İzmir"]}, 4, 1000),
    ({"sutun": "Bölge", "op": "!=", "deger": "Marmara"}, 6, 1070),       # boş Bölge (Konya) dahil değil
    ({"sutun": "Tutar", "op": ">", "deger": 200}, 3, 950),               # 250+300+400
    ({"sutun": "Tutar", "op": "arasi", "deger": [100, 250]}, 4, 650),    # 100+250+180+120, uçlar dahil
    ({"sutun": "Tarih", "op": ">", "deger": "2024-03-01"}, 3, 230),      # 50+120+60; 1 Mart dahil değil
    ({"sutun": "Tarih", "op": "son_n_ay", "deger": 1}, 4, 410),          # 30.03.2024'e göre: Mart
    ({"sutun": "Tarih", "op": "son_n_gun", "deger": 10}, 2, 180),        # 25 ve 30 Mart: 120+60
])
def test_filtreler(df, filtre, satir, toplam):
    s = calis(df, islem="toplam", olcu="Tutar", filtreler=[filtre])
    assert (s.satir_once, s.satir_sonra) == (10, satir)
    assert s.deger == toplam


def test_son_n_ay_referans_tarih_bildirilir(df):
    s = calis(df, islem="sayim", filtreler=[{"sutun": "Tarih", "op": "son_n_ay", "deger": 3}])
    assert s.ek["referans_tarih"] == pd.Timestamp("2024-03-30")
    assert any("30.03.2024" in u for u in s.uyarilar)


def test_birden_fazla_filtre(df):
    s = calis(df, islem="toplam", olcu="Tutar", filtreler=[
        {"sutun": "Tarih", "op": "yil==", "deger": 2024}, {"sutun": "Bölge", "op": "==", "deger": "Ege"}])
    assert s.deger == 480


def test_bos_sonuc_uyari_verir(df):
    s = calis(df, islem="toplam", olcu="Tutar", filtreler=[{"sutun": "Tarih", "op": "yil==", "deger": 2030}])
    assert math.isnan(s.deger) and "Filtreye uyan kayıt yok." in s.uyarilar


def test_sayisal_yil_sutunu(df):
    df = df.assign(Yıl=pd.array([2024] * 8 + [2023] * 2, dtype="Int64"))
    s = calis(df, islem="sayim", filtreler=[{"sutun": "Yıl", "op": "yil==", "deger": 2023}])
    assert s.deger == 2


# --- ham sonuçlar ------------------------------------------------------------
def test_sayisal_dagilim_ham_degerler(df):
    s = calis(df, islem="dagilim", olcu="Tutar")
    assert (s.tur, s.x, len(s.tablo)) == ("ham", "Tutar", 9)


def test_iliski(df):
    s = calis(df, islem="iliski", olcu="Tutar", olcu2="Adet")
    assert (s.tur, s.x, s.y) == ("ham", "Adet", "Tutar")
    assert len(s.tablo) == 9
    beklenen = df.dropna(subset=["Tutar"])[["Adet", "Tutar"]].astype(float).corr().iat[0, 1]
    assert s.ek["korelasyon"] == pytest.approx(beklenen)


def test_liste_en_buyuk_3(df):
    s = calis(df, islem="liste", olcu="Tutar", siralama={"yon": "azalan", "n": 3})
    assert s.tablo["Tutar"].tolist() == [400, 300, 250]
    assert s.tablo.columns.tolist() == df.columns.tolist()


# --- hatalar -----------------------------------------------------------------
@pytest.mark.parametrize("plan, mesaj", [
    ({"islem": "toplam", "olcu": "Fiyat"}, "'Fiyat' adlı sütun veride yok"),
    ({"islem": "toplam", "olcu": "Şehir"}, "sayısal değil"),
    ({"islem": "toplam"}, "ölçü sütunu gerekli"),
    ({"islem": "egilim", "olcu": "Tutar"}, "zaman sütunu gerekli"),
    ({"islem": "sayim", "zaman": {"sutun": "Şehir", "periyot": "ay"}}, "tarih değil"),
    ({"islem": "liste", "siralama": {"yon": "azalan", "n": 3}}, "sıralamak için"),
    ({"islem": "iliski", "olcu": "Tutar", "olcu2": "Şehir"}, "iki sayısal sütun"),
    ({"islem": "sayim", "filtreler": [{"sutun": "Şehir", "op": ">", "deger": "A"}]}, "metin sütunu"),
    ({"islem": "sayim", "filtreler": [{"sutun": "Şehir", "op": "ay==", "deger": 1}]}, "tarih değil"),
])
def test_plan_hatalari(df, plan, mesaj):
    with pytest.raises(PlanHatasi, match=mesaj):
        calistir(df, AnalizPlani.from_dict(plan))


# --- Katman 2: satis.csv üzerinde pandas ile çapraz kontrol (İG-4) ----------
@pytest.fixture(scope="module")
def satis():
    return profille(yukle(KOK / "eval" / "datasets" / "satis.csv").df).df


@pytest.mark.parametrize("islem, fonk", [("toplam", "sum"), ("ortalama", "mean"), ("min", "min"), ("maks", "max")])
def test_capraz_kontrol_bolge(satis, islem, fonk):
    s = calis(satis, islem=islem, olcu="Satış Tutarı", boyut="Bölge")
    beklenen = getattr(satis.groupby("Bölge")["Satış Tutarı"], fonk)()
    for bolge, deger in sozluk(s, "Bölge").items():
        assert deger == pytest.approx(beklenen[bolge])


def test_capraz_kontrol_ilk5_ve_yil(satis):
    s = calis(satis, islem="toplam", olcu="Satış Tutarı", boyut="Şehir", siralama={"yon": "azalan", "n": 5},
              filtreler=[{"sutun": "Tarih", "op": "yil==", "deger": 2024}])
    v = satis[satis["Tarih"].dt.year == 2024]
    beklenen = v.groupby("Şehir")["Satış Tutarı"].sum().sort_values(ascending=False).head(5)
    assert s.tablo["Şehir"].tolist() == beklenen.index.tolist()
    assert s.tablo["Toplam Satış Tutarı"].tolist() == pytest.approx(beklenen.tolist())


def test_capraz_kontrol_aylik(satis):
    s = calis(satis, islem="toplam", olcu="Satış Adedi", zaman={"sutun": "Tarih", "periyot": "ay"})
    beklenen = satis.groupby(satis["Tarih"].dt.to_period("M"))["Satış Adedi"].sum()
    assert len(s.tablo) == 24
    assert s.tablo["Toplam Satış Adedi"].sum() == satis["Satış Adedi"].sum()
    assert s.tablo["Toplam Satış Adedi"].tolist() == beklenen.tolist()


def test_ornek_komutlarin_beklenen_planlari_calisir(satis):
    """Etiketli komutlardaki bütün planlar (alternatifler dahil) hatasız çalışmalı."""
    import json
    for satir in (KOK / "eval" / "commands" / "satis.jsonl").read_text(encoding="utf-8").splitlines():
        kayit = json.loads(satir)
        for plan in [kayit["beklenen_plan"], *kayit.get("alternatif_planlar", [])]:
            calistir(satis, AnalizPlani.from_dict(plan))


def test_arasi_bitis_gunu_tam_dahil_saatli_sutunda():
    """Bitiş "2023-03-31" iken 2023-03-31 20:00 kaydı sayılır (karar 2026-12-09)."""
    import pandas as pd
    from data.executor import calistir
    from nlu.schema import AnalizPlani
    df = pd.DataFrame({"Tarih": pd.to_datetime(["2023-02-28 23:00", "2023-03-01 00:00", "2023-03-31 20:00",
                                                "2023-04-01 00:00"])})
    plan = AnalizPlani.from_dict({"islem": "sayim", "olcu": None, "olcu2": None, "boyut": None, "zaman": None,
                                  "filtreler": [{"sutun": "Tarih", "op": "arasi",
                                                 "deger": ["2023-03-01", "2023-03-31"]}], "siralama": None})
    assert calistir(df, plan).deger == 2
    plan.filtreler[0].deger = ["2023-03-01", "2023-03-31 12:00"]          # saat verilmişse o an sınırdır
    assert calistir(df, plan).deger == 1


def test_bos_grup_tek_bicim_ve_uyari():
    import numpy as np
    import pandas as pd
    from data.executor import BOS_GOSTERIM, calistir
    from nlu.schema import AnalizPlani
    df = pd.DataFrame({"Grup": ["A", "B", "C"], "Tutar": pd.array([10.0, 20.0, np.nan], dtype="Float64")})

    def plan(**k):
        d = {"islem": "toplam", "olcu": "Tutar", "olcu2": None, "boyut": None, "zaman": None, "filtreler": [],
             "siralama": None}
        d.update(k)
        return AnalizPlani.from_dict(d)
    r = calistir(df, plan(boyut="Grup"))
    assert r.tablo["Toplam Tutar"].dtype == "float64"                  # <NA> değil NaN: gösterimde BOS_GOSTERIM
    assert BOS_GOSTERIM in r.tablo.to_string(na_rep=BOS_GOSTERIM) and "<NA>" not in r.tablo.to_string(na_rep=BOS_GOSTERIM)
    assert any("1 grupta hesaplanacak değer yok" in u and ": C." in u for u in r.uyarilar)
    r = calistir(df, plan(filtreler=[{"sutun": "Grup", "op": "==", "deger": "C"}]))
    assert pd.isna(r.deger) and any("Hesaplanacak değer yok" in u for u in r.uyarilar)


# --- oran (pay): paydası 0 olan grup -------------------------------------------------------------------------
def _pay_tablosu():
    # Marmara'nın Tutar toplamı 0: Online payı 0/0, hesaplanamaz
    return pd.DataFrame({"Bölge": ["Ege", "Ege", "Marmara", "Marmara", "Akdeniz"],
                         "Kanal": ["Online", "Mağaza", "Online", "Mağaza", "Mağaza"],
                         "Tutar": [10.0, 30.0, 0.0, 0.0, 5.0]})


def test_pay_sifir_payda_uyarisiz_ve_okunur_not():
    import warnings
    p = AnalizPlani.from_dict({"islem": "toplam", "olcu": "Tutar", "boyut": "Bölge",
                               "pay": {"kosul": [{"sutun": "Kanal", "op": "==", "deger": "Online"}]}})
    with warnings.catch_warnings():
        warnings.simplefilter("error")                     # "invalid value encountered in divide" çıkmamalı
        r = calistir(_pay_tablosu(), p)
    oran = dict(zip(r.tablo["Bölge"], r.tablo.iloc[:, 1]))
    assert oran["Ege"] == 25.0 and oran["Akdeniz"] == 0.0
    assert math.isnan(oran["Marmara"])                     # değer aynı: boş (gösterimde —)
    assert any(u.startswith("1 grupta oran hesaplanamadı (—): bölünecek toplam 0") and u.endswith(": Marmara.")
               for u in r.uyarilar)
    assert not any("hesaplanacak değer yok" in u for u in r.uyarilar)


def test_pay_kosulsuz_toplam_sifir():
    import warnings
    t = pd.DataFrame({"Bölge": ["Ege", "Marmara"], "Tutar": [0.0, 0.0]})
    p = AnalizPlani.from_dict({"islem": "toplam", "olcu": "Tutar", "boyut": "Bölge", "pay": {"kosul": []}})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        r = calistir(t, p)
    assert r.tablo.iloc[:, 1].isna().all()
    assert any("2 grupta oran hesaplanamadı" in u for u in r.uyarilar)
