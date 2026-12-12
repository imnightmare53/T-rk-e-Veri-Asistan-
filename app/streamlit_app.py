"""Streamlit arayüzü. Çalıştırma (proje kökünden):

    streamlit run app/streamlit_app.py

Ekranlar: yükleme -> sütun onayı -> analiz (sohbet, P5: nlu/secim.py Secici). Adım 3: sohbet ve soru kartı.
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

KOK = Path(__file__).resolve().parents[1]
if str(KOK) not in sys.path:                 # streamlit betiğin klasörünü (app/) ekler, proje kökünü eklemez
    sys.path.insert(0, str(KOK))

from data.loader import VeriOkumaHatasi  # noqa: E402
from nlu.secim import PLAN, RET, RP, SORU_SINIRI, Karar, SunucuKapali, diger_secenekleri  # noqa: E402
from ui import cumle as C  # noqa: E402
from ui import oturum as O  # noqa: E402
from ui import sutunlar as S  # noqa: E402
from ui.ornekler import ornek_komutlar  # noqa: E402
from ui.tema import AVATAR_SVG, adim_gostergesi, rozet, tema_css, ust_serit  # noqa: E402

st.set_page_config(page_title="Türkçe Veri Asistanı", page_icon="📊", layout="centered",
                   initial_sidebar_state="expanded")
st.html(f"<style>{tema_css()}</style>")

D = st.session_state
D.setdefault("ekran", "yukle")               # yukle | onay | analiz
D.setdefault("yukleyici_no", 0)
D.setdefault("tablo", None)                  # S.YuklenenTablo
D.setdefault("kararlar", {})                 # {sütun: {"rol", "kaynak"}}: kullanıcının kararları (otomatik hariç)
D.setdefault("onceki_kararlar", False)       # bu dosya için kayıtlı kararlar geri yüklendi
D.setdefault("rol_uzerine_yaz", {})
D.setdefault("mesajlar", [])                 # sohbet: {"kim": "kullanici"|"asistan", "tur": ..., ...}
D.setdefault("bekleyen", None)               # cevap bekleyen P5 sorusu: {"karar", "komut", "cevaplar"}


def e(x) -> str:
    return html.escape(str(x))


# --- yükleme -----------------------------------------------------------------------------------------------
def baska_dosya() -> None:
    D.tablo, D.kararlar, D.onceki_kararlar, D.rol_uzerine_yaz = None, {}, False, {}
    D.mesajlar, D.bekleyen = [], None
    D.yukleyici_no += 1
    D.ekran = "yukle"


def ekran_yukle() -> None:
    st.html(adim_gostergesi(1))
    st.html('<div class="tva tva-kart"><div class="tva-kart-baslik">Tablonuzu yükleyin</div>'
            '<div class="tva-ikincil">CSV ya da Excel (XLSX) dosyası; en çok 200 MB. Dosya bilgisayarınızdan '
            'çıkmaz.</div></div>')
    dosya = st.file_uploader("Dosya seçin ya da buraya sürükleyin", type=["csv", "xlsx"],
                             key=f"yukleyici_{D.yukleyici_no}")
    if dosya is None:
        return
    with st.spinner("Tablo okunuyor…"):
        try:
            t = S.tablo_yukle(dosya.name, dosya.getvalue())
        except VeriOkumaHatasi as hata:
            st.error(f"Dosya okunamadı: {hata}")
            return
    D.tablo = t
    D.kararlar = {ad: k for ad, k in S.kararlari_oku(t.sha256).items() if ad in t.roller}
    D.onceki_kararlar = bool(D.kararlar)
    D.ekran = "onay"
    st.rerun()


# --- sütun onayı -------------------------------------------------------------------------------------------
def dosya_ozeti(t: S.YuklenenTablo) -> None:
    o = S.tablo_ozeti(t)
    parca = [f"{S.bicim.sayi(o['satir'])} satır", f"{o['sutun']} sütun"]
    if o["tarih_araligi"]:
        parca.append(o["tarih_araligi"])
    sol, sag = st.columns([3, 1], vertical_alignment="center")
    sol.html(f'<div class="tva"><div class="tva-kart-etiket tva-ikincil">Yüklenen dosya</div>'
             f'<div style="font-weight:700;font-size:17px">{e(o["ad"])}</div>'
             f'<div class="tva-ikincil">{" · ".join(e(p) for p in parca)}</div></div>')
    sag.button("Başka dosya seç", on_click=baska_dosya, width="stretch")


def belirsiz_sorular(t: S.YuklenenTablo) -> list[str]:
    """Sarı kutu: belirsiz sütunlar için birer soru. Cevaplanmamış sütunları döndürür."""
    if not t.belirsizler:
        return []
    if D.onceki_kararlar and all(ad in D.kararlar for ad in t.belirsizler):
        st.caption("Bu dosyayı daha önce yüklemiştiniz; belirsiz sütunlar için verdiğiniz cevaplar geri yüklendi.")
        return []
    bekleyen = []
    with st.container(key="tva-soru-belirsiz"):
        st.html('<div class="tva"><div class="tva-kart-etiket">Soru</div>'
                '<div style="font-weight:700;font-size:17px">Bu sütunlardan emin olamadım</div>'
                '<div>Adı ile değerleri birbirini tutmuyor. Her biri için doğru rolü seçin.</div></div>')
        for ad in t.belirsizler:
            if D.onceki_kararlar and ad in D.kararlar:
                continue
            sp, r = t.profil.sutunlar[ad], t.roller[ad]
            oneri, alt = S.arayuz_rolu(r), S.alternatif_rol(sp, r)
            etiket = {f"{S.ROL_ADI[oneri]} (önerim)": oneri, S.ROL_ADI[alt]: alt,
                      "başka bir şey, tablodan seçeceğim": S.BASKA}
            secilen = st.radio(
                f"**{ad}**: {S.deger_araligi(sp, t.df)}. Bu sütun ne?",
                list(etiket), index=None, horizontal=True, key=f"belirsiz_{t.sha256[:12]}_{ad}",
            )
            secim = etiket.get(secilen)
            if secim is None:
                bekleyen.append(ad)
            elif secim == S.BASKA:
                if D.kararlar.get(ad, {}).get("kaynak") != "kullanici":
                    D.kararlar[ad] = {"rol": oneri, "kaynak": "kullanici"}
            else:
                D.kararlar[ad] = {"rol": secim, "kaynak": "soru"}
        if any(str(st.session_state.get(f"belirsiz_{t.sha256[:12]}_{ad}")).startswith("başka") for ad in t.belirsizler):
            st.caption("“Başka bir şey” dediğiniz sütunun rolünü aşağıdaki tabloda, Rol sütunundan seçin.")
    return bekleyen


def sutun_tablosu(t: S.YuklenenTablo) -> dict[str, dict]:
    """Bütün sütunlar; Rol düzenlenebilir. Etkin kararları döndürür ({sütun: {"rol", "kaynak"}})."""
    anahtar = f"roller_{t.sha256[:12]}"
    satirlar = []
    for ad, r in t.roller.items():
        k = D.kararlar.get(ad)
        rol, kaynak = (k["rol"], k["kaynak"]) if k else (S.arayuz_rolu(r), "otomatik")
        satirlar.append({"Sütun": ad, "Örnek değerler": S.ornek_degerler(t.df, ad), "Rol": S.ROL_ADI[rol],
                         "Kaynak": S.KAYNAK_ADI[kaynak]})
    # Tablodaki düzenlemeler (önceki çalıştırmadan) bu çalıştırmada da görünsün, kaynakları "kullanıcı" olsun
    for i, degisen in st.session_state.get(anahtar, {}).get("edited_rows", {}).items():
        if "Rol" in degisen and degisen["Rol"]:
            satirlar[int(i)]["Rol"], satirlar[int(i)]["Kaynak"] = degisen["Rol"], S.KAYNAK_ADI["kullanici"]
    tablo = st.data_editor(
        pd.DataFrame(satirlar), key=anahtar, hide_index=True, width="stretch", num_rows="fixed",
        disabled=["Sütun", "Örnek değerler", "Kaynak"],
        column_config={
            "Sütun": st.column_config.TextColumn("Sütun", width="medium"),
            "Örnek değerler": st.column_config.TextColumn("Örnek değerler (ilk 3 farklı)", width="large"),
            "Rol": st.column_config.SelectboxColumn("Rol", options=[S.ROL_ADI[r] for r in S.ROLLER], required=True,
                                                    help="Rolü değiştirmek için hücreye tıklayın"),
            "Kaynak": st.column_config.TextColumn("Kaynak", width="small"),
        },
    )
    etkin = {}
    for satir in tablo.to_dict("records"):
        ad, rol = satir["Sütun"], S.ADDAN_ROL[satir["Rol"]]
        kaynak = S.KAYNAK_ADDAN[satir["Kaynak"]]
        if kaynak != "otomatik" or rol != S.arayuz_rolu(t.roller[ad]):
            etkin[ad] = {"rol": rol, "kaynak": "kullanici" if kaynak == "otomatik" else kaynak}
    st.html('<div class="tva" style="font-size:14px;line-height:1.9">'
            + "<br>".join(f'{rozet(r)} <span class="tva-ikincil">{S.ROL_ACIKLAMASI[r]}</span>' for r in S.ROLLER)
            + "</div>")
    return etkin


def ekran_onay() -> None:
    t: S.YuklenenTablo = D.tablo
    st.html(adim_gostergesi(2))
    with st.container(key="tva-kart-dosya"):
        dosya_ozeti(t)
    bekleyen = belirsiz_sorular(t)
    with st.container(key="tva-kart-sutunlar"):
        st.html('<div class="tva"><div class="tva-kart-baslik">Sütunları kontrol edin</div>'
                '<div class="tva-ikincil">Her sütuna bir rol verdim. Yanlış olanı Rol hücresinden değiştirin.'
                '</div></div>')
        etkin = sutun_tablosu(t)
    hatalar = [h for ad, k in etkin.items()
               if (h := S.rol_hatasi(t.profil.sutunlar[ad], t.roller[ad], k["rol"]))]
    for h in hatalar:
        st.html(f'<div class="tva"><span class="tva-uyari">Uyarı</span> {e(h)}</div>')
    sol, sag = st.columns([2, 3], vertical_alignment="center")
    if sol.button("Onayla ve analize başla", type="primary", disabled=bool(bekleyen or hatalar),
                  width="stretch"):
        S.kararlari_yaz(t.sha256, etkin)
        D.kararlar = etkin
        D.rol_uzerine_yaz = S.rol_uzerine_yaz(t, etkin)
        D.ekran = "analiz"
        st.rerun()
    if bekleyen:
        sag.html('<div class="tva tva-ikincil">Önce sarı sorudaki seçimi yapın.</div>')
    elif hatalar:
        sag.html('<div class="tva tva-ikincil">Önce uyarıdaki rolü düzeltin.</div>')


# --- analiz: yan panel ------------------------------------------------------------------------------------
def duzenle() -> None:
    D.ekran = "onay"


def yan_panel() -> None:
    t: S.YuklenenTablo | None = D.tablo
    with st.sidebar:
        st.html('<div class="tva tva-panel-baslik">Dosya</div>')
        if t is None:
            st.html('<div class="tva tva-panel-bos">Henüz dosya yüklenmedi.</div>')
            return
        o = S.tablo_ozeti(t)
        st.html(f'<div class="tva"><div style="font-weight:700">{e(o["ad"])}</div>'
                f'<div class="tva-ikincil">{S.bicim.sayi(o["satir"])} satır, {o["sutun"]} sütun</div></div>')
        kutular = S.ozet_kutulari(t, D.kararlar)
        for satir in range(0, len(kutular), 2):                 # 2×2: st.columns(2), iki satır
            for sutun, (d, etiket) in zip(st.columns(2, gap="small"), kutular[satir:satir + 2]):
                uzun = " tva-ozet-deger-uzun" if len(d) > 7 else ""
                sutun.html(f'<div class="tva tva-ozet-kutu"><div class="tva-ozet-deger{uzun}">{e(d)}</div>'
                           f'<div class="tva-ozet-etiket">{e(etiket)}</div></div>')
        st.html('<hr class="tva-ayirici">')
        st.html('<div class="tva tva-panel-baslik">Sütun rolleri</div>')
        satirlar = [f'<div style="display:flex;justify-content:space-between;gap:8px;margin:3px 0">'
                    f'<span>{e(ad)}</span>{rozet(rol)}</div>' for ad, rol in S.etkin_roller(t, D.kararlar).items()]
        st.html(f'<div class="tva" style="font-size:14px">{"".join(satirlar)}</div>')
        st.button("Düzenle", on_click=duzenle, width="stretch", help="Sütun rollerini değiştir")
        if D.ekran == "analiz":
            st.html('<hr class="tva-ayirici">')
            st.html('<div class="tva tva-panel-baslik">Örnek komutlar</div>')
            for i, k in enumerate(ornek_komutlar(t.profil, _roller_icin_ornek(t))):
                st.button(k, key=f"ornek_{i}", on_click=komut_gonder, args=(k,), width="stretch")


def _roller_icin_ornek(t: S.YuklenenTablo):
    k = D.get("kurulum")
    return k.secici.pl.roller if k is not None else t.roller


# --- analiz: P5 oturumu ------------------------------------------------------------------------------------
def kurulum() -> O.Kurulum:
    """Tablo ve rol kararları için bir kez kurulur (rol değişince yeniden)."""
    anahtar = (D.tablo.sha256, tuple(sorted(D.rol_uzerine_yaz.items())))
    if D.get("kurulum_anahtari") != anahtar:
        with st.spinner("Sütun adlarını anlamlandırıyorum…"):
            D.kurulum = O.kur(D.tablo, D.rol_uzerine_yaz)
        D.kurulum_anahtari = anahtar
    return D.kurulum


def mesaj(**m) -> None:
    D.mesajlar.append(m)


def isle(k: Karar, komut: str) -> None:
    """P5 kararını sohbete koyar; soru ise bekleyen soru olur."""
    if k.tur == "soru":
        D.bekleyen = {"karar": k, "komut": komut, "cevaplar": {}}
        return
    D.bekleyen = None
    mesaj(kim="asistan", tur=k.tur, karar=k, komut=komut)


def komut_gonder(komut: str) -> None:
    D.gelen_komut = komut


def komutu_calistir(komut: str) -> None:
    bas = len(D.mesajlar)
    if D.bekleyen is not None:
        mesaj(kim="asistan", tur="iz", metin="Önceki soru cevaplanmadan yeni komut yazıldı; o komutu bıraktım.")
        D.bekleyen = None
    mesaj(kim="kullanici", metin=komut)
    for no in range(bas, len(D.mesajlar)):                # düşünürken kullanıcının mesajı görünsün
        mesaji_ciz(no, D.mesajlar[no])
    durum = O.sunucu_durumu()
    if durum != "hazir":
        mesaj(kim="asistan", tur="sunucu", durum=durum)
        return
    kur_ = kurulum()
    with st.spinner("Düşünüyorum…"):
        try:
            k = kur_.secici.anla(komut)
        except SunucuKapali:
            mesaj(kim="asistan", tur="sunucu", durum="kapali")
            return
    isle(k, komut)


def cevapla(soru_no: int, deger, etiket: str) -> None:
    """Soru kartındaki seçenek düğmesi. Partideki bütün sorular cevaplanınca P5'e devam edilir (model çağrılmaz)."""
    b = D.bekleyen
    k: Karar = b["karar"]
    soru = k.sorular[soru_no]
    b["cevaplar"][soru.parca] = deger
    mesaj(kim="asistan", tur="iz", metin=f"Sordum: “{soru.metin}” Cevabınız: {etiket}")
    if all(s.parca in b["cevaplar"] for s in k.sorular):
        isle(D.kurulum.secici.devam(k, b["cevaplar"]), b["komut"])


# --- analiz: kartlar ---------------------------------------------------------------------------------------
def anladigim_html(plan, bilinmeyen=frozenset()) -> str:
    if plan is None:
        return ""
    govde = "".join(
        (f'<span class="tva-parca{" tva-parca-bilinmiyor" if x.bilinmiyor else ""}">{e(x.metin)}</span>'
         if x.alan else e(x.metin)) for x in C.anladigim(plan, bilinmeyen))
    return f'<div class="tva tva-anladigim"><span class="tva-ikincil">Anladığım:</span> {govde}</div>'


def soru_karti() -> None:
    b = D.bekleyen
    k: Karar = b["karar"]
    kalan = [i for i, s in enumerate(k.sorular) if s.parca not in b["cevaplar"]]
    bilinmeyen = {s.parca for s in k.sorular if s.parca not in b["cevaplar"]}
    with st.chat_message("assistant", avatar=AVATAR_SVG):
        with st.container(key=f"tva-soru-{len(D.mesajlar)}"):
            ilk = k.sorular[kalan[0]]
            st.html(f'<div class="tva"><div class="tva-kart-etiket">Soru</div>'
                    f'<div style="font-weight:700;font-size:17px">Bir şeyi netleştirmem gerekiyor, soru '
                    f'{O.soru_sirasi(k, ilk.parca)} / en çok {SORU_SINIRI}</div></div>')
            if RP in bilinmeyen:
                st.html('<div class="tva">Bu komutu yapıp yapamayacağımdan emin değilim.</div>')
            st.html(anladigim_html(O.taban_plan(k, b["cevaplar"]), bilinmeyen - {RP}))
            for i in kalan:
                s = k.sorular[i]
                st.html(f'<div class="tva" style="font-weight:600;margin-top:6px">{e(s.metin)}</div>')
                secenekler = s.secenekler
                sutun = st.columns(min(len(secenekler) + (1 if s.diger else 0), 4))
                for j, sec in enumerate(secenekler):
                    deger = sec.plan if s.parca != RP else (RET if j == 0 else PLAN)
                    sutun[j % len(sutun)].button(sec.etiket, key=f"soru_{len(D.mesajlar)}_{i}_{j}", on_click=cevapla,
                                                 args=(i, deger, sec.etiket), width="stretch")
                if s.diger:
                    taban = O.taban_plan(k, b["cevaplar"]) or secenekler[0].plan
                    with sutun[len(secenekler) % len(sutun)].popover("Diğer…", width="stretch"):
                        st.caption("Seçeneklerde yoksa buradan seçin:")
                        for j, sec in enumerate(diger_secenekleri(s.parca, taban, D.kurulum.secici.pl)):
                            st.button(sec.etiket, key=f"diger_{len(D.mesajlar)}_{i}_{j}", on_click=cevapla,
                                      args=(i, sec.plan, sec.etiket), width="stretch")


def mesaji_ciz(no: int, m: dict) -> None:
    if m["kim"] == "kullanici":                         # sağda koyu balon, avatarsız (st.chat_message kullanılmaz)
        st.html(f'<div class="tva tva-kullanici" aria-label="Sizin mesajınız"><div class="tva-balon">'
                f'{e(m["metin"])}</div></div>')
        return
    with st.chat_message("assistant", avatar=AVATAR_SVG):
        tur = m["tur"]
        if tur == "iz":
            st.html(f'<div class="tva tva-iz">{e(m["metin"])}</div>')
        elif tur == "sunucu":
            baslik, nasil = O.SUNUCU_MESAJI[m["durum"]]
            with st.container(key=f"tva-acma-sunucu-{no}"):
                st.html(f'<div class="tva"><div class="tva-kart-etiket">Sunucu</div>'
                        f'<div style="font-weight:700">{e(baslik)}</div></div>')
                st.markdown(nasil)
        elif tur == "plan":                                     # adım 4'te sonuç kartı
            k: Karar = m["karar"]
            with st.container(key=f"tva-kart-sonuc-{no}"):
                st.html(f'<div class="tva tva-kart-baslik">{e(C.baslik(k.plan))}</div>' + anladigim_html(k.plan))
                tablo = D.kurulum.secici.yurutucu.tablo(k.plan)
                if tablo is not None:
                    st.dataframe(S.bicim.tablo(tablo), hide_index=True, width="stretch")
                if k.uyari:
                    st.html(f'<div class="tva"><span class="tva-uyari">Uyarı</span> {e(k.uyari)}</div>')
        else:                                                   # adım 5'te ret / açma / cevapsız kartları
            metin = {"ret": "Bu komutu yapamıyorum.", "acma": "Komutu biraz açar mısınız?",
                     "cevapsiz": "Komutu anlayamadım."}[tur]
            st.markdown(metin)


def ekran_analiz() -> None:
    st.html(adim_gostergesi(3))
    with st.chat_message("assistant", avatar=AVATAR_SVG):
        st.html(f'<div class="tva tva-kart"><b>{e(D.tablo.ad)}</b> hazır. Ne görmek istediğinizi Türkçe yazın; '
                'soldaki örnek komutlardan birine de tıklayabilirsiniz.</div>')
    yeni = st.chat_input("Komutunuzu yazın (ör. bölgelere göre toplam satış)")
    gelen = yeni or D.pop("gelen_komut", None)
    for no, m in enumerate(D.mesajlar):
        mesaji_ciz(no, m)
    if gelen and gelen.strip():
        komutu_calistir(gelen.strip())
        st.rerun()
    if D.bekleyen is not None:
        soru_karti()


st.html(ust_serit())
yan_panel()
{"yukle": ekran_yukle, "onay": ekran_onay, "analiz": ekran_analiz}[D.ekran if D.tablo is not None else "yukle"]()
