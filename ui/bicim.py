"""Türkçe sayı ve tarih biçimi: 1.269.024 TL, 5.513,76, 05.03.2024, "Oca 2023 – Ara 2024"."""
from __future__ import annotations

import math
from datetime import date, datetime
from typing import Any

import pandas as pd

AY_KISA = ("Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara")


def sayi(x: Any, basamak: int = 2, birim: str = "") -> str:
    """Türkçe sayı: binlik ayırıcı nokta, ondalık virgül; `basamak` haneye yuvarlanır. Yuvarlanınca tam sayıysa
    ondalık yazılmaz (1.269.024), değilse hep `basamak` hane (5.513,70). NaN ya da boş: "–"."""
    if x is None or (isinstance(x, float) and math.isnan(x)) or x is pd.NA:
        return "–"
    if isinstance(x, bool):
        return "evet" if x else "hayır"
    try:
        f = float(x)
    except (TypeError, ValueError):
        return str(x)
    if math.isinf(f):
        return "∞" if f > 0 else "-∞"
    f = round(f, basamak)
    if f.is_integer():
        metin = f"{int(round(f)):,}".replace(",", ".")
    else:
        metin = f"{f:,.{basamak}f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return f"{metin} {birim}".rstrip()


def tarih(x: Any) -> str:
    """gg.aa.yyyy; saat bilgisi varsa gg.aa.yyyy SS:dd."""
    if x is None or x is pd.NaT or (isinstance(x, float) and math.isnan(x)):
        return "–"
    t = pd.Timestamp(x)
    if (t.hour, t.minute, t.second) != (0, 0, 0):
        return t.strftime("%d.%m.%Y %H:%M")
    return t.strftime("%d.%m.%Y")


def donem(bas: Any, son: Any) -> str:
    """Kısa dönem: "Oca 2023 – Ara 2024"; aynı aysa tek ay."""
    b, s = pd.Timestamp(bas), pd.Timestamp(son)
    ilk, son_ = f"{AY_KISA[b.month - 1]} {b.year}", f"{AY_KISA[s.month - 1]} {s.year}"
    return ilk if ilk == son_ else f"{ilk} – {son_}"


def deger(x: Any) -> str:
    """Tablodaki tek bir değerin Türkçe yazılışı (örnek değerler, değer aralığı)."""
    if isinstance(x, (pd.Timestamp, datetime, date)):
        return tarih(x)
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return sayi(x)
    if hasattr(x, "item"):                      # numpy sayısı
        return deger(x.item())
    return str(x)


def tablo(df: pd.DataFrame, basamak: int = 2):
    """st.dataframe için Türkçe biçimli görünüm (pandas Styler): sayılar 1.117.892,44, tarihler gg.aa.yyyy.
    Değerler sayı olarak kalır; tablo sıralaması biçimli metne göre değil, sayıya göre yapılır."""
    bicimler = {}
    for ad in df.columns:
        if pd.api.types.is_bool_dtype(df[ad]):
            continue
        if pd.api.types.is_numeric_dtype(df[ad]):
            bicimler[ad] = lambda x, b=basamak: sayi(x, b)
        elif pd.api.types.is_datetime64_any_dtype(df[ad]):
            bicimler[ad] = tarih
    return df.style.format(bicimler)
