"""Kayıtlı model istem türünü taşır: LoRA'lı kayıtta ölçüm kısa istemi (eğitimdeki) kullanmalı."""
from eval.sanal_kullanici import KayitliModel
from nlu.yerel_model import istem_sec, kisa_girdi, zengin_girdi


class _Ic:
    def __init__(self, lora):
        self._l = lora

    def lora_yuklu(self):
        return self._l


def test_kayittan_istem_turu():
    assert istem_sec(KayitliModel(None, {}, lora=True)) is kisa_girdi
    assert istem_sec(KayitliModel(None, {}, lora=False)) is zengin_girdi
    assert istem_sec(KayitliModel(None, {})) is zengin_girdi


def test_ic_modelden_istem_turu():
    assert istem_sec(KayitliModel(_Ic(True), {})) is kisa_girdi
    assert istem_sec(KayitliModel(_Ic(False), {})) is zengin_girdi
    assert istem_sec(KayitliModel(_Ic(True), {}, lora=False)) is zengin_girdi


def test_liste_filtresinde_tek_ya_da_bos_deger_cokertmez():
    """LoRA modeli 'not in' + null yazdı; kademelideki plan karşılaştırması çökmemeli (2026-12-09)."""
    from eval.metrics import tam_plan_ayni
    from nlu.schema import AnalizPlani
    a = AnalizPlani.from_dict({"islem": "sayim", "filtreler": [{"sutun": "x", "op": "not in", "deger": None}]})
    b = AnalizPlani.from_dict({"islem": "sayim", "filtreler": [{"sutun": "x", "op": "in", "deger": "a"}]})
    c = AnalizPlani.from_dict({"islem": "sayim", "filtreler": [{"sutun": "x", "op": "in", "deger": ["a"]}]})
    assert not tam_plan_ayni(a, b)
    tam_plan_ayni(b, c)                      # çökmemeli (eşdeğerlik ayrı konu)


def test_kayittaki_gecersiz_plan_bozuk_cevap_sayilir():
    """Kayıttaki plan sonradan sıkılaşan şemaya uymazsa çökmez: canlıdaki gibi 'plan kurulamadı'."""
    from eval.sanal_kullanici import istem_ozeti
    m = [{"role": "user", "content": "x"}]
    plan = {"islem": "sayim", "filtreler": [{"sutun": "T", "op": "ay_in", "deger": [2021, 2022]}]}
    kayit = {istem_ozeti(m): {"plan": plan, "ham": "{}", "sure_ms": 1.0, "hata": "", "istem_jeton": 5, "uyari": ""}}
    c = KayitliModel(None, kayit).plan_uret(m, {})
    assert c.plan is None and c.hata.startswith("plan kurulamadı")
