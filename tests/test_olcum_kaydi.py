"""Dondurma-5 eşiksiz kayıtları (eval/olcum_kaydi.py; 2026-12-13): E3 bilgisi, gecikme özeti, güç, ısı, soğuma."""
import os
import time

import pytest

from eval import olcum_kaydi as o


def test_soguma_300_sn():
    assert o.SOGUMA_SN == 300


def test_soguma_bekle_toplam_sure_ve_satirlar():
    uykular, satirlar = [], []
    o.soguma_bekle(yaz=satirlar.append, uyku=uykular.append)
    assert sum(uykular) == 300 and uykular == [60] * 5
    assert satirlar[0] == "Soğuma beklemesi: 300 sn" and satirlar[-1] == "  kalan 60 sn"


def test_isinma_bilgisi_kapi_degil():
    s = o.isinma_bilgisi([187.0, 190.0, 300.5, 500.0], "E3-son", "ölçüm sonunda")
    assert "bilgi, kapı değil" in s and "ortanca 245.2 ms" in s and "en çok 500.0 ms" in s
    assert "KALDI" not in s and "GEÇTİ" not in s
    assert "ölçülmedi" in o.isinma_bilgisi([], "E3", "x")


def test_gecikme_ozeti_tek_ve_cok_metinli_ayri():
    g = [{"metin": 1, "istemci_ms": x, "sunucu_ms": x - 5} for x in range(201, 211)]
    g.append({"metin": 12, "istemci_ms": 1400.0, "sunucu_ms": None})
    tek, cok = o.gecikme_ozeti(g)
    assert tek.startswith("tek ifade: 10 istek, 10 metin") and "ortanca 205.5 ms, p90 209.0, en çok 210.0" in tek
    assert "sunucu ortanca 200.5 ms" in tek
    assert cok.startswith("çok metinli: 1 istek, 12 metin") and "sunucu" not in cok
    assert o.gecikme_ozeti([]) == ["tek ifade: istek yok", "çok metinli: istek yok"]


@pytest.mark.parametrize("sarjda, mod, uyari", [
    (True, "En iyi performans", None),
    (True, "Dengeli", "güç modu En iyi performans değil"),
    (False, "En iyi performans", "şarja takılı değil"),
    (None, "tanınmadı", "şarja takılı değil; güç modu En iyi performans değil"),
])
def test_guc_satirlari(sarjda, mod, uyari):
    s = o.guc_satirlari({"sarjda": sarjda, "pil_yuzde": 90, "guc_plani": "Dengeli", "guc_plani_guid": "g",
                         "guc_modu": mod, "guc_modu_guid": "m"})
    assert s[0].startswith("Güç: ")
    if uyari is None:
        assert len(s) == 1
    else:
        assert s[1].startswith("UYARI (kapı değil)") and s[1].endswith(uyari)


def test_guc_modu_guidleri():
    assert o.GUC_MODLARI["ded574b5-45a0-4f42-8737-46345c09c238"] == o.ISTENEN_GUC_MODU == "En iyi performans"
    assert o.GUC_MODLARI["00000000-0000-0000-0000-000000000000"] == "Dengeli"


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_guc_durumu_okunur():
    d = o.guc_durumu()
    assert set(d) == {"sarjda", "pil_yuzde", "guc_plani", "guc_plani_guid", "guc_modu", "guc_modu_guid"}
    assert d["guc_plani_guid"] and d["guc_modu_guid"]


def _okuyucu(degerler):
    it = iter(degerler)
    return lambda: next(it, None)


def test_isi_kaydedici_evre_basina_ozet():
    k = o.IsiKaydedici(okuyucu=_okuyucu([
        {"performans_yuzde": 180, "frekans_mhz": 3600, "sicaklik_c": 60.0, "pasif_sinir_yuzde": 100, "kisma_nedeni": 0},
        {"performans_yuzde": 120, "frekans_mhz": 2400, "sicaklik_c": 85.0, "pasif_sinir_yuzde": 80, "kisma_nedeni": 1},
        {"performans_yuzde": 110, "frekans_mhz": 2200, "sicaklik_c": 90.0, "pasif_sinir_yuzde": 70, "kisma_nedeni": 1},
    ]))
    k.isaret("K satırı")
    k.ornekle()
    k.isaret("K+Bilge satırı")
    k.ornekle()
    k.ornekle()
    k.ornekle()                                  # okuyucu None döndürür: sayılmaz
    s = k.ozet_satirlari()
    assert s[0].startswith("Isı/işlemci kaydı") and len(s) == 3
    assert s[1].startswith("- K satırı: 1 örnek; işlemci performansı ortanca %180")
    assert "sıcaklık ortanca 87.5 °C, en çok 90.0 °C" in s[2] and "pasif sınır en düşük %70" in s[2]
    assert "kısma nedeni olan örnek 2" in s[2]


def test_isi_kaydedici_eksik_alanlar_ve_bos():
    k = o.IsiKaydedici(okuyucu=_okuyucu([{"performans_yuzde": None, "sicaklik_c": 70.0}]))
    assert k.ozet_satirlari()[0].startswith("Isı/işlemci kaydı: örnek yok")
    k.ornekle()
    assert k.ozet_satirlari()[1] == "- başlangıç: 1 örnek; sıcaklık ortanca 70.0 °C, en çok 70.0 °C"


def test_isi_kaydedici_arka_planda():
    k = o.IsiKaydedici(okuyucu=lambda: {"performans_yuzde": 100.0}, aralik_sn=0.02).baslat()
    son = time.time() + 5
    while len(k.ornekler) < 3 and time.time() < son:
        time.sleep(0.01)
    k.durdur()
    n = len(k.ornekler)
    time.sleep(0.1)
    assert n >= 3 and len(k.ornekler) == n          # durdurulunca örnek eklenmez


@pytest.mark.skipif(os.name != "nt", reason="Windows PDH")
def test_pdh_sayaclari_okunur():
    """Yönetici yetkisi gerekmez; ikinci okumada işlemci performansı ve frekans dolu olmalı."""
    p = o.PdhOkuyucu()
    try:
        time.sleep(0.3)
        d = p.oku()
    finally:
        p.kapat()
    assert set(d) == {"performans_yuzde", "frekans_mhz", "sicaklik_c", "pasif_sinir_yuzde", "kisma_nedeni"}
    assert d["performans_yuzde"] is not None and d["frekans_mhz"] and d["frekans_mhz"] > 0
