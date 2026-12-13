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
    assert s[1].startswith("- K satırı (süre ") and "): 1 örnek; işlemci performansı ortanca %180" in s[1]
    assert "sıcaklık ortanca 87.5 °C, en çok 90.0 °C" in s[2] and "pasif sınır en düşük %70" in s[2]
    assert "kısma nedeni olan örnek 2" in s[2]


def test_isi_kaydedici_eksik_alanlar_ve_bos():
    k = o.IsiKaydedici(okuyucu=_okuyucu([{"performans_yuzde": None, "sicaklik_c": 70.0}]))
    assert k.ozet_satirlari()[0].startswith("Isı/işlemci kaydı: örnek yok")
    k.ornekle()
    assert k.ozet_satirlari()[1].startswith("- başlangıç (süre ")
    assert k.ozet_satirlari()[1].endswith("): 1 örnek; sıcaklık ortanca 70.0 °C, en çok 70.0 °C")


def test_isi_kaydedici_evre_sureleri_ve_ornek_almayan_evre():
    """2026-12-14: her evrenin duvar saati süresi yazılır; 5 sn'den kısa (örneksiz) evre de görünür; ısınma evresinin
    içindeki uzun bekleme (geliştirme denemesi: ölçülen 38,9 sn, evre 46 dk) rapordan okunur."""
    t = [0.0]
    k = o.IsiKaydedici(okuyucu=lambda: {"sicaklik_c": 50.0}, saat=lambda: t[0])
    k.isaret("sütun anlamlandırma")
    t[0] = 0.9
    k.isaret("Gemma ısınması")
    for _ in range(3):
        t[0] += 920.0
        k.ornekle()
    k.isaret("K satırı")
    t[0] += 30.0
    k.ornekle()
    k.isaret("sütun anlamlandırma")              # aynı ad yeniden: süreler toplanır, satır bir kez
    t[0] += 1.1
    s = k.ozet_satirlari()
    assert "süre: evrenin duvar saati süresi" in s[0]
    assert s[1:] == ["- sütun anlamlandırma (süre 2.0 sn): örnek yok (5 sn'den kısa)",
                     "- Gemma ısınması (süre 46.0 dk): 3 örnek; sıcaklık ortanca 50.0 °C, en çok 50.0 °C",
                     "- K satırı (süre 30.0 sn): 1 örnek; sıcaklık ortanca 50.0 °C, en çok 50.0 °C"]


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


class _SahteKonsol:
    def __init__(self, mod, yazilir=True, konsol=True):
        self.mod, self.yazilir, self.konsol, self.yazilan, self.kapanan = mod, yazilir, konsol, [], 0

    def ac(self):
        return 7 if self.konsol else None

    def oku(self, h):
        return self.mod

    def yaz(self, h, mod):
        self.yazilan.append(mod)
        if self.yazilir:
            self.mod = mod
        return self.yazilir

    def kapat(self, h):
        self.kapanan += 1


def test_hizli_duzenleme_kapanir_ve_eski_haline_doner():
    """2026-12-14 (kullanıcı kararı): ölçüm boyunca Hızlı Düzenleme kapalı; bitince eski mod geri yazılır."""
    api = _SahteKonsol(0x01F7)                       # Windows varsayılanı: Hızlı Düzenleme açık
    hd = o.HizliDuzenleme(api)
    s = hd.kapat()
    assert api.mod == 0x01B7 and not api.mod & o.ENABLE_QUICK_EDIT_MODE and api.mod & o.ENABLE_EXTENDED_FLAGS
    assert "ölçüm boyunca kapalı (mod 0x01f7 -> 0x01b7, geri okundu)" in s and api.kapanan == 0
    assert hd.geri_al() == "Konsol Hızlı Düzenleme: eski hâline döndü (mod 0x01f7)"
    assert api.mod == 0x01F7 and api.kapanan == 1
    assert hd.geri_al() is None                      # bir kez


def test_hizli_duzenleme_zaten_kapali_konsol_yok_yazilamadi():
    api = _SahteKonsol(0x01B7)
    hd = o.HizliDuzenleme(api)
    assert "zaten kapalıydı (mod 0x01b7)" in hd.kapat() and api.yazilan == [] and hd.geri_al() is None
    assert o.HizliDuzenleme(_SahteKonsol(0, konsol=False)).kapat().endswith("konsol yok, uygulanmadı")
    api = _SahteKonsol(0x01F7, yazilir=False)
    hd = o.HizliDuzenleme(api)
    assert "KAPATILAMADI (mod 0x01f7); ölçüm sürer, pencereye tıklamayın" in hd.kapat()
    assert hd.geri_al() is None and api.kapanan == 1


@pytest.mark.skipif(os.name != "nt", reason="Windows konsolu")
def test_hizli_duzenleme_gercek_konsolda_geri_doner():
    """Gerçek API: konsol varsa kapatılır ve eski mod aynen geri yazılır; yoksa 'konsol yok'."""
    hd = o.HizliDuzenleme()
    api = o._KonsolApi()
    h = api.ac()
    once = api.oku(h) if h is not None else None
    s = hd.kapat()
    assert s.startswith("Konsol Hızlı Düzenleme (bilgi, kapı değil): ")
    hd.geri_al()
    if h is not None:
        assert api.oku(h) == once
        api.kapat(h)
