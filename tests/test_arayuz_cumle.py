"""Plandan başlık ve "Anladığım" cümlesi (ui/cumle.py), örnek komut şablonları (ui/ornekler.py), soru kartının
taban planı ve karar izi (ui/oturum.py)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Planlayici
from nlu.schema import AnalizPlani, Filtre, Islem, Pay, Periyot, Siralama, Zaman
from nlu.secim import Secici, diger_secenekleri
from ui import cumle as C
from ui import oturum as O
from ui.ornekler import ornek_komutlar

KOK = Path(__file__).resolve().parents[1]
VERI = KOK / "eval" / "datasets"


def P(**k) -> AnalizPlani:
    return AnalizPlani(**k)


def cumle(plan, bilinmeyen=frozenset()) -> str:
    return C.duz_metin(C.anladigim(plan, bilinmeyen))


# --- her işlem ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("plan, beklenen", [
    (P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"),
     "[Bölge] sütununa göre gruplayıp [Satış Tutarı] sütununun [toplamını] aldım."),
    (P(islem=Islem.ORTALAMA, olcu="Yaş"), "[Yaş] sütununun [ortalamasını] aldım."),
    (P(islem=Islem.SAYIM, boyut="Şehir"), "[Şehir] sütununa göre gruplayıp [satırları saydım]."),
    (P(islem=Islem.MIN, olcu="Fiyat"), "[Fiyat] sütununun [en küçük değerini] buldum."),
    (P(islem=Islem.MAKS, olcu="Fiyat"), "[Fiyat] sütununun [en büyük değerini] buldum."),
    (P(islem=Islem.MEDYAN, olcu="Maaş"), "[Maaş] sütununun [medyanını] aldım."),
    (P(islem=Islem.STD_SAPMA, olcu="Maaş"), "[Maaş] sütununun [standart sapmasını] hesapladım."),
    (P(islem=Islem.LISTE), "[satırları listeledim]."),
    (P(islem=Islem.DAGILIM, olcu="Satış Tutarı"), "[Satış Tutarı] sütununun [dağılımını] çıkardım."),
    (P(islem=Islem.DAGILIM, boyut="Ürün Kategorisi"), "[Ürün Kategorisi] sütununun [dağılımını] çıkardım."),
    (P(islem=Islem.EGILIM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY)),
     "[Tarih] sütununu [aylara] göre gruplayıp [Satış Tutarı] sütununun [zaman içindeki değişimini] çıkardım."),
    (P(islem=Islem.ILISKI, olcu="Satış Tutarı", olcu2="Satış Adedi"),
     "[Satış Adedi] sütunu ile [Satış Tutarı] sütunu arasındaki [ilişkiye] baktım."),
])
def test_islem_kaliplari(plan, beklenen):
    assert cumle(plan) == beklenen


def test_zaman_filtre_ve_siralama():
    plan = P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge", zaman=Zaman("Tarih", Periyot.CEYREK),
             filtreler=[Filtre("Ürün Kategorisi", "==", "Gıda"), Filtre("Tarih", "yil==", 2024)],
             siralama=Siralama("azalan", 5))
    assert cumle(plan) == (
        "[Ürün Kategorisi = Gıda] ve [2024 yılı] olan satırlarda [Bölge] sütununa göre ve [Tarih] sütununu "
        "[çeyreklere] göre gruplayıp [Satış Tutarı] sütununun [toplamını] aldım, sonucu [büyükten küçüğe] "
        "sıraladım, ilk [5] tanesini aldım.")


def test_liste_siralamasi_olcuyu_yazar_ve_n_yoksa_ilk_yazilmaz():
    assert cumle(P(islem=Islem.LISTE, olcu="Fiyat", siralama=Siralama("artan"))) == \
        "[satırları listeledim], sonucu [Fiyat] sütununa göre [küçükten büyüğe] sıraladım."


def test_ek_olculer_ve_pay():
    assert cumle(P(islem=Islem.TOPLAM, olcu="Adet", ek_olculer=["Tutar"], boyut="Bölge")) == \
        "[Bölge] sütununa göre gruplayıp [Adet, Tutar] sütunlarının [toplamını] aldım."
    assert cumle(P(islem=Islem.TOPLAM, olcu="Tutar", boyut="Bölge", pay=Pay([]))).endswith(
        "[toplamını] aldım ve sonucu yüzde olarak verdim.")


def test_alanlar_p5_parcalarina_baglanir():
    plan = P(islem=Islem.TOPLAM, olcu="Tutar", boyut="Bölge", filtreler=[Filtre("Şehir", "==", "Ankara")],
             siralama=Siralama("azalan", 3))
    alanlar = {x.alan: x.p5_parcasi for x in C.anladigim(plan) if x.alan}
    assert alanlar == {"filtre:0": "filtre", "boyut": "grup", "olcu": "ölçü", "islem": "işlem",
                       "siralama_yon": "işlem", "siralama_n": "işlem"}


def test_bilinmeyen_parca_soru_isareti():
    plan = P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge")
    assert cumle(plan, {"ölçü"}) == "[Bölge] sütununa göre gruplayıp [?] sütununun [toplamını] aldım."
    assert cumle(plan, {"grup", "işlem"}) == \
        "[?] sütununa göre gruplayıp [Satış Tutarı] sütununun [?] hesapladım."
    assert cumle(plan, {"filtre"}).startswith("[?] olan satırlarda ")
    assert all(x.bilinmiyor for x in C.anladigim(plan, {"ölçü"}) if x.metin == "?")


# --- başlık ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("plan, beklenen", [
    (P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge"), "Bölge bazında toplam Satış Tutarı"),
    (P(islem=Islem.ORTALAMA, olcu="Satış Adedi", zaman=Zaman("Tarih", Periyot.AY)), "Aylara göre ortalama Satış Adedi"),
    (P(islem=Islem.SAYIM), "Kayıt sayısı"),
    (P(islem=Islem.SAYIM, filtreler=[Filtre("Şehir", "==", "Ankara")]), "Kayıt sayısı (Şehir: Ankara)"),
    (P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Şehir", siralama=Siralama("azalan", 5)),
     "Şehir bazında toplam Satış Tutarı, ilk 5"),
    (P(islem=Islem.DAGILIM, boyut="Ürün Kategorisi"), "Ürün Kategorisi dağılımı"),
    (P(islem=Islem.ILISKI, olcu="Satış Tutarı", olcu2="Satış Adedi"), "Satış Adedi ile Satış Tutarı ilişkisi"),
    (P(islem=Islem.EGILIM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.YIL)), "Yıllara göre Satış Tutarı değişimi"),
    (P(islem=Islem.LISTE, olcu="Fiyat", siralama=Siralama("azalan", 5)), "Satırlar, Fiyat sırasıyla, ilk 5"),
    (P(islem=Islem.MEDYAN, olcu="Maaş"), "Medyan Maaş"),
    # filtreler başlıkta, parantez içinde
    (P(islem=Islem.TOPLAM, olcu="Satış Tutarı", zaman=Zaman("Tarih", Periyot.AY),
       filtreler=[Filtre("Ürün Kategorisi", "==", "Gıda")]),
     "Aylara göre toplam Satış Tutarı (Ürün Kategorisi: Gıda)"),
    (P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Bölge",
       filtreler=[Filtre("Ürün Kategorisi", "in", ["Gıda", "Giyim"])]),
     "Bölge bazında toplam Satış Tutarı (Ürün Kategorisi: Gıda, Giyim)"),
    (P(islem=Islem.SAYIM, boyut="Bölge", filtreler=[Filtre("Satış Tutarı", ">", 10000)]),
     "Bölge bazında kayıt sayısı (Satış Tutarı > 10.000)"),
    (P(islem=Islem.ORTALAMA, olcu="Satış Tutarı",
       filtreler=[Filtre("Bölge", "==", "Ege"), Filtre("Satış Adedi", ">=", 2.5)]),
     "Ortalama Satış Tutarı (Bölge: Ege, Satış Adedi ≥ 2,5)"),
    (P(islem=Islem.TOPLAM, olcu="Satış Tutarı", boyut="Şehir", filtreler=[Filtre("Bölge", "!=", "Ege")],
       siralama=Siralama("azalan", 5)),
     "Şehir bazında toplam Satış Tutarı (Bölge: Ege dışında), ilk 5"),
    (P(islem=Islem.TOPLAM, olcu="Satış Tutarı", filtreler=[Filtre("Tarih", "yil==", 2024)]),
     "Toplam Satış Tutarı (2024 yılı)"),
])
def test_baslik(plan, beklenen):
    assert C.baslik(plan) == beklenen


# --- örnek komutlar ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("dosya, beklenen", [
    ("satis.csv", ["Bölge bazında toplam Satış Adedi", "aylara göre toplam Satış Adedi",
                   "Satış Adedi ile Satış Tutarı arasındaki ilişki"]),
    ("ibb_muze_ziyaretci.xlsx", ["Müze Adı bazında toplam Değer", "her Müze Adı için kaç kayıt var",
                                 "Değer sütununun dağılımı"]),
])
def test_ornek_komutlar(dosya, beklenen):
    pl = Planlayici(profille(duzenle(yukle(VERI / dosya).df).df))
    assert ornek_komutlar(pl.profil, pl.roller) == beklenen


@pytest.mark.parametrize("dosya", ["satis.csv", "sentetik_hastane.csv", "sentetik_okul.csv", "ibb_dogalgaz_aylik.xlsx",
                                   "ibb_muze_ziyaretci.xlsx", "gorulmemis_kafe.csv"])
def test_ornek_komutlari_kurallar_anlar(dosya):
    pl = Planlayici(profille(duzenle(yukle(VERI / dosya).df).df))
    komutlar = ornek_komutlar(pl.profil, pl.roller)
    assert len(komutlar) == 3
    assert all(pl.planla(k).plan is not None for k in komutlar)


# --- soru kartı: taban plan, sıra, iz; "Diğer…" -------------------------------------------------------------
def _secici_ve_hamlar():
    pl = Planlayici(profille(duzenle(yukle(VERI / "satis.csv").df).df))

    def h(komut, m):
        d = {a: v for a, v in pl.planla(komut).plan.to_dict().items() if a not in ("grafik", "guven", "uyarilar")}
        if m in ("L250", "T"):
            d["olcu"] = "Satış Adedi"
        if m == "T":
            d["islem"] = "ortalama"
        return json.dumps(d, ensure_ascii=False), "stop"
    return Secici(pl, hamlar=h)


def test_soru_karti_taban_plan_ve_iz():
    s = _secici_ve_hamlar()
    k = s.anla("bölgelere göre toplam satış")
    assert k.tur == "soru" and [x.parca for x in k.sorular] == ["ölçü"]
    assert O.soru_sirasi(k, "ölçü") == 1
    taban = O.taban_plan(k)
    assert taban.boyut == "Bölge" and taban.islem is Islem.TOPLAM
    assert cumle(taban, {"ölçü"}) == "[Bölge] sütununa göre gruplayıp [?] sütununun [toplamını] aldım."
    secilen = next(x.plan for x in k.sorular[0].secenekler if x.etiket == "Satış Tutarı")
    assert O.taban_plan(k, {"ölçü": secilen}).olcu == "Satış Tutarı"
    iz = O.karar_izi(k)
    assert iz.adaylar == ["Kurallar", "Model L250", "Model Y", "Model T"] and iz.t_soruldu
    assert "ölçü" in iz.ayrisan and "grup" not in iz.ayrisan
    assert iz.oylar["ölçü"] == {"Kurallar": "Satış Tutarı", "Model L250": "Satış Adedi", "Model Y": "Satış Tutarı",
                                "Model T": "Satış Adedi"}


def test_diger_secenekleri_her_parcada_calisir():
    s = _secici_ve_hamlar()
    taban = s.pl.planla("bölgelere göre toplam satış tutarı").plan
    etiket = {pc: [x.etiket for x in diger_secenekleri(pc, taban, s.pl)] for pc in ("işlem", "ölçü", "grup", "filtre")}
    assert etiket["ölçü"] == ["Satış Adedi", "Satış Tutarı", "sütun yok (kayıt sayısı)"]
    assert "Tarih: aylara göre" in etiket["grup"] and "Şehir sütununa göre" in etiket["grup"]
    assert "Satış Tutarı sütununa göre" not in etiket["grup"]
    assert etiket["filtre"] == ["filtre yok (bütün satırlar)"] and "ortalama" in etiket["işlem"]
