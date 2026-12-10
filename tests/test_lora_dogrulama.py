"""İnce ayar verisi ve doğrulaması (torch gerekmez): hedef biçimi, doğrulama satırları, çıktının değerlendirilmesi."""
import json
from pathlib import Path

import pytest

from eval.egitim.dogrulama import degerlendir, json_ayikla, ozetle, tablo_yukle
from eval.egitim.lora_veri import ornek_uret
from nlu.schema import AnalizPlani
from nlu.yerel_model import PLAN_ALANLARI, hedef_metni

KOK = Path(__file__).resolve().parent.parent
ELLE = KOK / "eval" / "commands" / "gelistirme_elle.jsonl"
BEKLENEN = {"islem": "toplam", "olcu": "Satış Tutarı", "boyut": "Bölge", "siralama": {"yon": "azalan", "n": 1}}


@pytest.fixture(scope="module")
def satis():
    return tablo_yukle(KOK / "eval" / "datasets" / "satis.csv")


def _satir(beklenen=BEKLENEN, kume="gercek"):
    return {"veri": "satis.csv", "kume": kume, "kaynak": "t:1", "beklenen": beklenen, "sira": {}, "tarih_sutunlari": []}


def test_hedef_sunucunun_bicimiyle_ayni():
    """Sunucu json_schema ile 2 boşluk girintili, her alan ayrı satırda yazar (2026-12-08 gözlemi)."""
    metin = hedef_metni(AnalizPlani.from_dict(BEKLENEN))
    assert metin.startswith('{\n  "islem": "toplam",\n  "olcu": "Satış Tutarı",')
    assert '  "siralama": {\n    "yon": "azalan",\n    "n": 1\n  },\n  "ek_olculer": [],\n  "pay": null\n}' in metin
    d = json.loads(metin)
    assert list(d) == list(PLAN_ALANLARI) and json.dumps(d, ensure_ascii=False, indent=2) == metin


def test_dogru_plan_tam_ve_yurutme(satis):
    r = degerlendir(hedef_metni(AnalizPlani.from_dict(BEKLENEN)), _satir(), satis)
    assert r["json"] and r["tam"] and r["yurutme"] and not r["hata"]


def test_kod_citli_cikti_json_sayilmaz_ama_plan_okunur(satis):
    r = degerlendir("```json\n" + json.dumps(BEKLENEN) + "\n```", _satir(), satis)
    assert not r["json"] and r["tam"]


def test_yanlis_plan_yurutmede_de_yanlis(satis):
    r = degerlendir(json.dumps({**BEKLENEN, "islem": "ortalama"}), _satir(), satis)
    assert r["json"] and not r["tam"] and not r["yurutme"]


def test_ayni_plan_farkli_yazim_yurutmede_dogru(satis):
    """Model tek değerli filtreyi liste ile yazdı (in [x]): sonuç tablosu aynı olduğu için yürütmede doğru."""
    beklenen = {"islem": "toplam", "olcu": "Satış Tutarı", "filtreler": [{"sutun": "Bölge", "op": "==", "deger": "Marmara"}]}
    model = {**beklenen, "filtreler": [{"sutun": "Bölge", "op": "in", "deger": ["Marmara"]}]}
    r = degerlendir(json.dumps(model, ensure_ascii=False), _satir(beklenen), satis)
    assert r["yurutme"]


def test_json_olmayan_cikti(satis):
    r = degerlendir("Bölgelere göre toplam ciro", _satir(), satis)
    assert not r["json"] and not r["tam"] and not r["yurutme"] and r["hata"] == "JSON yok"


def test_json_ayikla_sondaki_metni_atar():
    assert json_ayikla('{"a": 1} fazlası') == ({"a": 1}, False)


def test_ozet_kumeleri_ayri_puan_ortalama():
    s = [{"kume": "sentetik", "json": True, "tam": True, "yurutme": True},
         {"kume": "sentetik", "json": True, "tam": False, "yurutme": False},
         {"kume": "gercek", "json": True, "tam": True, "yurutme": True}]
    o = ozetle(s)
    assert o["kumeler"]["sentetik"]["yurutme"] == 0.5 and o["kumeler"]["gercek"]["yurutme"] == 1.0
    assert o["puan"] == 0.75


def test_dogrulama_satirlari_cevapsiz_ve_yalniz_istenen_veri():
    satirlar = ornek_uret([ELLE], None, None, 0, dogrulama=True, kume="gercek", yalniz={"satis.csv"})
    assert satirlar and all(s["veri"] == "satis.csv" and s["kume"] == "gercek" for s in satirlar)
    assert all(m["role"] != "assistant" for s in satirlar for m in s["messages"])
    assert all(AnalizPlani.from_dict(s["beklenen"]) for s in satirlar)


def test_haric_veri_egitime_hic_girmez():
    satirlar = ornek_uret([ELLE], None, None, 0, haric={"satis.csv"})
    assert satirlar and all(s["veri"] != "satis.csv" for s in satirlar)
    assert all(s["messages"][-1]["role"] == "assistant" for s in satirlar)


def test_yasak_dosya_reddedilir():
    with pytest.raises(SystemExit):
        ornek_uret([KOK / "eval" / "commands" / "gelistirme_kullanici.jsonl"], None, None, 0, dogrulama=True, kume="x")


def test_secim_puani_ret_nedeni_ve_ayrik_parca():
    s = [{"kume": "kavram", "json": True, "tam": True, "yurutme": True, "dogru": True, "yeni_kalip": True},
         {"kume": "kavram", "json": True, "tam": True, "yurutme": True, "dogru": False, "yeni_kalip": False},  # ret nedeni yanlış
         {"kume": "kavram", "json": True, "tam": False, "yurutme": False, "dogru": False, "yeni_kalip": False},
         {"kume": "kavram", "json": True, "tam": True, "yurutme": True, "dogru": True, "yeni_kalip": False}]
    o = ozetle(s)
    assert o["puan"] == 0.75 and o["secim_puani"] == 0.5
    assert o["parcalar"]["ayrik"]["n"] == 1 and o["parcalar"]["ayrik"]["dogru"] == 1.0
    assert o["parcalar"]["kalan"]["n"] == 3 and o["parcalar"]["kalan"]["dogru_sayi"] == 1


def test_ret_beklenen_ornekte_dogru_ret_nedeni_ister():
    satir = {"kume": "kavram", "beklenen_ret": "tahmin", "yeni_kalip": True}
    assert degerlendir('{"ret": "tahmin"}', satir, None)["dogru"]
    r = degerlendir('{"ret": "anlamsiz"}', satir, None)
    assert r["yurutme"] and not r["dogru"] and r["yeni_kalip"]
