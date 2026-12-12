"""Plotly grafik üretimi (Faz 3b, İG-5): yürütücünün sonucundan (data.executor.Sonuc) ve planın grafik türünden.

    sütun (gruplu hesap)   -> büyükten küçüğe yatay çubuk, değer çubuğun ucunda
    çizgi (zaman, eğilim)  -> çizgi (çok serili sonuçta seri başına bir çizgi)
    histogram (dağılım)    -> histogram
    dağılım (ilişki)       -> nokta grafiği
    sayı, tablo            -> grafik yok (kart büyük sayıyı ya da tabloyu gösterir)

Görünüm: tek renk #1F7A4D, çubuk uçları 4 px yuvarlak, soluk ızgara #E4EAE3, saydam zemin, Figtree,
Türkçe sayı biçimi (layout.separators=",.": ondalık virgül, binlik nokta).
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from nlu.schema import AnalizPlani, Grafik

VURGU = "#1F7A4D"
SERI_RENKLERI = ("#1F7A4D", "#1D4E89", "#4C3A8F", "#B4581F", "#7A4A00", "#47524B", "#9B1C1C", "#2F8F9D")
IZGARA = "#E4EAE3"
YAZI = "#1C2A22"
YAZI_2 = "#56645B"


def _bicim(seri: pd.Series) -> str:
    """d3 sayı biçimi: tam sayılarda ondalıksız, değilse 2 hane (binlik ayırıcıyla)."""
    s = pd.to_numeric(seri, errors="coerce").dropna()
    return ",.0f" if len(s) and (s % 1 == 0).all() else ",.2f"


def _eksen(seri: pd.Series) -> dict:
    """Eksen işaretleri ondalıksız ("200.000"; "k" kısaltması yok). Değerler tam sayı değilse ve aralık 10'dan
    küçükse ondalık kalır ("0,5"). Tam sayılı küçük aralıkta işaretler birer birer (yinelenen "1, 1, 2" olmasın)."""
    s = pd.to_numeric(seri, errors="coerce").dropna()
    if s.empty:
        return {}
    aralik = float(s.max() - min(s.min(), 0))
    tam = bool((s % 1 == 0).all())
    if aralik < 10:
        return dict(tickformat=",d", dtick=1) if tam else dict(tickformat=",.2~f")
    return dict(tickformat=",.0f")


AY_KISA = ("Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara")


def zaman_etiketi(t: pd.Timestamp, periyot: str) -> str:
    """Zaman ekseni etiketi: aylık "Oca 2023", çeyreklik "2023 Ç1", yıllık "2023", günlük/haftalık gg.aa.yyyy."""
    if periyot in ("ay",):
        return f"{AY_KISA[t.month - 1]} {t.year}"
    if periyot == "ceyrek":
        return f"{t.year} Ç{(t.month - 1) // 3 + 1}"
    if periyot == "yil":
        return str(t.year)
    return f"{t:%d.%m.%Y}"


def _zaman_ekseni(fig: go.Figure, tarihler: pd.Series, periyot: str, en_cok: int = 12) -> None:
    """Tarih ekseninde Türkçe etiketler (Plotly'nin İngilizce ay adları yerine): işaretler elle verilir."""
    tekil = pd.Series(sorted(pd.to_datetime(tarihler.dropna().unique())))
    adim = max(1, -(-len(tekil) // en_cok))
    isaret = tekil.iloc[::adim]
    fig.update_xaxes(tickmode="array", tickvals=list(isaret), ticktext=[zaman_etiketi(x, periyot) for x in isaret])


def _duzen(fig: go.Figure, yukseklik: int) -> go.Figure:
    fig.update_layout(
        separators=",.",
        height=yukseklik,
        margin=dict(l=12, r=28, t=8, b=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Figtree, system-ui, sans-serif", size=14, color=YAZI),
        hoverlabel=dict(font_family="Figtree, system-ui, sans-serif"),
        showlegend=len(fig.data) > 1,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text=""),
        bargap=0.28,
    )
    for eksen in (fig.update_xaxes, fig.update_yaxes):
        eksen(gridcolor=IZGARA, zerolinecolor=IZGARA, linecolor=IZGARA, tickfont_color=YAZI_2,
              title_font_color=YAZI_2, automargin=True, title_standoff=10)
    return fig


def _degerler(tablo: pd.DataFrame, x: str | None) -> list[str]:
    return [c for c in tablo.columns if c != x and pd.api.types.is_numeric_dtype(tablo[c])]


def ciz(sonuc, plan: AnalizPlani) -> go.Figure | None:
    """Grafik; sayı ve tablo sonuçlarında None."""
    t, g = sonuc.tablo, plan.grafik
    if t is None or t.empty or g in (None, Grafik.SAYI, Grafik.TABLO) or sonuc.tur == "sayi":
        return None
    if g is Grafik.HISTOGRAM:
        x = sonuc.x or t.columns[0]
        fig = go.Figure(go.Histogram(x=t[x], marker=dict(color=VURGU, cornerradius=4), nbinsx=30,
                                     hovertemplate=f"{x}: %{{x}}<br>Satır: %{{y:,d}}<extra></extra>"))
        fig.update_xaxes(title_text=x, **_eksen(t[x]))
        fig.update_yaxes(title_text="satır sayısı", tickformat=",d")
        return _duzen(fig, 380)
    if g is Grafik.DAGILIM:
        x, y = sonuc.x, sonuc.y
        fig = go.Figure(go.Scatter(x=t[x], y=t[y], mode="markers",
                                   marker=dict(color=VURGU, size=8, opacity=0.7, line=dict(width=0)),
                                   hovertemplate=f"{x}: %{{x:{_bicim(t[x])}}}<br>{y}: %{{y:{_bicim(t[y])}}}<extra></extra>"))
        fig.update_xaxes(title_text=x, **_eksen(t[x]))
        fig.update_yaxes(title_text=y, **_eksen(t[y]))
        return _duzen(fig, 420)
    x = sonuc.x
    degerler = [sonuc.y] if sonuc.y in t.columns else _degerler(t, x)
    if x is None or not degerler:
        return None
    if g is Grafik.CIZGI:
        per = plan.zaman.periyot.value if plan.zaman else "ay"
        tarihli = pd.api.types.is_datetime64_any_dtype(t[x])
        etiket = t[x].map(lambda v: zaman_etiketi(v, per)) if tarihli else t[x].astype(str)
        t = t.assign(_etiket=etiket)
        fig = go.Figure()
        if sonuc.renk and sonuc.renk in t.columns:
            for i, (ad, parca) in enumerate(t.groupby(sonuc.renk, sort=True)):
                fig.add_trace(go.Scatter(x=parca[x], y=parca[degerler[0]], mode="lines+markers", name=str(ad),
                                         customdata=parca["_etiket"],
                                         line=dict(color=SERI_RENKLERI[i % len(SERI_RENKLERI)], width=2.5),
                                         marker=dict(size=5)))
        else:
            for i, y in enumerate(degerler):
                fig.add_trace(go.Scatter(x=t[x], y=t[y], mode="lines+markers", name=y, customdata=t["_etiket"],
                                         line=dict(color=SERI_RENKLERI[i % len(SERI_RENKLERI)], width=2.5),
                                         marker=dict(size=5)))
        fig.update_traces(hovertemplate=f"%{{customdata}}<br>%{{y:{_bicim(t[degerler[0]])}}}<extra>%{{fullData.name}}</extra>")
        fig.update_yaxes(title_text=degerler[0], rangemode="tozero", **_eksen(t[degerler[0]]))
        if tarihli:
            _zaman_ekseni(fig, t[x], per)
        elif pd.api.types.is_integer_dtype(t[x]):            # Yıl, Ay No: 2015 ("2.015" değil), birer birer
            fig.update_xaxes(tickformat="d", dtick=1 if t[x].nunique() <= 15 else None)
        fig.update_xaxes(title_text="")
        return _duzen(fig, 400)
    # Sütun: yatay çubuk, büyükten küçüğe (artan sıralama istendiyse küçükten büyüğe); en büyüğü üstte
    artan = plan.siralama is not None and plan.siralama.yon == "artan"
    t = t.sort_values(degerler[0], ascending=artan)
    kategori = t[x].astype(str)
    fig = go.Figure()
    for i, y in enumerate(degerler):
        bicim = _bicim(t[y])
        fig.add_trace(go.Bar(y=kategori, x=t[y], orientation="h", name=y,
                             marker=dict(color=SERI_RENKLERI[i % len(SERI_RENKLERI)], cornerradius=4),
                             texttemplate=f"%{{x:{bicim}}}", textposition="outside", cliponaxis=False,
                             textfont=dict(color=YAZI, size=13),
                             hovertemplate=f"%{{y}}<br>{y}: %{{x:{bicim}}}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", title_text="", type="category")
    en_buyuk = float(t[degerler].max().max())
    fig.update_xaxes(title_text="", **_eksen(t[degerler[0]]),
                     range=[0, en_buyuk * 1.2] if en_buyuk > 0 else None)   # uçtaki değer yazısına yer
    fig.update_layout(barmode="group", uniformtext_minsize=11)
    return _duzen(fig, 80 + 36 * len(t) * max(1, len(degerler)))
