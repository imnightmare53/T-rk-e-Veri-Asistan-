"""data/loader.py testleri. Test dosyaları tmp_path içinde test sırasında üretilir."""
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import Workbook

from data.loader import VeriOkumaHatasi, yukle

KOK = Path(__file__).resolve().parent.parent

BASLIK = ["Şehir", "Bölge", "Satış Tutarı", "Adet"]
SATIRLAR = [
    ["İstanbul", "Marmara", 1234.5, 3],
    ["Iğdır", "Doğu Anadolu", 99.9, 1],
    ["İzmir, Konak", "Ege", 10.0, 2],
]


def _csv_yaz(yol: Path, ayrac=",", kodlama="utf-8", ondalik=".", binlik=False) -> Path:
    def bicimle(h):
        if isinstance(h, float):
            s = f"{h:,.2f}" if binlik else f"{h:.2f}"          # 1,234.50
            if ondalik == ",":
                s = s.replace(",", "#").replace(".", ",").replace("#", ".")  # 1.234,50
            return s
        return str(h)

    def satir(hucreler):
        out = []
        for h in map(bicimle, hucreler):
            out.append(f'"{h}"' if ayrac in h else h)
        return ayrac.join(out)

    metin = "\n".join([satir(BASLIK)] + [satir(r) for r in SATIRLAR]) + "\n"
    yol.write_bytes(metin.encode(kodlama))
    return yol


def _beklenen_kontrol(df: pd.DataFrame):
    assert list(df.columns) == BASLIK
    assert df["Şehir"].tolist() == ["İstanbul", "Iğdır", "İzmir, Konak"]
    assert df["Satış Tutarı"].tolist() == pytest.approx([1234.5, 99.9, 10.0])
    assert df["Adet"].tolist() == [3, 1, 2]


# --- kodlama ---------------------------------------------------------------
@pytest.mark.parametrize("kodlama", ["utf-8", "utf-8-sig", "cp1254"])
def test_kodlamalar_ayni_sonucu_verir(tmp_path, kodlama):
    sonuc = yukle(_csv_yaz(tmp_path / "v.csv", kodlama=kodlama))
    assert sonuc.kodlama == kodlama
    _beklenen_kontrol(sonuc.df)


def test_bozuk_turkce_karakter_uyarisi(tmp_path):
    yol = tmp_path / "v.csv"
    yol.write_text("Şehir,Adet\nİstanbul,1\n", encoding="utf-8")
    bozuk = yol.read_bytes().decode("latin-1").encode("utf-8")  # çift kodlanmış dosya: Şehir -> Åžehir
    yol.write_bytes(bozuk)
    sonuc = yukle(yol)
    assert any("bozuk" in u for u in sonuc.uyarilar)


# --- ayraç ve ondalık ------------------------------------------------------
@pytest.mark.parametrize("ayrac", [",", ";", "\t", "|"])
def test_ayraclar_ayni_sonucu_verir(tmp_path, ayrac):
    sonuc = yukle(_csv_yaz(tmp_path / "v.csv", ayrac=ayrac))
    assert sonuc.ayrac == ayrac
    _beklenen_kontrol(sonuc.df)


def test_turkce_ondalik_ve_binlik(tmp_path):
    sonuc = yukle(_csv_yaz(tmp_path / "v.csv", ayrac=";", ondalik=",", binlik=True, kodlama="cp1254"))
    assert (sonuc.ayrac, sonuc.ondalik) == (";", ",")
    _beklenen_kontrol(sonuc.df)


def test_ingilizce_binlik(tmp_path):
    sonuc = yukle(_csv_yaz(tmp_path / "v.csv", binlik=True))
    assert sonuc.ondalik == "."
    _beklenen_kontrol(sonuc.df)


def test_bastaki_sifir_metin_kalir(tmp_path):
    yol = tmp_path / "v.csv"
    yol.write_text("Posta Kodu,Nüfus\n06100,500\n34000,700\n", encoding="utf-8")
    df = yukle(yol).df
    assert df["Posta Kodu"].tolist() == ["06100", "34000"]
    assert df["Nüfus"].tolist() == [500, 700]


def test_eksik_degerler(tmp_path):
    yol = tmp_path / "v.csv"
    yol.write_text("Şehir,Adet\nAnkara,5\nKonya,\nRize,-\nBursa,NA\n", encoding="utf-8")
    df = yukle(yol).df
    assert df["Adet"].isna().tolist() == [False, True, True, True]
    assert str(df["Adet"].dtype) == "Int64"


# --- başlık ve temizlik ----------------------------------------------------
def test_xlsx_ustte_rapor_basligi(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Rapor"
    ws.append(["2024 Satış Raporu"])
    ws.append([])
    ws.append(BASLIK)
    for r in SATIRLAR:
        ws.append(r)
    wb.save(tmp_path / "v.xlsx")

    sonuc = yukle(tmp_path / "v.xlsx")
    assert (sonuc.sayfa, sonuc.baslik_satiri) == ("Rapor", 2)
    assert any("Başlık 3. satırda" in u for u in sonuc.uyarilar)
    _beklenen_kontrol(sonuc.df)


def test_xlsx_bos_sayfa_atlanir_ve_sayfa_secimi(tmp_path):
    wb = Workbook()
    wb.active.title = "Boş"
    ws = wb.create_sheet("Veri")
    ws.append(BASLIK)
    for r in SATIRLAR:
        ws.append(r)
    ws2 = wb.create_sheet("Diğer")
    ws2.append(["A", "B"])
    ws2.append([1, 2])
    wb.save(tmp_path / "v.xlsx")

    sonuc = yukle(tmp_path / "v.xlsx")
    assert sonuc.sayfa == "Veri"
    assert any("2 dolu sayfa" in u for u in sonuc.uyarilar)
    _beklenen_kontrol(sonuc.df)

    assert yukle(tmp_path / "v.xlsx", sayfa="Diğer").df.columns.tolist() == ["A", "B"]
    with pytest.raises(VeriOkumaHatasi, match="Mevcut sayfalar"):
        yukle(tmp_path / "v.xlsx", sayfa="Yok")


def test_baslik_eksik_sutunlar_olsa_da_bulunur(tmp_path):
    yol = tmp_path / "v.csv"
    yol.write_text("Şehir,Bölge,,Adet,,Fiyat,Yıl\n"
                   "Ankara,İç Anadolu,x,5,y,10,2024\n"
                   "Rize,Karadeniz,z,3,t,20,2023\n", encoding="utf-8")
    sonuc = yukle(yol)
    assert sonuc.baslik_satiri == 0
    assert sonuc.df.columns.tolist() == ["Şehir", "Bölge", "Sütun 3", "Adet", "Sütun 5", "Fiyat", "Yıl"]


def test_temizlik(tmp_path):
    yol = tmp_path / "v.csv"
    yol.write_text("  Şehir  , Fiyat ,,Fiyat\n"
                   " Ankara ,10,,11\n"
                   ",,,\n"
                   "Rize,20,,21\n", encoding="utf-8")
    sonuc = yukle(yol)
    df = sonuc.df
    assert df.columns.tolist() == ["Şehir", "Fiyat", "Fiyat (2)"]
    assert df["Şehir"].tolist() == ["Ankara", "Rize"]
    assert "1 boş sütun silindi." in sonuc.uyarilar
    assert "1 boş satır silindi." in sonuc.uyarilar


# --- hatalar ---------------------------------------------------------------
def test_olmayan_dosya(tmp_path):
    with pytest.raises(VeriOkumaHatasi, match="bulunamadı"):
        yukle(tmp_path / "yok.csv")


def test_bos_dosya(tmp_path):
    (tmp_path / "v.csv").write_bytes(b"")
    with pytest.raises(VeriOkumaHatasi, match="boş"):
        yukle(tmp_path / "v.csv")


def test_xls_reddedilir(tmp_path):
    (tmp_path / "v.xls").write_bytes(b"x")
    with pytest.raises(VeriOkumaHatasi, match=r"\.xlsx"):
        yukle(tmp_path / "v.xls")


def test_bozuk_xlsx(tmp_path):
    (tmp_path / "v.xlsx").write_bytes(b"bu bir excel degil")
    with pytest.raises(VeriOkumaHatasi, match="açılamadı"):
        yukle(tmp_path / "v.xlsx")


def test_sadece_baslik(tmp_path):
    (tmp_path / "v.csv").write_text("Şehir,Adet\n", encoding="utf-8")
    with pytest.raises(VeriOkumaHatasi, match="veri bulunamadı"):
        yukle(tmp_path / "v.csv")


# --- gerçek örnek veri -----------------------------------------------------
def test_ornek_satis_verisi():
    sonuc = yukle(KOK / "eval" / "datasets" / "satis.csv")
    assert sonuc.df.shape == (300, 7)
    assert sonuc.uyarilar == []
    assert str(sonuc.df["Satış Adedi"].dtype) == "Int64"
    assert sonuc.df["Satış Tutarı"].dtype == "float64"


# --- gerçek kamu verisinden çıkan durumlar (İBB açık veri) ---------------------------
def _tsv(yol: Path, satirlar: list[list[str]]) -> Path:
    """Sekmeyle ayrılmış dosya; ayraç tespit edilebilsin diye başa bir sıra numarası sütunu eklenir."""
    satirlar = [["no", *satirlar[0]]] + [[str(i), *r] for i, r in enumerate(satirlar[1:], 1)]
    yol.write_text("\n".join("\t".join(r) for r in satirlar), encoding="utf-8")
    return yol


def test_sayi_bicimi_sutun_sutun(tmp_path):
    # aynı dosyada Türkçe ondalık ("2,5") ve İngilizce binlik ("1,053,017") birlikte
    satirlar = [["oran", "tuketim"]] + [[f"{i},5", f"{i},053,017"] for i in range(1, 6)]
    sonuc = yukle(_tsv(tmp_path / "v.csv", satirlar))
    assert sonuc.df["oran"].tolist() == [1.5, 2.5, 3.5, 4.5, 5.5]
    assert sonuc.df["tuketim"].tolist() == [1053017, 2053017, 3053017, 4053017, 5053017]


def test_birden_cok_binlik_grubu_kesin_ingilizce(tmp_path):
    satirlar = [["a"]] + [["1,053,017"], ["12,355,235"]]
    assert yukle(_tsv(tmp_path / "v.csv", satirlar)).df["a"].tolist() == [1053017, 12355235]


def test_binlik_baskin_sutunda_bozuk_deger_bos_birakilir(tmp_path):
    # İBB doğalgaz verisi: "31,62" kaynakta bozuk (31,620). Sütun ondalık sanılırsa 8,456 abone 8,456 olurdu
    degerler = [f"{i},{i * 7 % 1000:03d}" for i in range(1, 40)] + ["31,62"]
    sonuc = yukle(_tsv(tmp_path / "v.csv", [["abone"]] + [[d] for d in degerler]))
    s = sonuc.df["abone"]
    assert s.iloc[0] == 1007 and pd.isna(s.iloc[-1])
    assert any("31,62" in u and "boş bırakıldı" in u for u in sonuc.uyarilar)


def test_gercek_ondalik_sutun_binlik_sanilmaz(tmp_path):
    # hane sayısı değişen virgüller ondalıktır (2,5 / 3,75 / 1,125)
    satirlar = [["fiyat"], ["2,5"], ["3,75"], ["1,125"], ["10,2"]]
    assert yukle(_tsv(tmp_path / "v.csv", satirlar)).df["fiyat"].tolist() == [2.5, 3.75, 1.125, 10.2]


def test_kucuk_sutunda_bozuk_degere_tolerans_yok(tmp_path):
    satirlar = [["kod"], ["5"], ["abc"], ["7"]]
    assert yukle(_tsv(tmp_path / "v.csv", satirlar)).df["kod"].tolist() == ["5", "abc", "7"]


def test_aciklamali_yil(tmp_path):
    satirlar = [["yil", "tuketim"], ["2019", "10"], ["2019", "12"], ["2020 (Ocak-Nisan)", "4"]]
    sonuc = yukle(_tsv(tmp_path / "v.csv", satirlar))
    assert sonuc.df["yil"].tolist() == [2019, 2019, 2020]
    assert any("Ocak-Nisan" in u for u in sonuc.uyarilar)     # eksik dönem bilgisi kaybolmasın


def test_cogunlugu_aciklamali_sutun_metin_kalir(tmp_path):
    satirlar = [["donem"], ["2019 (1. yarı)"], ["2019 (2. yarı)"], ["2020"]]
    assert yukle(_tsv(tmp_path / "v.csv", satirlar)).df["donem"].tolist() == ["2019 (1. yarı)", "2019 (2. yarı)", "2020"]


def test_xlsx_metadata_sayfasi_atlanir(tmp_path):
    wb = Workbook()
    meta = wb.active
    meta.title = "Metadata"
    meta.append(["İsim", "Açıklama"])
    meta.append(["Kategori", "Güvenlik"])
    veri = wb.create_sheet("Yangın Sayıları")
    veri.append(["Yıl", "Yangın Sayısı"])
    veri.append([2019, 120])
    wb.save(tmp_path / "v.xlsx")
    sonuc = yukle(tmp_path / "v.xlsx")
    assert sonuc.sayfa == "Yangın Sayıları"
    assert any("Metadata" in u for u in sonuc.uyarilar)


def test_xlsx_yalnizca_metadata_varsa_o_okunur(tmp_path):
    wb = Workbook()
    wb.active.title = "Metadata"
    wb.active.append(["A", "B"])
    wb.active.append(["x", "y"])
    wb.save(tmp_path / "v.xlsx")
    assert yukle(tmp_path / "v.xlsx").sayfa == "Metadata"


def test_harf_iceren_bozuk_deger_toleransa_girmez(tmp_path):
    # İBB raylı sistem: koordinatların bir kısmı Excel'de tarihe dönmüş ("29.Eyl"); sütun sayıya çevrilmemeli
    degerler = ["289.343.888.888.889"] * 30 + ["29.Eyl"]
    assert yukle(_tsv(tmp_path / "v.csv", [["boylam"]] + [[d] for d in degerler])).df["boylam"].iloc[-1] == "29.Eyl"



# --- gerçek veri setleri (eval/datasets, İBB) ------------------------------------------
VERI = KOK / "eval" / "datasets"


def test_ibb_dogalgaz_musteri():
    sonuc = yukle(VERI / "ibb_dogalgaz_musteri.csv")
    df = sonuc.df
    assert (sonuc.kodlama, sonuc.ayrac) == ("cp1254", "\t")
    assert df["gaz_tuketimi"].iloc[0] == 1053017                  # İngilizce binlik
    assert df["gaz_abone_sayisi"].max() > 100_000                 # 90,872 -> 90872 (ondalık sanılmadı)
    assert set(df["yil"].dropna()) == set(range(2010, 2021))      # "2020 (Ocak-Nisan)" -> 2020
    assert any("Ocak-Nisan" in u for u in sonuc.uyarilar)
    assert any("31,62" in u or "boş bırakıldı" in u for u in sonuc.uyarilar)


def test_ibb_dogalgaz_aylik():
    sonuc = yukle(VERI / "ibb_dogalgaz_aylik.xlsx")
    assert sonuc.df.columns.tolist() == ["Yıl", "Ay No", "İlçe", "Dogalgaz Tüketim Miktarı (m3)"]
    assert len(sonuc.df) == 3900


def test_ibb_muze_genis_bicim():
    df = yukle(VERI / "ibb_muze_ziyaretci.xlsx").df
    assert df.columns.tolist() == ["Müze Adı", "2021", "2022", "2023", "2024", "2025"]
    assert len(df) == 39


# --- değerden sütun türü: birim işaretli sayılar, boşluklu binlik, yer tutucular ---------------
@pytest.mark.parametrize("degerler, beklenen, birim", [
    (["₺1.250,00", "₺980,50", "₺12.000,00"], [1250.0, 980.5, 12000.0], "TL"),
    (["1.250,5 TL", "980 TL", "12.000 TL"], [1250.5, 980.0, 12000.0], "TL"),
    (["₺1.250.000", "300 TL", "45 TRY"], [1250000, 300, 45], "TL"),             # ₺, TL, TRY aynı birim
    (["$3,400.50", "$12.25", "$1,000.00"], [3400.5, 12.25, 1000.0], "$"),
    (["€12", "€7,5", "€3"], [12.0, 7.5, 3.0], "€"),
    (["₺-5", "-₺2,5", "₺10"], [-5.0, -2.5, 10.0], "TL"),                # eksi işaret iki yerde de
    (["%12,5", "%3", "%40,25"], [12.5, 3.0, 40.25], "%"),                # yüzde 12,5 -> 12.5 (0.125 değil)
    (["12,5%", "-%3", "40,25 %"], [12.5, -3.0, 40.25], "%"),
    (["3,5 km", "12 km", "0,8 km"], [3.5, 12.0, 0.8], "km"),
    (["45 m²", "120 m2", "80 m²"], [45, 120, 80], "m²"),
    (["30 dk", "45 dk", "5 DK"], [30, 45, 5], "dk"),
    (["12 kişi", "5 KİŞİ", "8 kişi"], [12, 5, 8], "kişi"),
    (["1 250 000", "980 500", "12"], [1250000, 980500, 12], None),       # boşluklu binlik
    (["1 250,5", "3,25", "7"], [1250.5, 3.25, 7.0], None),          # bölünmez boşluk
    (["150 TL", "300", "75"], [150, 300, 75], "TL"),                     # birimsiz değerler de olabilir
])
def test_birimli_sayilar(tmp_path, degerler, beklenen, birim):
    sonuc = yukle(_tsv(tmp_path / "v.csv", [["deger"]] + [[d] for d in degerler]))
    assert sonuc.df["deger"].tolist() == beklenen
    assert sonuc.df.attrs.get("birimler", {}).get("deger") == birim


@pytest.mark.parametrize("degerler", [
    ["3+1", "2+1", "4+1"],                      # oda sayısı
    ["2. kat", "5. kat", "1. kat"],
    ["1-2 gün", "3 gün", "5 gün"],             # aralık
    ["3 yıldızlı", "5 yıldızlı", "4 yıldızlı"],  # listede olmayan birim
    ["34100", "06420", "35210"],                # posta kodu (baştaki sıfır)
    ["TL 100 TL", "5", "6"],
])
def test_birimli_sayiya_benzeyen_metinler_metin_kalir(tmp_path, degerler):
    sonuc = yukle(_tsv(tmp_path / "v.csv", [["deger"]] + [[d] for d in degerler]))
    assert sonuc.df["deger"].tolist() == degerler
    assert "deger" not in sonuc.df.attrs.get("birimler", {})


def test_farkli_birimler_metin_kalir_ve_uyarilir(tmp_path):
    degerler = ["3 km", "500 m", "2 km"]
    sonuc = yukle(_tsv(tmp_path / "v.csv", [["mesafe"]] + [[d] for d in degerler]))
    assert sonuc.df["mesafe"].tolist() == degerler
    assert any("farklı birimler" in u and "km" in u and "m)" in u for u in sonuc.uyarilar)


def test_yer_tutucular_bos_sayilir_ve_uyarilir(tmp_path):
    degerler = ["1.250.000", "..", "980", "x", "1.100", "yok", "730", "455", "12"]
    sonuc = yukle(_tsv(tmp_path / "v.csv", [["nufus"]] + [[d] for d in degerler]))
    s = sonuc.df["nufus"]
    assert s.dropna().tolist() == [1250000, 980, 1100, 730, 455, 12]
    assert s.isna().sum() == 3
    assert any("3 değer" in u and "'..'" in u and "boş bırakıldı" in u for u in sonuc.uyarilar)


def test_yer_tutucu_cogunluktaysa_sutun_metin_kalir(tmp_path):
    degerler = ["yok", "yok", "3", "yok"]
    sonuc = yukle(_tsv(tmp_path / "v.csv", [["cocuk"]] + [[d] for d in degerler]))
    assert sonuc.df["cocuk"].tolist() == degerler


def test_yer_tutucu_sayi_olmayan_sutunda_dokunulmaz(tmp_path):
    degerler = ["var", "yok", "var"]
    sonuc = yukle(_tsv(tmp_path / "v.csv", [["engel"]] + [[d] for d in degerler]))
    assert sonuc.df["engel"].tolist() == degerler


def test_birimli_turkce_ondalik_dosya_genelini_belirler(tmp_path):
    # belirsiz "1.250" sütunu, birimli sütunlardaki kesin Türkçe biçime göre okunur
    satirlar = [["fiyat", "adet"], ["₺1.250,50", "1.250"], ["₺3,75", "2.000"], ["₺10,00", "3.500"]]
    sonuc = yukle(_tsv(tmp_path / "v.csv", satirlar))
    assert sonuc.ondalik == ","
    assert sonuc.df["adet"].tolist() == [1250, 2000, 3500]
