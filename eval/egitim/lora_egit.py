"""Gemma-4-E4B'ye QLoRA ince ayarı (karar 2026-12-08: bu bilgisayarda, RTX 4050 6 GB).

Proje ortamında DEĞİL, eğitim ortamında çalışır (torch + transformers + peft + bitsandbytes):

    <egitim>/venv/Scripts/python.exe eval/egitim/lora_egit.py --model <egitim>/gemma-4-E4B-it \
        --veri <egitim>/deneme/deneme.jsonl --cikti <egitim>/deneme/adaptor --adim 20

Bellek yerleşimi: dil katmanları 4 bit (NF4) ekran kartında; katman başı gömme tablosu (embed_tokens_per_layer,
bf16 5,6 GB, yalnız satır okunur) ile ses/görüntü kısımları işlemci RAM'inde. Yalnız LoRA katmanları eğitilir.
Kayıp yalnız cevap (plan JSON) jetonlarında hesaplanır. Rapor: <cikti>/rapor.json (süre, tepe bellek, kayıplar).
"""
from __future__ import annotations

import argparse
import json
import math
import random
import time
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForImageTextToText, AutoTokenizer, BitsAndBytesConfig

HEDEF = r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)"
CPU_PARCALARI = ("model.language_model.embed_tokens_per_layer", "model.vision_tower", "model.audio_tower",
                 "model.embed_vision", "model.embed_audio")


def cihaz_haritasi(model_klasoru: Path) -> dict[str, str | int]:
    """Üst düzey modüller: CPU_PARCALARI işlemcide, kalanı ekran kartında."""
    from accelerate import init_empty_weights
    from transformers import AutoConfig
    cfg = AutoConfig.from_pretrained(model_klasoru)
    with init_empty_weights():
        bos = AutoModelForImageTextToText.from_config(cfg)
    harita: dict[str, str | int] = {}
    for ad, _ in bos.named_children():
        for alt, _ in getattr(bos, ad).named_children():
            tam = f"{ad}.{alt}"
            if tam == "model.language_model":
                for a2, _ in getattr(getattr(bos, ad), alt).named_children():
                    t2 = f"{tam}.{a2}"
                    harita[t2] = "cpu" if t2 in CPU_PARCALARI else 0
            else:
                harita[tam] = "cpu" if tam in CPU_PARCALARI else 0
        if not list(getattr(bos, ad).named_children()):
            harita[ad] = 0
    return harita


def ornekleri_hazirla(tok, yol: Path, en_uzun: int) -> list[dict]:
    ornekler = []
    for satir in yol.read_text(encoding="utf-8").splitlines():
        m = json.loads(satir)["messages"]
        istem = tok.apply_chat_template(m[:-1], tokenize=False, add_generation_prompt=True)
        tam = istem + m[-1]["content"] + "<turn|>"   # Gemma 4 sohbet şablonunda tur sonu
        ids_istem = tok(istem, add_special_tokens=False)["input_ids"]
        ids = tok(tam, add_special_tokens=False)["input_ids"]
        if len(ids) > en_uzun:
            continue
        etiket = [-100] * len(ids_istem) + ids[len(ids_istem):]
        ornekler.append({"input_ids": ids, "labels": etiket})
    return ornekler


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--veri", type=Path, required=True)
    p.add_argument("--cikti", type=Path, required=True)
    p.add_argument("--adim", type=int, default=20, help="iyileştirme adımı (her adım --birikim örnek)")
    p.add_argument("--birikim", type=int, default=4)
    p.add_argument("--oran", type=float, default=2e-4)
    p.add_argument("--r", type=int, default=16)
    p.add_argument("--en-uzun", type=int, default=2048)
    p.add_argument("--tohum", type=int, default=0)
    p.add_argument("--yer", choices=["yerel", "colab"], default="yerel",
                   help="yerel: 6 GB, PLE ve ses/görüntü işlemcide; colab: hepsi ekran kartında (T4 15 GB)")
    p.add_argument("--hesap", choices=["bf16", "fp16"], default="bf16",
                   help="4 bit katmanların hesap türü; T4 bf16'yı yavaş taklit eder, sorun olursa fp16")
    a = p.parse_args()
    a.cikti.mkdir(parents=True, exist_ok=True)
    random.seed(a.tohum)
    torch.manual_seed(a.tohum)

    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(a.model)
    tur = torch.bfloat16 if a.hesap == "bf16" else torch.float16
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=tur,
                           bnb_4bit_use_double_quant=True, llm_int8_enable_fp32_cpu_offload=a.yer == "yerel",
                           llm_int8_skip_modules=["vision_tower", "audio_tower", "embed_vision", "embed_audio",
                                                  "embed_tokens_per_layer", "lm_head"])
    model = AutoModelForImageTextToText.from_pretrained(
        a.model, quantization_config=q, dtype=tur,
        device_map=cihaz_haritasi(a.model) if a.yer == "yerel" else {"": 0},
        low_cpu_mem_usage=True)
    yukleme = time.time() - t0
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=a.r, lora_alpha=2 * a.r, lora_dropout=0.05, target_modules=HEDEF,
                                             task_type="CAUSAL_LM"))
    egitilen = sum(x.numel() for x in model.parameters() if x.requires_grad)

    ornekler = ornekleri_hazirla(tok, a.veri, a.en_uzun)
    uzunluklar = [len(o["input_ids"]) for o in ornekler]
    opt = torch.optim.AdamW([x for x in model.parameters() if x.requires_grad], lr=a.oran)
    torch.cuda.reset_peak_memory_stats()
    model.train()
    kayiplar, sira, t1 = [], [], time.time()
    for adim in range(a.adim):
        top = 0.0
        for _ in range(a.birikim):
            if not sira:
                sira = list(range(len(ornekler)))
                random.shuffle(sira)
            o = ornekler[sira.pop()]
            ids = torch.tensor([o["input_ids"]], device="cuda")
            etiket = torch.tensor([o["labels"]], device="cuda")
            kayip = model(input_ids=ids, labels=etiket).loss / a.birikim
            kayip.backward()
            top += kayip.item()
        opt.step()
        opt.zero_grad(set_to_none=True)
        kayiplar.append(round(top, 4))
        if not math.isfinite(top):            # fp16 taşması: adaptör kaydedilmez (defterdeki NaN notuna bak)
            (a.cikti / "rapor.json").write_text(json.dumps({"hata": f"kayıp {top} (adım {adim + 1})",
                                                            "hesap": a.hesap, "kayiplar": kayiplar},
                                                           ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"DURDU: kayıp {top} (adım {adim + 1}); adaptör kaydedilmedi", flush=True)
            return 1
        print(f"adım {adim + 1}/{a.adim} kayıp {top:.4f} tepe bellek "
              f"{torch.cuda.max_memory_allocated() / 2**30:.2f} GB", flush=True)
    egitim = time.time() - t1
    model.save_pretrained(a.cikti)
    rapor = {"ornek": len(ornekler), "jeton_ort": round(sum(uzunluklar) / max(1, len(uzunluklar))),
             "jeton_en_cok": max(uzunluklar, default=0), "adim": a.adim, "birikim": a.birikim, "r": a.r,
             "yer": a.yer, "hesap": a.hesap, "gpu": torch.cuda.get_device_name(0),
             "egitilen_parametre": egitilen, "yukleme_sn": round(yukleme), "egitim_sn": round(egitim),
             "adim_basi_sn": round(egitim / max(1, a.adim), 1),
             "tepe_bellek_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2),
             "tepe_ayrilan_gb": round(torch.cuda.max_memory_reserved() / 2**30, 2), "kayiplar": kayiplar,
             "ilk_kayip": kayiplar[0] if kayiplar else math.nan, "son_kayip": kayiplar[-1] if kayiplar else math.nan}
    (a.cikti / "rapor.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in rapor.items() if k != "kayiplar"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
