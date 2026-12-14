"""dondurma-5c: Bilge istek kuralları tek yerde, tablo adından bağımsız kimlik, istemcide kodlama hatası BilgeHatasi,
çevrimdışı ön denetim (diske yazmaz, ağa çıkmaz, yalnız sayı basar)."""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import threading
from pathlib import Path

import numpy as np
import pytest

import eval.taze5_olcum as t5
from eval.bilge_gidis_donus import ISINMA, OLCULEN
from eval.bilge_on_denetim import CevrimdisiIstemci, _kok_metni, bilge_on_denetimi
from eval.metrics import Ornek
from eval.run_experiments import ornekleri_oku
from nlu import bilge_kurallari as kur
from nlu import bilge_sunucu
from nlu.bilge_istemci import (BilgeHatasi, BilgeIstemcisi, BilgeModu, GrupluBilgeModeli, KIMLIK_ALANLARI,
                               beklenen_kimlik)
from nlu.bilge_sunucu import _Hata, istek_coz, sunucu_kur

KOK = Path(__file__).resolve().parents[1]
BOYUT = 8


# --- ortak kurallar ------------------------------------------------------------------------
def test_sunucu_ve_istemci_ayni_fonksiyonu_kullanir():
    import nlu.bilge_istemci as ist
    assert bilge_sunucu.istek_denetimi is kur.istek_denetimi and ist.istek_denetimi is kur.istek_denetimi
    assert (bilge_sunucu.EN_COK_METIN, bilge_sunucu.EN_UZUN_METIN) == (kur.EN_COK_METIN, kur.EN_UZUN_METIN) == (512, 500)


@pytest.mark.parametrize("kimlik, metinler, neden", [
    (None, ["a"], None),
    ("k" * 64, ["a"], None),
    ("k" * 65, ["a"], "kimlik_gecersiz"),
    (5, ["a"], "kimlik_gecersiz"),
    (None, [], "bos_liste"),
    (None, "a", "bos_liste"),
    (None, ["a"] * 513, "cok_metin"),
    (None, ["a"] * 512, None),
    (None, ["a", "   "], "metin_gecersiz"),
    (None, ["a", 3], "metin_gecersiz"),
    (None, ["a" * 501], "metin_uzun"),
    (None, ["a" * 500], None),
    ("k" * 65, [], "kimlik_gecersiz"),                 # sıra sunucudakiyle aynı: ilk tutmayan kural
])
def test_istek_denetimi_ve_sunucu_ayni_nedeni_verir(kimlik, metinler, neden):
    assert kur.istek_denetimi(kimlik, metinler) == neden
    govde = json.dumps({"kimlik": kimlik, "metinler": metinler}).encode()
    if neden is None:
        assert istek_coz(govde) == (kimlik, metinler)
    else:
        with pytest.raises(_Hata) as e:
            istek_coz(govde)
        assert (e.value.kod, e.value.neden) == (400, neden)


@pytest.mark.parametrize("ad", ["t.csv", "x" * 51 + ".csv", "taze_tur5/" + "ğüşİöç y" * 40 + ".xlsx", ""])
def test_tablo_kimligi_addan_bagimsiz_ve_kisa(ad):
    k = kur.tablo_kimligi(3, ad)
    assert k.startswith("tablo:3-") and len(k) == len("tablo:3-") + 12 and kur.istek_denetimi(k, ["a"]) is None
    assert k == kur.tablo_kimligi(3, ad) and k != kur.tablo_kimligi(4, ad)
    assert len(kur.tablo_kimligi(999, ad)) <= kur.EN_UZUN_KIMLIK
    if len(ad) > 8:
        assert ad not in k and ad[:8] not in k


def test_tablo_kimligi_sira_gecersiz():
    for sira in (0, -1, True, 1.0):
        with pytest.raises(ValueError):
            kur.tablo_kimligi(sira, "t")


# --- gerçek HTTP: eski kimlik 400'dü, yenisi geçer ---------------------------------------------
class Kodlayici:
    boyut = BOYUT

    def __init__(self):
        self.gelen: list[list[str]] = []

    def kodla(self, metinler):
        self.gelen.append(list(metinler))
        v = np.ones((len(metinler), BOYUT), dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)


@pytest.fixture
def sunucu():
    k = {a: v for a, v in beklenen_kimlik().items() if a in KIMLIK_ALANLARI or a in ("surumler", "sha256")}
    kod = Kodlayici()
    s = sunucu_kur(kod, {**k, "boyut": BOYUT, "baslangic": "x"}, port=0, gunluk=io.StringIO())
    threading.Thread(target=s.serve_forever, daemon=True).start()
    s.adres, s.kod = f"http://127.0.0.1:{s.server_address[1]}", kod
    yield s
    s.shutdown()
    s.server_close()


def _zorunlu(adres):
    return BilgeIstemcisi(BilgeModu.ZORUNLU, adres, beklenen={**beklenen_kimlik(), "boyut": BOYUT})


def test_uzun_tablo_adi_artik_400_degil(sunucu):
    """Deneme 2'nin durumu: "tablo:" + 10 karakterlik önek + 51 karakterlik ad = 67 > 64. Eski kimlikle sunucu 400
    verirdi; yeni kimlikle istek geçer ve ad sunucuya gitmez."""
    uzun = "taze_tur5/" + "x" * 51
    assert kur.istek_denetimi("tablo:" + uzun, ["a"]) == "kimlik_gecersiz"      # eski biçim
    model = GrupluBilgeModeli(_zorunlu(sunucu.adres), {"kisa.csv": ["a b"], uzun: ["c", "d e"]})
    model.etkin_tablo = uzun
    model.vektor("c")
    assert sunucu.kod.gelen == [["c", "d e"]] and sunucu.durum.hata_sayisi == 0


def test_kodlanamayan_metin_bilge_hatasi_olur_ve_gonderilmez(sunucu):
    """bilge_istemci._istek: UTF-8'e çevirme try içinde; eskiden UnicodeEncodeError BilgeHatasi olmadan çıkardı
    (planlayıcının except Exception'ı yutabilirdi)."""
    ist = _zorunlu(sunucu.adres)
    ist.baslat()
    with pytest.raises(BilgeHatasi, match="kodlanamadı"):
        ist.kodla(["a\ud800b"])
    assert not issubclass(BilgeHatasi, Exception) and ist.zorunlu_hatalar
    assert sunucu.durum.istek_sayisi == 0
    istege = BilgeIstemcisi(BilgeModu.ISTEGE_BAGLI, sunucu.adres)
    assert istege.kodla(["a\ud800b"]) is None and istege.uyarilar and not istege.etkin


def test_istemci_kurala_aykiri_istegi_gondermez(sunucu):
    ist = _zorunlu(sunucu.adres)
    with pytest.raises(BilgeHatasi, match="istek ön denetimi: kimlik_gecersiz"):
        ist.kodla(["a"], kimlik="k" * 65)
    with pytest.raises(BilgeHatasi, match="istek ön denetimi: metin_uzun"):
        ist.kodla(["a" * 501])
    assert sunucu.durum.istek_sayisi == 0


# --- çevrimdışı ön denetim --------------------------------------------------------------------
class _Denetci:
    """Python denetim kancası: etkinken dosya yazma/oluşturma, klasör, silme, yeniden adlandırma ve ağ bağlantısı
    olaylarını kaydeder ve engeller. Kanca süreç boyunca kalır; yalnız 'etkin' iken bakar."""
    YAZMA_BAYRAKLARI = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
    OLAYLAR = ("os.mkdir", "os.rename", "os.remove", "os.rmdir", "os.truncate", "shutil.copyfile", "shutil.rmtree",
               "socket.connect", "socket.bind", "socket.sendto", "urllib.Request", "http.client.connect")
    etkin = False
    kayit: list[tuple[str, str]] = []
    _kuruldu = False

    @classmethod
    def kur(cls):
        if not cls._kuruldu:
            sys.addaudithook(cls._kanca)
            cls._kuruldu = True

    @classmethod
    def _kanca(cls, olay, args):
        if not cls.etkin:
            return
        if olay == "open":
            yol, kip, bayrak = (list(args) + [None, None, None])[:3]
            yazar = (isinstance(kip, str) and any(c in kip for c in "wax+")) or \
                    (isinstance(bayrak, int) and bayrak & cls.YAZMA_BAYRAKLARI)
            if yazar:
                cls.kayit.append((olay, str(yol)))
                raise PermissionError(f"ön denetim diske yazmaya çalıştı: {yol}")
        elif olay in cls.OLAYLAR:
            cls.kayit.append((olay, str(args[:1])))
            raise PermissionError(f"ön denetim {olay}")


@pytest.fixture
def denetci(monkeypatch):
    import eval.bilge_gidis_donus  # noqa: F401 - içe aktarmalar (bayt kodu) kancadan önce
    import eval.taze_tur  # noqa: F401
    import nlu.bilge_anlam  # noqa: F401
    import nlu.column_matcher  # noqa: F401
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    _Denetci.kur()
    _Denetci.kayit = []
    _Denetci.etkin = True
    try:
        yield _Denetci
    finally:
        _Denetci.etkin = False


def test_on_denetim_gelistirme_kumesinde_gecer_yazmaz_aga_cikmaz_icerik_basmaz(denetci):
    orn = ornekleri_oku(t5.GELISTIRME_DOSYASI)
    ok, satirlar = t5.bilge_istek_on_denetimi(orn, t5.GELISTIRME_BUGUN)      # ölçümün çağırdığı fonksiyon
    denetci.etkin = False
    assert denetci.kayit == []                     # dosya yazma, klasör, silme, ağ bağlantısı: hiç
    assert ok, satirlar
    metin = "\n".join(satirlar)
    assert sum(s.startswith("Bilge ön denetimi, tablo ") for s in satirlar) == 3
    assert "ifadeler (eşleşmesiz dal" in metin and f"E3 ısınma: {ISINMA + 2 * OLCULEN} istek" in metin and satirlar[-1].startswith(
        "Bilge ön denetimi GEÇTİ")
    # içerik yok: tablo adı, komut metni, sütun adı
    from eval.taze_tur import Olcum
    c = Olcum(orn, None, t5.GELISTIRME_BUGUN).calistirici()
    for o in orn:
        assert o.komut not in metin and Path(o.veri).name not in metin and Path(o.veri).stem not in metin
        for sutun in c.planlayici(o.veri).profil.df.columns:
            if len(str(sutun)) >= 5:
                assert str(sutun) not in metin


def test_on_denetim_gemmaya_sormaz(monkeypatch):
    from eval.egitim import canli_prova

    def yasak(*a, **k):
        raise AssertionError("Gemma'ya istek")

    monkeypatch.setattr(canli_prova, "sor", yasak)
    monkeypatch.setattr("urllib.request.OpenerDirector.open", yasak)
    ok, _ = bilge_on_denetimi(ornekleri_oku(t5.GELISTIRME_DOSYASI)[:6], t5.GELISTIRME_BUGUN)
    assert ok


class _EslesenIstemci(CevrimdisiIstemci):
    """Her metne aynı vektör: her benzerlik 1, anlam katmanı eşleşen dala girer (ifadeyi genişletebilir). Gelen
    tekli metinleri tutar (yalnız test)."""

    def __init__(self):
        super().__init__()
        v = np.full(self._boyut, 1 / np.sqrt(self._boyut), dtype="<f4")
        self._sifir = base64.b64encode(v.tobytes()).decode("ascii")
        self.tekliler: list[str] = []

    def _gonder(self, yol, veri, zaman_asimi):
        if yol == "/kodla":
            g = json.loads(veri)
            if g["kimlik"] is None:
                self.tekliler.append(g["metinler"][0])
        return super()._gonder(yol, veri, zaman_asimi)


def test_eslesen_dalda_her_ifade_komutun_kok_metninin_parcasi():
    """Üst sınırın gerekçesi: eşleşmeyle genişletilmiş ifade de komutun kök metninin ardışık bir parçasıdır."""
    from eval.taze_tur import Olcum
    from nlu.normalizer import normalize
    orn = ornekleri_oku(t5.GELISTIRME_DOSYASI)
    ist = _EslesenIstemci()
    ok, _ = bilge_on_denetimi(orn, t5.GELISTIRME_BUGUN, istemci=ist)
    assert ok and ist.tekliler
    c = Olcum(orn, None, t5.GELISTIRME_BUGUN).calistirici()
    kokler = [_kok_metni(normalize(o.komut, c.planlayici(o.veri).sozluk).tokenler) for o in orn]
    assert all(any(m in k for k in kokler) for m in ist.tekliler)


def _tablo(tmp_path, sutunlar: list[str]) -> str:
    yol = tmp_path / "t.csv"
    yol.write_text(",".join(sutunlar) + "\n" + ",".join("1" for _ in sutunlar) + "\n", encoding="utf-8")
    return str(yol)


def _orn(veri, komut="toplam"):
    return [Ornek(veri, komut, None, anlamamali=True)]


def test_on_denetim_uzun_sutun_metni_kalir(tmp_path):
    ok, satirlar = bilge_on_denetimi(_orn(_tablo(tmp_path, ["kalem" * 120, "fiyat"])), t5.GELISTIRME_BUGUN)
    assert not ok and "KALDI" in satirlar[-1] and "metin_uzun" in satirlar[-1]
    assert "kalem" not in "\n".join(satirlar)


def test_on_denetim_cok_sutun_kalir(tmp_path):
    ok, satirlar = bilge_on_denetimi(_orn(_tablo(tmp_path, [f"s{i}" for i in range(513)])), t5.GELISTIRME_BUGUN)
    assert not ok and "cok_metin" in satirlar[-1]


def test_on_denetim_uzun_komut_kalir(tmp_path):
    ok, satirlar = bilge_on_denetimi(_orn(_tablo(tmp_path, ["fiyat"]), " ".join(["zumbalak"] * 80)),
                                     t5.GELISTIRME_BUGUN)
    assert not ok and "KALDI" in satirlar[-1] and "zumbalak" not in "\n".join(satirlar)


def test_on_denetim_kalirsa_olcum_baslamaz(monkeypatch):
    """Başlangıç kontrolü: ön denetim kalırsa hatalara girer (main: ÖLÇÜM BAŞLAMADI, deneme hakkı harcanmaz)."""
    from eval import bellek_kapilari as kapi
    from eval.egitim import canli_prova, taze4_olcum
    import eval.temiz_ortam as temiz
    monkeypatch.setattr(canli_prova, "surum", lambda: "abc123")
    monkeypatch.setattr(temiz, "surecler", lambda: [("llama-server.exe", 1)])
    monkeypatch.setattr(temiz, "ortam", lambda: {"satirlar": []})
    monkeypatch.setattr(kapi, "port_acik", lambda: False)
    monkeypatch.setattr(taze4_olcum, "adaptor_denetimi", lambda: [])
    monkeypatch.setattr(kapi, "e5_oku", lambda: ({}, None))
    monkeypatch.setattr(kapi, "e5_rapor_satirlari", lambda k, n: (True, ["E5: GEÇTİ"]))
    monkeypatch.setattr(t5, "kisma_on_denetimi", lambda: (True, "kısma tamam"))
    monkeypatch.setattr(t5, "bilge_istek_on_denetimi",
                        lambda orn, bugun: (False, ["Bilge ön denetimi KALDI: /kodla: HTTP 400 (metin_uzun)"]))
    hatalar, bilgi, _ = t5.baslangic_kontrolleri(t5.GelistirmeDefteri(), gelistirme=True)
    assert hatalar == ["Bilge ön denetimi KALDI: /kodla: HTTP 400 (metin_uzun)"]

    basladi = []
    monkeypatch.setattr(t5, "baslangic_kontrolleri", lambda defter, gelistirme=False: (hatalar, [], {}))
    monkeypatch.setattr(t5, "DenemeDefteri", lambda: type("D", (), {"baslat": lambda s: basladi.append(1)})())
    assert t5.main([]) == 1 and basladi == []


def test_denetci_yazmayi_ve_baglantiyi_gercekten_yakalar(tmp_path, denetci):
    """Kancanın kendisi çalışıyor mu (yukarıdaki 'kayıt boş' iddiası boş olmasın)."""
    import socket
    with pytest.raises(PermissionError):
        open(tmp_path / "x.txt", "w")
    with pytest.raises(PermissionError):
        (tmp_path / "k").mkdir()
    with pytest.raises(PermissionError):
        socket.create_connection(("127.0.0.1", 9), timeout=0.1)
    (tmp_path / "x.txt").exists()                  # okuma serbest
    denetci.etkin = False
    assert [o for o, _ in denetci.kayit][:2] == ["open", "os.mkdir"] and len(denetci.kayit) == 3
