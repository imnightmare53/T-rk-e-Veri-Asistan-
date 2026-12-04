"""CSV / XLSX dosya okuma (İG-1).

Akış:
    1. Ön kontroller (var mı, boş mu, uzantı, boyut)
    2. CSV: kodlama tespiti -> ayraç tespiti -> satırlara bölme
       XLSX: dolu ilk sayfanın satırları
    3. Başlık satırı tespiti (üstteki rapor başlıkları / boş satırlar atlanır)
    4. Temizlik (boş satır/sütun, sütun adları, hücre boşlukları)
    5. Sayı biçimi tespiti (1.234,56 / 1,234.56) ve sayısal sütunların dönüştürülmesi

Tarih ayrıştırma ve sütun rolü (ölçü/boyut/...) burada YAPILMAZ: data/profiler.py'nin işi.
"""
from __future__ import annotations

import csv
import io
import math
import re
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

DESTEKLENEN_UZANTILAR = {".csv", ".txt", ".xlsx"}
KODLAMALAR = ("utf-8-sig", "utf-8", "cp1254")  # sıra önemli: cp1254 her baytı çözer, en sonda
AYRACLAR = (",", ";", "\t", "|")
MAKS_BOYUT = 200 * 1024 * 1024
EKSIK_DEGERLER = {"", "na", "n/a", "nan", "null", "none", "-"}

_SAYI_TR = re.compile(r"^[+-]?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$")    # 1.234,56
_SAYI_EN = re.compile(r"^[+-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$")    # 1,234.56
_BELIRSIZ = re.compile(r"^[+-]?\d{1,3}[.,]\d{3}$")                 # 1.234 / 1,234: iki türlü de okunur
_TARIH = re.compile(r"^\d{1,4}[-./]\d{1,2}[-./]\d{1,4}")
_BOZUK_KARAKTER = re.compile(r"Ã[\x80-\xbf]|Ä[±°]|Å[\x9f\x9eŸž]")  # UTF-8'in yanlış çözülmesi


class VeriOkumaHatasi(Exception):
    """Dosya okunamadığında fırlatılır. Mesajı doğrudan kullanıcıya gösterilebilir."""


@dataclass
class YuklemeSonucu:
    df: pd.DataFrame
    kodlama: str | None = None        # xlsx'te None
    ayrac: str | None = None          # xlsx'te None
    ondalik: str = "."                # "." veya ","
    sayfa: str | None = None          # xlsx'te okunan sayfa
    baslik_satiri: int = 0            # 0 tabanlı
    uyarilar: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Dışarıya açık fonksiyon
# ---------------------------------------------------------------------------
def yukle(yol: str | Path, *, sayfa: str | None = None) -> YuklemeSonucu:
    """CSV/XLSX dosyasını okur, temizler ve YuklemeSonucu döndürür."""
    yol = Path(yol)
    _on_kontrol(yol)

    if yol.suffix.lower() == ".xlsx":
        satirlar, sonuc = _xlsx_oku(yol, sayfa)
    else:
        satirlar, sonuc = _csv_oku(yol)

    sonuc.df, sonuc.baslik_satiri = _tablo_olustur(satirlar, sonuc.uyarilar)
    sonuc.ondalik = _ondalik_tespit(sonuc.df)
    _sayilari_donustur(sonuc.df, sonuc.ondalik)
    return sonuc


# ---------------------------------------------------------------------------
# 1. Ön kontroller
# ---------------------------------------------------------------------------
def _on_kontrol(yol: Path) -> None:
    if not yol.is_file():
        raise VeriOkumaHatasi(f"Dosya bulunamadı: {yol}")
    uzanti = yol.suffix.lower()
    if uzanti == ".xls":
        raise VeriOkumaHatasi(
            "Eski Excel biçimi (.xls) desteklenmiyor. Excel'de 'Farklı Kaydet → .xlsx' ile kaydedip tekrar deneyin."
        )
    if uzanti not in DESTEKLENEN_UZANTILAR:
        raise VeriOkumaHatasi(f"Desteklenmeyen dosya türü: {uzanti or '(uzantısız)'}. Lütfen .xlsx veya .csv kullanın.")
    boyut = yol.stat().st_size
    if boyut == 0:
        raise VeriOkumaHatasi("Dosya boş.")
    if boyut > MAKS_BOYUT:
        raise VeriOkumaHatasi(f"Dosya çok büyük ({boyut / 2**20:.0f} MB). En fazla {MAKS_BOYUT // 2**20} MB desteklenir.")


# ---------------------------------------------------------------------------
# 2a. CSV
# ---------------------------------------------------------------------------
def _csv_oku(yol: Path) -> tuple[list[list[Any]], YuklemeSonucu]:
    ham = yol.read_bytes()
    metin, kodlama = _kodlama_coz(ham)
    sonuc = YuklemeSonucu(df=pd.DataFrame(), kodlama=kodlama)

    if _BOZUK_KARAKTER.search(metin[:65536]):
        sonuc.uyarilar.append(
            "Türkçe karakterler bozuk görünüyor (ör. 'Ã¼', 'ÅŸ'). Dosya kaydedilirken kodlama hatası yapılmış olabilir."
        )

    sonuc.ayrac = _ayrac_tespit(metin)
    satirlar = list(csv.reader(io.StringIO(metin, newline=""), delimiter=sonuc.ayrac))
    return satirlar, sonuc


def _kodlama_coz(ham: bytes) -> tuple[str, str]:
    if ham.startswith(b"\xef\xbb\xbf"):
        return ham.decode("utf-8-sig"), "utf-8-sig"
    for kodlama in KODLAMALAR[1:]:
        try:
            return ham.decode(kodlama), kodlama
        except UnicodeDecodeError:
            continue
    raise VeriOkumaHatasi("Dosyanın karakter kodlaması tanınamadı (UTF-8 veya Windows-1254 bekleniyor).")


def _ayrac_tespit(metin: str, ornek_satir: int = 20) -> str:
    """Her satırda aynı sayıda alan üreten ayracı seçer. Tırnak içi karakterler sayılmaz."""
    ornek = [s for s in metin.splitlines()[: ornek_satir * 2] if s.strip()][:ornek_satir]
    if not ornek:
        return ","
    en_iyi, en_iyi_puan = ",", (0.0, 0)
    for ayrac in AYRACLAR:
        alan_sayilari = [len(r) for r in csv.reader(ornek, delimiter=ayrac)]
        en_sik, tekrar = Counter(alan_sayilari).most_common(1)[0]
        if en_sik <= 1:
            continue
        puan = (tekrar / len(alan_sayilari), en_sik)  # önce tutarlılık, sonra alan sayısı
        if puan > en_iyi_puan:
            en_iyi, en_iyi_puan = ayrac, puan
    return en_iyi


# ---------------------------------------------------------------------------
# 2b. XLSX
# ---------------------------------------------------------------------------
def _xlsx_oku(yol: Path, sayfa: str | None) -> tuple[list[list[Any]], YuklemeSonucu]:
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        kitap = load_workbook(yol, read_only=True, data_only=True)
    except (zipfile.BadZipFile, InvalidFileException, KeyError, OSError) as e:
        raise VeriOkumaHatasi("Excel dosyası açılamadı; dosya bozuk veya parola korumalı olabilir.") from e

    try:
        if sayfa is not None:
            if sayfa not in kitap.sheetnames:
                raise VeriOkumaHatasi(f"'{sayfa}' adlı sayfa yok. Mevcut sayfalar: {', '.join(kitap.sheetnames)}")
            secilen, satirlar = sayfa, _sayfa_satirlari(kitap[sayfa])
            dolu_sayfalar = [sayfa]
        else:
            dolu_sayfalar, secilen, satirlar = [], None, []
            for ad in kitap.sheetnames:
                s = _sayfa_satirlari(kitap[ad])
                if s:
                    dolu_sayfalar.append(ad)
                    if secilen is None:
                        secilen, satirlar = ad, s
    finally:
        kitap.close()

    if secilen is None:
        raise VeriOkumaHatasi("Excel dosyasındaki sayfaların hepsi boş.")
    sonuc = YuklemeSonucu(df=pd.DataFrame(), sayfa=secilen)
    if len(dolu_sayfalar) > 1:
        sonuc.uyarilar.append(
            f"Dosyada {len(dolu_sayfalar)} dolu sayfa var; '{secilen}' sayfası okundu. Diğerleri: {', '.join(dolu_sayfalar[1:])}"
        )
    return satirlar, sonuc


def _sayfa_satirlari(ws) -> list[list[Any]]:
    satirlar = [list(r) for r in ws.iter_rows(values_only=True)]
    return satirlar if any(not _bos_mu(h) for r in satirlar for h in r) else []


# ---------------------------------------------------------------------------
# 3-4. Başlık tespiti ve temizlik
# ---------------------------------------------------------------------------
def _tablo_olustur(satirlar: list[list[Any]], uyarilar: list[str]) -> tuple[pd.DataFrame, int]:
    satirlar = [[_hucre_temizle(h) for h in r] for r in satirlar]
    baslik_i = _baslik_satiri_bul(satirlar)
    if baslik_i > 0:
        uyarilar.append(f"Başlık {baslik_i + 1}. satırda bulundu; üstteki {baslik_i} satır atlandı.")

    genislik = max((len(r) for r in satirlar[baslik_i:]), default=0)
    duzgun = [r + [None] * (genislik - len(r)) for r in satirlar[baslik_i:]]
    if len(duzgun) < 2:
        raise VeriOkumaHatasi("Dosyada başlık satırının altında veri bulunamadı.")

    df = pd.DataFrame(duzgun[1:], columns=range(genislik))
    basliklar = duzgun[0]

    bos_sutun = [c for c in df.columns if df[c].isna().all() and _bos_mu(basliklar[c])]
    bos_satir = int(df.isna().all(axis=1).sum())
    df = df.drop(columns=bos_sutun).dropna(how="all").reset_index(drop=True)
    if bos_sutun:
        uyarilar.append(f"{len(bos_sutun)} boş sütun silindi.")
    if bos_satir:
        uyarilar.append(f"{bos_satir} boş satır silindi.")
    if df.empty:
        raise VeriOkumaHatasi("Dosyada veri bulunamadı.")

    df.columns = _sutun_adlari([basliklar[c] for c in df.columns], list(df.columns))
    return df.infer_objects(), baslik_i


def _hucre_temizle(h: Any) -> Any:
    if isinstance(h, str):
        h = h.strip()
        return None if h.lower() in EKSIK_DEGERLER else h
    if isinstance(h, float) and math.isnan(h):
        return None
    return h


def _bos_mu(h: Any) -> bool:
    return h is None or (isinstance(h, str) and not h.strip())


def _metin_mi(h: Any) -> bool:
    """Hücre 'sayı/tarih değil, metin' mi? (başlık satırı tespiti için)"""
    if not isinstance(h, str):
        return False
    return not (_SAYI_TR.match(h) or _SAYI_EN.match(h) or _TARIH.match(h))


def _baslik_satiri_bul(satirlar: list[list[Any]], aranacak: int = 10) -> int:
    """Üstteki rapor başlıklarını / boş satırları atlayıp gerçek başlık satırını bulur.

    Başlık = ilk 10 satır içinde, tablonun olağan genişliğinin en az %60'ı (ve en az 2 hücresi)
    dolu, en az bir metin hücresi olan ilk satır. %60: başlığı eksik birkaç sütun olsa da
    gerçek başlık seçilsin; tek hücrelik rapor başlıkları ("2024 Satış Raporu") elensin.
    """
    doluluk = [sum(not _bos_mu(h) for h in r) for r in satirlar[:50]]
    sayimlar = Counter(d for d in doluluk if d > 0)
    if not sayimlar:
        return 0
    genislik = sayimlar.most_common(1)[0][0]
    esik = min(genislik, max(2, math.ceil(0.6 * genislik)))
    for i, r in enumerate(satirlar[:aranacak]):
        if doluluk[i] >= esik and any(_metin_mi(h) for h in r):
            return i
    return 0


def _sutun_adlari(basliklar: list[Any], konumlar: list[int]) -> list[str]:
    adlar, goruldu = [], Counter()
    for b, konum in zip(basliklar, konumlar):
        if isinstance(b, float) and b.is_integer():
            b = int(b)  # Excel'de 2024 -> 2024.0 gelir
        ad = " ".join(str(b).split()) if not _bos_mu(b) else ""
        if not ad or ad.startswith("Unnamed:"):
            ad = f"Sütun {konum + 1}"
        goruldu[ad] += 1
        adlar.append(ad if goruldu[ad] == 1 else f"{ad} ({goruldu[ad]})")
    return adlar


# ---------------------------------------------------------------------------
# 5. Sayı biçimi
# ---------------------------------------------------------------------------
def _metin_hucreleri(df: pd.DataFrame, en_fazla: int = 1000):
    for c in df.columns:
        for h in df[c].head(en_fazla):
            if isinstance(h, str):
                yield h


def _ondalik_tespit(df: pd.DataFrame) -> str:
    """Dosya genelinde ondalık ayırıcıyı belirler. Belirsiz '1.234' biçimi oy kullanmaz."""
    tr = en = 0
    for h in _metin_hucreleri(df):
        if _BELIRSIZ.match(h):
            continue
        if "," in h and _SAYI_TR.match(h):
            tr += 1
        elif "." in h and _SAYI_EN.match(h):
            en += 1
    return "," if tr > en else "."


def _sayilari_donustur(df: pd.DataFrame, ondalik: str) -> None:
    """Değerlerinin tamamı sayı olan metin sütunlarını sayıya çevirir (yerinde).

    Baştaki sıfırı olan sütunlar (posta kodu, telefon) metin olarak kalır.
    """
    desen = _SAYI_TR if ondalik == "," else _SAYI_EN
    for c in df.columns:
        dolu = df[c].dropna()
        if dolu.empty or not all(isinstance(h, str) for h in dolu):
            continue
        if not all(desen.match(h) for h in dolu):
            continue
        if any(len(h) > 1 and h.lstrip("+-")[0] == "0" and h.lstrip("+-")[1:2].isdigit() for h in dolu):
            continue
        if ondalik == ",":
            temiz = df[c].str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
        else:
            temiz = df[c].str.replace(",", "", regex=False)
        sayilar = pd.to_numeric(temiz)
        if (sayilar.dropna() % 1 == 0).all():
            sayilar = sayilar.astype("Int64")
        df[c] = sayilar
