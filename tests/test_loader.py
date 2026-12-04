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
