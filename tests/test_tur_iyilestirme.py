"""İyileştirme turu (karar 2026-12-10): A kimlik sütunu, B ölçek rolü, C kalıplar, D eşikte model, E ortak sıralama.
Genel Türkçe kalıplarla, tur 1 cümleleri kullanılmadan."""
from datetime import date

import pandas as pd
import pytest

from data.profiler import profille
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import Islem

BUGUN = date(2026, 12, 6)


def _pl(df):
    return Planlayici(profille(df), Ayarlar(anlam=False), bugun=BUGUN)


def _ogrenciler():
    n = 40
    return pd.DataFrame({
        "OgrenciNo": list(range(1001, 1001 + n)),
        "Bölüm": (["Fizik", "Kimya", "Biyoloji", "Matematik"] * 10),
        "Devam": [50 + (i * 7) % 50 for i in range(n)],
        "Not": [40 + (i * 13) % 60 for i in range(n)],
    })


# --- A: kimlik sütunu açık gruplama olmadan grup olmaz ---------------------------
def test_a_tekil_kimlik_grup_olmaz():
    pl = _pl(_ogrenciler())
    p = pl.planla("öğrencilerin ortalama notu").plan
    assert p is not None and p.islem is Islem.ORTALAMA and p.olcu == "Not" and p.boyut is None


def test_a_tekil_kimlik_listede_grup_olmaz():
    p = _pl(_ogrenciler()).planla("notu 80 üzeri olan öğrencileri listele").plan
    assert p is not None and p.boyut is None


def test_a_acik_gruplamada_kimlik_grup_olur():
    p = _pl(_ogrenciler()).planla("öğrencilere göre ortalama not").plan
    assert p is not None and p.boyut == "OgrenciNo"


# --- B: ölçek rolü -------------------------------------------------------------
def _saglik():
    n = 60
    return pd.DataFrame({
        "Meslek": (["Doktor", "Hemşire", "Mühendis"] * 20),
        "Yaş": [25 + (i * 7) % 40 for i in range(n)],
        "Stres Seviyesi": [3 + i % 6 for i in range(n)],          # 6 farklı tam sayı, adında grup kelimesi
        "Uyku Kalitesi": [4 + i % 5 for i in range(n)],           # 5 farklı tam sayı
        "Uyku Süresi": [5.5 + (i % 7) * 0.4 for i in range(n)],
    })


def test_b_olcek_rolleri_ve_istem_ana_rolu_yazar():
    from nlu.roles import Rol
    from nlu.yerel_model import sema_ozeti
    pl = _pl(_saglik())
    stres, kalite, sure = pl.roller["Stres Seviyesi"], pl.roller["Uyku Kalitesi"], pl.roller["Uyku Süresi"]
    assert stres.olcek and stres.ana is Rol.BOYUT and stres.olabilir(Rol.OLCU)
    assert kalite.olcek and kalite.ana is Rol.OLCU and kalite.olabilir(Rol.BOYUT)
    assert not sure.olcek
    ozet = sema_ozeti(pl)                                     # istem ana rolü yazar (ölçek etiketi modeli bozdu)
    assert "Stres Seviyesi (sayı, kategori)" in ozet and "Uyku Kalitesi (sayı, ölçü)" in ozet


def test_b_islem_kelimesinden_sonra_olcek_olcu_olur():
    p = _pl(_saglik()).planla("mesleklere göre ortalama stres seviyesi").plan
    assert p is not None and p.islem is Islem.ORTALAMA and p.olcu == "Stres Seviyesi" and p.boyut == "Meslek"


def test_b_ipucusuz_grup_adli_olcek_grup_kalir():
    p = _pl(_saglik()).planla("stres seviyelerine göre ortalama uyku süresi").plan
    assert p is not None and p.boyut == "Stres Seviyesi" and p.olcu == "Uyku Süresi"


def test_b_karsilastirmada_olcek_olcu_olur():
    p = _pl(_saglik()).planla("stres seviyesi 6'dan büyük olanların ortalama uyku süresi").plan
    assert p is not None and any(f.sutun == "Stres Seviyesi" and f.op == ">" for f in p.filtreler)


# --- C: kalıplar ----------------------------------------------------------------
def test_c_tek_satir_en_yuksek_olan_kisi():
    p = _pl(_saglik()).planla("uyku süresi en yüksek olan kişinin mesleğini göster").plan
    assert p is not None and p.islem is Islem.LISTE and p.olcu == "Uyku Süresi" and p.boyut is None
    assert p.siralama is not None and p.siralama.yon == "azalan" and p.siralama.n == 1


def test_c_tek_satirda_esit_satirlarin_hepsi_gosterilir():
    from data.executor import calistir
    df = _saglik()
    p = _pl(df).planla("stres seviyesi en yüksek olan kişiyi listele").plan
    assert p is not None and p.islem is Islem.LISTE and p.olcu == "Stres Seviyesi"
    tablo = calistir(df, p).tablo
    assert len(tablo) == int((df["Stres Seviyesi"] == df["Stres Seviyesi"].max()).sum()) > 1


def test_c_nesne_kategori_sutunuysa_tek_satir_tetiklenmez():
    pl = _pl(_ogrenciler())
    p = pl.planla("ortalama notu en yüksek olan bölüm").plan
    assert p is not None and p.islem is not Islem.LISTE and p.boyut == "Bölüm"
    p = pl.planla("hangi bölüm en yüksek ortalama nota sahip").plan
    assert p is not None and p.islem is not Islem.LISTE and p.boyut == "Bölüm"


def test_c_acik_gruplamada_tek_satir_tetiklenmez():
    p = _pl(_saglik()).planla("her mesleğin ortalama uyku süresini hesapla ve en düşük olanı göster").plan
    assert p is not None and p.boyut == "Meslek"


def test_c_grup_karsilastirma():
    pl = _pl(_saglik())
    for komut in ("doktorlar ile mühendislerin ortalama uyku süresini karşılaştır",
                  "doktorları ve hemşireleri uyku süresi bakımından kıyasla"):
        p = pl.planla(komut).plan
        assert p is not None and p.boyut == "Meslek" and p.olcu == "Uyku Süresi", komut
        assert any(f.sutun == "Meslek" and f.op == "in" and len(f.deger) == 2 for f in p.filtreler)


def test_c_kategorik_sayisal_iliski_gruplu_ortalama():
    p = _pl(_ogrenciler()).planla("devam ile bölüm arasındaki korelasyon").plan
    assert p is not None and p.islem is Islem.ORTALAMA and p.olcu == "Devam" and p.boyut == "Bölüm"


# --- D: bilinmeyen kelime eşiği aşılınca model atlanmaz (kademeli) --------------
class _Model:
    def __init__(self, plan):
        self.plan, self.cagri = plan, 0

    def plan_uret(self, mesajlar, sema):
        from nlu.schema import AnalizPlani
        from nlu.yerel_model import ModelCevabi
        self.cagri += 1
        temel = {"islem": "sayim", "olcu": None, "olcu2": None, "boyut": None, "zaman": None, "filtreler": [],
                 "siralama": None}
        return ModelCevabi(AnalizPlani.from_dict({**temel, **self.plan}) if self.plan else None, "", 1.0,
                           "" if self.plan else "ret: anlamsiz")


KOMUT_D = "zorlu kurgulu fiyakalı şatafatlı mesleklerin ortalama uyku süresi"     # 4 bilinmeyen kelime


def test_d_esik_asilinca_model_sorulur_ve_gecerli_plani_ilk_olur():
    from nlu.kademeli import KademeliPlanlayici
    pl = _pl(_saglik())
    assert pl.planla(KOMUT_D).plan is None                                    # yalnız kurallar: kısmen anlaşıldı
    m = _Model({"islem": "medyan", "olcu": "Uyku Süresi", "boyut": "Meslek"})        # kuralınkinden farklı
    s = KademeliPlanlayici(pl, m).planla(KOMUT_D)
    assert m.cagri == 1 and s.plan is not None and s.plan.islem is Islem.MEDYAN and s.plan.boyut == "Meslek"
    assert s.adimlar["kademe"].yol == "model_ilk"
    assert any("Tanımadığım" in u for u in s.plan.uyarilar)                     # uyarı kalır


def test_d_esik_asilinca_model_ayni_plani_bulursa_kuralin_plani_gosterilir():
    from nlu.kademeli import KademeliPlanlayici
    m = _Model({"islem": "ortalama", "olcu": "Uyku Süresi", "boyut": "Meslek"})
    s = KademeliPlanlayici(_pl(_saglik()), m).planla(KOMUT_D)
    assert s.plan is not None and s.plan.islem is Islem.ORTALAMA and s.adimlar["kademe"].yol == "model_ayni"


def test_d_model_reddederse_kismen_anlasildi():
    from nlu.kademeli import KademeliPlanlayici
    s = KademeliPlanlayici(_pl(_saglik()), _Model(None)).planla(KOMUT_D)
    assert s.plan is None and s.anlasilmadi


def test_d_tabloya_bag_yoksa_model_sorulmaz():
    from nlu.kademeli import KademeliPlanlayici
    m = _Model({"islem": "sayim"})
    s = KademeliPlanlayici(_pl(_saglik()), m).planla("zorlu kurgulu fiyakalı şatafatlı gösterişli")
    assert m.cagri == 0 and s.plan is None


# --- E: kural ve model planlarının ortak sıralaması -------------------------------
def test_e_model_komuttaki_sayiyi_kullaniyorsa_one_gecer():
    from nlu.kademeli import KademeliPlanlayici
    pl = _pl(_saglik())
    komut = "7 saatten fazla uyuyan kişileri listele"
    kural = pl.planla(komut)
    if kural.plan is None or kural.plan.filtreler or not kural.aciklanamayan:
        pytest.skip("kurallar bu komutu artık çözüyor ya da modele gitmiyor")
    m = _Model({"islem": "liste", "filtreler": [{"sutun": "Uyku Süresi", "op": ">", "deger": 7}]})
    s = KademeliPlanlayici(pl, m).planla(komut)
    assert s.adimlar["kademe"].yol == "model_ilk" and s.plan.filtreler


def test_e_esitlikte_kuralin_plani_ilk_kalir():
    from nlu.kademeli import model_one_gecer
    from nlu.schema import AnalizPlani
    pl = _pl(_saglik())
    kural = pl.planla("mesleklere göre ortalama uyku süresi", son_karar=False)
    model = AnalizPlani.from_dict({"islem": "medyan", "olcu": "Uyku Süresi", "olcu2": None, "boyut": "Meslek",
                                   "zaman": None, "filtreler": [], "siralama": None})
    assert not model_one_gecer(pl, kural, pl._bitir(model, None))


def test_e_kimlik_grubu_tur_ihlalidir():
    from nlu.kademeli import tur_ihlali
    from nlu.schema import AnalizPlani
    pl = _pl(_ogrenciler())
    p = AnalizPlani.from_dict({"islem": "ortalama", "olcu": "Not", "olcu2": None, "boyut": "OgrenciNo",
                               "zaman": None, "filtreler": [], "siralama": None})
    assert tur_ihlali(pl, p) == 1


# --- taze ön kaydı: güven aralığı ---------------------------------------------
def test_wilson_araligi():
    from eval.taze_tur import wilson
    lo, hi = wilson(26, 39)
    assert abs(lo - 0.5094) < 0.002 and abs(hi - 0.7929) < 0.002
    assert wilson(0, 0) == (0.0, 1.0) and wilson(0, 10)[0] == 0.0


# --- taze tur 3 yazılım hatası: döngüsel periyodun açıklaması çöküyordu ---------
@pytest.mark.parametrize("periyot", ["gun", "hafta", "ay", "ceyrek", "yil", "ay_adi", "haftanin_gunu", "saat"])
def test_her_periyot_aciklanir(periyot):
    from nlu.explain import acikla
    from nlu.schema import AnalizPlani, Periyot
    assert {p.value for p in Periyot} == {"gun", "hafta", "ay", "ceyrek", "yil", "ay_adi", "haftanin_gunu", "saat"}
    for boyut in (None, "Meslek"):
        p = AnalizPlani.from_dict({"islem": "sayim", "olcu": None, "olcu2": None, "boyut": boyut,
                                   "zaman": {"sutun": "Tarih", "periyot": periyot}, "filtreler": [], "siralama": None})
        assert acikla(p)


# --- model cevabının ortak çözümü (onarım a, varsayılan kapalı) ------------------
def test_cevap_coz_onarim_acik_kapali(monkeypatch):
    import json
    import nlu.yerel_model as ym
    ham = json.dumps({"islem": "ortalama", "olcu": None, "olcu2": None, "boyut": "Meslek", "zaman": None,
                      "filtreler": [], "siralama": None, "ek_olculer": ["Uyku Süresi", "Yaş"], "pay": None})
    monkeypatch.setattr(ym, "MODEL_ONARIMI", False)
    plan, hata, ret, onarim = ym.cevap_coz(ham)
    assert plan is None and hata.startswith("plan kurulamadı") and not onarim
    monkeypatch.setattr(ym, "MODEL_ONARIMI", True)
    plan, hata, ret, onarim = ym.cevap_coz(ham)
    assert plan.olcu == "Uyku Süresi" and plan.ek_olculer == ["Yaş"] and onarim == "ek_olculer_ilki_olcu"
    assert ym.cevap_coz('{"ret": "tahmin"}')[2] == "tahmin"


# --- sayım kuralı (karar 2026-12-11, varsayılan kapalı; geliştirme kümesinde denenir) -------------------
def test_cevap_coz_sayim_kurali(monkeypatch):
    import json
    import nlu.yerel_model as ym
    monkeypatch.setattr(ym, "MODEL_ONARIMI", False)
    taban = {"islem": "sayim", "olcu": None, "olcu2": None, "boyut": "Bölge", "zaman": None, "filtreler": [],
             "siralama": None, "ek_olculer": ["Satış Adedi"], "pay": None}
    monkeypatch.setattr(ym, "SAYIM_KURALI", False)
    plan, hata, _, onarim = ym.cevap_coz(json.dumps(taban))
    assert plan is None and hata.startswith("plan kurulamadı") and not onarim
    monkeypatch.setattr(ym, "SAYIM_KURALI", True)
    plan, hata, _, onarim = ym.cevap_coz(json.dumps(taban))
    assert plan is not None and not hata and onarim == "sayim_ek_olculer_atildi"
    assert plan.islem.value == "sayim" and plan.olcu is None and plan.ek_olculer == [] and plan.boyut == "Bölge"
    # yalnız sayım: liste ve dağılım dokunulmaz ("satışları sil" -> liste uyarısız cevap olmasın)
    for islem in ("liste", "dagilim", "egilim"):
        plan, hata, _, onarim = ym.cevap_coz(json.dumps({**taban, "islem": islem}))
        assert plan is None and hata.startswith("plan kurulamadı") and not onarim
    # olcu doluysa kural işlemez (geçerli plan olduğu gibi kalır)
    plan, _, _, onarim = ym.cevap_coz(json.dumps({**taban, "olcu": "Satış Tutarı"}))
    assert plan is not None and plan.ek_olculer == ["Satış Adedi"] and not onarim
