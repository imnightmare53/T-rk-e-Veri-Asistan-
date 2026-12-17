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
from nlu.secim import (PLAN, RET, RP, SORU_SINIRI, Karar, SunucuKapali, diger_secenekleri,  # noqa: E402
                       parca_etiketi)
from ui import duzenleme as DZ  # noqa: E402
from ui import grafik_istegi as GI  # noqa: E402
from ui import kartlar as K  # noqa: E402
from ui import cumle as C  # noqa: E402
from ui import oturum as O  # noqa: E402
from ui import sonuc as R  # noqa: E402
from ui import sutunlar as S  # noqa: E402
from ui import temizlik as TZ  # noqa: E402
from ui.ornekler import ornek_komutlar  # noqa: E402
from viz import gorunum as G  # noqa: E402
from ui.tema import AVATAR_SVG, DIL_BETIGI, SEKME_SIMGESI, adim_gostergesi, rozet, tema_css, ust_serit  # noqa: E402

st.set_page_config(page_title="Türkçe Veri Asistanı", page_icon=str(SEKME_SIMGESI), layout="centered",
                   initial_sidebar_state="expanded")
st.html(f"<style>{tema_css()}</style>")
st.html(DIL_BETIGI, unsafe_allow_javascript=True)            # sayfa dili Türkçe (Chrome çeviri önermesin)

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
        satirlar.append({"Sütun": ad, "Örnek değerler": S.ornek_degerler(t.df, ad, duz=rol in ("kimlik", "zaman")), "Rol": S.ROL_ADI[rol],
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
            temizle_menusu()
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
        satirlar = [f'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;'
                    f'margin:3px 0"><span>{e(ad)}</span>{rozet(rol)}</div>' for ad, rol in S.etkin_roller(t, D.kararlar).items()]
        st.html(f'<div class="tva" style="font-size:14px">{"".join(satirlar)}</div>')
        st.button("Düzenle", on_click=duzenle, width="stretch", help="Sütun rollerini değiştir")
        if D.ekran == "analiz":
            st.html('<hr class="tva-ayirici">')
            st.html('<div class="tva tva-panel-baslik">Örnek komutlar</div>')
            for i, k in enumerate(ornek_komutlar(t.profil, _roller_icin_ornek(t))):
                st.button(k, key=f"ornek_{i}", on_click=komut_gonder, args=(k,), width="stretch")
        temizle_menusu()


def sohbeti_temizle() -> None:
    D.mesajlar, D.bekleyen = [], None


def kayitlari_sil() -> None:
    TZ.kayitlari_sil()
    D.temizle_onay = False
    baska_dosya()


def temizle_menusu() -> None:
    st.html('<hr class="tva-ayirici">')
    with st.popover("Temizle", width="stretch"):
        if D.tablo is not None:
            st.button("Sohbeti temizle", on_click=sohbeti_temizle, width="stretch",
                      disabled=not D.mesajlar and D.bekleyen is None, help="Tablo yüklü kalır")
            st.button("Başka dosya seç", key="temizle_baska", on_click=baska_dosya, width="stretch")
            st.html('<hr class="tva-ayirici">')
        o = TZ.kayit_ozeti()
        st.html(f'<div class="tva"><div class="tva-kart-etiket tva-ikincil">Bilgisayarda kayıtlı '
                f'({e(S.uygulama_klasoru())})</div>'
                + "".join(f"<div>{e(x)}</div>" for x in TZ.ozet_satirlari(o)) +
                '<div class="tva-ikincil" style="margin-top:4px">Sütun adı karşılıkları (önbellek) silinmez.</div></div>')
        if not o.bos_mu():
            onay = st.checkbox("Hepsini silmek istediğimi onaylıyorum", key="temizle_onay")
            st.button("Kayıtlı verileri sil", on_click=kayitlari_sil, disabled=not onay, type="primary",
                      width="stretch", help="Sohbet ve yüklü tablo da kapanır")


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


def isle(k: Karar, komut: str, istek: GI.Istek | None = None) -> None:
    """P5 kararını sohbete koyar; soru ise bekleyen soru olur. istek: komuttan ayıklanan grafik isteği."""
    if k.tur == "soru":
        D.bekleyen = {"karar": k, "komut": komut, "cevaplar": {}, "istek": istek}
        return
    D.bekleyen = None
    mesaj(kim="asistan", tur=k.tur, karar=k, komut=komut, plan=k.plan, uyari=k.uyari, duzenleme=0, hata="",
          istek=istek, grafik_turu=None, tur_surum=0)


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
    kalan, istek = GI.ayikla(komut, kur_.secici.pl.profil.df.columns)   # grafik isteği P5'e gitmez
    with st.spinner("Düşünüyorum…"):
        try:
            k = kur_.secici.anla(kalan)
        except SunucuKapali:
            mesaj(kim="asistan", tur="sunucu", durum="kapali")
            return
    isle(k, kalan, istek)


def cevapla(soru_no: int, deger, etiket: str) -> None:
    """Soru kartındaki seçenek düğmesi. Partideki bütün sorular cevaplanınca P5'e devam edilir (model çağrılmaz)."""
    b = D.bekleyen
    k: Karar = b["karar"]
    soru = k.sorular[soru_no]
    b["cevaplar"][soru.parca] = deger
    mesaj(kim="asistan", tur="iz", metin=f"Sordum: “{soru.metin}” Cevabınız: {etiket}")
    if all(s.parca in b["cevaplar"] for s in k.sorular):
        isle(D.kurulum.secici.devam(k, b["cevaplar"]), b["komut"], b.get("istek"))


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


# --- analiz: sonuç kartı -----------------------------------------------------------------------------------
def parca_degistir(no: int, yeni, alan: str) -> None:
    """"Anladığım" parçası, "+ Filtre ekle", "+ Sıralama ekle", uyarının önerisi: modeller çağrılmadan yeniden
    çalıştırır. `alan` değişen parça (ui/cumle.py alan adı; "filtre:0" gibi sıra numarası atılır)."""
    m = D.mesajlar[no]
    d = DZ.uygula(D.kurulum.secici.pl, D.kurulum.secici.yurutucu, yeni)
    if d.hata:
        m["hata"] = d.hata
        return
    degisen = list(m.get("degisen", []))
    if (ad := alan.split(":")[0]) not in degisen:
        degisen.append(ad)
    m.update(plan=d.plan, uyari=d.uyari, hata="", duzenleme=m["duzenleme"] + 1, degisen=degisen)


def filtre_ekle(no: int) -> None:
    sutun, op, deger = (D.get(f"fe_sutun_{no}"), D.get(f"fe_op_{no}"), D.get(f"fe_deger_{no}"))
    if sutun is None or deger is None:
        D.mesajlar[no]["hata"] = "Filtre için sütun ve değer seçin."
        return
    parca_degistir(no, DZ.filtre_ekle(D.mesajlar[no]["plan"], sutun, op, deger), "filtre")


def siralama_ekle(no: int) -> None:
    yon = "azalan" if D.get(f"se_yon_{no}", "büyükten küçüğe") == "büyükten küçüğe" else "artan"
    parca_degistir(no, DZ.siralama_ekle(D.mesajlar[no]["plan"], yon, int(D.get(f"se_n_{no}") or 0)), "siralama")


def tur_sec(no: int, tur, gorunum: str) -> None:
    """Grafik türü (seçici ya da cümledeki grafik parçası): plan değişmez, yalnız çizim."""
    m = D.mesajlar[no]
    m["grafik_turu"] = tur
    m["tur_surum"] = m.get("tur_surum", 0) + 1
    D[f"gorunum_{no}"] = gorunum


def tur_secici_degisti(no: int, anahtar: str) -> None:
    tur_sec(no, D[anahtar], "Grafik")


def anladigim_satiri(no: int, m: dict, grafik: str | None = None, turler=()) -> None:
    """Cümle tek bir yatay akışta: düz kelimeler ve değiştirilebilir parçalar (st.popover). Satır sonunda kayar.
    grafik: kullanıcı türü yazdıysa cümlenin sonundaki grafik parçası; turler: o sonuca uygun türler."""
    plan, pl = m["plan"], D.kurulum.secici.pl
    with st.container(horizontal=True, wrap=True, gap=None, vertical_alignment="center",
                      key=f"tva-cumle-{no}"):
        st.html('<span class="tva tva-kelime tva-ikincil">Anladığım:</span>', width="content")
        for j, birim in enumerate(C.akis_birimleri(C.anladigim(plan, grafik=grafik))):
            if len(birim) == 1:
                cumle_ogesi(no, m, j, birim[0], plan, pl, turler)
                continue
            # parça + noktalama: satır sonunda bölünmeyen tek birim
            with st.container(horizontal=True, wrap=False, gap=None, vertical_alignment="center", width="content",
                              key=f"tva-cumle-birim-{no}-{j}"):
                for oge in birim:
                    cumle_ogesi(no, m, j, oge, plan, pl, turler)
    ek_dugmeleri(no, m, plan, pl)


def cumle_ogesi(no: int, m: dict, j: int, oge, plan, pl, turler) -> None:
    """Cümlenin bir öğesi: düz kelime (noktalaması bitişik) ya da değiştirilebilir parça (popover)."""
    tur, x = oge
    if tur == "kelime":
        noktalama = " tva-noktalama" if x in C.NOKTALAMA else ""
        st.html(f'<span class="tva tva-kelime{noktalama}">{e(x)}</span>', width="content")
        return
    if x.alan == "grafik":
        with st.popover(x.metin, key=f"tva-parca-{no}-{m['duzenleme']}-{m.get('tur_surum', 0)}-{j}",
                        help="Grafik türünü değiştirmek için tıklayın"):
            st.caption("Şununla göster:")
            for i, t in enumerate(turler):
                st.button(G.TUR_ADI[t], key=f"gt_{no}_{m['duzenleme']}_{i}", on_click=tur_sec,
                          args=(no, t, "Grafik"), width="stretch")
            st.button("Tablo", key=f"gt_{no}_{m['duzenleme']}_tablo", on_click=tur_sec,
                      args=(no, m.get("grafik_turu"), "Tablo"), width="stretch")
        return
    secenekler = DZ.secenekler(x.alan, plan, pl)
    with st.popover(x.metin, key=f"tva-parca-{no}-{m['duzenleme']}-{j}", help="Değiştirmek için tıklayın",
                    disabled=not secenekler):
        st.caption("Şununla değiştir:")
        for i, sec in enumerate(secenekler):
            st.button(sec.etiket, key=f"pd_{no}_{m['duzenleme']}_{j}_{i}", on_click=parca_degistir,
                      args=(no, sec.plan, x.alan), width="stretch")


def ek_dugmeleri(no: int, m: dict, plan, pl) -> None:
    with st.container(horizontal=True, gap="small", key=f"tva-ekle-{no}"):
        with st.popover("+ Filtre ekle", key=f"tva-ekle-filtre-{no}-{m['duzenleme']}"):
            sutunlar = [s for s in pl.profil.df.columns if pl.profil.sutunlar[s].tip in ("metin", "sayisal")]
            sutun = st.selectbox("Sütun", sutunlar, key=f"fe_sutun_{no}")
            if pl.profil.sutunlar[sutun].tip == "sayisal":
                st.selectbox("Koşul", list(DZ.OP_ADI), format_func=DZ.OP_ADI.get, key=f"fe_op_{no}")
                st.number_input("Değer", key=f"fe_deger_{no}", value=None, placeholder="sayı yazın")
            else:
                st.selectbox("Koşul", ["==", "!="], format_func=DZ.OP_ADI.get, key=f"fe_op_{no}")
                st.selectbox("Değer", DZ.filtre_degerleri(pl, sutun), key=f"fe_deger_{no}", index=None,
                             placeholder="değer seçin")
            st.button("Filtreyi ekle", type="primary", key=f"fe_ekle_{no}", on_click=filtre_ekle, args=(no,))
        if plan.siralama is None:
            with st.popover("+ Sıralama ekle", key=f"tva-ekle-sirala-{no}-{m['duzenleme']}"):
                st.radio("Yön", ["büyükten küçüğe", "küçükten büyüğe"], key=f"se_yon_{no}", horizontal=True)
                st.number_input("İlk kaç tanesi? (0: hepsi)", min_value=0, step=1, value=0, key=f"se_n_{no}")
                st.button("Sıralamayı ekle", type="primary", key=f"se_ekle_{no}", on_click=siralama_ekle, args=(no,))


def karar_izi_html(k: Karar, m: dict) -> str:
    iz = O.karar_izi(k)
    adlar = {RP: "ret / plan", "işlem": "işlem", "ölçü": "ölçü", "grup": "grup", "filtre": "filtre"}
    bas = "".join(f"<th>{e(a)}</th>" for a in iz.adaylar)
    satirlar = []
    for pc, oy in iz.oylar.items():
        ayrisan = pc in iz.ayrisan
        etiket = ' <span class="tva-iz-etiket">ayrıştı</span>' if ayrisan else ""
        hucre = "".join(f"<td>{e(oy.get(a, '–'))}</td>" for a in iz.adaylar)
        satirlar.append(f'<tr class="{"tva-iz-ayrisan" if ayrisan else ""}"><th>{adlar[pc]}{etiket}</th>{hucre}</tr>')
    notlar = []
    if not iz.t_soruldu:
        notlar.append("Kurallar, Model L250 ve Model Y her parçada anlaştığı için Model T'ye sorulmadı.")
    if iz.sorulan:
        cevap = []
        for pc in iz.sorulan:
            c = k.cevaplar.get(pc)
            metin = {RET: "ret", PLAN: "plan dene"}.get(c) if isinstance(c, str) else (
                parca_etiketi(pc, c) if c is not None else "cevaplanmadı")
            cevap.append(f"{adlar[pc]}: {metin}")
        notlar.append("Size sorulan: " + "; ".join(cevap) + ".")
    elif not iz.ayrisan:
        notlar.append("Bütün adaylar aynı sonucu verdi; soru sorulmadı.")
    else:
        notlar.append("Her parçada oyların yarısından fazlasını alan değer seçildi; soru gerekmedi.")
    if m.get("degisen"):
        notlar.append(f"Siz sonra {R.degisen_notu(m['degisen'])} (modeller yeniden çağrılmadı; yukarıdaki oylar ilk "
                      "kararındır).")
    return (f'<div class="tva"><table class="tva-iz-tablo"><thead><tr><th>parça</th>{bas}</tr></thead>'
            f'<tbody>{"".join(satirlar)}</tbody></table>'
            + "".join(f'<p class="tva-ikincil" style="margin:6px 0 0">{e(n)}</p>' for n in notlar) + "</div>")


def sonuc_karti(no: int, m: dict) -> None:
    from data.executor import calistir
    from viz.charts import ciz
    plan, k = m["plan"], m["karar"]
    pl = D.kurulum.secici.pl
    try:
        sonuc = calistir(pl.profil.df, plan)
    except Exception as hata:                               # noqa: BLE001 (plan P5'te çalışmıştı; düzenleme denetlendi)
        st.error(f"Sonuç hesaplanamadı: {hata}")
        return
    baslik = C.baslik(plan)
    with st.container(key=f"tva-kart-sonuc-{no}"):
        sol, sag = st.columns([5, 2], vertical_alignment="top")
        sol.html(f'<div class="tva tva-kart-baslik">{e(baslik)}</div>')
        if sonuc.satir_once == sonuc.satir_sonra:
            bilgi = f"{S.bicim.sayi(sonuc.satir_once)} satırın hepsi kullanıldı"
        else:
            bilgi = (f"{S.bicim.sayi(sonuc.satir_once)} satırın {S.bicim.sayi(sonuc.satir_sonra)} tanesi "
                     "kullanıldı (filtre)")
        not_ = (f'<div class="tva-degisen">✎ {e(R.degisen_notu(m["degisen"]))}</div>' if m.get("degisen") else "")
        sag.html(f'<div class="tva tva-ikincil tva-kart-bilgi">{e(bilgi)}{not_}</div>')
        # Grafik türü: kullanıcının seçimi > komuttaki istek (uygunsa; değilse en yakın tür ve not) > varsayılan
        turler = G.secenekler(plan, sonuc)
        istek = m.get("istek")
        uyg = GI.uygula(istek, plan, sonuc) if istek is not None else None
        secili = m.get("grafik_turu") if m.get("grafik_turu") in turler else None
        tur = secili or (uyg.tur if uyg else G.varsayilan(plan, sonuc))
        grafik_notu = uyg.not_ if uyg is not None and m.get("tur_surum", 0) == 0 else None
        varsayilan_gorunum = ("Tablo" if (uyg is not None and uyg.gorunum == "Tablo") or not turler else "Grafik")
        gorunum_simdi = D.get(f"gorunum_{no}", varsayilan_gorunum)
        anladigim_satiri(no, m, GI.cumle_parcasi(tur, gorunum_simdi) if istek is not None else None, turler)
        if m["hata"]:
            st.html(f'<div class="tva"><span class="tva-uyari tva-uyari-hata">Değişmedi</span> {e(m["hata"])}</div>')
        if m["uyari"]:
            uyari_karti(no, plan, sonuc.tablo)
        for u in [*plan.uyarilar, *(x for x in sonuc.uyarilar if not (m["uyari"] and x == "Filtreye uyan kayıt yok."))]:
            st.html(f'<div class="tva"><span class="tva-uyari">Uyarı</span> {e(u)}</div>')
        if grafik_notu:
            st.html(f'<div class="tva tva-grafik-notu">{e(grafik_notu)}</div>')
        oran = R.oran_parcalari(pl.profil.df, plan) if tur in (G.Tur.YUZDE, G.Tur.HALKA) and sonuc.tur == "sayi" else None
        egilim = bool(D.get(f"egilim_{no}")) if tur is G.Tur.NOKTA else False
        fig = ciz(sonuc, plan, tur, egilim=egilim, oran=oran, kosul_adi=R.kosul_adi(plan))
        secenek = ["Grafik", "Tablo", "Plan"]
        sol_g, sag_g = st.columns([3, 2], vertical_alignment="center")
        with sol_g:
            ilk = {} if f"gorunum_{no}" in D else {"default": varsayilan_gorunum}   # durum API'siyle çakışmasın
            gorunum = st.segmented_control("Görünüm", secenek, key=f"gorunum_{no}", label_visibility="collapsed",
                                           required=True, **ilk)
        if gorunum == "Grafik" and len(turler) > 1:
            anahtar = f"gtur_{no}_{m['duzenleme']}_{m.get('tur_surum', 0)}"
            sag_g.selectbox("Grafik türü", turler, index=turler.index(tur) if tur in turler else 0, key=anahtar,
                            format_func=lambda t: f"Grafik türü: {G.TUR_ADI[t]}", label_visibility="collapsed",
                            on_change=tur_secici_degisti, args=(no, anahtar))
        if gorunum == "Grafik" and tur is G.Tur.NOKTA:
            st.checkbox("Eğilim çizgisi", key=f"egilim_{no}")
        if gorunum == "Grafik" and sonuc.tur == "sayi" and fig is None:
            st.html(f'<div class="tva tva-buyuk-sayi">{e(S.bicim.sayi(sonuc.deger))}</div>'
                    f'<div class="tva tva-ikincil">{e(sonuc.y or "")} · {e(R.baglam_satiri(plan, sonuc))}</div>')
        elif gorunum == "Grafik" and fig is not None:
            st.plotly_chart(fig, theme=None, key=f"grafik_{no}_{m['duzenleme']}_{m.get('tur_surum', 0)}",
                            config={"displaylogo": False, "modeBarButtonsToRemove": ["select2d", "lasso2d"],
                                    "toImageButtonOptions": {"format": "png", "filename": R.dosya_adi(baslik),
                                                             "scale": 2}})
        elif gorunum == "Plan":
            st.code(plan.to_json(indent=2), language="json")
        else:
            if gorunum == "Grafik":
                st.caption("Bu sonuç için grafik yok; tablo gösteriliyor.")
            st.dataframe(S.bicim.tablo(sonuc.tablo, duz=R.duz_sutunlar(pl)), hide_index=True, width="stretch")
            toplam = R.toplam_satiri(sonuc.tablo, plan)
            if toplam:
                st.html('<div class="tva tva-toplam">' + "".join(
                    f'<span><span class="tva-ikincil">{e(ad if ad.startswith("Toplam") else "Toplam " + ad)}:</span> <b>{e(d)}</b></span>'
                    for ad, d in toplam) + "</div>")
        st.download_button("CSV indir", R.csv_baytlari(sonuc.tablo), file_name=f"{R.dosya_adi(baslik)}.csv",
                           mime="text/csv", key=f"csv_{no}_{m['duzenleme']}", icon=":material/download:")
        with st.expander("Sistem nasıl karar verdi?"):
            st.html(karar_izi_html(k, m))
            st.html(f'<pre class="tva-json">{e(plan.to_json(indent=2))}</pre>')


# --- analiz: uyarı, ret ve açma kartları --------------------------------------------------------------------
def uyari_karti(no: int, plan, tablo) -> None:
    """Sonuç kontrolünün uyarısı: sarı etiket, neden, varsa öneri düğmesi (modeller çağrılmadan yeniden çalışır)."""
    u = K.supheli_uyari(plan, D.kurulum.secici.pl, tablo)
    if u is None:
        return
    with st.container(key=f"tva-uyari-{no}-{D.mesajlar[no]['duzenleme']}", horizontal=True, wrap=True,
                      vertical_alignment="center", gap="small"):
        st.html(f'<div class="tva"><span class="tva-uyari">{e(u.baslik)}</span> {e(u.neden)}</div>', width="stretch")
        if u.oneri_plani is not None:
            st.button(u.oneri_etiketi, key=f"oneri_{no}_{D.mesajlar[no]['duzenleme']}", on_click=parca_degistir,
                      args=(no, u.oneri_plani, "filtre"))


def ornek_dugmeleri(no: int, ornekler: list[str], etiket: str | None = None) -> None:
    with st.container(horizontal=True, wrap=True, gap="small"):
        for i, o in enumerate(ornekler):
            st.button(etiket or o, key=f"kart_ornek_{no}_{i}", on_click=komut_gonder, args=(o,),
                      icon=":material/arrow_forward:" if etiket else None)


def ret_karti(no: int, m: dict) -> None:
    r = K.ret_icerigi(m["karar"], D.kurulum.secici.pl)
    with st.container(key=f"tva-ret-{no}"):
        st.html(f'<div class="tva"><div class="tva-kart-etiket">Yapamıyorum</div>'
                f'<div class="tva-kart-baslik">{e(r.baslik)}</div><p style="margin:4px 0 0">{e(r.neden)}</p>'
                + (f'<p class="tva-kucuk" style="margin:6px 0 0">Tablodaki sütunlar: {e(", ".join(r.sutunlar))}</p>'
                   if r.sutunlar else "")
                + ('<p style="margin:10px 0 0;font-weight:600">Bunun yerine şunları deneyebilirsiniz:</p>'
                   if r.ornekler else "") + "</div>")
        ornek_dugmeleri(no, r.ornekler)


def acma_karti(no: int, m: dict) -> None:
    k: Karar = m["karar"]
    pl = D.kurulum.secici.pl
    a = K.acma_icerigi(k, pl)
    if m["tur"] == "acma":
        baslik = f"Komutta {len(a.parcalar)} parçadan emin olamadım"
        govde = (f"Bunlar için {SORU_SINIRI}'den fazla soru sormam gerekirdi; komutu biraz daha açık yazar "
                 "mısınız?")
    else:
        baslik = "Bu komuttan çalışan bir plan çıkaramadım"
        govde = "Adayların önerdiği planların hiçbiri bu tabloda sonuç vermedi; komutu biraz daha açık yazar mısınız?"
    satirlar = "".join(
        f'<li><b>{e(ad)}</b>: {e(" / ".join(d)) if d else "aday yok"}</li>' for ad, d in a.parcalar)
    with st.container(key=f"tva-acma-{no}"):
        st.html(f'<div class="tva"><div class="tva-kart-etiket">Biraz açar mısınız?</div>'
                f'<div class="tva-kart-baslik">{e(baslik)}</div><p style="margin:4px 0 0">{e(govde)}</p>'
                + (f'<ul class="tva-acma-liste">{satirlar}</ul>' if satirlar else "")
                + (f'<p style="margin:10px 0 0">Örneğin: <b>“{e(a.ornek)}”</b></p>' if a.ornek else "") + "</div>")
        if a.ornek:
            ornek_dugmeleri(no, [a.ornek], etiket="Bu örneği kullan")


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
        elif tur == "plan":
            sonuc_karti(no, m)
        elif tur == "ret":
            ret_karti(no, m)
        elif tur in ("acma", "cevapsiz"):
            acma_karti(no, m)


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
if serit := O.sunucu_serit_html(O.sunucu_durumu_onbellekli()):      # açılışta ve her ekranda görünür
    st.html(serit)
yan_panel()
{"yukle": ekran_yukle, "onay": ekran_onay, "analiz": ekran_analiz}[D.ekran if D.tablo is not None else "yukle"]()
