"""Grafik türleri (arayüz katmanı): sonuç türüne göre sunulan türler ve varsayılan tür.

Plan şemasındaki `Grafik` alanı (nlu/schema.py) değişmez; buradaki türler yalnız çizimi seçer. Varsayılan tür, bugüne
kadarki seçimdir (viz/chart_selector.py): gruplu sonuçta yatay çubuk, zamanda çizgi, dağılımda histogram, ilişkide
nokta, tek sayıda sayı kartı.

    sonuç sınıfı        sunulan türler (ilki varsayılan)
    oran (tek sayı)     tek sayı, yüzde çubuğu, halka (koşul / diğer)
    gruplu toplam       yatay çubuk, dikey çubuk, halka (≤6 grup, değerler ≥0), treemap (değerler ≥0)
    gruplu özet         yatay çubuk, dikey çubuk, lollipop   (ortalama, medyan, en küçük/büyük, std; koşullu oran)
    zaman               çizgi, alan (toplam/sayım, tek ölçü), dikey çubuk (toplam/sayım), yıl karşılaştırması (aylık
                        ve en az iki takvim yılı)
    grup + zaman        çok çizgili (≤6 grup), ısı haritası
    dağılım             histogram, kutu grafiği
    ilişki              nokta (+ seçmeli eğilim çizgisi, r)
    tek sayı            tek sayı
    liste               (grafik yok; tablo)

Halka ve treemap tek ölçülü, boş değeri olmayan sonuçta sunulur. Birden çok ölçü, en büyük değerlerinin oranı 10'dan
küçükse tek eksende, değilse ölçü başına yan yana küçük grafiklerle çizilir (ikinci y ekseni yok; viz/charts.py).
Grup + zamanda 6'dan çok grup varsa çok çizgili sunulmaz, ısı haritası varsayılan olur.
"""
from __future__ import annotations

from enum import Enum

import pandas as pd

from nlu.schema import AnalizPlani, Grafik, Islem, Periyot

HALKA_EN_COK = 6
COK_CIZGI_EN_COK = 6


class Tur(str, Enum):
    SAYI = "sayi"
    YUZDE = "yuzde_cubugu"
    YATAY = "yatay_cubuk"
    DIKEY = "dikey_cubuk"
    HALKA = "halka"
    TREEMAP = "treemap"
    LOLLIPOP = "lollipop"
    CIZGI = "cizgi"
    ALAN = "alan"
    YIL = "yil_karsilastirmasi"
    COK_CIZGI = "cok_cizgi"
    ISI = "isi_haritasi"
    HISTOGRAM = "histogram"
    KUTU = "kutu"
    NOKTA = "nokta"


TUR_ADI = {Tur.SAYI: "Tek sayı", Tur.YUZDE: "Yüzde çubuğu", Tur.YATAY: "Yatay çubuk", Tur.DIKEY: "Dikey çubuk",
           Tur.HALKA: "Halka", Tur.TREEMAP: "Treemap", Tur.LOLLIPOP: "Lollipop", Tur.CIZGI: "Çizgi",
           Tur.ALAN: "Alan", Tur.YIL: "Yıl karşılaştırması", Tur.COK_CIZGI: "Çok çizgili",
           Tur.ISI: "Isı haritası", Tur.HISTOGRAM: "Histogram", Tur.KUTU: "Kutu grafiği", Tur.NOKTA: "Nokta"}

# "Anladığım" cümlesinin sonu: "…, [halka grafikle] gösterdim."
TUR_ILE = {Tur.SAYI: "tek sayıyla", Tur.YUZDE: "yüzde çubuğuyla", Tur.YATAY: "yatay çubuk grafikle",
           Tur.DIKEY: "dikey çubuk grafikle", Tur.HALKA: "halka grafikle", Tur.TREEMAP: "treemap ile",
           Tur.LOLLIPOP: "lollipop grafikle", Tur.CIZGI: "çizgi grafikle", Tur.ALAN: "alan grafikle",
           Tur.YIL: "yıl karşılaştırmasıyla", Tur.COK_CIZGI: "çok çizgili grafikle", Tur.ISI: "ısı haritasıyla",
           Tur.HISTOGRAM: "histogramla", Tur.KUTU: "kutu grafiğiyle", Tur.NOKTA: "nokta grafiğiyle"}

TOPLANIR = {Islem.TOPLAM, Islem.SAYIM, Islem.EGILIM}


def sinif(plan: AnalizPlani, sonuc) -> str:
    """oran | sayi | liste | iliski | dagilim | zaman | grup_zaman | gruplu_toplam | gruplu_ozet"""
    if plan.islem is Islem.LISTE:
        return "liste"
    if plan.islem is Islem.ILISKI:
        return "iliski"
    if plan.islem is Islem.DAGILIM and plan.olcu:
        return "dagilim"
    if sonuc.tur == "sayi":
        return "oran" if plan.pay is not None else "sayi"
    if sonuc.tablo is None or sonuc.tablo.empty or sonuc.x is None:
        return "liste"                     # gruplamasız birden çok ölçü: tablo
    if plan.siralama is None and (sonuc.tur == "seri" or plan.zaman is not None or plan.grafik is Grafik.CIZGI):
        return "grup_zaman" if sonuc.renk else "zaman"
    toplanir = (plan.islem in TOPLANIR or plan.islem is Islem.DAGILIM) and not (plan.pay and plan.pay.kosul)
    return "gruplu_toplam" if toplanir else "gruplu_ozet"


def degerler(sonuc) -> list[str]:
    """Grafikte çizilecek değer sütunları: gruplama sütunları (x, renk) dışındaki sayısal sütunlar; ilki sonuc.y."""
    t = sonuc.tablo
    d = [c for c in t.columns if c not in (sonuc.x, sonuc.renk) and pd.api.types.is_numeric_dtype(t[c])
         and not pd.api.types.is_bool_dtype(t[c])]
    return sorted(d, key=lambda c: c != sonuc.y)


def _parca_butun(sonuc) -> bool:
    """Halka/treemap: tek ölçü, boş değer yok, değerler ≥0, toplamı >0."""
    d = degerler(sonuc)
    if len(d) != 1:
        return False
    s = pd.to_numeric(sonuc.tablo[d[0]], errors="coerce")
    return bool(s.notna().all() and (s >= 0).all() and s.sum() > 0)


def yil_karsilastirilabilir(plan: AnalizPlani, sonuc) -> bool:
    """Aylık periyot, tarih ekseni ve en az iki takvim yılı."""
    if plan.zaman is None or plan.zaman.periyot is not Periyot.AY or sonuc.x not in sonuc.tablo:
        return False
    x = sonuc.tablo[sonuc.x]
    return bool(pd.api.types.is_datetime64_any_dtype(x) and x.dt.year.nunique() >= 2)


def grup_sayisi(sonuc) -> int:
    t = sonuc.tablo
    if sonuc.renk and sonuc.renk in t:
        return int(t[sonuc.renk].nunique())
    return len(t)


def secenekler(plan: AnalizPlani, sonuc) -> list[Tur]:
    """Bu sonuca uygun türler; ilki varsayılan (bugünkü seçim)."""
    s = sinif(plan, sonuc)
    if s == "oran":
        return [Tur.SAYI, Tur.YUZDE, Tur.HALKA] if pd.notna(sonuc.deger) else [Tur.SAYI]
    if s == "sayi":
        return [Tur.SAYI]
    if s == "liste":
        return []
    if s == "iliski":
        return [Tur.NOKTA]
    if s == "dagilim":
        return [Tur.HISTOGRAM, Tur.KUTU]
    tek = len(degerler(sonuc)) == 1
    if s == "zaman":
        t = [Tur.CIZGI]
        toplanir = plan.islem in TOPLANIR and plan.pay is None
        if tek and toplanir:
            t.append(Tur.ALAN)
        if toplanir:
            t.append(Tur.DIKEY)
        if tek and yil_karsilastirilabilir(plan, sonuc):
            t.append(Tur.YIL)
        return t
    if s == "grup_zaman":
        return ([Tur.COK_CIZGI] if grup_sayisi(sonuc) <= COK_CIZGI_EN_COK else []) + [Tur.ISI]
    t = [Tur.YATAY, Tur.DIKEY]
    if s == "gruplu_toplam":
        if _parca_butun(sonuc):
            if len(sonuc.tablo) <= HALKA_EN_COK:
                t.append(Tur.HALKA)
            t.append(Tur.TREEMAP)
    elif tek:
        t.append(Tur.LOLLIPOP)
    return t


def varsayilan(plan: AnalizPlani, sonuc) -> Tur | None:
    """Bugünkü seçim. Plan "pasta" istediyse (NLU'nun kendi çıkarımı) ve halka uygunsa halka."""
    t = secenekler(plan, sonuc)
    if not t:
        return None
    if plan.grafik is Grafik.PASTA and Tur.HALKA in t:
        return Tur.HALKA
    return t[0]


def r_sozlu(r: float) -> str:
    """Korelasyonun sözlü karşılığı: |r| < 0,3 zayıf, < 0,7 orta, ≥ 0,7 güçlü; işaretine göre pozitif/negatif."""
    a = abs(r)
    guc = "zayıf" if a < 0.3 else "orta" if a < 0.7 else "güçlü"
    yon = "pozitif" if r > 0 else "negatif" if r < 0 else "yönsüz"
    return f"{guc} {yon} ilişki"


OLCEK_ORANI = 10


def ayni_olcek(tablo: pd.DataFrame, degerler_: list[str]) -> bool:
    """Ölçüler tek eksende okunur mu: en büyük (mutlak) değerlerinin oranı OLCEK_ORANI'ndan küçükse."""
    if len(degerler_) < 2:
        return True
    tepeler = [float(pd.to_numeric(tablo[d], errors="coerce").abs().max()) for d in degerler_]
    tepeler = [0.0 if pd.isna(v) else v for v in tepeler]
    if max(tepeler) == 0:
        return True
    return min(tepeler) > 0 and max(tepeler) / min(tepeler) < OLCEK_ORANI
