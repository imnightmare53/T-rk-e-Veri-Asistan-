"""Bilge'nin anlam katmanına bağlanması (nlu/bilge_anlam.py, column_matcher eşiği; kullanıcı kararı K1, 2026-12-13)."""
from __future__ import annotations

import hashlib
import io
import json
import threading
from pathlib import Path

import numpy as np
import pytest

from nlu.bilge_anlam import BILGE_ESIK, BilgeAnlam
from nlu.bilge_istemci import KIMLIK_ALANLARI, BilgeHatasi, BilgeIstemcisi, BilgeModu, beklenen_kimlik
from nlu.bilge_sunucu import sunucu_kur

KOK = Path(__file__).resolve().parents[1]
BOYUT = int(beklenen_kimlik().get("boyut", 2048))


class Kodlayici:
    boyut = BOYUT

    def __init__(self, hata: bool = False):
        self.gelen: list[list[str]] = []
        self.hata = hata

    def kodla(self, metinler):
        self.gelen.append(list(metinler))
        if self.hata:
            raise RuntimeError("model çöktü")
        v = np.stack([np.resize(np.frombuffer(hashlib.sha256(m.encode()).digest(), dtype="<u4").astype(np.float32),
                                BOYUT) for m in metinler])
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def _kimlik() -> dict:
    k = {a: v for a, v in beklenen_kimlik().items() if a in KIMLIK_ALANLARI or a in ("surumler", "sha256")}
    return {**k, "boyut": BOYUT, "sha_sn": 0.1, "yukleme_sn": 0.1, "yukleme_sonu_bellek_mb": None,
            "baslangic": "2026-12-13T10:00:00"}


@pytest.fixture
def sahte_bilge():
    acilan = []

    def ac(kodlayici=None, **kw):
        k = kodlayici or Kodlayici()
        s = sunucu_kur(k, _kimlik(), port=0, gunluk=io.StringIO(), **kw)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        acilan.append(s)
        s.kodlayici = k
        s.adres = f"http://127.0.0.1:{s.server_address[1]}"
        return s

    yield ac
    for s in acilan:
        s.shutdown()
        s.server_close()


def _istemci(adres: str) -> BilgeIstemcisi:
    ist = BilgeIstemcisi(BilgeModu.ZORUNLU, adres, beklenen={**beklenen_kimlik(), "boyut": BOYUT})
    ist.baslat()
    return ist


def test_sutun_metinleri_gidis_donusun_dogruladigi_metinler():
    """8 geliştirme tablosunda uyarlayıcının sütun metinleri models/embedding/metinler_sinama.json ile birebir aynı
    (gidiş-dönüş bu metinlerin vektörlerini doğruladı); ürünün sözlüğündeki sütun adlarından üretilir."""
    from eval.run_experiments import Calistirici
    from nlu.planner import Ayarlar
    beklenen = json.loads((KOK / "models" / "embedding" / "metinler_sinama.json").read_text(encoding="utf-8"))["sutunlar"]
    c = Calistirici(Ayarlar())
    ortak = BilgeAnlam(None)
    for veri, metinler in beklenen.items():
        ortak.tablo_icin(veri, list(c.planlayici(veri).sozluk.sutun_kelimeleri))
        assert ortak.gruplu.sutunlar[veri] == metinler, veri


def test_gorunum_arayuzu():
    t = BilgeAnlam(None, temsil=lambda ad: ad.lower()).tablo_icin("x.csv", ["Satış Tutarı", "Bölge"])
    assert t.esik == BILGE_ESIK == 0.75 and t.tablo == {}
    assert t.sutun_temsili(("satış", "tutar"), "Satış Tutarı") == "satış tutarı"


def test_gruplama_sutunlar_tek_istek_ifadeler_tek_tek_onbellekli(sahte_bilge):
    s = sahte_bilge()
    ist = _istemci(s.adres)
    ortak = BilgeAnlam(ist, temsil=lambda ad: ad.lower())
    t = ortak.tablo_icin("x.csv", ["Satış Tutarı", "Bölge", "Ay"])
    t.hazirla()
    assert s.kodlayici.gelen == [["satış tutarı", "bölge", "ay"]] and "x.csv" in ortak.hazirlama_sn
    t.vektor("bölge")                                   # sütun metni: yeni istek yok
    t.vektor("tüket gaz")
    t.vektor("tüket  gaz")                              # aynı ifade (boşluk düzeltilir): önbellekten
    assert s.kodlayici.gelen[1:] == [["tüket gaz"]] and ist.istek_sayisi == 2


def test_bos_sutun_metni_sunucuya_gitmez_sifir_vektor(sahte_bilge):
    s = sahte_bilge()
    ist = _istemci(s.adres)
    t = BilgeAnlam(ist, temsil=lambda ad: "" if ad == "%" else ad.lower()).tablo_icin("x.csv", ["%", "Bölge"])
    t.hazirla()
    assert s.kodlayici.gelen == [["bölge"]]
    v = t.vektor(t.sutun_temsili((), "%"))
    assert v.shape == (BOYUT,) and not v.any()


# --- column_matcher: eşik modelden okunur ----------------------------------
class SabitModel:
    """Her sütun metni e1; her ifade e1 ile kosinüsü 0,70 olan vektör."""

    def __init__(self, esik=None):
        if esik is not None:
            self.esik = esik
        self.tablo = {}
        self._sutunlar: set[str] = set()

    def sutun_temsili(self, kelimeler, sutun_adi):
        m = " ".join(kelimeler)
        self._sutunlar.add(m)
        return m

    def vektor(self, metin):
        v = np.zeros(4, dtype=np.float32)
        if metin in self._sutunlar:
            v[0] = 1.0
        else:
            v[0], v[1] = 0.70, (1 - 0.49) ** 0.5
        return v


def _anlam_kaniti(komut: str, model) -> bool:
    from data.loader import yukle
    from data.profiler import profille
    from data.reshape import duzenle
    from nlu.column_matcher import ANLAM, eslestir
    from nlu.normalizer import normalize
    from nlu.sozluk import veri_sozlugu
    profil = profille(duzenle(yukle(KOK / "eval" / "datasets" / "satis.csv").df).df)
    sozluk = veri_sozlugu(profil)
    es = eslestir(normalize(komut, sozluk).tokenler, sozluk, model)
    return any(k.tur == ANLAM for e in es for a in [e.secilen, *e.alternatifler] for k in a.kanitlar)


def test_esik_modelden_okunur():
    """Benzerlik 0,70: KeNet'in eşiğiyle (0,65, modelde esik yok) kanıt olur, Bilge'ninkiyle (0,75) olmaz."""
    komut = "zorbalık katsayısını göster"
    assert _anlam_kaniti(komut, SabitModel())
    assert not _anlam_kaniti(komut, SabitModel(esik=0.75))
    assert _anlam_kaniti(komut, SabitModel(esik=0.69))        # float32 kosinüs 0,6999...


def test_planlayici_bilge_hatasini_yutmaz(sahte_bilge):
    """Planlayici.planla her Exception'ı yakalar; zorunlu moddaki Bilge hatası yine de dışarı çıkmalı (K'ya
    sessizce düşmemeli)."""
    from eval.run_experiments import Calistirici
    from nlu.planner import Ayarlar
    s = sahte_bilge(Kodlayici(hata=True))
    ist = _istemci(s.adres)
    c = Calistirici(Ayarlar(anlam=True), BilgeAnlam(ist))
    pl = c.planlayici("satis.csv")
    pl.anlam = BilgeAnlam(ist).tablo_icin("satis.csv", list(pl.sozluk.sutun_kelimeleri))
    with pytest.raises(BilgeHatasi):
        pl.planla("zorbalık katsayısını göster")
    assert ist.zorunlu_hatalar


# --- istege_bagli mod: BilgeHatasi dışarı çıkmaz (arayüz çökmez) ---------------------------------------------
def _kapali_adres() -> str:
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()                                           # port artık kapalı: bağlantı reddedilir
    return f"http://127.0.0.1:{port}"


def _istege_bagli_planlayici(adres: str):
    from eval.run_experiments import Calistirici
    from nlu.planner import Ayarlar
    ist = BilgeIstemcisi(BilgeModu.ISTEGE_BAGLI, adres, zaman_asimi=2, beklenen={**beklenen_kimlik(), "boyut": BOYUT})
    ist.baslat()
    ortak = BilgeAnlam(ist)
    c = Calistirici(Ayarlar(anlam=True), ortak)
    pl = c.planlayici("satis.csv")
    pl.anlam = ortak.tablo_icin("satis.csv", list(pl.sozluk.sutun_kelimeleri))
    return ist, pl


@pytest.mark.parametrize("durum", ["sunucu_kapali", "kodlama_hatasi"])
def test_istege_bagli_modda_bilge_hatasi_disari_cikmaz(sahte_bilge, durum):
    """İsteğe bağlı modda sunucu kapalı ya da kodlama çökse de planla() BilgeHatasi fırlatmaz (BaseException olduğu
    için Planlayici'nin Exception yakalayıcısı onu durduramazdı; arayüz çökerdi). İstemci bir uyarı yazar, kapanır."""
    adres = _kapali_adres() if durum == "sunucu_kapali" else sahte_bilge(Kodlayici(hata=True)).adres
    ist, pl = _istege_bagli_planlayici(adres)
    for komut in ("zorbalık katsayısını göster", "bölgelere göre toplam satış"):
        pl.planla(komut)                                 # BilgeHatasi olsaydı test burada düşerdi
    assert not ist.etkin and ist.uyarilar and ist.zorunlu_hatalar == []


def test_istege_bagli_istemci_hicbir_yolda_bilge_hatasi_firlatmaz(sahte_bilge):
    """İstemcinin bütün çağrıları, sunucu kapalıyken: None döner, fırlatmaz."""
    ist = BilgeIstemcisi(BilgeModu.ISTEGE_BAGLI, _kapali_adres(), zaman_asimi=2)
    assert ist.baslat() is None
    assert ist.ifade_kodla("x") is None and ist.kodla(["x", "y"]) is None
    assert ist.tablo_kodla(["x"]) is None


def test_arayuz_planlayicisinda_anlam_modeli_yok():
    """Bugünkü arayüz (ui/oturum.kur) planlayıcıyı anlam modeli olmadan kurar: Bilge'ye hiç istek gitmez."""
    import inspect
    from ui import oturum
    kaynak = inspect.getsource(oturum.kur)
    assert "Planlayici(t.profil, Ayarlar(), None," in kaynak
    from nlu.planner import Ayarlar
    assert Ayarlar().anlam is False


@pytest.mark.xfail(strict=True, reason="BULGU (2026-12-13, düzeltilmedi): isteğe bağlı modda Bilge düşünce "
                   "GrupluBilgeModeli None vektörü önbelleğe alır; anlam katmanı TypeError verir, Planlayici bunu yakalar "
                   "ve komut K'ye dönmek yerine plansız kalır. Bilge arayüze bağlanmadan önce düzeltilmeli.")
def test_istege_bagli_modda_bilge_dusunce_k_ile_ayni_plan(sahte_bilge):
    from eval.run_experiments import Calistirici
    from nlu.planner import Ayarlar
    _, pl = _istege_bagli_planlayici(_kapali_adres())
    k = Calistirici(Ayarlar()).planlayici("satis.csv")
    komut = "bölgelere göre toplam satış miktarı"
    a, b = pl.planla(komut).plan, k.planla(komut).plan
    assert b is not None and a is not None and a.to_dict() == b.to_dict()
