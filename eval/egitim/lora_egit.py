"""Gemma-4-E4B'ye QLoRA ince ayarı (karar 2026-12-08: eğitim Colab'da, T4; yerel 6 GB yalnız deneme için).

Proje ortamında DEĞİL, eğitim ortamında çalışır (torch + transformers + peft + bitsandbytes):

    python lora_egit.py --model google/gemma-4-E4B-it --veri egitim.jsonl --cikti /content/drive/MyDrive/lora/tam \
        --adim 500 --yer colab --hesap fp16 --dogrulama dogrulama.jsonl --kod kod --veri-klasoru kod/eval/datasets

Kayıp yalnız cevap (plan JSON) jetonlarında hesaplanır: istem jetonlarının etiketi -100.
Uzunluk: --en-uzun'u aşan örnek varsa eğitim BAŞLAMAZ (hiçbir örnek kesilmez ya da sessizce atlanmaz; karar
2026-12-08). En uzun örnek ve sınır rapora yazılır.
Ara kayıt (--kayit-araligi, varsayılan 100 adım): <cikti>/ara/adim_N/ (adaptör + iyileştirici + sıra + rastgelelik
durumu). Oturum kesilirse aynı komut --devam ile son ara kayıttan sürer. Colab'da <cikti> Google Drive'dadır.
Doğrulama (--dogrulama): her ara kayıtta doğrulama satırlarının planları üretilir, tabloda çalıştırılır
(eval/egitim/dogrulama.py); en yüksek puanlı ara kayıt <cikti>/en_iyi/'ye kopyalanır. Kümeler ayrı raporlanır.
Çıktılar: <cikti>/son/ (son adaptör), <cikti>/en_iyi/, <cikti>/rapor.json.

Kaggle (karar 2026-12-09, Colab GPU hakkı bitti): --yer kaggle (hepsi ekran kartında, T4 gibi), <cikti>
/kaggle/working altında. Kesilen bir versiyonun çıktısı yeni versiyona girdi olarak eklenir ve --onceki ile verilir:
--devam son ara kaydı <cikti>/ara/ ile --onceki altındaki ara/ klasörlerinin hepsinde arar. --en-cok-saat dolunca
eğitim ara kaydı yazıp temiz biter (Kaggle'ın oturum sınırından önce; çıktı versiyonda kalır).
Yeniden eğitim deneyi (DONDURMA.md, 2026-12-10):
  --yalniz-uzunluk: yalnız jetonlayıcı; sohbet şablonu uygulanmış eğitim örneklerinden --en-uzun'u aşanları sayar
    (sıfır değilse çıkış 1), model yüklenmez.
  --yalniz-dogrulama <adaptör klasörü>: eğitim yok; model eğitimdekiyle aynı biçimde kurulur, adaptör ağırlıkları
    yüklenir (--devam ile aynı yol), doğrulama aynı dogrula() ile (aynı istem, üretim ayarları, puanlama) yapılır.
    Çıktı: <cikti>/dogrulama/adaptor.jsonl ve <cikti>/rapor.json.
  --secim tum: ara kayıt seçimi bütün doğrulama örneklerinde "dogru" oranıyla (ret örneğinde ret nedeni de);
    eşitlikte erken adım. Varsayılan kume_ort (eski davranış).
İstem (--istem kisa|uzun): bütün eğitim ve doğrulama örneklerinin sistem iletisi bu istemle aynı olmalı, değilse
eğitim başlamaz; istem türü her adaptörün yanına istem.json olarak yazılır (ölçümde aynı istem kullanılsın).

Bellek yerleşimi (--yer yerel): dil katmanları 4 bit (NF4) ekran kartında; katman başı gömme tablosu
(embed_tokens_per_layer) ile ses/görüntü kısımları işlemci RAM'inde. Yalnız LoRA katmanları eğitilir.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import shutil
import sys
import time
from pathlib import Path

# Bellek parçalanmasını azaltır (pilot 2: doğrulamadan sonra eğitimde OOM uyarıları). torch'tan önce ayarlanmalı.
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import torch
from peft import LoraConfig, get_peft_model, get_peft_model_state_dict, set_peft_model_state_dict
from safetensors.torch import load_file
from transformers import AutoModelForImageTextToText, AutoTokenizer, BitsAndBytesConfig

HEDEF = r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)"
CPU_PARCALARI = ("model.language_model.embed_tokens_per_layer", "model.vision_tower", "model.audio_tower",
                 "model.embed_vision", "model.embed_audio")
TUR_SONU = "<turn|>"          # Gemma 4 sohbet şablonunda tur sonu (sunucunun EOS'u)
CEVAP_JETON = 400             # nlu/yerel_model.py ile aynı
# nlu/yerel_model.py KISA_SISTEM ile aynı (tests/test_kayitli_istem.py denetler); uzun istemin sistem iletisi başka
KISA_SISTEM = "Türkçe komutu verilen tablo için analiz planına (JSON) çevir. Yalnız JSON yaz."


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


def istem_metni(tok, mesajlar: list[dict]) -> str:
    return tok.apply_chat_template(mesajlar, tokenize=False, add_generation_prompt=True)


def ornekleri_hazirla(tok, yol: Path, en_uzun: int) -> tuple[list[dict], list[tuple[str, int]]]:
    """(örnekler, sınırı aşanlar [(kaynak, jeton)]). Aşan varsa çağıran durur."""
    ornekler, asan = [], []
    for satir in yol.read_text(encoding="utf-8").splitlines():
        d = json.loads(satir)
        m = d["messages"]
        istem = istem_metni(tok, m[:-1])
        ids_istem = tok(istem, add_special_tokens=False)["input_ids"]
        ids = tok(istem + m[-1]["content"] + TUR_SONU, add_special_tokens=False)["input_ids"]
        if ids[:len(ids_istem)] != ids_istem:
            raise SystemExit(f"{d.get('kaynak')}: istem ile cevabın sınırında jetonlar birleşiyor; maske kayar")
        if len(ids) > en_uzun:
            asan.append((d.get("kaynak", "?"), len(ids)))
        etiket = [-100] * len(ids_istem) + ids[len(ids_istem):]
        ornekler.append({"input_ids": ids, "labels": etiket})
    return ornekler, asan


# ---------------------------------------------------------------------------
# Doğrulama
# ---------------------------------------------------------------------------
@torch.no_grad()
def dogrula(model, tok, satirlar: list[dict], tablolar: dict, toplu: int) -> tuple[dict, list[dict], float]:
    from eval.egitim.dogrulama import degerlendir, ozetle
    t = time.time()
    model.eval()
    tok.padding_side = "left"
    sonuclar = []
    bitis = sorted({tok.convert_tokens_to_ids(TUR_SONU), tok.eos_token_id} - {None})
    for i in range(0, len(satirlar), toplu):
        parca = satirlar[i:i + toplu]
        g = tok([istem_metni(tok, s["messages"]) for s in parca], add_special_tokens=False, return_tensors="pt",
                padding=True).to("cuda")
        cikti = model.generate(**g, max_new_tokens=CEVAP_JETON, do_sample=False, use_cache=True,
                               eos_token_id=bitis, pad_token_id=tok.pad_token_id)
        for s, c in zip(parca, cikti[:, g["input_ids"].shape[1]:]):
            ham = tok.decode(c, skip_special_tokens=True)
            r = degerlendir(ham, s, tablolar[s["veri"]])
            r["ham"] = ham
            sonuclar.append(r)
        del g, cikti
        print(f"  doğrulama: {len(sonuclar)}/{len(satirlar)} örnek ({time.time() - t:.0f} sn)", flush=True)
    model.train()
    torch.cuda.empty_cache()        # üretimin önbelleği eğitime dönmeden bırakılsın
    return ozetle(sonuclar), sonuclar, time.time() - t


# ---------------------------------------------------------------------------
# Ara kayıt
# ---------------------------------------------------------------------------
def ara_kaydet(model, opt, klasor: Path, durum: dict) -> None:
    gecici = klasor.with_name(klasor.name + ".yaziliyor")
    if gecici.exists():
        shutil.rmtree(gecici)
    model.save_pretrained(gecici)
    torch.save({**durum, "opt": opt.state_dict(), "py_rng": random.getstate(),
                "torch_rng": torch.get_rng_state(), "cuda_rng": torch.cuda.get_rng_state_all()},
               gecici / "durum.pt")
    if klasor.exists():
        shutil.rmtree(klasor)
    gecici.rename(klasor)           # yarım kalmış yazım "son kayıt" sanılmasın
    eskiler = sorted((k for k in klasor.parent.glob("adim_*") if k.name.split("_")[-1].isdigit()),
                     key=lambda k: int(k.name.split("_")[-1]))
    for k in eskiler[:-2]:          # son iki ara kayıt kalır (Drive alanı; biri bozulursa öbürü)
        shutil.rmtree(k)
    if hasattr(os, "sync"):
        os.sync()                   # Colab'da Drive'a gönderimi hızlandırır (2026-12-09: oturum kapanınca kayıt gitti)


def son_ara_kayit(cikti: Path, onceki: list[Path] | None = None) -> Path | None:
    """<cikti>/ara/adim_N ve --onceki klasörlerinin altındaki her ara/adim_N arasında en büyük N."""
    adaylar = list((cikti / "ara").glob("adim_*"))
    for o in onceki or []:
        adaylar += [k.parent for k in o.rglob("durum.pt") if k.parent.parent.name == "ara"]
    tam = [k for k in adaylar if k.name.split("_")[-1].isdigit() and (k / "durum.pt").exists()
           and (k / "adapter_model.safetensors").exists()]        # yarım kayıt (2026-12-09 adim_250) sayılmaz
    return max(tam, key=lambda k: int(k.name.split("_")[-1]), default=None)


def istem_turu(yol: Path) -> set[str]:
    """Örneklerin sistem iletisine göre istem türleri: kisa (KISA_SISTEM), uzun (başka sistem iletisi), yok."""
    turler = set()
    for s in yol.read_text(encoding="utf-8").splitlines():
        if s.strip():
            m = json.loads(s)["messages"]
            sistem = m[0]["content"] if m and m[0]["role"] == "system" else None
            turler.add("yok" if sistem is None else "kisa" if sistem == KISA_SISTEM else "uzun")
    return turler


def istem_yaz(klasor: Path, bilgi: dict) -> None:
    klasor.mkdir(parents=True, exist_ok=True)
    (klasor / "istem.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=1), encoding="utf-8")


def parca_ozeti(ozet: dict) -> str:
    return " | ".join(f"{ad}: {p['dogru_sayi']}/{p['n']} = {p['dogru']:.3f}" for ad, p in ozet["parcalar"].items())


def yalniz_dogrula(a, model, tok, dogrulama, tablolar, istem_bilgisi, yukleme) -> int:
    """Var olan adaptörü, eğitimdeki doğrulamanın aynısıyla ölçer (yeniden eğitim ön kaydı: L250)."""
    if not dogrulama:
        print("DURDU: --yalniz-dogrulama için --dogrulama gerekli", flush=True)
        return 1
    k = a.yalniz_dogrulama
    cfg = json.loads((k / "adapter_config.json").read_text(encoding="utf-8"))
    if cfg.get("r") != a.r or cfg.get("lora_alpha") != 2 * a.r:
        print(f"DURDU: adaptör r={cfg.get('r')}, alpha={cfg.get('lora_alpha')}; beklenen r={a.r}", flush=True)
        return 1
    if (k / "istem.json").exists() and a.istem:
        i = json.loads((k / "istem.json").read_text(encoding="utf-8"))["istem"]
        if i != a.istem:
            print(f"DURDU: adaptör '{i}' istemle eğitilmiş, ölçüm '{a.istem}'", flush=True)
            return 1
    agirlik = load_file(str(k / "adapter_model.safetensors"))
    sonuc = set_peft_model_state_dict(model, agirlik)
    beklenmeyen = list(getattr(sonuc, "unexpected_keys", []) or [])
    if beklenmeyen:
        print(f"DURDU: adaptörde modele uymayan {len(beklenmeyen)} ağırlık (ilk: {beklenmeyen[:3]})", flush=True)
        return 1
    n_model = len(get_peft_model_state_dict(model))
    if len(agirlik) != n_model or cfg.get("target_modules") != HEDEF:
        print(f"DURDU: adaptörde {len(agirlik)} ağırlık, modelde {n_model}; hedef {cfg.get('target_modules')!r}",
              flush=True)
        return 1
    print(f"adaptör yüklendi: {k} ({len(agirlik)} ağırlık, modeldekiyle aynı)", flush=True)
    ozet, ayrinti, sure = dogrula(model, tok, dogrulama, tablolar, a.toplu)
    print(f"doğrulama (yalnız): {json.dumps(ozet, ensure_ascii=False)} ({sure:.0f} sn)", flush=True)
    print(f"PARÇALAR: {parca_ozeti(ozet)}", flush=True)
    (a.cikti / "dogrulama").mkdir(exist_ok=True)
    (a.cikti / "dogrulama" / "adaptor.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in ayrinti) + "\n", encoding="utf-8")
    rapor = {"kip": "yalniz_dogrulama", "adaptor": str(k), "istem": a.istem, "dogrulama": ozet,
             "dogrulama_sn": round(sure), "yukleme_sn": round(yukleme), "toplu": a.toplu,
             "gpu": torch.cuda.get_device_name(0)}
    (a.cikti / "rapor.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
    print("BİTTİ.", flush=True)
    return 0


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--veri", type=Path, required=True)
    p.add_argument("--cikti", type=Path, required=True)
    p.add_argument("--adim", type=int, default=20, help="iyileştirme adımı (her adım --birikim örnek)")
    p.add_argument("--birikim", type=int, default=4)
    p.add_argument("--oran", type=float, default=2e-4)
    p.add_argument("--r", type=int, default=16)
    p.add_argument("--en-uzun", type=int, default=1024, help="bunu aşan örnek varsa eğitim başlamaz")
    p.add_argument("--tohum", type=int, default=0)
    p.add_argument("--yer", choices=["yerel", "colab", "kaggle"], default="yerel",
                   help="yerel: 6 GB, PLE ve ses/görüntü işlemcide; colab/kaggle: hepsi ekran kartında (T4 15 GB)")
    p.add_argument("--hesap", choices=["bf16", "fp16"], default="bf16",
                   help="4 bit katmanların hesap türü; T4 bf16'yı yavaş taklit eder, sorun olursa fp16")
    p.add_argument("--kayit-araligi", type=int, default=100, help="kaç adımda bir ara kayıt (son ikisi kalır)")
    p.add_argument("--dogrulama-araligi", type=int, default=None,
                   help="kaç adımda bir doğrulama (varsayılan: --kayit-araligi); son adımda her zaman yapılır")
    p.add_argument("--sure-olcum", type=int, default=10, help="bu kadar adımdan sonra adım başı süre ve tahmin yazılır")
    p.add_argument("--devam", action="store_true", help="<cikti>/ara/ ve --onceki içindeki son ara kayıttan sür")
    p.add_argument("--onceki", type=Path, action="append", default=[],
                   help="önceki (kesilmiş) çalıştırmanın çıktı klasörü; birden çok verilebilir (Kaggle: /kaggle/input/...)")
    p.add_argument("--istem", choices=["kisa", "uzun"], default=None,
                   help="örneklerin istemi bu olmalı (değilse başlamaz); adaptörlerin yanına istem.json yazılır")
    p.add_argument("--en-cok-saat", type=float, default=None,
                   help="bu kadar saat dolunca ara kaydı yazıp temiz bitir (Kaggle oturum sınırı 12 saat)")
    p.add_argument("--dogrulama", type=Path, help="lora_veri.py --dogrulama satırları")
    p.add_argument("--kod", type=Path, help="proje kodunun klasörü (data/, nlu/, ortak/, eval/): doğrulama için")
    p.add_argument("--veri-klasoru", type=Path, help="doğrulama tablolarının klasörü")
    p.add_argument("--toplu", type=int, default=8, help="doğrulamada aynı anda üretilen örnek")
    p.add_argument("--secim", choices=["kume_ort", "tum"], default="kume_ort",
                   help="ara kayıt seçimi: kume_ort (kümelerin yürütme ortalaması) ya da tum (bütün örneklerde doğru)")
    p.add_argument("--yalniz-uzunluk", action="store_true", help="yalnız uzunluk denetimi (model yüklenmez)")
    p.add_argument("--yalniz-dogrulama", type=Path, default=None,
                   help="eğitim yok: bu adaptörü (adapter_model.safetensors) doğrulama satırlarında ölç")
    a = p.parse_args()
    a.dogrulama_araligi = a.dogrulama_araligi or a.kayit_araligi
    if a.dogrulama and not (a.kod and a.veri_klasoru):
        p.error("--dogrulama için --kod ve --veri-klasoru gerekli")
    a.cikti.mkdir(parents=True, exist_ok=True)
    istem_bilgisi = None
    if a.istem:
        for yol in [a.veri] + ([a.dogrulama] if a.dogrulama else []):
            turler = istem_turu(yol)
            if turler != {a.istem}:
                print(f"DURDU: {yol.name} istemi {sorted(turler)}, beklenen '{a.istem}'", flush=True)
                return 1
        istem_bilgisi = {"istem": a.istem, "sistem": KISA_SISTEM if a.istem == "kisa" else "(uzun istem)",
                         "not": "ölçümde aynı istem kullanılmalı (nlu/yerel_model.py istem_sec)"}
        istem_yaz(a.cikti, istem_bilgisi)
        print(f"istem: {a.istem} (bütün örneklerde aynı)", flush=True)
    random.seed(a.tohum)
    torch.manual_seed(a.tohum)

    t0 = time.time()
    tok = AutoTokenizer.from_pretrained(a.model)
    ornekler, asan = ornekleri_hazirla(tok, a.veri, a.en_uzun)
    uzunluklar = [len(o["input_ids"]) for o in ornekler]
    en_uzun_ornek = max(uzunluklar, default=0)
    print(f"{len(ornekler)} örnek; en uzun {en_uzun_ornek} jeton, ortalama "
          f"{sum(uzunluklar) / max(1, len(uzunluklar)):.0f}, sınır {a.en_uzun}", flush=True)
    print(f"UZUNLUK: sohbet şablonu uygulanmış hâliyle {a.en_uzun} jetonu aşan eğitim örneği: {len(asan)}", flush=True)
    if a.yalniz_uzunluk:
        if a.dogrulama:
            ist = [len(tok(istem_metni(tok, json.loads(s)["messages"]), add_special_tokens=False)["input_ids"])
                   for s in a.dogrulama.read_text(encoding="utf-8").splitlines() if s.strip()]
            print(f"doğrulama istemleri: {len(ist)}; en uzun {max(ist)} jeton (+ en çok {CEVAP_JETON} cevap jetonu)",
                  flush=True)
        print("DURDU: sınırı aşan örnek var" if asan else "UZUNLUK TAMAM", flush=True)
        return 1 if asan else 0
    if asan:
        (a.cikti / "rapor.json").write_text(json.dumps(
            {"hata": f"{len(asan)} örnek {a.en_uzun} jetonu aşıyor; eğitim başlamadı", "en_uzun_sinir": a.en_uzun,
             "jeton_en_cok": en_uzun_ornek, "asanlar": asan[:50]}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"DURDU: {len(asan)} örnek sınırı aşıyor (ilk 10: {asan[:10]}). Veriyi kısalt ya da --en-uzun'u "
              f"büyüt (bellek!).", flush=True)
        return 1

    dogrulama, tablolar = [], {}
    if a.dogrulama:
        sys.path.insert(0, str(a.kod.resolve()))
        from eval.egitim.dogrulama import tablo_yukle
        dogrulama = [json.loads(s) for s in a.dogrulama.read_text(encoding="utf-8").splitlines() if s.strip()]
        for v in sorted({s["veri"] for s in dogrulama}):
            tablolar[v] = tablo_yukle(a.veri_klasoru / v)
        print(f"doğrulama: {len(dogrulama)} satır, {len(tablolar)} tablo", flush=True)

    tur = torch.bfloat16 if a.hesap == "bf16" else torch.float16
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=tur,
                           bnb_4bit_use_double_quant=True, llm_int8_enable_fp32_cpu_offload=a.yer == "yerel",
                           llm_int8_skip_modules=["vision_tower", "audio_tower", "embed_vision", "embed_audio",
                                                  "embed_tokens_per_layer", "lm_head"])
    model = AutoModelForImageTextToText.from_pretrained(
        a.model, quantization_config=q, dtype=tur,
        device_map=cihaz_haritasi(Path(a.model)) if a.yer == "yerel" else {"": 0},
        low_cpu_mem_usage=True)
    yukleme = time.time() - t0
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=a.r, lora_alpha=2 * a.r, lora_dropout=0.05, target_modules=HEDEF,
                                             task_type="CAUSAL_LM"))
    egitilen = sum(x.numel() for x in model.parameters() if x.requires_grad)
    opt = torch.optim.AdamW([x for x in model.parameters() if x.requires_grad], lr=a.oran)

    if a.yalniz_dogrulama:
        return yalniz_dogrula(a, model, tok, dogrulama, tablolar, istem_bilgisi, yukleme)

    bas_adim, kayiplar, sira, gecmis, en_iyi = 0, [], [], [], None
    dogrulama_sn = 0.0              # bu çalıştırmadaki doğrulama süresi (eğitim süresinden ayrı)
    if a.devam:
        k = son_ara_kayit(a.cikti, a.onceki)
        if k is None:
            print("--devam: ara kayıt yok, baştan başlıyor", flush=True)
        else:
            set_peft_model_state_dict(model, load_file(str(k / "adapter_model.safetensors")))
            d = torch.load(k / "durum.pt", weights_only=False)
            opt.load_state_dict(d["opt"])
            random.setstate(d["py_rng"])
            torch.set_rng_state(d["torch_rng"])
            torch.cuda.set_rng_state_all(d["cuda_rng"])
            bas_adim, kayiplar, sira, gecmis, en_iyi = d["adim"], d["kayiplar"], d["sira"], d["gecmis"], d["en_iyi"]
            print(f"--devam: {k} kaydından, adım {bas_adim + 1}'den sürüyor", flush=True)
            kok = k.parent.parent                       # önceki çalıştırmanın çıktı klasörü
            if kok != a.cikti:
                for alt in ("en_iyi", "dogrulama"):     # önceki doğrulamalar ve en iyi adaptör taşınır
                    if (kok / alt).exists() and not (a.cikti / alt).exists():
                        shutil.copytree(kok / alt, a.cikti / alt)
                ara_kaydet(model, opt, a.cikti / "ara" / k.name, {kk: d[kk] for kk in
                           ("adim", "kayiplar", "sira", "gecmis", "en_iyi")})   # bu versiyonun çıktısında da dursun

    torch.cuda.reset_peak_memory_stats()
    model.train()
    t1 = time.time()
    for adim in range(bas_adim, a.adim):
        if a.en_cok_saat and time.time() - t0 > a.en_cok_saat * 3600:
            if adim > bas_adim and adim % a.kayit_araligi != 0:     # son adım zaten kaydedilmediyse
                ara_kaydet(model, opt, a.cikti / "ara" / f"adim_{adim}",
                           {"adim": adim, "kayiplar": kayiplar, "sira": sira, "gecmis": gecmis, "en_iyi": en_iyi})
            (a.cikti / "rapor.json").write_text(json.dumps(
                {"durum": f"süre doldu ({a.en_cok_saat} saat), {adim}/{a.adim} adım", "kayiplar": kayiplar,
                 "dogrulama": gecmis, "en_iyi": en_iyi}, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"SÜRE DOLDU: {adim}/{a.adim} adımda durdu, ara kayıt yazıldı. Bu versiyonun çıktısını yeni "
                  f"versiyona girdi olarak ekleyip yeniden çalıştır (--devam).", flush=True)
            return 3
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

        n = adim + 1
        if n - bas_adim == a.sure_olcum and n < a.adim:
            adim_sn = (time.time() - t1 - dogrulama_sn) / a.sure_olcum
            kalan = a.adim - n
            n_dog = sum(1 for k in range(n + 1, a.adim + 1) if k % a.dogrulama_araligi == 0 or k == a.adim)
            print(f"SÜRE: adım başına {adim_sn:.1f} sn (ilk {a.sure_olcum} adımın ortalaması). Tahmini toplam eğitim "
                  f"süresi {a.adim} adım için {a.adim * adim_sn / 3600:.1f} saat; kalan {kalan} adım "
                  f"{kalan * adim_sn / 3600:.1f} saat. Üstüne {n_dog} doğrulama gelir (ilki bitince süresi yazılır). "
                  f"Doğrulamalar hariç tahmini bitiş: "
                  f"{time.strftime('%H:%M', time.localtime(time.time() + kalan * adim_sn))} (sunucu saati, UTC; Türkiye için +3).",
                  flush=True)
        dogrulama_zamani = n % a.dogrulama_araligi == 0 or n == a.adim
        if n % a.kayit_araligi == 0 or dogrulama_zamani:
            if dogrulama and dogrulama_zamani:
                ozet, ayrinti, sure = dogrula(model, tok, dogrulama, tablolar, a.toplu)
                dogrulama_sn += sure
                gecmis.append({"adim": n, **ozet, "sure_sn": round(sure)})
                print(f"doğrulama adım {n}: {json.dumps(ozet, ensure_ascii=False)} ({sure:.0f} sn)", flush=True)
                print(f"PARÇALAR adım {n}: {parca_ozeti(ozet)}", flush=True)
                (a.cikti / "dogrulama").mkdir(exist_ok=True)
                (a.cikti / "dogrulama" / f"adim_{n}.jsonl").write_text(
                    "\n".join(json.dumps(r, ensure_ascii=False) for r in ayrinti) + "\n", encoding="utf-8")
                puan = ozet["secim_puani"] if a.secim == "tum" else ozet["puan"]
                if en_iyi is None or puan > en_iyi["puan"]:            # eşitlikte erken adım kalır
                    en_iyi = {"adim": n, "puan": puan, "secim": a.secim}
                    if (a.cikti / "en_iyi").exists():
                        shutil.rmtree(a.cikti / "en_iyi")
                    model.save_pretrained(a.cikti / "en_iyi")
            ara_kaydet(model, opt, a.cikti / "ara" / f"adim_{n}",
                       {"adim": n, "kayiplar": kayiplar, "sira": sira, "gecmis": gecmis, "en_iyi": en_iyi})
            if istem_bilgisi:
                istem_yaz(a.cikti / "ara" / f"adim_{n}", istem_bilgisi)
                if (a.cikti / "en_iyi").exists():
                    istem_yaz(a.cikti / "en_iyi", istem_bilgisi)
            print(f"ARA KAYIT adım {n}", flush=True)
    egitim = time.time() - t1 - dogrulama_sn
    model.save_pretrained(a.cikti / "son")
    if istem_bilgisi:
        istem_yaz(a.cikti / "son", istem_bilgisi)
    rapor = {"istem": a.istem, "ornek": len(ornekler), "jeton_ort": round(sum(uzunluklar) / max(1, len(uzunluklar))),
             "jeton_en_cok": en_uzun_ornek, "en_uzun_sinir": a.en_uzun, "asan_ornek": 0,
             "adim": a.adim, "birikim": a.birikim, "r": a.r, "oran": a.oran,
             "yer": a.yer, "hesap": a.hesap, "gpu": torch.cuda.get_device_name(0),
             "egitilen_parametre": egitilen, "yukleme_sn": round(yukleme), "egitim_sn": round(egitim),
             "dogrulama_sn": round(dogrulama_sn),
             "adim_basi_sn": round(egitim / max(1, a.adim - bas_adim), 1), "devam_edilen_adim": bas_adim,
             "tepe_bellek_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2),
             "tepe_ayrilan_gb": round(torch.cuda.max_memory_reserved() / 2**30, 2),
             "dogrulama": gecmis, "en_iyi": en_iyi, "kayiplar": kayiplar,
             "ilk_kayip": kayiplar[0] if kayiplar else math.nan, "son_kayip": kayiplar[-1] if kayiplar else math.nan}
    (a.cikti / "rapor.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in rapor.items() if k != "kayiplar"}, ensure_ascii=False))
    print("BİTTİ.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
