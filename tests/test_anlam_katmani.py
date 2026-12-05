"""nlu/anlam.py ve sütun eşleştiricinin anlam katmanı (adım 4).

Çoğu test küçük, elle kurulmuş bir modelle çalışır (model dosyası gerekmez). Gerçek model
(models/anlam_tr.npz, git dışı) varsa onunla da birkaç davranış denetlenir.
"""
import numpy as np
import pandas as pd
import pytest

from data.profiler import profille
from nlu.anlam import ANLAM_KATSAYI, MODEL_DOSYASI, AnlamModeli, anlam_modeli
from nlu.column_matcher import ANLAM, eslestir
from nlu.normalizer import normalize
from nlu.sozluk import veri_sozlugu


def _model(vektorler: dict[str, list[float]], anlam_sayilari: dict[str, int] | None = None) -> AnlamModeli:
    kelimeler = list(vektorler)
    m = np.array([vektorler[k] for k in kelimeler], dtype=np.float32)
    m /= np.linalg.norm(m, axis=1, keepdims=True)
    sayilar = np.array([(anlam_sayilari or {}).get(k, 1) for k in kelimeler])
    return AnlamModeli(kelimeler, m.astype(np.float16), sayilar)


# Dört anlam ekseni: tüketim, abone, fiyat/ücret, zaman
MODEL = _model({
    "gaz": [0.5, 0.5, 0, 0], "tüketim": [1, 0, 0, 0], "harcama": [0.95, 0, 0.1, 0], "abone": [0, 1, 0, 0],
    "sayı": [0, 0.3, 0, 0.1], "fiyat": [-0.3, 0, 1, 0], "bilgi": [-0.3, 0, 1, 0], "sene": [0, 0, 0.1, 1],
    "yıl": [0, 0, 0, 1], "şekil": [0, 0, 1, 0.5], "sekil": [1, 1, 1, 1],
}, anlam_sayilari={"şekil": 9, "sekil": 1})


@pytest.fixture(scope="module")
def sozluk():
    df = pd.DataFrame({"ilce": ["Kadıköy", "Fatih"], "gaz_abone_sayisi": [10, 20],
                       "gaz_tuketimi": [1.5, 2.5], "yil": [2020, 2021]})
    return veri_sozlugu(profille(df))


def esles(komut, sozluk, anlam=MODEL):
    return eslestir(normalize(komut, sozluk).tokenler, sozluk, anlam)


# ---------------------------------------------------------------------------
# Model: vektör ve Türkçeleştirme
# ---------------------------------------------------------------------------
def test_vektor_bilinmeyen_kelime_sifir():
    assert not MODEL.vektor("bilinmeyen").any()
    assert MODEL.benzerlik("bilinmeyen", "gaz") == 0.0


def test_vektor_bilinen_kelimelerin_ortalamasi():
    assert MODEL.benzerlik("gaz harcama xyz", "gaz harcama") == pytest.approx(1.0, abs=1e-3)


def test_turkcelestir():
    assert MODEL.turkcelestir("tuketim") == "tüketim"                     # sözlükte ascii hâli yok
    assert MODEL.turkcelestir("sekil") == "sekil"                         # ascii hâli de kelime: dokunma
    assert MODEL.turkcelestir("sekil", ascii_kaynak=True) == "şekil"     # sütun adı ascii: yaygın olan
    assert MODEL.turkcelestir("sekl", ascii_kaynak=True) == "şekil"      # düşen ünlü
    assert MODEL.sutun_temsili(("gaz", "tuketim"), "gaz_tuketimi") == "gaz tüketim"


# ---------------------------------------------------------------------------
# Eşleştirici
# ---------------------------------------------------------------------------
def test_bilinmeyen_kelime_anlam_kanitiyla_eslesir(sozluk):
    [e] = [e for e in esles("ilçelere göre gaz harcaması", sozluk) if e.sutun != "ilce"]
    assert e.sutun == "gaz_tuketimi" and e.ifade == "gaz harcaması"
    anlam = [k for k in e.secilen.kanitlar if k.tur == ANLAM]
    assert anlam and anlam[0].puan <= ANLAM_KATSAYI
    assert "gaz harcama" in anlam[0].aciklama                             # gerekçe açıklamada


def test_anlam_modeli_yoksa_eski_davranis(sozluk):
    assert [e.sutun for e in esles("gaz harcaması", sozluk, anlam=None)] == ["gaz_abone_sayisi"]


def test_guclu_kural_eslesmesine_dokunulmaz(sozluk):
    [e] = esles("gaz tüketimi", sozluk)                                 # sütun adının tamamı: 1,0
    assert e.sutun == "gaz_tuketimi"
    assert all(k.tur != ANLAM for k in e.secilen.kanitlar)


def test_zayif_kural_eslesmesi_anlamla_desteklenir(sozluk):
    # "abone" tek başına yalnız niteleyici kanıtı (0,5, zayıf): modele de sorulur, kanıtlar birlikte tutulur
    [e] = esles("abone sayısı", sozluk)
    assert e.sutun == "gaz_abone_sayisi"
    assert {k.tur for k in e.secilen.kanitlar} >= {ANLAM}


def test_benzerlik_esik_altindaysa_kanit_yok(sozluk):
    assert all(k.tur != ANLAM for e in esles("gaz fiyatı", sozluk) for k in e.secilen.kanitlar)


def test_islev_ve_alan_kelimeleri_sorulmaz(sozluk):
    # "toplam", "göster" modele sorulmaz: sütun adı değiller. "harcama" çözümleyicide harcam + a olur,
    # ama model yazılışı tanıdığı için onu kullanır.
    eslesmeler = esles("toplam harcama göster", sozluk)
    assert [(e.ifade, e.sutun) for e in eslesmeler] == [("harcama", "gaz_tuketimi")]


def test_zaman_kelimesi_sorulur(sozluk):
    # "sene" alan sözlüğünde zaman kelimesi, ama sütun adı da olabilir (`yil`)
    assert [e.sutun for e in esles("sene", sozluk)] == ["yil"]


def test_dolgu_kelimesi_seyreltmez(sozluk):
    # dizinin tamamı eşiği geçmez; tek kelime ("gaz") seçilmez, en iyi iki kelimelik alt dizi seçilir
    eslesmeler = esles("gaz harcaması fiyat bilgisi", sozluk)
    assert [(e.ifade, e.sutun) for e in eslesmeler] == [("gaz harcaması", "gaz_tuketimi")]


# ---------------------------------------------------------------------------
# Gerçek model (varsa)
# ---------------------------------------------------------------------------
gercek_yok = pytest.mark.skipif(not MODEL_DOSYASI.exists(), reason="anlam modeli üretilmemiş (eval.anlam.kur)")


@gercek_yok
@pytest.mark.parametrize("komut, beklenen", [
    ("ilçelere göre tüketilen gaz miktarını göster", "gaz_tuketimi"),
    ("yıllara göre gaz harcaması", "gaz_tuketimi"),
])
def test_gercek_model(sozluk, komut, beklenen):
    sutunlar = [e.sutun for e in esles(komut, sozluk, anlam_modeli())]
    assert beklenen in sutunlar


@gercek_yok
def test_gercek_model_yanlis_alarm_vermez(sozluk):
    assert "gaz_tuketimi" not in [e.sutun for e in esles("gaz fiyatı", sozluk, anlam_modeli())]
