"""Plotly grafik üretimi (Faz 3b, İG-5): yürütücünün sonucundan (data.executor.Sonuc) ve görünüm türünden
(viz/gorunum.py Tur; verilmezse sonucun varsayılan türü).

    yatay / dikey çubuk  gruplu hesap: büyükten küçüğe, değer çubuğun ucunda
    lollipop             gruplu özet: ince sap + nokta, değer ucunda
    halka, treemap       parçalar / bütün (toplam, sayım; oranda koşul / diğer)
    yüzde çubuğu         oran: dolu kısım / bütün, "69 / 420" etiketi
    çizgi, alan          zaman (çok ölçüde ölçü başına bir çizgi)
    yıl karşılaştırması  x: Oca–Ara, her yıl ayrı çizgi, yıl etiketi çizgi ucunda
    çok çizgili          grup + zaman: grup başına bir çizgi, ad çizgi ucunda
    ısı haritası         satır: grup, sütun: dönem; tek tonlu sıralı skala, hücrede değer
    histogram, kutu      dağılım (ham değerler)
    nokta                ilişki; seçmeli eğilim çizgisi, üstte r ve sözlü karşılığı
    tek sayı, tablo      grafik yok (kart büyük sayıyı ya da tabloyu gösterir)

Görünüm: tek seride #1F7A4D; çok seride 6 renklik sabit sıralı palet (renk körlüğü denetimi: komşu çiftlerde
protan/deutan ΔE ≥ 11, normal görmede ≥ 18; ilk üç renk her çiftte ≥ 11), çubuk uçları 4 px yuvarlak, soluk ızgara
#E4EAE3, saydam zemin, Figtree, Türkçe sayı biçimi (layout.separators=",.": ondalık virgül, binlik nokta), her türde
ipucu (hover). Grafiğin verisi sonuç tablosunun kendisidir; grafik için yeniden hesap yapılmaz.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from nlu.schema import AnalizPlani
from viz.gorunum import Tur, ayni_olcek, degerler as _deger_sutunlari, r_sozlu, sinif, varsayilan

VURGU = "#1F7A4D"
SERI_RENKLERI = ("#1F7A4D", "#4087DE", "#C35C9B", "#A28218", "#A8372A", "#724AAB")
ISI_SKALASI = [[0.0, "#E5F2EA"], [1.0, "#155A38"]]
BOS_ZEMIN = "#E4EAE3"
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




def _renk(i: int) -> str:
    """Sabit sıralı palet; 6'dan çok seride son renk yinelenmez, döngü yerine gri kullanılır."""
    return SERI_RENKLERI[i] if i < len(SERI_RENKLERI) else YAZI_2


def _uc_etiketleri(fig: go.Figure) -> None:
    """Çizgi serilerinin adları çizgi uçlarında (doğrudan etiket); ad, serinin rengindeki kısa çizginin yanında
    metin renginde yazılır."""
    for tr in fig.data:
        if tr.type != "scatter" or not tr.name or tr.x is None or len(tr.x) == 0:
            continue
        xs, ys = list(tr.x), list(tr.y)
        son = max((i for i, v in enumerate(ys) if v is not None and pd.notna(v)), default=None)
        if son is None:
            continue
        fig.add_annotation(x=xs[son], y=ys[son], text=f'<span style="color:{tr.line.color}">━</span> {tr.name}',
                           showarrow=False, xanchor="left", xshift=8, font=dict(color=YAZI, size=12))
    fig.update_layout(margin=dict(r=110))


def _cubuk(t: pd.DataFrame, x: str, degerler: list[str], plan: AnalizPlani, dikey: bool,
           zaman: bool = False) -> go.Figure:
    """Yatay (en büyüğü üstte) ya da dikey (en büyüğü solda) çubuk; artan sıralama istendiyse küçükten büyüğe.
    zaman: dönemler kendi sırasında, Türkçe etiketle (dikey). Ölçüler farklı ölçekteyse yan yana paneller."""
    if zaman:
        per = plan.zaman.periyot.value if plan.zaman else "ay"
        tarihli = pd.api.types.is_datetime64_any_dtype(t[x])
        kategori = t[x].map(lambda v: zaman_etiketi(v, per)) if tarihli else t[x].astype(str)
    else:
        artan = plan.siralama is not None and plan.siralama.yon == "artan"
        t = t.sort_values(degerler[0], ascending=artan, na_position="last")
        kategori = t[x].astype(str)
    if not ayni_olcek(t, degerler):
        return _paneller(t, kategori, degerler, "dikey" if dikey else "yatay")
    fig = go.Figure()
    for i, y in enumerate(degerler):
        bicim = _bicim(t[y])
        eksen = "y" if dikey else "x"
        fig.add_trace(go.Bar(**({"x": kategori, "y": t[y]} if dikey else {"y": kategori, "x": t[y], "orientation": "h"}),
                             name=y, marker=dict(color=_renk(i), cornerradius=4),
                             texttemplate=f"%{{{eksen}:{bicim}}}" if not (zaman and len(t) > 12) else None,
                             textposition="outside", cliponaxis=False, textfont=dict(color=YAZI, size=13),
                             hovertemplate=f"%{{{'x' if dikey else 'y'}}}<br>{y}: %{{{eksen}:{bicim}}}<extra></extra>"))
    en_buyuk = float(t[degerler].max().max()) if t[degerler].notna().any().any() else 0.0
    aralik = [0, en_buyuk * 1.2] if en_buyuk > 0 else None          # uçtaki değer yazısına yer
    if dikey:
        fig.update_xaxes(title_text="", type="category", categoryorder="array", categoryarray=list(kategori))
        if zaman and len(kategori) > 8:                  # 24 ay: düz yazılı, en çok 8 işaret (Oca 2023, Nis 2023…)
            adim = -(-len(kategori) // 8)
            isaret = list(kategori)[::adim]
            fig.update_xaxes(tickmode="array", tickvals=isaret, ticktext=isaret, tickangle=0)
        fig.update_yaxes(title_text="", **_eksen(t[degerler[0]]), range=aralik)
        yukseklik = 420
    else:
        fig.update_yaxes(autorange="reversed", title_text="", type="category")
        fig.update_xaxes(title_text="", **_eksen(t[degerler[0]]), range=aralik)
        yukseklik = 80 + 36 * len(t) * max(1, len(degerler))
    fig.update_layout(barmode="group", uniformtext_minsize=11)
    return _duzen(fig, yukseklik)


def _paneller(t: pd.DataFrame, kategori: pd.Series, degerler: list[str], tip: str,
              etiket: pd.Series | None = None) -> go.Figure:
    """Farklı ölçekteki ölçüler: ölçü başına yan yana küçük grafik (small multiples). Her panelin kendi değer ekseni
    vardır (ikinci y ekseni değil: paneller üst üste binmez); grup sırası bütün panellerde aynıdır.
    tip: "yatay" | "dikey" (çubuk) | "cizgi" (kategori zaman ekseni, etiket ipucundaki dönem adı)."""
    from plotly.subplots import make_subplots
    k = len(degerler)
    fig = make_subplots(rows=1, cols=k, subplot_titles=degerler, shared_yaxes=tip == "yatay",
                        horizontal_spacing=0.06 if tip == "yatay" else 0.08)
    for i, y in enumerate(degerler, 1):
        bicim = _bicim(t[y])
        if tip == "cizgi":
            fig.add_trace(go.Scatter(x=kategori, y=t[y], mode="lines+markers", name=y, showlegend=False,
                                     customdata=etiket if etiket is not None else kategori,
                                     line=dict(color=VURGU, width=2.5), marker=dict(size=5),
                                     hovertemplate=f"%{{customdata}}<br>{y}: %{{y:{bicim}}}<extra></extra>"),
                          row=1, col=i)
            fig.update_yaxes(rangemode="tozero", **_eksen(t[y]), row=1, col=i)
            continue
        dikey = tip == "dikey"
        eksen = "y" if dikey else "x"
        fig.add_trace(go.Bar(**({"x": kategori, "y": t[y]} if dikey else {"y": kategori, "x": t[y], "orientation": "h"}),
                             name=y, showlegend=False, marker=dict(color=VURGU, cornerradius=4),
                             hovertemplate=f"%{{{'x' if dikey else 'y'}}}<br>{y}: %{{{eksen}:{bicim}}}<extra></extra>"),
                      row=1, col=i)
        en_buyuk = float(t[y].max()) if t[y].notna().any() else 0.0
        aralik = [0, en_buyuk * 1.05] if en_buyuk > 0 else None
        if dikey:
            fig.update_yaxes(**_eksen(t[y]), range=aralik, row=1, col=i)
        else:
            fig.update_xaxes(**_eksen(t[y]), range=aralik, row=1, col=i)
    sira = dict(type="category", categoryorder="array", categoryarray=list(dict.fromkeys(kategori)))
    if tip == "yatay":
        fig.update_yaxes(autorange="reversed", title_text="", **sira)
        yukseklik = 110 + 36 * len(t)
    else:
        fig.update_xaxes(title_text="", **(sira if tip == "dikey" else {}))
        yukseklik = 400
    fig.update_annotations(font=dict(size=13, color=YAZI_2))
    fig = _duzen(fig, yukseklik)
    fig.update_layout(showlegend=False, margin=dict(l=12, r=28, t=36, b=12))
    return fig


def _lollipop(t: pd.DataFrame, x: str, y: str, plan: AnalizPlani) -> go.Figure:
    artan = plan.siralama is not None and plan.siralama.yon == "artan"
    t = t.sort_values(y, ascending=artan, na_position="last")
    kategori, deger, bicim = t[x].astype(str).tolist(), t[y].tolist(), _bicim(t[y])
    sap_x, sap_y = [], []
    for k, v in zip(kategori, deger):
        sap_x += [0, v, None]
        sap_y += [k, k, None]
    fig = go.Figure([
        go.Scatter(x=sap_x, y=sap_y, mode="lines", line=dict(color=VURGU, width=2), hoverinfo="skip",
                   showlegend=False),
        go.Scatter(x=deger, y=kategori, mode="markers+text", name=y, marker=dict(color=VURGU, size=11),
                   text=deger, texttemplate=f"%{{x:{bicim}}}", textposition="middle right", cliponaxis=False,
                   textfont=dict(color=YAZI, size=13), showlegend=False,
                   hovertemplate=f"%{{y}}<br>{y}: %{{x:{bicim}}}<extra></extra>"),
    ])
    en_buyuk = float(pd.Series(deger).max()) if pd.Series(deger).notna().any() else 0.0
    fig.update_yaxes(autorange="reversed", title_text="", type="category")
    fig.update_xaxes(title_text="", **_eksen(t[y]), range=[0, en_buyuk * 1.25] if en_buyuk > 0 else None)
    return _duzen(fig, 80 + 36 * len(t))


def _yuzde_metni(oranlar) -> list[str]:
    """Türkçe yüzde, hep tek ondalık: "%23,8", "%21,0" (işaret önde, ondalık virgül). oranlar: 0–1 arası."""
    return [yuzde_metni(v * 100) for v in oranlar]


def yuzde_metni(yuzde: float) -> str:
    return "%" + f"{yuzde:.1f}".replace(".", ",")


def _orta_yazi(fig: go.Figure, buyuk: str, kucuk: str) -> None:
    """Halkanın ortası: büyük sayı, altında küçük etiket."""
    fig.add_annotation(x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False, align="center",
                       text=(f'<span style="font-size:24px;font-weight:700;color:{YAZI}">{buyuk}</span><br>'
                             f'<span style="font-size:13px;color:{YAZI_2}">{kucuk}</span>'))


def _halka(etiketler: list[str], degerler_: list[float], bicim: str, ad: str, renkler=None,
           orta: tuple[str, str] | None = None) -> go.Figure:
    renkler = renkler or [_renk(i) for i in range(len(etiketler))]
    toplam = float(sum(degerler_)) or 1.0
    yuzde = _yuzde_metni([v / toplam for v in degerler_])
    fig = go.Figure(go.Pie(labels=etiketler, values=degerler_, hole=0.55, sort=False, direction="clockwise",
                           marker=dict(colors=renkler, line=dict(color="#FFFFFF", width=2)),
                           text=yuzde, textinfo="label+text", textposition="outside", texttemplate="%{label}<br>%{text}",
                           textfont=dict(color=YAZI, size=13),
                           hovertemplate=f"%{{label}}<br>{ad}: %{{value:{bicim}}}<br>Pay: %{{text}}<extra></extra>"))
    fig = _duzen(fig, 420)
    fig.update_layout(showlegend=False, margin=dict(l=40, r=40, t=30, b=30))
    if orta is not None:
        _orta_yazi(fig, *orta)
    return fig


def toplam_etiketi(y: str) -> str:
    """Halkanın ortasındaki küçük etiket: "Toplam Satış Tutarı" -> "toplam Satış Tutarı", "Kayıt Sayısı" ->
    "toplam kayıt"."""
    if y.startswith("Toplam "):
        return "toplam " + y[len("Toplam "):]
    if y == "Kayıt Sayısı":
        return "toplam kayıt"
    return "toplam " + y


def _treemap(t: pd.DataFrame, x: str, y: str) -> go.Figure:
    t = t.sort_values(y, ascending=False)
    bicim = _bicim(t[y])
    yuzde = _yuzde_metni((t[y] / t[y].sum()).tolist())
    fig = go.Figure(go.Treemap(labels=t[x].astype(str), parents=[""] * len(t), values=t[y], sort=True, text=yuzde,
                               marker=dict(colors=[VURGU] * len(t), line=dict(color="#FFFFFF", width=2)),
                               texttemplate=f"<b>%{{label}}</b><br>%{{value:{bicim}}}<br>%{{text}}",
                               textfont=dict(color="#FFFFFF", size=14), tiling=dict(pad=2),
                               hovertemplate=f"%{{label}}<br>{y}: %{{value:{bicim}}}<br>Pay: %{{text}}<extra></extra>"))
    fig = _duzen(fig, 420)
    fig.update_layout(margin=dict(l=4, r=4, t=4, b=4))
    return fig


def _yuzde_cubugu(yuzde: float, oran: tuple[float, float] | None, ad: str) -> go.Figure:
    """Oran: dolu kısım / bütün; çubuğun üstünde "%16,4 · 49 / 300"."""
    from ui import bicim as B
    etiket = yuzde_metni(yuzde)
    if oran is not None:
        etiket += f" · {B.sayi(oran[0])} / {B.sayi(oran[1])}"
    fig = go.Figure([
        go.Bar(y=[""], x=[yuzde], orientation="h", marker=dict(color=VURGU, cornerradius=4), name=ad,
               hovertemplate=f"{ad}: %{{x:,.1f}}<extra></extra>"),
        go.Bar(y=[""], x=[max(0.0, 100 - yuzde)], orientation="h", marker=dict(color=BOS_ZEMIN), name="diğer",
               hovertemplate="Diğer: %{x:,.1f}<extra></extra>"),
    ])
    fig.add_annotation(x=0, y=1.0, yref="paper", yanchor="bottom", xanchor="left", showarrow=False, text=etiket,
                       font=dict(size=20, color=YAZI))
    fig.update_xaxes(range=[0, 100], ticksuffix="", tickvals=[0, 25, 50, 75, 100],
                     ticktext=["%0", "%25", "%50", "%75", "%100"], title_text="")
    fig.update_yaxes(showticklabels=False)
    fig = _duzen(fig, 150)
    fig.update_layout(barmode="stack", showlegend=False, bargap=0.2, margin=dict(l=12, r=28, t=44, b=12))
    return fig


def _cizgi(t: pd.DataFrame, x: str, degerler: list[str], renk: str | None, plan: AnalizPlani,
           alan: bool = False) -> go.Figure:
    per = plan.zaman.periyot.value if plan.zaman else "ay"
    tarihli = pd.api.types.is_datetime64_any_dtype(t[x])
    etiket = t[x].map(lambda v: zaman_etiketi(v, per)) if tarihli else t[x].astype(str)
    t = t.assign(_etiket=etiket)
    fig = go.Figure()
    if renk and renk in t.columns:
        seriler = [(str(ad), parca, degerler[0]) for ad, parca in t.groupby(renk, sort=True)]
    else:
        if not ayni_olcek(t, degerler):
            return _paneller(t, t[x].astype(str) if not tarihli else t["_etiket"], degerler, "cizgi", t["_etiket"])
        seriler = [(y, t, y) for y in degerler]
    for i, (ad, parca, y) in enumerate(seriler):
        r = _renk(i) if len(seriler) > 1 else VURGU
        fig.add_trace(go.Scatter(x=parca[x], y=parca[y], mode="lines+markers", name=ad, customdata=parca["_etiket"],
                                 line=dict(color=r, width=2.5), marker=dict(size=5),
                                 fill="tozeroy" if alan else None,
                                 fillcolor="rgba(31,122,77,0.18)" if alan else None))
    fig.update_traces(hovertemplate=f"%{{customdata}}<br>%{{y:{_bicim(t[degerler[0]])}}}<extra>%{{fullData.name}}</extra>")
    fig.update_yaxes(title_text=degerler[0], rangemode="tozero", **_eksen(t[degerler[0]]))
    if tarihli:
        _zaman_ekseni(fig, t[x], per)
    elif pd.api.types.is_integer_dtype(t[x]):            # Yıl, Ay No: 2015 ("2.015" değil), birer birer
        fig.update_xaxes(tickformat="d", dtick=1 if t[x].nunique() <= 15 else None)
    fig.update_xaxes(title_text="")
    fig = _duzen(fig, 400)
    if len(seriler) > 1:
        _uc_etiketleri(fig)
    return fig


def _yil_karsilastirmasi(t: pd.DataFrame, x: str, y: str) -> go.Figure:
    """x: Oca–Ara, her yıl ayrı çizgi; yıl etiketi çizginin ucunda."""
    t = t.assign(_yil=t[x].dt.year, _ay=t[x].dt.month)
    bicim = _bicim(t[y])
    fig = go.Figure()
    for i, (yil, parca) in enumerate(t.groupby("_yil", sort=True)):
        parca = parca.sort_values("_ay")
        fig.add_trace(go.Scatter(x=parca["_ay"], y=parca[y], mode="lines+markers", name=str(yil),
                                 customdata=[f"{AY_KISA[a - 1]} {yil}" for a in parca["_ay"]],
                                 line=dict(color=_renk(i), width=2.5), marker=dict(size=5),
                                 hovertemplate=f"%{{customdata}}<br>{y}: %{{y:{bicim}}}<extra></extra>"))
    fig.update_xaxes(tickmode="array", tickvals=list(range(1, 13)), ticktext=list(AY_KISA), range=[0.6, 12.4],
                     title_text="")
    fig.update_yaxes(title_text=y, rangemode="tozero", **_eksen(t[y]))
    fig = _duzen(fig, 400)
    _uc_etiketleri(fig)
    fig.update_layout(showlegend=False)
    return fig


def _isi_haritasi(t: pd.DataFrame, x: str, renk: str, y: str, plan: AnalizPlani) -> go.Figure:
    """Satır: grup, sütun: dönem; hücrede değer."""
    per = plan.zaman.periyot.value if plan.zaman else "ay"
    tarihli = pd.api.types.is_datetime64_any_dtype(t[x])
    tablo = t.pivot_table(index=renk, columns=x, values=y, aggfunc="first", dropna=False, observed=False)
    sutunlar = [zaman_etiketi(c, per) if tarihli else str(c) for c in tablo.columns]
    bicim = _bicim(t[y])
    yazili = len(sutunlar) <= 16
    fig = go.Figure(go.Heatmap(z=tablo.to_numpy(dtype=float), x=sutunlar, y=[str(i) for i in tablo.index],
                               colorscale=ISI_SKALASI, xgap=2, ygap=2,
                               texttemplate=f"%{{z:{bicim}}}" if yazili else None, textfont=dict(size=11),
                               colorbar=dict(thickness=10, tickformat=",.0f", outlinewidth=0),
                               hovertemplate=f"%{{y}} · %{{x}}<br>{y}: %{{z:{bicim}}}<extra></extra>"))
    fig.update_xaxes(type="category", title_text="", showgrid=False)
    fig.update_yaxes(type="category", title_text="", autorange="reversed", showgrid=False)
    return _duzen(fig, 90 + 34 * len(tablo.index))


def _kutu(t: pd.DataFrame, x: str, renk: str | None) -> go.Figure:
    fig = go.Figure()
    bicim = _bicim(t[x])
    if renk and renk in t.columns and t[renk].nunique() <= 12:
        for ad, parca in t.groupby(renk, sort=True):
            fig.add_trace(go.Box(x=parca[x], name=str(ad), orientation="h", marker=dict(color=VURGU, size=5),
                                 line=dict(color=VURGU, width=1.5), fillcolor="rgba(31,122,77,0.18)",
                                 boxpoints="outliers",
                                 hovertemplate=f"{ad}: %{{x:{bicim}}}<extra></extra>"))
        fig.update_yaxes(type="category", autorange="reversed", title_text="")
        yukseklik = 90 + 44 * t[renk].nunique()
    else:
        fig.add_trace(go.Box(x=t[x], name=x, orientation="h", marker=dict(color=VURGU, size=5),
                             line=dict(color=VURGU, width=1.5), fillcolor="rgba(31,122,77,0.18)",
                             boxpoints="outliers", hovertemplate=f"{x}: %{{x:{bicim}}}<extra></extra>"))
        fig.update_yaxes(showticklabels=False)
        yukseklik = 240
    fig.update_xaxes(title_text=x, **_eksen(t[x]))
    fig = _duzen(fig, yukseklik)
    fig.update_layout(showlegend=False)
    return fig


def _nokta(t: pd.DataFrame, x: str, y: str, r: float | None, egilim: bool) -> go.Figure:
    import numpy as np
    fig = go.Figure(go.Scatter(x=t[x], y=t[y], mode="markers", name="kayıtlar",
                               marker=dict(color=VURGU, size=8, opacity=0.7, line=dict(width=0)),
                               hovertemplate=f"{x}: %{{x:{_bicim(t[x])}}}<br>{y}: %{{y:{_bicim(t[y])}}}<extra></extra>"))
    if egilim and len(t) >= 2 and t[x].nunique() > 1:
        a, b = np.polyfit(t[x].astype(float), t[y].astype(float), 1)
        uc = np.array([float(t[x].min()), float(t[x].max())])
        fig.add_trace(go.Scatter(x=uc, y=a * uc + b, mode="lines", name="eğilim", line=dict(color=YAZI_2, width=2,
                                 dash="dash"), hovertemplate="eğilim: %{y:,.2f}<extra></extra>"))
    if r is not None:
        from ui import bicim as B
        fig.add_annotation(x=0, y=1.0, xref="paper", yref="paper", yanchor="bottom", xanchor="left", showarrow=False,
                           text=f"r = {B.sayi(r, 2)} · {r_sozlu(r)}", font=dict(size=14, color=YAZI))
    fig.update_xaxes(title_text=x, **_eksen(t[x]))
    fig.update_yaxes(title_text=y, **_eksen(t[y]))
    fig = _duzen(fig, 420)
    fig.update_layout(showlegend=False, margin=dict(l=12, r=28, t=36 if r is not None else 8, b=12))
    return fig


def ciz(sonuc, plan: AnalizPlani, tur: Tur | None = None, egilim: bool = False,
        oran: tuple[float, float] | None = None, kosul_adi: str = "koşul") -> go.Figure | None:
    """Grafik; sayı kartı, tablo ve uygun olmayan türde None. tur verilmezse sonucun varsayılan türü.
    oran: oran sonucunda (pay, payda) — yüzde çubuğunun "69 / 420" etiketi; kosul_adi halkada koşul diliminin adı."""
    t = sonuc.tablo
    if t is None or t.empty:
        return None
    tur = tur if tur is not None else varsayilan(plan, sonuc)
    if tur in (None, Tur.SAYI):
        return None
    if tur is Tur.YUZDE or (tur is Tur.HALKA and sonuc.tur == "sayi"):
        yuzde = float(sonuc.deger)
        if pd.isna(yuzde):
            return None
        if tur is Tur.YUZDE:
            return _yuzde_cubugu(yuzde, oran, sonuc.y or "")
        from ui import bicim as B
        alt = f"{B.sayi(oran[0])} / {B.sayi(oran[1])}" if oran is not None else kosul_adi
        return _halka([kosul_adi, "diğer"], [yuzde, max(0.0, 100 - yuzde)], ",.1f", "Yüzde",
                      renkler=[VURGU, BOS_ZEMIN], orta=(yuzde_metni(yuzde), alt))
    if tur is Tur.HISTOGRAM:
        x = sonuc.x or t.columns[0]
        fig = go.Figure(go.Histogram(x=t[x], marker=dict(color=VURGU, cornerradius=4), nbinsx=30,
                                     hovertemplate=f"{x}: %{{x}}<br>Satır: %{{y:,d}}<extra></extra>"))
        fig.update_xaxes(title_text=x, **_eksen(t[x]))
        fig.update_yaxes(title_text="satır sayısı", tickformat=",d")
        return _duzen(fig, 380)
    if tur is Tur.KUTU:
        return _kutu(t, sonuc.x or t.columns[0], sonuc.renk)
    if tur is Tur.NOKTA:
        return _nokta(t, sonuc.x, sonuc.y, sonuc.ek.get("korelasyon"), egilim)
    x = sonuc.x
    degerler = _deger_sutunlari(sonuc)
    if x is None or not degerler:
        return None
    if tur in (Tur.CIZGI, Tur.ALAN, Tur.COK_CIZGI):
        return _cizgi(t, x, degerler, sonuc.renk, plan, alan=tur is Tur.ALAN)
    if tur is Tur.YIL:
        return _yil_karsilastirmasi(t, x, degerler[0])
    if tur is Tur.ISI:
        return _isi_haritasi(t, x, sonuc.renk, degerler[0], plan)
    if tur is Tur.HALKA:
        s = t.sort_values(degerler[0], ascending=False)
        from ui import bicim as B
        y = degerler[0]
        orta = None if plan.pay is not None else (B.kisa_sayi(s[y].sum()), toplam_etiketi(y))  # payda toplam hep %100
        return _halka(s[x].astype(str).tolist(), s[y].tolist(), _bicim(s[y]), y, orta=orta)
    if tur is Tur.TREEMAP:
        return _treemap(t, x, degerler[0])
    if tur is Tur.LOLLIPOP:
        return _lollipop(t, x, degerler[0], plan)
    return _cubuk(t, x, degerler, plan, dikey=tur is Tur.DIKEY, zaman=sinif(plan, sonuc) == "zaman")
