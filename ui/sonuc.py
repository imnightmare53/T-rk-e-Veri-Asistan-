"""Sonuç kartının arayüz dışı yardımcıları: toplam satırı, CSV, dosya adı."""
from __future__ import annotations

import re

import pandas as pd

from nlu.schema import AnalizPlani, Islem
from ortak.metin import ascii_katla, tr_kucuk_harf
from ui import bicim

TOPLANIR = {Islem.TOPLAM, Islem.SAYIM}


def toplam_satiri(tablo: pd.DataFrame, plan: AnalizPlani) -> list[tuple[str, str]]:
    """Tablonun altındaki toplam satırı: [(sütun, Türkçe toplam)]. Yalnız toplanabilir sonuçlarda (toplam, sayım)
    ve birden çok satırda; ortalama, en küçük, medyan gibi değerlerin toplamı anlamsız olduğu için verilmez.
    Yüzde (pay) sonuçlarında da verilmez."""
    if plan.islem not in TOPLANIR or plan.pay is not None or len(tablo) < 2:
        return []
    return [(c, bicim.sayi(tablo[c].sum())) for c in tablo.columns
            if pd.api.types.is_numeric_dtype(tablo[c]) and not pd.api.types.is_bool_dtype(tablo[c])
            and c not in {plan.boyut, plan.zaman.sutun if plan.zaman else None}]


def duz_sutunlar(pl) -> set[str]:
    """Ayırıcısız yazılacak sayı sütunları: zaman (Yıl, Ay No) ve kimlik (Protokol No) rolündekiler."""
    from nlu.roles import Rol
    return {ad for ad, r in pl.roller.items() if r.ana in (Rol.ZAMAN, Rol.KIMLIK)}


FORMUL_BASLARI = ("=", "+", "-", "@", "\t", "\r")


def _formulsuz(x):
    """CSV formül enjeksiyonu: =, +, -, @, sekme ya da satır başıyla başlayan METİN hücresinin başına ' eklenir;
    Excel onu formül değil metin olarak açar. Sayılar (negatifler dahil) metin olmadığı için dokunulmaz."""
    return "'" + x if isinstance(x, str) and x.startswith(FORMUL_BASLARI) else x


def csv_baytlari(tablo: pd.DataFrame) -> bytes:
    """Türkçe Excel'in doğrudan açtığı CSV: ayraç ';', ondalık ',', UTF-8 (BOM'lu); metin hücreleri ve sütun adları
    formül enjeksiyonuna karşı korunur (_formulsuz)."""
    t = tablo.copy()
    for ad in t.columns:
        if not (pd.api.types.is_numeric_dtype(t[ad]) or pd.api.types.is_datetime64_any_dtype(t[ad])):
            t[ad] = t[ad].map(_formulsuz)
    t.columns = [_formulsuz(str(ad)) for ad in t.columns]
    return t.to_csv(index=False, sep=";", decimal=",", date_format="%d.%m.%Y").encode("utf-8-sig")


PARCA_ADI = {"olcu": "ölçü", "olcu2": "ölçü", "islem": "hesap", "boyut": "gruplama", "zaman": "zaman",
             "periyot": "zaman", "siralama_yon": "sıralama", "siralama_n": "sıralama", "siralama": "sıralama",
             "filtre": "filtre"}


def degisen_notu(degisen: list[str]) -> str:
    """Sonuç kartındaki not: "1 parçayı siz değiştirdiniz (ölçü)"; aynı parçanın iki alanı bir sayılır."""
    adlar = list(dict.fromkeys(PARCA_ADI.get(a, a) for a in degisen))
    return f"{len(adlar)} parçayı siz değiştirdiniz ({', '.join(adlar)})" if adlar else ""


def dosya_adi(baslik: str) -> str:
    ad = re.sub(r"[^a-z0-9]+", "_", ascii_katla(tr_kucuk_harf(baslik))).strip("_")
    return ad[:60] or "sonuc"


BAGLAM_ISLEM = {Islem.TOPLAM: "toplamı", Islem.ORTALAMA: "ortalaması", Islem.MEDYAN: "medyanı",
                Islem.MIN: "en küçüğü", Islem.MAKS: "en büyüğü", Islem.STD_SAPMA: "standart sapması"}


def baglam_satiri(plan: AnalizPlani, sonuc) -> str:
    """Tek sayının altındaki bağlam: "300 kaydın ortalaması"; filtre varsa "59 kayıt üzerinden"."""
    n = bicim.sayi(sonuc.satir_sonra)
    if plan.filtreler or plan.pay is not None:
        return f"{n} kayıt üzerinden"
    if plan.islem is Islem.SAYIM:
        return "tablodaki bütün kayıtlar"
    return f"{n} kaydın {BAGLAM_ISLEM.get(plan.islem, 'sonucu')}"


def oran_parcalari(df: pd.DataFrame, plan: AnalizPlani) -> tuple[float, float] | None:
    """Tek sayılık oranda (pay, payda): koşullu satırlardaki değer ve bütün değer ("69 / 420"). Yürütücü iki kez,
    yüzdesiz planla çalıştırılır; yüzde, pay / payda × 100 ile aynıdır."""
    from dataclasses import replace

    from data.executor import calistir
    if plan.pay is None or not plan.pay.kosul or plan.boyut or plan.zaman:
        return None
    try:
        payda = calistir(df, replace(plan, pay=None, siralama=None))
        pay = calistir(df, replace(plan, pay=None, siralama=None, filtreler=[*plan.filtreler, *plan.pay.kosul]))
        if payda.tur != "sayi" or pay.tur != "sayi":
            return None
        return float(pay.deger if pd.notna(pay.deger) else 0), float(payda.deger)
    except Exception:            # noqa: BLE001 (etiket yalnız süs; hesaplanamazsa gösterilmez)
        return None


def kosul_adi(plan: AnalizPlani) -> str:
    """Oran halkasında koşul diliminin adı: "Bölge = Ege"."""
    from ui.cumle import filtre_metni
    return " ve ".join(filtre_metni(f) for f in plan.pay.kosul) if plan.pay and plan.pay.kosul else "koşul"
