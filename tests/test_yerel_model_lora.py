"""YerelModel ve dondurma-3 sunucusu (iki adaptör, --lora-init-without-apply): sunucu ölçeği 1.0 bildiriyor ve
"lora"sız isteğe adaptörleri uyguluyor (2026-12-11 denemesi). Bu sunucuda istekler bütün adaptörleri açıkça 0
ölçekle gönderir: model T, istem uzun (canlı provadaki T isteğiyle aynı). Başka sunucularda eski davranış."""
from nlu.yerel_model import YerelModel, istem_sec, kisa_girdi, zengin_girdi

IKILI = [{"id": 0, "path": "C:\\m\\egitim\\tam\\adaptor_500_en_iyi.gguf", "scale": 1.0},
         {"id": 1, "path": "C:\\m\\egitim\\tam\\adaptor_Y_son.gguf", "scale": 1.0}]


def _model(liste):
    m = YerelModel(adres="http://127.0.0.1:1")
    m._adaptorler = lambda: liste           # sunucu yerine
    return m


def test_ikili_sunucuda_istek_T():
    m = _model(IKILI)
    assert m.ikili_sunucu() and not m.lora_yuklu()
    assert m.lora_alani() == [{"id": 0, "scale": 0.0}, {"id": 1, "scale": 0.0}]
    assert istem_sec(m) is zengin_girdi


def test_tek_adaptorlu_eski_sunucu_degismez():
    m = _model([{"id": 0, "path": "/x/adaptor_500_en_iyi.gguf", "scale": 1.0}])
    assert not m.ikili_sunucu() and m.lora_alani() is None
    assert m.lora_yuklu() and istem_sec(m) is kisa_girdi


def test_adaptorsuz_sunucu_degismez():
    m = _model([])
    assert m.lora_alani() is None and not m.lora_yuklu() and istem_sec(m) is zengin_girdi


def test_sira_farkliysa_ikili_sayilmaz():
    m = _model(list(reversed(IKILI)))
    assert not m.ikili_sunucu()


def test_sunucuya_ulasilamazsa_alan_yok():
    m = _model(None)
    assert m.lora_alani() is None and not m.lora_yuklu()


def test_plan_istegine_lora_alani_eklenir(monkeypatch):
    import json

    import nlu.yerel_model as ym
    gonderilen = {}

    class Cevap:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]}).encode()

    def urlopen(istek, timeout=None):
        if hasattr(istek, "data"):
            gonderilen.update(json.loads(istek.data.decode("utf-8")))
            return Cevap()
        raise OSError("yalnız istek")

    monkeypatch.setattr(ym.urllib.request, "urlopen", urlopen)
    m = _model(IKILI)
    m.plan_uret([{"role": "user", "content": "x"}], {})
    assert gonderilen["lora"] == [{"id": 0, "scale": 0.0}, {"id": 1, "scale": 0.0}]
    assert gonderilen["cache_prompt"] is False
    gonderilen.clear()
    m.json_uret([{"role": "user", "content": "x"}], {}, 10)
    assert gonderilen["lora"] == [{"id": 0, "scale": 0.0}, {"id": 1, "scale": 0.0}]
