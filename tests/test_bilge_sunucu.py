"""Bilge sunucusu ve istemcisi: gerçek HTTP katmanı, sahte kodlayıcı (model yüklenmez, torch gerekmez)."""
from __future__ import annotations

import hashlib
import io
import json
import os
import socket
import struct
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pytest

from nlu.bilge_istemci import (BilgeHatasi, BilgeIstemcisi, BilgeModu, GrupluBilgeModeli, KIMLIK_ALANLARI,
                               beklenen_kimlik, kimlik_farklari)
from nlu.bilge_sunucu import BellekPenceresi, STS, main as sunucu_main, ornekleyici_baslat, sunucu_kur

BOYUT = 8


class SahteKodlayici:
    boyut = BOYUT

    def __init__(self, bekle: float = 0.0, hata: bool = False, boyut_bozuk: bool = False):
        self.bekle, self.hata, self.boyut_bozuk = bekle, hata, boyut_bozuk
        self.gelen: list[list[str]] = []

    def kodla(self, metinler):
        self.gelen.append(list(metinler))
        time.sleep(self.bekle)
        if self.hata:
            raise RuntimeError("model çöktü")
        v = np.stack([np.frombuffer(hashlib.sha256(m.encode()).digest()[:4 * BOYUT], dtype="<u4").astype(np.float32)
                      for m in metinler])
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        return v[:, :-1] if self.boyut_bozuk else v


def _kimlik() -> dict:
    k = {a: v for a, v in beklenen_kimlik().items() if a in KIMLIK_ALANLARI or a in ("surumler", "sha256")}
    k["boyut"] = BOYUT
    return {**k, "sha_sn": 0.1, "yukleme_sn": 0.1, "yukleme_sonu_bellek_mb": None, "baslangic": "2026-12-13T10:00:00"}


def _beklenen() -> dict:
    return {**beklenen_kimlik(), "boyut": BOYUT}


@pytest.fixture
def sunucu_ac():
    acilanlar = []

    def ac(kodlayici=None, kimlik=None, **kw):
        gunluk = io.StringIO()
        s = sunucu_kur(kodlayici or SahteKodlayici(), kimlik or _kimlik(), port=0, gunluk=gunluk, **kw)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        acilanlar.append(s)
        s.gunluk = gunluk
        s.adres = f"http://127.0.0.1:{s.server_address[1]}"
        return s

    yield ac
    for s in acilanlar:
        s.shutdown()
        s.server_close()


def _bos_port() -> str:
    s = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    port = s.server_address[1]
    s.server_close()
    return f"http://127.0.0.1:{port}"


def _gunluk_bekle(s, parca: str, sure: float = 5.0) -> None:
    son = time.time() + sure
    while parca not in s.gunluk.getvalue() and time.time() < son:
        time.sleep(0.02)
    assert parca in s.gunluk.getvalue()


def _zorunlu(adres: str, **kw) -> BilgeIstemcisi:
    return BilgeIstemcisi(BilgeModu.ZORUNLU, adres, beklenen=_beklenen(), **kw)


# --- sunucu ----------------------------------------------------------------
def test_yalniz_127_0_0_1(sunucu_ac):
    assert sunucu_ac().server_address[0] == "127.0.0.1"


def test_host_argumani_yok():
    with pytest.raises(SystemExit):
        sunucu_main(["--host", "0.0.0.0"])


def test_saglik_kimligi(sunucu_ac):
    s = sunucu_ac()
    saglik = BilgeIstemcisi(BilgeModu.ISTEGE_BAGLI, s.adres).saglik()
    assert saglik["durum"] == "hazir" and saglik["istem"] == STS and saglik["dtype"] == "float32"
    assert saglik["torch_is_parcacigi"] == 8 and saglik["istek_sayisi"] == 0 and saglik["pid"] > 0
    assert saglik["gonderilemeyen_sayisi"] == 0
    assert kimlik_farklari(saglik, _beklenen()) == []


def test_gidis_donus_bit_duzeyinde_ayni(sunucu_ac):
    kod = SahteKodlayici()
    s = sunucu_ac(kod)
    v = _zorunlu(s.adres).kodla(["ürün cins", "satış tutar"], kimlik="k1")
    assert v.dtype == np.float32 and v.tobytes() == SahteKodlayici().kodla(["ürün cins", "satış tutar"]).tobytes()


@pytest.mark.parametrize("govde, neden", [
    ({"metinler": []}, "bos_liste"),
    ({"metinler": ["a"] * 513}, "cok_metin"),
    ({"metinler": ["a" * 501]}, "metin_uzun"),
    ({"metinler": ["  "]}, "metin_gecersiz"),
    ({"metinler": ["a"], "kimlik": 5}, "kimlik_gecersiz"),
])
def test_gecersiz_istek_400(sunucu_ac, govde, neden):
    import urllib.error
    import urllib.request
    s = sunucu_ac()
    istek = urllib.request.Request(s.adres + "/kodla", data=json.dumps(govde).encode(), method="POST")
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(istek, timeout=5)
    assert e.value.code == 400 and json.loads(e.value.read())["hata"] == neden
    assert s.durum.hata_sayisi == 1 and s.durum.istek_sayisi == 1


def test_gunluge_metin_yazilmaz(sunucu_ac):
    s = sunucu_ac()
    _zorunlu(s.adres).kodla(["gizli taze ifade"])
    _gunluk_bekle(s, "metin=1")                         # satır cevap gönderildikten sonra yazılır
    assert "gizli" not in s.gunluk.getvalue()


# --- kimlik ----------------------------------------------------------------
@pytest.mark.parametrize("degistir, beklenen_fark", [
    (lambda k: k["surumler"].update(torch="2.12.0"), "sürüm torch"),
    (lambda k: k.update(torch_is_parcacigi=12), "torch_is_parcacigi"),
    (lambda k: k.update(dtype="bfloat16"), "dtype"),
    (lambda k: k.update(istem="başka"), "istem"),
    (lambda k: k["sha256"].update({"model.safetensors": "0" * 64}), "SHA-256 farklı: model.safetensors"),
    (lambda k: k["sha256"].update({"fazla.py": "0" * 64}), "SHA-256 farklı: fazla.py"),
])
def test_kimlik_farki_yakalanir(sunucu_ac, degistir, beklenen_fark):
    kimlik = json.loads(json.dumps(_kimlik()))
    degistir(kimlik)
    s = sunucu_ac(kimlik=kimlik)
    with pytest.raises(BilgeHatasi, match=beklenen_fark):
        _zorunlu(s.adres).baslat()


def test_on_kayit_kimligi_sunucunun_alanlarini_iceriyor():
    k = beklenen_kimlik()
    assert all(a in k for a in KIMLIK_ALANLARI)
    assert k["torch_is_parcacigi"] == 8 and k["dtype"] == "float32" and k["aygit"] == "cpu"
    assert k["surumler"] == {"torch": "2.11.0+cu128", "transformers": "5.27.0", "sentence_transformers": "6.3.0"}
    assert "model.safetensors" in k["sha256"] and "modeling_llama_bidirect.py" in k["sha256"]


# --- zorunlu mod: her hata ölçümü durdurur -----------------------------------
def test_zorunlu_beklenen_kimliksiz_kurulamaz():
    with pytest.raises(ValueError):
        BilgeIstemcisi(BilgeModu.ZORUNLU, "http://127.0.0.1:1")


def test_zorunlu_baglanti_reddi():
    with pytest.raises(BilgeHatasi, match="bağlantı"):
        _zorunlu(_bos_port()).kodla(["a"])


def test_zorunlu_zaman_asimi(sunucu_ac):
    s = sunucu_ac(SahteKodlayici(bekle=1.0))
    ist = _zorunlu(s.adres, zaman_asimi=0.3, metin_basina_sn=0.1)
    ist.baslat()
    with pytest.raises(BilgeHatasi, match="zaman aşımı"):
        ist.kodla(["a"])


def test_kodla_zaman_siniri_metin_sayisina_bagli():
    ist = _zorunlu("http://127.0.0.1:1")
    assert ist.kodla_zaman_siniri(1) == 30.0 and ist.kodla_zaman_siniri(12) == 30.0
    assert ist.kodla_zaman_siniri(31) == 31.0 and ist.kodla_zaman_siniri(346) == 346.0


def test_kodla_zaman_siniri_uygulanir(sunucu_ac):
    s = sunucu_ac(SahteKodlayici(bekle=0.6))
    ist = _zorunlu(s.adres, zaman_asimi=0.2, metin_basina_sn=0.5)
    ist.baslat()
    with pytest.raises(BilgeHatasi, match="zaman aşımı"):
        ist.kodla(["a"])                                # sınır max(0,2; 1 × 0,5) = 0,5 sn < 0,6 sn
    ist2 = _zorunlu(s.adres, zaman_asimi=0.2, metin_basina_sn=0.5)
    ist2.baslat()
    assert ist2.kodla(["a", "b"]).shape == (2, BOYUT)  # sınır 1,0 sn


def test_cagriya_ozel_zaman_siniri(sunucu_ac):
    s = sunucu_ac(SahteKodlayici(bekle=0.6))
    ist = _zorunlu(s.adres, zaman_asimi=0.2, metin_basina_sn=0.01)
    ist.baslat()
    assert ist.kodla(["a"], zaman_asimi=5.0).shape == (1, BOYUT)
    with pytest.raises(BilgeHatasi, match="zaman aşımı"):
        ist.kodla(["b"])                                # çağrıya özel sınır sonraki çağrıya taşınmaz


def _rst_ile_kapat(port: int, govde: bytes) -> None:
    """İsteği gönderip cevabı beklemeden bağlantıyı RST ile kapatır (zaman aşımına uğrayan istemci gibi)."""
    k = socket.create_connection(("127.0.0.1", port))
    k.sendall(b"POST /kodla HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\n"
              b"Content-Length: %d\r\n\r\n" % len(govde) + govde)
    time.sleep(0.1)
    k.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("HH" if os.name == "nt" else "ii", 1, 0))
    k.close()


def test_gonderilemeyen_cevap_gunluge_ve_sayaca(sunucu_ac):
    s = sunucu_ac(SahteKodlayici(bekle=0.5))
    _rst_ile_kapat(s.server_address[1], json.dumps({"metinler": ["gizli", "ifade"]}).encode())
    son = time.time() + 5
    while s.durum.gonderilemeyen_sayisi == 0 and time.time() < son:
        time.sleep(0.02)
    _gunluk_bekle(s, "GÖNDERİLEMEDİ")
    satir = [x for x in s.gunluk.getvalue().splitlines() if "POST /kodla" in x]
    assert s.durum.gonderilemeyen_sayisi == 1 and s.durum.hata_sayisi == 0
    assert len(satir) == 1 and "200 metin=2 " in satir[0] and " ms GÖNDERİLEMEDİ (" in satir[0]
    sure_ms = float(satir[0].split("metin=2 ")[1].split(" ms")[0])
    assert sure_ms >= 500                               # süre gönderimden önce ölçüldü, kodlamayı kapsıyor
    assert "gizli" not in s.gunluk.getvalue()
    # sunucu ayakta, sonraki istekler normal; bitiş denetimi gönderilemeyen cevabı yakalar
    ist = _zorunlu(s.adres)
    assert ist.saglik()["gonderilemeyen_sayisi"] == 1
    ist.kodla(["a"])
    with pytest.raises(BilgeHatasi, match="1 cevabı gönderemedi"):
        ist.bitis_denetimi()


def test_bitis_denetimi_gonderilemeyen_alani_yoksa_kalir(sunucu_ac, monkeypatch):
    s = sunucu_ac()
    ist = _zorunlu(s.adres)
    ist.kodla(["a"])
    eski = ist.saglik
    monkeypatch.setattr(ist, "saglik", lambda: {k: v for k, v in eski().items() if k != "gonderilemeyen_sayisi"})
    with pytest.raises(BilgeHatasi, match="bildirmiyor"):
        ist.bitis_denetimi()


def test_zorunlu_model_hatasi_500(sunucu_ac):
    s = sunucu_ac(SahteKodlayici(hata=True))
    with pytest.raises(BilgeHatasi, match="HTTP 500"):
        _zorunlu(s.adres).kodla(["a"])


def test_zorunlu_boyut_uyusmazligi(sunucu_ac):
    s = sunucu_ac(SahteKodlayici(boyut_bozuk=True))
    with pytest.raises(BilgeHatasi, match="boyut_uyusmuyor"):
        _zorunlu(s.adres).kodla(["a"])


def test_zorunlu_araya_giren_istek_yakalanir(sunucu_ac):
    s = sunucu_ac()
    ist = _zorunlu(s.adres)
    ist.kodla(["a"])
    BilgeIstemcisi(BilgeModu.ISTEGE_BAGLI, s.adres).kodla(["b"])      # başka bir istemci
    with pytest.raises(BilgeHatasi, match="istek numarası"):
        ist.kodla(["c"])


def test_zorunlu_yeniden_baslayan_sunucu_yakalanir(sunucu_ac):
    s1 = sunucu_ac()
    ist = _zorunlu(s1.adres)
    ist.kodla(["a"])
    s2 = sunucu_ac(kimlik={**_kimlik(), "baslangic": "2026-12-13T11:00:00"})     # aynı adreste yeni süreç gibi
    ist.adres = s2.adres
    with pytest.raises(BilgeHatasi, match="istek numarası"):
        ist.kodla(["b"])
    ist.istek_sayisi = 0
    with pytest.raises(BilgeHatasi, match="yeniden başlamış"):
        ist.bitis_denetimi()


def test_zorunlu_bitis_denetimi_sayaclar(sunucu_ac):
    s = sunucu_ac()
    ist = _zorunlu(s.adres)
    ist.kodla(["a", "b"])
    ist.ifade_kodla("c")
    son = ist.bitis_denetimi()
    assert son["istek_sayisi"] == 2 and son["gonderilemeyen_sayisi"] == 0
    ist.istek_sayisi = 3
    with pytest.raises(BilgeHatasi, match="2 istek saydı, istemci 3"):
        ist.bitis_denetimi()


class _BozukYanit(BaseHTTPRequestHandler):
    """/saglik doğru, /kodla bozuk yanıt veren sunucu."""
    yanit: dict = {}

    def log_message(self, *a):
        pass

    def _yaz(self, veri):
        govde = json.dumps(veri).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def do_GET(self):
        self._yaz({"durum": "hazir", **_kimlik(), "istek_sayisi": 0, "pid": 1})

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self._yaz(self.yanit)


def _b64(v) -> str:
    import base64
    return base64.b64encode(np.asarray(v, dtype="<f4").tobytes()).decode()


@pytest.mark.parametrize("yanit, neden", [
    ({"kimlik": None, "istek_no": 1, "boyut": BOYUT, "dtype": "float16", "vektorler_b64": [_b64([0.1] * BOYUT)]},
     "dtype"),
    ({"kimlik": None, "istek_no": 1, "boyut": BOYUT, "dtype": "float32", "vektorler_b64": []}, "vektör sayısı"),
    ({"kimlik": None, "istek_no": 1, "boyut": BOYUT, "dtype": "float32",
      "vektorler_b64": [_b64([float("nan")] * BOYUT)]}, "NaN"),
    ({"kimlik": None, "istek_no": 1, "boyut": BOYUT, "dtype": "float32", "vektorler_b64": [_b64([0.1] * 3)]},
     "uzunluğu"),
    ({"kimlik": "baska", "istek_no": 1, "boyut": BOYUT, "dtype": "float32", "vektorler_b64": [_b64([0.1] * BOYUT)]},
     "istek kimliği"),
])
def test_zorunlu_bozuk_yanit(yanit, neden):
    sinif = type("B", (_BozukYanit,), {"yanit": yanit})
    s = HTTPServer(("127.0.0.1", 0), sinif)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        with pytest.raises(BilgeHatasi, match=neden):
            _zorunlu(f"http://127.0.0.1:{s.server_address[1]}").kodla(["a"])
    finally:
        s.shutdown()
        s.server_close()


# --- isteğe bağlı ve kapalı mod ----------------------------------------------
def test_istege_bagli_k_ya_duser_ve_bir_kez_uyarir():
    ist = BilgeIstemcisi(BilgeModu.ISTEGE_BAGLI, _bos_port())
    assert ist.kodla(["a"]) is None and ist.ifade_kodla("b") is None
    assert not ist.etkin and len(ist.uyarilar) == 1 and "K ile devam" in ist.uyarilar[0]


def test_istege_bagli_sunucu_hatasinda_da_duser(sunucu_ac):
    s = sunucu_ac(SahteKodlayici(hata=True))
    ist = BilgeIstemcisi(BilgeModu.ISTEGE_BAGLI, s.adres)
    assert ist.kodla(["a"]) is None and len(ist.uyarilar) == 1


def test_kapali_mod_baglanmaz():
    ist = BilgeIstemcisi(BilgeModu.KAPALI, "http://127.0.0.1:1")
    assert ist.kodla(["a"]) is None and ist.baslat() is None and ist.uyarilar == []


# --- gruplama (ölçüm ve gidiş-dönüş aynı sınıfı kullanır) -----------------------
def test_gruplama_tablo_tek_istek_ifade_tek_basina(sunucu_ac):
    kod = SahteKodlayici()
    s = sunucu_ac(kod)
    model = GrupluBilgeModeli(_zorunlu(s.adres), {"t1": ["ürün cins", "bölge", "satış tutar"],
                                                   "t2": ["bölge", "il"]})
    model.etkin_tablo = "t1"
    model.vektor("bölge")
    model.vektor("satış  tutar")                     # boşluk farkı aynı metin
    model.vektor("ürün çeşit")                       # ifade
    model.vektor("ürün çeşit")                       # önbellekten
    model.etkin_tablo = "t2"
    model.vektor("bölge")                            # t2'nin sütunları ayrı istekte
    assert kod.gelen == [["ürün cins", "bölge", "satış tutar"], ["ürün çeşit"], ["bölge", "il"]]
    assert model.benzerlik("bölge", "il") == pytest.approx(float(model.vektor("bölge") @ model.vektor("il")))


# --- bellek penceresi (E4-boyunca) ve gecikme kaydı (2026-12-13) -----------
class SahteBellek:
    """Sırayla verilen çalışma kümesi değerlerini döndürür (sonuncuda kalır); None: okunamadı."""

    def __init__(self, *degerler):
        self.degerler, self.i = list(degerler), 0

    def __call__(self):
        d = self.degerler[min(self.i, len(self.degerler) - 1)]
        self.i += 1
        return None if d is None else {"calisma_kumesi": d, "tepe_calisma_kumesi": d, "ozel": d, "tepe_ozel": d}


def test_pencere_en_dusugu_tutar_ve_yenisi_siler():
    saat = iter([0.0, 1.0, 4.0, 4.5, 10.0, 11.0])
    p = BellekPenceresi(SahteBellek(5700, 5400, 5800, 5650, 5600, 5900), saat=lambda: next(saat))
    for _ in range(3):
        p.ornekle()
    o = p.ozet()
    assert (o["no"], o["ornek_sayisi"], o["en_dusuk_calisma_kumesi"], o["en_uzun_aralik_sn"]) == (0, 3, 5400, 3.0)
    y = p.yeni()                                   # yeni pencere: 5400 unutulur, açılışta bir örnek (5650)
    assert (y["no"], y["ornek_sayisi"], y["en_dusuk_calisma_kumesi"], y["en_uzun_aralik_sn"]) == (1, 1, 5650, 0.0)
    p.ornekle()
    p.ornekle()
    o = p.ozet()
    assert (o["ornek_sayisi"], o["en_dusuk_calisma_kumesi"], o["en_uzun_aralik_sn"]) == (3, 5600, 5.5)


def test_pencere_okunamayan_ornek_sayilir():
    p = BellekPenceresi(SahteBellek(5700, None, 5800))
    for _ in range(3):
        p.ornekle()
    o = p.ozet()
    assert (o["ornek_sayisi"], o["okunamayan"], o["en_dusuk_calisma_kumesi"]) == (2, 1, 5700)


def test_ornekleyici_arka_planda_ornekler():
    p = BellekPenceresi(SahteBellek(5600))
    dur = ornekleyici_baslat(p, aralik_sn=0.02)
    son = time.time() + 5
    while p.ozet()["ornek_sayisi"] < 3 and time.time() < son:
        time.sleep(0.01)
    dur.set()
    assert p.ozet()["ornek_sayisi"] >= 3


def test_saglikta_pencere_ve_istek_sirasinda_ornek(sunucu_ac):
    """/kodla'nın sonunda örnek alınır: kodlama sırasındaki düşüş (5300) sonradan düzelse de en düşük olarak kalır;
    bellek_mb ise o anki değeri (5800) gösterir. Arka plan örnekleyicisi bu testte fiilen kapalı (3600 sn)."""
    ck = {"deger": 5800}

    class DusurenKodlayici(SahteKodlayici):
        def kodla(self, metinler):
            ck["deger"] = 5300
            return super().kodla(metinler)

    s = sunucu_ac(DusurenKodlayici(), bellek_okuyucu=lambda: {"calisma_kumesi": ck["deger"]}, bellek_araligi_sn=3600)
    ist = _zorunlu(s.adres)
    ist.ifade_kodla("a")
    ck["deger"] = 5800
    y = ist.saglik()
    p = y["bellek_penceresi"]
    assert p["no"] == 0 and p["en_dusuk_calisma_kumesi"] == 5300 and p["okunamayan"] == 0
    assert y["bellek_mb"]["calisma_kumesi"] == 5800


def test_pencere_acmak_istek_sayacini_artirmaz(sunucu_ac):
    s = sunucu_ac(bellek_okuyucu=SahteBellek(5300, 5700), bellek_araligi_sn=3600)
    ist = _zorunlu(s.adres)
    ist.baslat()
    p = ist.bellek_penceresi_baslat()
    assert p["no"] == 1 and p["en_dusuk_calisma_kumesi"] == 5700 and ist.pencere_no == 1
    ist.ifade_kodla("a")                          # istek numarası denetimi (zorunlu) hâlâ tutuyor
    son = ist.bitis_denetimi()
    assert son["istek_sayisi"] == 1 and s.durum.istek_sayisi == 1
    assert son["bellek_penceresi"]["no"] == 1 and son["bellek_penceresi"]["en_dusuk_calisma_kumesi"] == 5700


def test_baskasinin_actigi_pencere_bitiste_yakalanir(sunucu_ac):
    s = sunucu_ac(bellek_okuyucu=SahteBellek(5700), bellek_araligi_sn=3600)
    ist = _zorunlu(s.adres)
    ist.bellek_penceresi_baslat()
    ist.ifade_kodla("a")
    _zorunlu(s.adres).bellek_penceresi_baslat()   # araya giren: düşük değer silinmiş olabilir
    with pytest.raises(BilgeHatasi, match="bellek penceresi değişmiş"):
        ist.bitis_denetimi()


def test_pencere_acilmadiysa_bitis_denetimi_pencereyi_yine_bildirir(sunucu_ac):
    s = sunucu_ac(bellek_okuyucu=SahteBellek(5700), bellek_araligi_sn=3600)
    ist = _zorunlu(s.adres)
    ist.ifade_kodla("a")
    assert ist.bitis_denetimi()["bellek_penceresi"]["no"] == 0


def test_gecikme_kaydi_metin_icermez(sunucu_ac):
    s = sunucu_ac()
    ist = _zorunlu(s.adres)
    ist.ifade_kodla("gizli ifade")
    ist.kodla(["x", "y", "z"])
    assert [g["metin"] for g in ist.gecikmeler] == [1, 3]
    assert all(g["istemci_ms"] >= 0 and isinstance(g["sunucu_ms"], float) for g in ist.gecikmeler)
    assert "gizli" not in json.dumps(ist.gecikmeler)


def test_bilinmeyen_post_yolu_404_ve_sayac_artmaz(sunucu_ac):
    s = sunucu_ac()
    ist = _zorunlu(s.adres)
    with pytest.raises(Exception):
        ist._istek("/baska", {})
    assert s.durum.istek_sayisi == 0
