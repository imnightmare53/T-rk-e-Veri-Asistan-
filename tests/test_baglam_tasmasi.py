"""Bağlam taşması (dondurma-5b, 2026-12-14): bir adayın plan isteği YALNIZ HTTP 400 + exceed_context_size_error ile
dönerse o aday cevap veremedi (bozuk) sayılır, komut sürer; ürün (nlu.secim) ve ölçüm (eval.egitim.canli_prova) aynı.
Başka her hata eskisi gibi: üründe SunucuKapali, ölçümde SunucuHatasi (GEÇERSİZ). Sahte llama-server gerçek HTTP ile;
yalnız geliştirme komutları."""
from __future__ import annotations

import io
import json
import socket
import threading
import urllib.error
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from eval.egitim import canli_prova
from eval.taze_tur import hata_turu
from nlu.secim import ModelIstemcisi, Secici, SunucuKapali, karar_ver
from nlu.yerel_model import BAGLAM_TASMASI, TASMA_HATA_TURU, baglam_tasmasi_mi

KOK = Path(__file__).resolve().parents[1]
GEL = KOK / "eval" / "commands" / "gelistirme_tur1.jsonl"
BUGUN = date(2026, 12, 6)
MODEL = {(0.0, 0.0): "T", (1.0, 0.0): "L250", (0.0, 1.0): "Y"}

TASMA = (400, {"error": {"code": 400, "message": "request (4463 tokens) exceeds the available context size (4096 "
                                                 "tokens), try increasing it", "type": TASMA_HATA_TURU,
                         "n_prompt_tokens": 4463, "n_ctx": 4096}})
BASKA_400 = (400, {"error": {"code": 400, "message": "geçersiz istek", "type": "invalid_request_error"}})
HATA_500 = (500, {"error": {"code": 500, "message": "çöktü", "type": "server_error"}})
DUZ_400 = (400, "bağlam aşıldı ama JSON değil")                       # gövde okunamıyor: taşma sayılmaz
TUR_YOK_400 = (400, {"error": {"code": 400, "message": "exceeds the available context size"}})   # tür yok
RET = (200, {"choices": [{"message": {"content": json.dumps({"ret": "sahte"})}, "finish_reason": "stop"}]})


@pytest.fixture
def sunucu():
    """Sahte llama-server: istekteki adaptör ölçeğinden modeli bulur, davranis[model] cevabını verir."""
    davranis: dict[str, tuple[int, object]] = {}
    sorulan: list[str] = []

    class Isleyici(BaseHTTPRequestHandler):
        def do_POST(self):
            g = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            m = MODEL[tuple(float(a["scale"]) for a in g["lora"])]
            sorulan.append(m)
            kod, govde = davranis.get(m, RET)
            ham = (govde if isinstance(govde, str) else json.dumps(govde)).encode("utf-8")
            self.send_response(kod)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(ham)))
            self.end_headers()
            self.wfile.write(ham)

        def log_message(self, *a):
            pass

    s = ThreadingHTTPServer(("127.0.0.1", 0), Isleyici)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    adres = f"http://127.0.0.1:{s.server_address[1]}"
    yield adres, davranis, sorulan
    s.shutdown()
    s.server_close()


def _orn(n: int = 3):
    from eval.run_experiments import ornekleri_oku
    return ornekleri_oku(GEL)[:n]


def _planlayici(o):
    from eval.taze_tur import Olcum
    return Olcum([o], None, BUGUN).calistirici().planlayici(o.veri)


def _kapali_adres() -> str:
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{k.getsockname()[1]}"


# --- tanıma: yalnız HTTP 400 + exceed_context_size_error ------------------------------------------
def _http(kod: int, govde) -> urllib.error.HTTPError:
    ham = (govde if isinstance(govde, str) else json.dumps(govde)).encode("utf-8")
    return urllib.error.HTTPError("http://x", kod, "hata", {}, io.BytesIO(ham))


@pytest.mark.parametrize("hata, beklenen", [
    (_http(*TASMA), True),
    (_http(*BASKA_400), False),
    (_http(500, TASMA[1]), False),                 # tür aynı ama kod 400 değil
    (_http(*DUZ_400), False),
    (_http(*TUR_YOK_400), False),                  # ileti benzer, tür yok: taşma sayılmaz
    (urllib.error.HTTPError("http://x", 400, "hata", {}, None), False),     # gövdesiz
    (urllib.error.URLError("bağlantı reddedildi"), False),
    (TimeoutError("zaman aşımı"), False),
    (ConnectionResetError(), False),
])
def test_baglam_tasmasi_mi(hata, beklenen):
    assert baglam_tasmasi_mi(hata) is beklenen


# --- ürün: ModelIstemcisi.sor -> Secici.adaylar -------------------------------------------------
def test_urun_istemcisi_tasmada_sinyal_doner(sunucu):
    adres, davranis, _ = sunucu
    davranis["T"] = TASMA
    assert ModelIstemcisi(adres).sor([{"role": "user", "content": "x"}], {}, "T") == ("", BAGLAM_TASMASI)


@pytest.mark.parametrize("cevap", [BASKA_400, HATA_500, DUZ_400, TUR_YOK_400])
def test_urun_istemcisi_baska_hatada_sunucu_kapali(sunucu, cevap):
    adres, davranis, _ = sunucu
    davranis["Y"] = cevap
    with pytest.raises(SunucuKapali):
        ModelIstemcisi(adres).sor([{"role": "user", "content": "x"}], {}, "Y")


def test_urun_istemcisi_sunucu_yoksa_sunucu_kapali():
    with pytest.raises(SunucuKapali):
        ModelIstemcisi(_kapali_adres(), zaman_asimi=5).sor([{"role": "user", "content": "x"}], {}, "L250")


@pytest.mark.parametrize("tasan", ["L250", "Y", "T"])
def test_urun_secici_tasan_aday_bozuk_digerleri_kullanilir(sunucu, tasan):
    adres, davranis, sorulan = sunucu
    davranis[tasan] = TASMA
    o = _orn(1)[0]
    s = Secici(_planlayici(o), ModelIstemcisi(adres), tablo_adi=o.veri)
    ad = s.adaylar(o.komut)
    ad_t = "T kurallı" if tasan == "T" else tasan
    assert ad[ad_t].bozuk and ad[ad_t].plan is None and ad[ad_t].neden == ""
    assert all(not a.bozuk for m, a in ad.items() if m != ad_t)
    assert sorulan == ["L250", "Y", "T"]               # taşma komutu durdurmadı, T de soruldu
    k = s.anla(o.komut)                                 # SunucuKapali yok: karar diğer adaylarla verilir
    assert k.adaylar[ad_t].bozuk
    assert k.tur == karar_ver({m: a.plan for m, a in ad.items() if not a.bozuk}, s.yurutucu).tur


def test_urun_secici_baska_hata_eskisi_gibi(sunucu):
    adres, davranis, _ = sunucu
    davranis["Y"] = BASKA_400
    o = _orn(1)[0]
    with pytest.raises(SunucuKapali):
        Secici(_planlayici(o), ModelIstemcisi(adres), tablo_adi=o.veri).anla(o.komut)


def test_urun_kayittan_yeniden_ayni(sunucu):
    """hamlar (kayıttan yeniden) yolunda da (ham, BAGLAM_TASMASI) aynı bozuk adayı verir."""
    o = _orn(1)[0]
    pl = _planlayici(o)
    ham = {"L250": ('{"ret": "sahte"}', "stop"), "Y": ("", BAGLAM_TASMASI), "T": ('{"ret": "sahte"}', "stop")}
    ad = Secici(pl, hamlar=lambda komut, m: ham[m]).adaylar(o.komut)
    assert ad["Y"].bozuk and not ad["L250"].bozuk and not ad["T kurallı"].bozuk


# --- ölçüm: canli_prova.sor -> canli_adaylar ----------------------------------------------------
def test_olcum_sor_tasma_ve_baska_hata(sunucu, monkeypatch):
    adres, davranis, _ = sunucu
    monkeypatch.setattr(canli_prova, "SUNUCU", adres)
    davranis.update(T=TASMA, Y=BASKA_400, L250=HATA_500)
    cv, ham, _, bitis = canli_prova.sor([{"role": "user", "content": "x"}], {}, "T")
    assert (cv.plan, ham, bitis, hata_turu(cv.hata)) == (None, "", BAGLAM_TASMASI, "tasma")
    assert hata_turu(canli_prova.cevabi_coz(ham, bitis).hata) == "tasma"           # kayıttan yeniden aynı
    for m in ("Y", "L250"):
        cv, _, _, bitis = canli_prova.sor([{"role": "user", "content": "x"}], {}, m)
        assert hata_turu(cv.hata) == "sunucu" and bitis == ""


def _canli(orn, **k):
    sonuc, hamlar = [], []
    canli_prova.canli_adaylar(orn, BUGUN, None, sunucu_hatasinda_dur=True, ilerleme=False,
                              her_komut=lambda i, s, h, b: (sonuc.append(s), hamlar.append(b)), **k)
    return sonuc, hamlar


def test_olcum_tasmada_surer_aday_bozuk(sunucu, monkeypatch):
    adres, davranis, _ = sunucu
    monkeypatch.setattr(canli_prova, "SUNUCU", adres)
    davranis["T"] = TASMA
    orn = _orn(3)
    sonuc, bitisler = _canli(orn)
    assert len(sonuc) == 3
    for (ad, _), b in zip(sonuc, bitisler):
        assert ad["T kurallı"].bozuk and b["T"] == BAGLAM_TASMASI
        assert not ad["L250"].bozuk and not ad["Y"].bozuk


@pytest.mark.parametrize("cevap", [BASKA_400, HATA_500, TUR_YOK_400])
def test_olcum_baska_hatada_durur(sunucu, monkeypatch, cevap):
    adres, davranis, _ = sunucu
    monkeypatch.setattr(canli_prova, "SUNUCU", adres)
    davranis["T"] = cevap
    with pytest.raises(canli_prova.SunucuHatasi):
        _canli(_orn(3))


def test_olcum_sunucu_yoksa_durur(monkeypatch):
    monkeypatch.setattr(canli_prova, "SUNUCU", _kapali_adres())
    with pytest.raises(canli_prova.SunucuHatasi):
        _canli(_orn(1))


# --- ürün ve ölçüm aynı adayları verir -----------------------------------------------------------
@pytest.mark.parametrize("tasan", ["L250", "Y", "T"])
def test_urun_ve_olcum_ayni_adaylar(sunucu, monkeypatch, tasan):
    adres, davranis, _ = sunucu
    monkeypatch.setattr(canli_prova, "SUNUCU", adres)
    davranis[tasan] = TASMA
    orn = _orn(3)
    olcum, _ = _canli(orn)
    for o, (ad_o, _) in zip(orn, olcum):
        ad_u = Secici(_planlayici(o), ModelIstemcisi(adres), tablo_adi=o.veri).adaylar(o.komut)
        assert set(ad_u) == set(ad_o)
        for m in ad_u:
            pu, po = ad_u[m].plan, ad_o[m].plan
            assert (ad_u[m].bozuk, ad_u[m].neden) == (ad_o[m].bozuk, ad_o[m].neden), m
            assert (pu is None and po is None) or pu.to_dict() == po.to_dict(), m
