"""Kısa istem yalnız LoRA adaptörü yüklüyken; adaptör yoksa uzun (zengin) istem (karar 2026-12-08)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.kademeli import KademeliPlanlayici
from nlu.planner import Ayarlar, Planlayici
from nlu.yerel_model import KISA_SISTEM, ModelCevabi, YerelModel, istem_sec, kisa_girdi, zengin_girdi

KOK = Path(__file__).resolve().parent.parent


def _sunucu(adaptorler):
    class Yanit(BaseHTTPRequestHandler):
        def do_GET(self):
            govde = json.dumps(adaptorler).encode()
            self.send_response(200 if self.path == "/lora-adapters" else 404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(govde)

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), Yanit)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


@pytest.mark.parametrize("adaptorler, beklenen", [
    ([], False),
    ([{"id": 0, "path": "adaptor.gguf", "scale": 1.0}], True),
    ([{"id": 0, "path": "adaptor.gguf", "scale": 0.0}], False),      # yüklü ama kapalı
])
def test_lora_yuklu_sunucudan(adaptorler, beklenen):
    s = _sunucu(adaptorler)
    try:
        m = YerelModel(f"http://127.0.0.1:{s.server_address[1]}", zaman_asimi=2)
        assert m.lora_yuklu() is beklenen
        assert istem_sec(m) is (kisa_girdi if beklenen else zengin_girdi)
    finally:
        s.shutdown()


def test_sunucu_yoksa_uzun_istem():
    m = YerelModel("http://127.0.0.1:9", zaman_asimi=1)
    assert not m.lora_yuklu() and istem_sec(m) is zengin_girdi


def test_lora_bildirmeyen_model_uzun_istem():
    assert istem_sec(object()) is zengin_girdi         # kayıttan okuyan ölçüm modelleri


class _Kaydeden:
    def __init__(self, lora):
        self.lora, self.mesajlar = lora, None

    def lora_yuklu(self):
        return self.lora

    def plan_uret(self, mesajlar, sema):
        self.mesajlar = mesajlar
        return ModelCevabi(None, "", 1.0, "sahte")


@pytest.mark.parametrize("lora", [True, False])
def test_kademeli_istemi_adaptore_gore_secer(lora):
    pl = Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / "sentetik_ik.xlsx").df).df),
                    Ayarlar(anlam=False))
    m = _Kaydeden(lora)
    KademeliPlanlayici(pl, m).planla("Kadın ve erkek çalışanların ortalama maaşı")   # açıklanamayan var: modele
    assert m.mesajlar is not None
    sistem = m.mesajlar[0]["content"]
    assert (sistem == KISA_SISTEM) is lora
    assert ("Kurallar (bu tablonun" in sistem) is not lora
