"""Plan kapsamı genişletmesi (karar 2026-12-08, K1-K5): şema, yürütücü, denetleyici, karşılaştırma.

K1 çoklu ölçü · K2 döngüsel zaman (ay adı, haftanın günü, saat) + gun_in / saat_arasi · K3 medyan, std_sapma ·
K4 pay · K5 icerir / icermez. Kuralların (komut -> plan) testleri ayrı adımda.
"""
import math

import pandas as pd
import pytest

from data.executor import PAY_ADI, PlanHatasi, calistir, saat_bilgisi_var
from data.profiler import profille
from eval.metrics import alanlari_karsilastir, tam_plan_ayni
from nlu.roles import Rol, SutunRolu
from nlu.schema import AnalizPlani, Filtre, Islem, Pay, Periyot, Zaman
from nlu.validator import denetle


@pytest.fixture
def okul():
    return pd.DataFrame({
        "Şube": ["A", "A", "B", "B", "C"],
        "Cinsiyet": ["Kadın", "Erkek", "Kadın", "Erkek", "Kadın"],
        "Vize Notu": [50.0, 70.0, 80.0, 60.0, 90.0],
        "Final Notu": [60.0, 80.0, 70.0, 50.0, 100.0],
        "Durum": ["Geçti", "Geçti", "Kaldı", "Geçti", "Geçti"],
    })


@pytest.fixture
def satis():
    """İki yıl, saat bilgili tarih; 2024-01-01 Pazartesi."""
    return pd.DataFrame({
        "Tarih": pd.to_datetime(["2024-01-01 09:30", "2024-01-06 18:00", "2024-01-07 20:15", "2025-01-02 09:00",
                                 "2025-03-03 12:00", "2024-03-04 18:45"]),
        "Bölge": ["Ege", "Ege", "Marmara", "Marmara", "Ege", "Marmara"],
        "Ürün": ["ÇOCUK KİTABI", "Işık Lambası", "İSTANBUL REHBERİ", None, "Yetişkin Kitabı", "IŞIK ZİNCİRİ"],
        "Tutar": [100.0, 200.0, 300.0, 400.0, 500.0, 600.0],
        "Birim Fiyat": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0],
    })


def plan(**k):
    return AnalizPlani(**k)


# ---------------------------------------------------------------------------
# Şema
# ---------------------------------------------------------------------------
def test_yeni_alanlar_bosken_sozlukte_yok():
    d = plan(islem=Islem.TOPLAM, olcu="Tutar").to_dict()
    assert "ek_olculer" not in d and "pay" not in d


def test_yeni_alanlar_gidip_gelir():
    p = plan(islem=Islem.SAYIM, boyut="Şube", ek_olculer=[], pay=Pay([Filtre("Durum", "==", "Geçti")]),
             zaman=Zaman("Tarih", Periyot.HAFTANIN_GUNU))
    d = p.to_dict()
    assert d["pay"] == {"kosul": [{"sutun": "Durum", "op": "==", "deger": "Geçti"}]}
    assert d["zaman"]["periyot"] == "haftanin_gunu"
    assert AnalizPlani.from_dict(d) == p
    q = plan(islem=Islem.ORTALAMA, olcu="Vize Notu", ek_olculer=["Final Notu"])
    assert AnalizPlani.from_dict(q.to_dict()) == q


def test_ek_olcu_ana_olcusuz_olmaz():
    with pytest.raises(ValueError):
        plan(islem=Islem.ORTALAMA, ek_olculer=["Final Notu"])


@pytest.mark.parametrize("op", ["gun_in", "saat_arasi", "icerir", "icermez"])
def test_yeni_filtre_islemleri_gecerli(op):
    Filtre("X", op, [1])


# ---------------------------------------------------------------------------
# K1 çoklu ölçü
# ---------------------------------------------------------------------------
def test_coklu_olcu_her_olcu_ayri_sutun(okul):
    s = calistir(okul, plan(islem=Islem.ORTALAMA, olcu="Vize Notu", ek_olculer=["Final Notu"], boyut="Şube"))
    assert list(s.tablo.columns) == ["Şube", "Ortalama Vize Notu", "Ortalama Final Notu"]
    assert s.tablo["Ortalama Vize Notu"].tolist() == [60.0, 70.0, 90.0]
    assert s.tablo["Ortalama Final Notu"].tolist() == [70.0, 60.0, 100.0]


def test_coklu_olcu_siralama_ilk_olcuye_gore(okul):
    s = calistir(okul, plan(islem=Islem.ORTALAMA, olcu="Final Notu", ek_olculer=["Vize Notu"], boyut="Şube",
                            siralama=__import__("nlu.schema", fromlist=["Siralama"]).Siralama("azalan", 2)))
    assert s.tablo["Şube"].tolist() == ["C", "A"]


def test_coklu_olcu_gruplamasiz_tek_satir(okul):
    s = calistir(okul, plan(islem=Islem.TOPLAM, olcu="Vize Notu", ek_olculer=["Final Notu"]))
    assert s.tur == "tablo" and s.tablo.iloc[0].tolist() == [350.0, 360.0]


def test_deger_listesi_coklu_olcu_degil(okul):
    """'Kadın ve erkek çalışanların ortalama maaşı' bir değer listesidir (filtre in), çoklu ölçü değil:
    tek değer sütunu. 'ortalama vize ve final notu' iki değer sütunu."""
    liste = calistir(okul, plan(islem=Islem.ORTALAMA, olcu="Vize Notu",
                                filtreler=[Filtre("Cinsiyet", "in", ["Kadın", "Erkek"])]))
    coklu = calistir(okul, plan(islem=Islem.ORTALAMA, olcu="Vize Notu", ek_olculer=["Final Notu"]))
    assert list(liste.tablo.columns) == ["Ortalama Vize Notu"] and liste.tur == "sayi"
    assert list(coklu.tablo.columns) == ["Ortalama Vize Notu", "Ortalama Final Notu"]


def test_coklu_olcu_kategorik_sutunla_calismaz(okul):
    with pytest.raises(PlanHatasi):
        calistir(okul, plan(islem=Islem.ORTALAMA, olcu="Vize Notu", ek_olculer=["Durum"]))


# ---------------------------------------------------------------------------
# K2 döngüsel zaman
# ---------------------------------------------------------------------------
def test_ay_adi_yillari_birlestirir(satis):
    s = calistir(satis, plan(islem=Islem.TOPLAM, olcu="Tutar", zaman=Zaman("Tarih", Periyot.AY_ADI)))
    assert s.tablo["Tarih (Ay)"].astype(str).tolist() == ["Ocak", "Mart"]
    assert s.tablo["Toplam Tutar"].tolist() == [1000.0, 1100.0]
    assert s.tur == "tablo"


def test_haftanin_gunu_takvim_sirasiyla(satis):
    s = calistir(satis, plan(islem=Islem.SAYIM, zaman=Zaman("Tarih", Periyot.HAFTANIN_GUNU)))
    assert s.tablo["Tarih (Haftanın Günü)"].astype(str).tolist() == ["Pazartesi", "Perşembe", "Cumartesi", "Pazar"]
    assert s.tablo["Kayıt Sayısı"].tolist() == [3, 1, 1, 1]


def test_saat_gruplamasi(satis):
    s = calistir(satis, plan(islem=Islem.SAYIM, zaman=Zaman("Tarih", Periyot.SAAT)))
    assert s.tablo["Tarih (Saat)"].tolist() == [9, 12, 18, 20]
    assert s.tablo["Kayıt Sayısı"].tolist() == [2, 1, 2, 1]


def test_saat_bilgisi_yoksa_calismaz(satis):
    gunluk = satis.assign(Tarih=satis["Tarih"].dt.normalize())
    assert saat_bilgisi_var(satis["Tarih"]) and not saat_bilgisi_var(gunluk["Tarih"])
    with pytest.raises(PlanHatasi):
        calistir(gunluk, plan(islem=Islem.SAYIM, zaman=Zaman("Tarih", Periyot.SAAT)))
    with pytest.raises(PlanHatasi):
        calistir(gunluk, plan(islem=Islem.SAYIM, filtreler=[Filtre("Tarih", "saat_arasi", [18, 23])]))


def test_hafta_sonu_ve_saat_filtresi(satis):
    hafta_sonu = calistir(satis, plan(islem=Islem.SAYIM, filtreler=[Filtre("Tarih", "gun_in", [6, 7])]))
    assert hafta_sonu.deger == 2
    aksam = calistir(satis, plan(islem=Islem.SAYIM, filtreler=[Filtre("Tarih", "saat_arasi", [18, 23])]))
    assert aksam.deger == 3


def test_ay_in_mevsim(satis):
    """Yaz/kış ayları mevcut ay_in ile (K2 eki): kış [12, 1, 2]."""
    s = calistir(satis, plan(islem=Islem.SAYIM, filtreler=[Filtre("Tarih", "ay_in", [12, 1, 2])]))
    assert s.deger == 4


# ---------------------------------------------------------------------------
# K3 medyan, standart sapma
# ---------------------------------------------------------------------------
def test_medyan_ve_orneklem_std(okul):
    m = calistir(okul, plan(islem=Islem.MEDYAN, olcu="Vize Notu"))
    assert m.deger == 70.0 and list(m.tablo.columns) == ["Medyan Vize Notu"]
    s = calistir(okul, plan(islem=Islem.STD_SAPMA, olcu="Vize Notu", boyut="Şube"))
    assert math.isclose(s.tablo.loc[s.tablo["Şube"] == "A", "Standart Sapma Vize Notu"].item(), math.sqrt(200))
    assert pd.isna(s.tablo.loc[s.tablo["Şube"] == "C", "Standart Sapma Vize Notu"].item())   # tek değer: n-1 = 0


def test_medyan_kategorik_sutunda_calismaz(okul):
    with pytest.raises(PlanHatasi):
        calistir(okul, plan(islem=Islem.MEDYAN, olcu="Durum"))


# ---------------------------------------------------------------------------
# K4 pay
# ---------------------------------------------------------------------------
def test_grup_payi_toplami_yuz(satis):
    s = calistir(satis, plan(islem=Islem.TOPLAM, olcu="Tutar", boyut="Bölge", pay=Pay()))
    assert list(s.tablo.columns) == ["Bölge", PAY_ADI]
    assert dict(zip(s.tablo["Bölge"], s.tablo[PAY_ADI].round(4))) == {"Ege": 38.0952, "Marmara": 61.9048}


def test_kosul_orani_tek_sayi(okul):
    s = calistir(okul, plan(islem=Islem.SAYIM, pay=Pay([Filtre("Durum", "==", "Geçti")])))
    assert s.tur == "sayi" and s.deger == 80.0


def test_kosul_orani_grup_basina_ve_siralama(okul):
    from nlu.schema import Siralama
    s = calistir(okul, plan(islem=Islem.SAYIM, boyut="Şube", pay=Pay([Filtre("Durum", "==", "Geçti")]),
                            siralama=Siralama("azalan", 1)))
    assert s.tablo["Şube"].tolist() == ["A", "C"]                # ikisi de %100 (eşitler gösterilir)
    t = calistir(okul, plan(islem=Islem.SAYIM, boyut="Şube", pay=Pay([Filtre("Durum", "==", "Geçti")])))
    assert t.tablo[PAY_ADI].tolist() == [100.0, 50.0, 100.0]


def test_filtre_pay_ve_paydaya_uygulanir(okul):
    s = calistir(okul, plan(islem=Islem.SAYIM, filtreler=[Filtre("Cinsiyet", "==", "Kadın")],
                            pay=Pay([Filtre("Durum", "==", "Geçti")])))
    assert math.isclose(s.deger, 200 / 3)


def test_pay_donem_icinde(satis):
    s = calistir(satis, plan(islem=Islem.TOPLAM, olcu="Tutar", boyut="Bölge",
                             zaman=Zaman("Tarih", Periyot.YIL), pay=Pay()))
    for _, grup in s.tablo.groupby("Tarih"):
        assert math.isclose(grup[PAY_ADI].sum(), 100.0)


def test_pay_ortalama_ile_calismaz(okul):
    with pytest.raises(PlanHatasi):
        calistir(okul, plan(islem=Islem.ORTALAMA, olcu="Vize Notu", boyut="Şube", pay=Pay()))


# ---------------------------------------------------------------------------
# K5 içerir
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("aranan,beklenen", [
    ("çocuk", 1), ("COCUK", 1), ("ÇOCUK", 1),        # Türkçe karaktersiz yazım da tutar
    ("ışık", 2), ("IŞIK", 2), ("isik", 2),           # I -> ı (str.lower() 'i' yapardı)
    ("istanbul", 1), ("İSTANBUL", 1),                # İ -> i (str.lower() 'i̇' yapardı)
    ("kitab", 2), (["çocuk", "rehber"], 2),
])
def test_icerir_turkce_harf_kurali(satis, aranan, beklenen):
    s = calistir(satis, plan(islem=Islem.SAYIM, filtreler=[Filtre("Ürün", "icerir", aranan)]))
    assert s.deger == beklenen


def test_icermez_bos_degeri_almaz(satis):
    s = calistir(satis, plan(islem=Islem.SAYIM, filtreler=[Filtre("Ürün", "icermez", "kitab")]))
    assert s.deger == 3                                 # 6 satır - 2 kitap - 1 boş


def test_icerir_metin_olmayan_sutunda_calismaz(satis):
    with pytest.raises(PlanHatasi):
        calistir(satis, plan(islem=Islem.SAYIM, filtreler=[Filtre("Tutar", "icerir", "1")]))


# ---------------------------------------------------------------------------
# Denetleyici ("reddetme" = plan değişir; model planı elenir)
# ---------------------------------------------------------------------------
@pytest.fixture
def roller():
    return {"Şube": SutunRolu(Rol.BOYUT), "Cinsiyet": SutunRolu(Rol.BOYUT), "Durum": SutunRolu(Rol.BOYUT),
            "Vize Notu": SutunRolu(Rol.OLCU, yogun=True), "Final Notu": SutunRolu(Rol.OLCU, yogun=True),
            "Tutar": SutunRolu(Rol.OLCU), "Birim Fiyat": SutunRolu(Rol.OLCU, yogun=True),
            "Bölge": SutunRolu(Rol.BOYUT), "Tarih": SutunRolu(Rol.ZAMAN), "Ürün": SutunRolu(Rol.BOYUT)}


@pytest.mark.parametrize("islem", [Islem.MEDYAN, Islem.STD_SAPMA])
def test_denetim_kategorik_medyan_std_reddeder(roller, islem):
    p = plan(islem=islem, olcu="Durum")
    d = denetle(p, roller)
    assert d.islem is Islem.SAYIM and d.uyarilar and not tam_plan_ayni(p, d)


@pytest.mark.parametrize("islem", [Islem.ORTALAMA, Islem.MEDYAN, Islem.MAKS])
def test_denetim_pay_yalniz_sayim_ve_toplam(roller, islem):
    d = denetle(plan(islem=islem, olcu="Tutar", boyut="Bölge", pay=Pay()), roller)
    assert d.pay is None and d.uyarilar


def test_denetim_yogun_olcunun_payi_reddedilir(roller):
    d = denetle(plan(islem=Islem.TOPLAM, olcu="Birim Fiyat", boyut="Bölge", pay=Pay()), roller)
    assert d.pay is None and "toplanabilir" in d.uyarilar[0]


def test_denetim_gecerli_pay_kalir(roller):
    for p in (plan(islem=Islem.TOPLAM, olcu="Tutar", boyut="Bölge", pay=Pay()),
              plan(islem=Islem.SAYIM, pay=Pay([Filtre("Durum", "==", "Geçti")]))):
        assert tam_plan_ayni(p, denetle(p, roller))


def test_denetim_kosulsuz_gruplamasiz_pay(roller):
    assert denetle(plan(islem=Islem.SAYIM, pay=Pay()), roller).pay is None


def test_denetim_ek_olculer(roller):
    d = denetle(plan(islem=Islem.ORTALAMA, olcu="Vize Notu", ek_olculer=["Durum", "Final Notu", "Vize Notu"]),
                roller)
    assert d.ek_olculer == ["Final Notu"]
    d = denetle(plan(islem=Islem.LISTE, olcu="Vize Notu", ek_olculer=["Final Notu"],
                     siralama=__import__("nlu.schema", fromlist=["Siralama"]).Siralama("azalan", 3)), roller)
    assert d.ek_olculer == []


def test_denetim_saatsiz_tarihte_saat_reddedilir(satis, roller):
    gunluk = profille(satis.assign(Tarih=satis["Tarih"].dt.normalize()))
    saatli = profille(satis)
    p = plan(islem=Islem.SAYIM, zaman=Zaman("Tarih", Periyot.SAAT),
             filtreler=[Filtre("Tarih", "saat_arasi", [18, 23])])
    d = denetle(p, roller, gunluk)
    assert d.zaman is None and d.filtreler == [] and len(d.uyarilar) == 2
    assert tam_plan_ayni(p, denetle(p, roller, saatli))


# ---------------------------------------------------------------------------
# Karşılaştırma
# ---------------------------------------------------------------------------
def test_karsilastirma_ek_olcu_sirasiz_pay_islemde():
    a = plan(islem=Islem.ORTALAMA, olcu="Vize Notu", ek_olculer=["Final Notu", "Proje"])
    b = plan(islem=Islem.ORTALAMA, olcu="Vize Notu", ek_olculer=["Proje", "Final Notu"])
    assert tam_plan_ayni(a, b)
    c = plan(islem=Islem.SAYIM, boyut="Şube", pay=Pay([Filtre("Durum", "==", "Geçti")]))
    e = plan(islem=Islem.SAYIM, boyut="Şube")
    assert not alanlari_karsilastir(c, e)["islem"] and alanlari_karsilastir(c, e)["filtreler"]
    g1 = plan(islem=Islem.SAYIM, filtreler=[Filtre("Tarih", "gun_in", [6, 7])])
    g2 = plan(islem=Islem.SAYIM, filtreler=[Filtre("Tarih", "gun_in", [7, 6])])
    assert tam_plan_ayni(g1, g2)
