"""nlu.model_sunucu: sunucu bayraklarının tek kaynağı (dondurma-3). Bayraklar 2026-12-11 canlı provasındaki
komutla (commit d196fac, eval/egitim/prova.sh) birebir aynı kalmalı: slot sayısı ve istem önbelleği gibi ayarlar
cevabı değiştiriyor."""
from pathlib import Path

from nlu import model_sunucu as ms

# 2026-12-11 canlı provasının sunucu komutu, yollar dışında (sıra dahil)
PROVA = ["-m", "<model>", "--lora", "<L250>", "--lora", "<Y>", "--lora-init-without-apply",
         "-ngl", "99", "-c", "4096", "--host", "127.0.0.1", "--port", "8080",
         "--jinja", "--reasoning", "off", "--reasoning-budget", "0"]


def _yollari_gizle(k: list[str]) -> list[str]:
    adlar = {"gemma-4-E4B-it-Q4_K_M.gguf": "<model>", "adaptor_500_en_iyi.gguf": "<L250>",
             "adaptor_Y_son.gguf": "<Y>"}
    return [adlar.get(Path(x).name, x) if ("/" in x or "\\" in x) else x for x in k]


def test_gemma_komutu_provadakiyle_ayni():
    k = ms.komut("gemma", 4096)
    assert Path(k[0]).name in ("llama-server.exe", "llama-server")
    assert _yollari_gizle(k[1:]) == PROVA


def test_adaptor_sirasi_istekteki_idlerle_ayni():
    from eval.egitim.gecikme_olcum import OLCEK
    assert ms.ADAPTORLER["gemma"] == ("adaptor_500_en_iyi.gguf", "adaptor_Y_son.gguf")
    assert OLCEK == {"T": (0.0, 0.0), "L250": (1.0, 0.0), "Y": (0.0, 1.0)}


def test_slot_ve_onbellek_bayragi_yok():
    """4 slot llama-server varsayılanı; önbellek istek gövdesinde kapatılır (sunucu bayrağı değil)."""
    k = ms.komut("gemma", 4096)
    assert not {"-np", "--parallel", "--cache-reuse", "--no-cache-prompt"} & set(k)


def test_istek_govdesinde_onbellek_kapali():
    from nlu.yerel_model import plan_istek_govdesi
    assert plan_istek_govdesi([{"role": "user", "content": "x"}], {})["cache_prompt"] is False


def test_qwen_adaptorsuz():
    assert "--lora" not in ms.komut("qwen", 4096)


def test_argumanlar_satir_satir(capsys):
    assert ms.main(["--argumanlar"]) == 0
    assert capsys.readouterr().out.splitlines() == ms.komut()
