"""Ö1 sütun anlamlandırma: denetim, çatışma ayıklama, sözlüğe ekleme, önbellek (model çağrılmaz)."""
import pandas as pd

from data.profiler import profille
from nlu.anlamlandirma import (
    Anlamlandirma, anlamlandir, catismalari_ayikla, denetle, deger_sutunlari, kaydet, oku, turkce_ad_mi,
)
from nlu.planner import Ayarlar, Planlayici


def _profil():
    df = pd.DataFrame({
        "Person ID": range(1, 13),
        "Gender": ["Male", "Female"] * 6,
        "Occupation": ["Doctor", "Nurse", "Teacher"] * 4,
        "Sleep Duration": [6.1, 7.2, 8.0, 5.5, 6.6, 7.7, 6.0, 7.0, 8.1, 5.9, 6.2, 7.4],
        "Quality of Sleep": [6, 7, 8, 5, 6, 7, 6, 7, 8, 5, 6, 7],
        "Blood Pressure": ["120/80", "126/83"] * 6,
    })
    return profille(df)


KARSILIK = Anlamlandirma(
    {"Person ID": ["kişi numarası"], "Gender": ["cinsiyet"], "Occupation": ["meslek"],
     "Sleep Duration": ["uyku süresi"], "Quality of Sleep": ["uyku kalitesi"], "Blood Pressure": ["tansiyon"]},
    {"Gender": {"Male": ["erkek"], "Female": ["kadın"]},
     "Occupation": {"Doctor": ["doktor"], "Nurse": ["hemşire"], "Teacher": ["öğretmen"]}})


def test_deger_sutunlari_kimlik_ve_sayi_bicimini_gondermez():
    d = deger_sutunlari(_profil())
    assert set(d) == {"Gender", "Occupation"}          # Blood Pressure "120/80" sayı biçimli; ID kimlik


def test_turkce_ad_mi():
    assert turkce_ad_mi("Satış Tutarı")
    assert not turkce_ad_mi("Sleep Duration")
    assert not turkce_ad_mi("pass_status")


def test_denetle_eksik_ya_da_uydurma_sutunda_hepsini_reddeder():
    assert denetle({"A": {"karsiliklar": ["a"]}}, ["A", "B"], {})[0] is None
    assert denetle({"A": {"karsiliklar": ["a"]}, "C": {"karsiliklar": ["c"]}}, ["A"], {})[0] is None


def test_denetle_gecersiz_karsiliklari_atar():
    a, hatalar = denetle({"Sleep Duration": {"karsiliklar": ["Uyku Süresi", "uyku 2", "ortalama", "sleep duration",
                                                             "çok uzun bir karşılık olur"]}},
                         ["Sleep Duration"], {})
    assert a.sutunlar["Sleep Duration"] == ["uyku süresi"]      # küçük harfe; sayılı, işlem kelimesi, orijinal atılır
    assert len(hatalar) == 2                                    # 5. karşılık sınır (4) dışında: hiç okunmaz


def test_catisma_ayiklama():
    p = _profil()
    a = Anlamlandirma({"Sleep Duration": ["uyku süresi", "uyku"], "Quality of Sleep": ["uyku kalitesi", "uyku"],
                       "Gender": ["cinsiyet", "kadın"], "Occupation": ["meslek", "gender"]},
                      {"Gender": {"Male": ["erkek"], "Female": ["kadın"]}})
    atilan = catismalari_ayikla(a, p)
    assert a.sutunlar["Sleep Duration"] == ["uyku süresi"]      # "uyku" iki sütunda
    assert a.sutunlar["Gender"] == ["cinsiyet"]                  # "kadın" sütunun değer karşılığı
    assert a.sutunlar["Occupation"] == ["meslek"]                # "gender" başka sütunun adı
    assert len(atilan) == 4


def test_karsiliklar_kurallarla_eslesir():
    p = _profil()
    pl = Planlayici(p, Ayarlar(red_esigi=None), anlamlandirma=KARSILIK)
    plan = pl.planla("kadın doktorların ortalama uyku süresi").plan
    assert plan.olcu == "Sleep Duration"
    assert {(f.sutun, f.deger) for f in plan.filtreler} == {("Gender", "Female"), ("Occupation", "Doctor")}
    # kapalıyken bağlanamaz
    kapali = Planlayici(p, Ayarlar(red_esigi=None, sutun_anlamlandirma=False), anlamlandirma=KARSILIK)
    assert kapali.planla("kadın doktorların ortalama uyku süresi").plan.olcu != "Sleep Duration"


def test_karsiliga_yazim_hatasi_aranmaz():
    p = _profil()
    a = Anlamlandirma({}, {"Occupation": {"Teacher": ["asla"]}})   # "kıyasla" ~ "asla" olmamalı
    pl = Planlayici(p, Ayarlar(red_esigi=None), anlamlandirma=a)
    assert not any(e.secilen.deger == "Teacher"
                   for e in pl.planla("cinsiyetleri kıyasla").adimlar.get("eslesmeler", []))


def test_onbellek_ve_yalniz_onbellek(tmp_path):
    p = _profil()
    s = anlamlandir(p, klasor=tmp_path, model_cagir=False)
    assert s.anlamlandirma is None and s.durum == "önbellekte yok" and "sınırlı" in s.uyari
    kaydet(p, KARSILIK, tmp_path)
    s = anlamlandir(p, klasor=tmp_path, model_cagir=False)
    assert s.durum == "önbellek" and s.anlamlandirma.sutunlar["Occupation"] == ["meslek"]


def test_kullanici_duzeltmesi_tablodan(tmp_path):
    p = _profil()
    satirlar = KARSILIK.tablo()
    for s in satirlar:
        if s["sütun"] == "Blood Pressure":
            s["Türkçesi"] = "tansiyon, kan basıncı"
    satirlar.append({"sütun": "Uydurma", "değer": "", "Türkçesi": "x"})
    yeni = Anlamlandirma.tablodan(satirlar, KARSILIK)
    assert yeni.sutunlar["Blood Pressure"] == ["tansiyon", "kan basıncı"] and "Uydurma" not in yeni.sutunlar
    kaydet(p, yeni, tmp_path)
    assert oku(p, tmp_path).kaynak == "düzeltilmiş"
