"""CSV / XLSX dosya okuma (İG-1).

Akış:
    1. Ön kontroller (var mı, boş mu, uzantı, boyut)
    2. CSV: kodlama tespiti -> ayraç tespiti -> satırlara bölme
       XLSX: dolu ilk sayfanın satırları
    3. Başlık satırı tespiti (üstteki rapor başlıkları / boş satırlar atlanır)
    4. Temizlik (boş satır/sütun, sütun adları, hücre boşlukları)
    5. Sayı biçimi tespiti (1.234,56 / 1,234.56) ve sayısal sütunların dönüştürülmesi.
       Biçim SÜTUN SÜTUN belirlenir: kamu verilerinde aynı dosyada iki biçim birlikte görülebiliyor
       (İBB doğalgaz verisi: "31,62" ve "1,053,017"). Dosya geneli yalnızca belirsiz sütunlarda kullanılır.
       "2020 (Ocak-Nisan)" gibi açıklamalı sayılar, sütunun çoğu düz sayıysa açıklama atılarak çevrilir.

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
_BINLIK = {",": re.compile(r"^[+-]?\d{1,3}(,\d{3})+$"), ".": re.compile(r"^[+-]?\d{1,3}(\.\d{3})+$")}
_SAYIMSI = re.compile(r"^[+-]?[\d.,]+$")                                  # yalnızca rakam ve ayırıcı
_ACIKLAMA = re.compile(r"\s*\([^()]*\)$")                          # "2020 (Ocak-Nisan)" -> "2020"
# Değerden sütun türü: sayının önündeki/arkasındaki işaret (birim). Anahtar küçük harf, değer gösterilecek birim.
# Yalnız bu listedekiler ayıklanır; "3+1", "2. kat", "3 yıldızlı" gibi değerler metin kalır.
_BIRIMLER = {
    "₺": "TL", "tl": "TL", "try": "TL", "$": "$", "us$": "$", "usd": "$", "€": "€", "eur": "€",
    "£": "£", "gbp": "£", "%": "%",
    "km": "km", "m": "m", "cm": "cm", "mm": "mm", "m²": "m²", "m2": "m²", "km²": "km²", "km2": "km²",
    "m³": "m³", "m3": "m³", "kg": "kg", "g": "g", "gr": "g", "ton": "ton", "lt": "L", "l": "L", "litre": "L",
    "ml": "mL", "kwh": "kWh", "mwh": "MWh", "kw": "kW", "mw": "MW", "km/sa": "km/sa", "km/h": "km/sa",
    "dk": "dk", "dakika": "dk", "sn": "sn", "saniye": "sn", "sa": "saat", "saat": "saat", "gün": "gün",
    "ay": "ay", "yıl": "yıl", "adet": "adet", "kişi": "kişi", "°c": "°C", "°": "°",
}
_ON_BIRIMLER = {"₺", "tl", "try", "$", "us$", "usd", "€", "eur", "£", "gbp", "%"}   # sayıdan önce gelebilenler
_KALIPLI_SAYI = re.compile(
    r"^(?P<i>[+-]?)\s*(?P<on>[^\d\s+-][^\d\s+-]*)?\s*(?P<sayi>[+-]?\d[\d.,\s]*)(?P<son>[^\d\s].*)?$"
)
_BOSLUKLU_BINLIK = re.compile(r"^[+-]?\d{1,3}(\s\d{3})+([.,]\d+)?$")      # 1 250 000 / 1 250,5
# Sayı sütununda "değer yok" anlamında yazılanlar (TÜİK: "-", "..", "x" gizli). Yalnız sayı sütununda boş sayılır.
_YER_TUTUCULAR = {"-", "–", "—", "..", "...", "x", "*", "yok", "bilinmiyor", "belirtilmemiş", "n/a", "na"}

_META_SAYFALAR = {"metadata", "meta data", "meta veri", "metaveri", "açıklama", "açıklamalar", "bilgi",
                  "readme", "notlar", "not", "kaynak", "kaynaklar", "info"}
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
    _sayilari_donustur(sonuc.df, sonuc.ondalik, sonuc.uyarilar)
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
            # İlk dolu sayfa; "Metadata", "Açıklama" gibi açıklama sayfaları başka dolu sayfa varsa atlanır
            dolu = [(ad, s) for ad in kitap.sheetnames if (s := _sayfa_satirlari(kitap[ad]))]
            dolu_sayfalar = [ad for ad, _ in dolu]
            veri = [(ad, s) for ad, s in dolu if ad.strip().casefold() not in _META_SAYFALAR] or dolu
            secilen, satirlar = veri[0] if veri else (None, [])
    finally:
        kitap.close()

    if secilen is None:
        raise VeriOkumaHatasi("Excel dosyasındaki sayfaların hepsi boş.")
    sonuc = YuklemeSonucu(df=pd.DataFrame(), sayfa=secilen)
    if len(dolu_sayfalar) > 1:
        sonuc.uyarilar.append(
            f"Dosyada {len(dolu_sayfalar)} dolu sayfa var; '{secilen}' sayfası okundu. "
            f"Diğerleri: {', '.join(a for a in dolu_sayfalar if a != secilen)}"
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
def _oy(h: str) -> str | None:
    """Hücre hangi biçime kesin işaret ediyor? ',' (1.234,5 / 2,5 / 1.053.017), '.' (1,234.5 / 2.5 /
    1,053,017) ya da None (1.234 gibi iki türlü okunabilen ya da ayırıcısız sayı)."""
    if _BELIRSIZ.match(h):
        return None
    if _SAYI_TR.match(h) and ("," in h or h.count(".") >= 2):
        return ","
    if _SAYI_EN.match(h) and ("." in h or h.count(",") >= 2):
        return "."
    return None


def _binlik_baskin(hucreler, ayirici: str) -> bool:
    """Ayırıcıyı içeren değerlerin %90'ından fazlası 3'lü gruplardan mı oluşuyor (8,456 / 90,872)?
    Gerçek ondalıklarda virgülden sonraki hane sayısı değişir (2,5 / 3,75); hep 3 hane binlik işaretidir.
    Böylece kaynaktaki tek tük bozuk değer ("31,62": 31,620'nin sıfırı düşmüş) bütün sütunu ondalık yapmaz."""
    ilgili = [h for h in hucreler if ayirici in h]
    return bool(ilgili) and sum(bool(_BINLIK[ayirici].match(h)) for h in ilgili) >= 0.9 * len(ilgili)


def _oylar(hucreler) -> Counter:
    """Bir sütunun biçim oyları. Ayırıcıların neredeyse hepsi 3'lü grupsa (8,456) ayırıcı binliktir:
    o ayırıcının ondalık oyları (bozuk "31,62") karşı biçimin oyuna dönüşür."""
    hucreler = [h for h in hucreler if isinstance(h, str)]
    oylar = Counter(o for h in hucreler if (o := _oy(h)))
    for ayirici, karsi in ((",", "."), (".", ",")):
        if oylar[ayirici] and _binlik_baskin(hucreler, ayirici):
            oylar[karsi] += oylar.pop(ayirici)
    return oylar


def _ondalik_tespit(df: pd.DataFrame) -> str:
    """Dosya genelindeki ondalık ayırıcı (belirsiz sütunlar için). Belirsiz '1.234' biçimi oy kullanmaz."""
    oylar = Counter()
    for c in df.columns:
        oylar += _oylar(df[c].head(1000).map(lambda h: _kalip_coz(h)[0] if isinstance(h, str) else h))
    return "," if oylar[","] > oylar["."] else "."


def _sayilari_donustur(df: pd.DataFrame, ondalik: str, uyarilar: list[str] | None = None) -> None:
    """Değerlerinin tamamı sayı olan metin sütunlarını sayıya çevirir (yerinde).

    Biçim sütun sütun belirlenir; sütunda kesin işaret yoksa dosya geneli (ondalik) kullanılır.
    Baştaki sıfırı olan sütunlar (posta kodu, telefon) metin olarak kalır.
    """
    uyarilar = uyarilar if uyarilar is not None else []
    for c in df.columns:
        dolu = df[c].dropna()
        if dolu.empty or not all(isinstance(h, str) for h in dolu):
            continue
        cozum = _kaliplari_coz(c, dolu, uyarilar)
        if cozum is None:
            continue
        dolu, birim, yer_tutucular = cozum
        oylar = _oylar(dolu.head(1000))
        if oylar[","] and oylar["."]:
            uyarilar.append(f"'{c}' sütununda iki farklı sayı biçimi var (1.234,5 ve 1,234.5); metin olarak bırakıldı.")
            continue
        sutun_ondalik = "," if oylar[","] else "." if oylar["."] else ondalik
        desen = _SAYI_TR if sutun_ondalik == "," else _SAYI_EN

        degerler = dolu
        aciklamali = [h for h in dolu if not desen.match(h) and desen.match(_ACIKLAMA.sub("", h))]
        if aciklamali and len(aciklamali) <= len(dolu) / 2:
            degerler = dolu.str.replace(_ACIKLAMA, "", regex=True)
        hatali = sorted({h for h in degerler if not desen.match(h)})
        n_hatali = sum(not desen.match(h) for h in degerler)
        # Tolerans yalnızca sayıya benzeyen bozuk değerlere ("31,62"), en fazla %5 (20 değerden az sütunda hiç).
        # Harf içeren değer ("29.Eyl": Excel'in tarihe çevirdiği koordinat) sütunun metin olduğunu gösterir.
        if n_hatali > int(0.05 * len(degerler)) or not all(_SAYIMSI.match(h) for h in hatali):
            continue
        if hatali:                               # birkaç bozuk değer: yanlış okumak yerine boş bırak
            degerler = degerler[degerler.map(lambda h: bool(desen.match(h)))]
        if any(len(h) > 1 and h.lstrip("+-")[0] == "0" and h.lstrip("+-")[1:2].isdigit() for h in degerler):
            continue

        if sutun_ondalik == ",":
            temiz = degerler.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
        else:
            temiz = degerler.str.replace(",", "", regex=False)
        sayilar = pd.to_numeric(temiz).reindex(df.index)
        if (sayilar.dropna() % 1 == 0).all():
            sayilar = sayilar.astype("Int64")
        df[c] = sayilar
        if birim:
            df.attrs.setdefault("birimler", {})[c] = birim
        if yer_tutucular:
            ornek = sorted(set(yer_tutucular))[:3]
            uyarilar.append(
                f"'{c}' sütunundaki {len(yer_tutucular)} değer ({', '.join(repr(o) for o in ornek)}) "
                "'değer yok' anlamında sayılıp boş bırakıldı."
            )
        if hatali:
            uyarilar.append(
                f"'{c}' sütununda sayı biçimine uymayan {n_hatali} değer boş bırakıldı "
                f"({', '.join(repr(h) for h in hatali[:3])}); kaynak dosyada hata olabilir."
            )
        if aciklamali and len(aciklamali) <= len(dolu) / 2:
            ornek = sorted(set(aciklamali))[:3]
            uyarilar.append(
                f"'{c}' sütunundaki açıklamalı değerler sayıya çevrildi ({', '.join(repr(o) for o in ornek)}); "
                "açıklama eksik dönem gibi önemli bir bilgi olabilir."
            )
        if sutun_ondalik != ondalik:
            uyarilar.append(f"'{c}' sütunu dosyanın genelinden farklı sayı biçiminde; sütunun kendi biçimiyle okundu.")


def _kucuk(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def _kalip_coz(h: str) -> tuple[str | None, str | None, bool]:
    """Tek hücre: (sayı metni, birim, yer tutucu mu).

    "₺1.250,00" -> ("1.250,00", "TL"); "%12,5" -> ("12,5", "%"); "1 250 000" -> ("1250000", None);
    ".." -> (None, None, True). Tanınmayan biçim olduğu gibi döner: ("3+1", None, False).
    """
    if _kucuk(h) in _YER_TUTUCULAR:
        return None, None, True
    m = _KALIPLI_SAYI.match(h)
    if not m:
        return h, None, False
    on, son = m["on"], m["son"]
    if on and son:
        return h, None, False
    birim = None
    if on or son:
        anahtar = _kucuk((on or son).strip())
        if anahtar not in _BIRIMLER or (on and anahtar not in _ON_BIRIMLER):
            return h, None, False
        birim = _BIRIMLER[anahtar]
    sayi = m["sayi"].strip()
    if any(k.isspace() for k in sayi):
        if not _BOSLUKLU_BINLIK.match(sayi):
            return h, None, False
        sayi = "".join(k for k in sayi if not k.isspace())
    if m["i"]:
        if sayi[0] in "+-":
            return h, None, False
        sayi = m["i"] + sayi
    return sayi, birim, False


def _kaliplari_coz(c: str, dolu: pd.Series, uyarilar: list[str]) -> tuple[pd.Series, str | None, list[str]] | None:
    """Sütundaki birim işaretlerini ve yer tutucuları ayıklar: (sayı metinleri, birim, yer tutucu değerler).

    Sütun sayı sütunu olamazsa None: değerlerin yarısı ya da fazlası yer tutucuysa, ya da birden çok birim
    varsa (km ve m: dönüştürerek toplamak yanlış sonuç verebilir; metin kalır, uyarı verilir).
    Sayıya çevirmenin geri kalan koşulları (_sayilari_donustur) değişmez.
    """
    cozumler = [_kalip_coz(h) for h in dolu]
    yer_tutucular = [h for h, (_, _, yer) in zip(dolu, cozumler) if yer]
    kalan = [(i, metin, birim) for i, (metin, birim, yer) in zip(dolu.index, cozumler) if not yer]
    if not kalan or len(yer_tutucular) >= len(dolu) / 2:
        return None
    birimler = sorted({b for _, _, b in kalan if b})
    if len(birimler) > 1:
        if all(_SAYIMSI.match(m) for _, m, _ in kalan):
            uyarilar.append(f"'{c}' sütununda farklı birimler var ({', '.join(birimler)}); "
                            "metin olarak bırakıldı.")
        return None
    temiz = pd.Series([m for _, m, _ in kalan], index=[i for i, _, _ in kalan], dtype=object)
    return temiz, (birimler[0] if birimler else None), yer_tutucular
