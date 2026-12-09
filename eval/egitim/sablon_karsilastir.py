"""Eğitim örneği ile sunucunun modele gerçekten gönderdiği metnin harfi harfine karşılaştırılması (Karar 1a,
2026-12-08). İki aşama, iki ortam:

1) TOPLA (proje ortamı; sunucu ayrıntılı günlükle çalışıyor olmalı):
       llama-server.exe ... --lora <adaptör.gguf> -v --log-file <günlük>
       python -m eval.egitim.sablon_karsilastir topla <egitim.jsonl> --kayit <kayit.jsonl> --gunluk <günlük> --en-cok 3
   Eğitim örneğinin mesajları gerçek plan isteğiyle aynı gövdeyle (nlu.yerel_model.plan_istek_govdesi, aynı
   şema) gönderilir. Sunucunun modele verdiği istem metni cevaptaki "__verbose" alanından, yoksa günlükten alınır;
   cevap metni ve sunucunun jetonları (/tokenize) kaydedilir.
2) KARŞILAŞTIR (eğitim ortamı: transformers):
       <egitim>/venv/Scripts/python.exe eval/egitim/sablon_karsilastir.py karsilastir --kayit <kayit.jsonl> \
           --model <egitim>/gemma-4-E4B-it
   Eğitim betiğinin kurduğu metinle (lora_egit.istem_metni + cevap + <turn|>) karşılaştırır: istem metni, istem
   jetonları, cevap metni ve biçimi. Fark varsa satır satır gösterir.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]


def _post(adres: str, yol: str, govde: dict) -> dict:
    istek = urllib.request.Request(f"{adres}{yol}", json.dumps(govde).encode("utf-8"),
                                   {"Content-Type": "application/json"})
    with urllib.request.urlopen(istek, timeout=180) as y:
        return json.loads(y.read().decode("utf-8"))


def _gunlukten_istem(gunluk: Path, sistem: str, kullanici: str) -> str | None:
    """Ayrıntılı günlükte bu isteğin istem metni: sistem mesajıyla başlayıp '<|turn>model\\n' ile biten son parça.
    Günlük satır sonlarını kaçışlı ('\\n') yazabilir: iki biçim de denenir."""
    metin = gunluk.read_text(encoding="utf-8", errors="replace")
    for kacisli in (False, True):
        donustur = (lambda s: s.replace("\n", "\\n")) if kacisli else (lambda s: s)
        bas_isaret, son_isaret = donustur(f"<|turn>system\n{sistem}"), donustur("<|turn>model\n")
        bas = metin.rfind(bas_isaret)
        if bas < 0 or donustur(kullanici[-80:]) not in metin[bas:]:
            continue
        son = metin.find(son_isaret, bas)
        if son < 0:
            continue
        parca = metin[bas:son + len(son_isaret)]
        if metin[max(0, bas - 5):bas] == "<bos>":
            parca = "<bos>" + parca
        return parca.replace("\\n", "\n") if kacisli else parca
    return None


def topla(a) -> int:
    sys.path.insert(0, str(KOK))
    from eval.run_experiments import Calistirici
    from nlu.planner import Ayarlar
    from nlu.yerel_model import SUNUCU, plan_istek_govdesi, cevap_semasi

    c = Calistirici(Ayarlar(), bugun=None)
    kayitlar = []
    for satir in a.egitim.read_text(encoding="utf-8").splitlines()[:a.en_cok]:
        d = json.loads(satir)
        mesajlar, hedef = d["messages"][:-1], d["messages"][-1]["content"]
        cevap = _post(SUNUCU, "/v1/chat/completions", plan_istek_govdesi(mesajlar, cevap_semasi(c.planlayici(d["veri"]))))
        istem = (cevap.get("__verbose") or {}).get("prompt")
        kaynak = "__verbose"
        if not istem and a.gunluk:
            istem, kaynak = _gunlukten_istem(a.gunluk, mesajlar[0]["content"], mesajlar[-1]["content"]), "günlük"
        jetonlar = _post(SUNUCU, "/tokenize", {"content": istem, "add_special": False, "parse_special": True})["tokens"] \
            if istem else None
        kayitlar.append({"kaynak": d.get("kaynak"), "messages": mesajlar, "hedef": hedef,
                         "sunucu_istem": istem, "istem_kaynagi": kaynak if istem else "bulunamadı",
                         "sunucu_istem_jetonlari": jetonlar,
                         "sunucu_istem_jeton_sayisi": cevap.get("usage", {}).get("prompt_tokens"),
                         "sunucu_cevap": cevap["choices"][0]["message"].get("content") or "",
                         "bitis": cevap["choices"][0].get("finish_reason")})
        print(f"{d.get('kaynak')}: istem {'alındı (' + kaynak + ')' if istem else 'BULUNAMADI'}", flush=True)
    a.kayit.write_text("\n".join(json.dumps(k, ensure_ascii=False) for k in kayitlar) + "\n", encoding="utf-8")
    return 0


def _fark(a: str, b: str, ad_a: str, ad_b: str) -> str:
    return "".join(difflib.unified_diff(a.splitlines(keepends=True), b.splitlines(keepends=True), ad_a, ad_b, n=1))


def karsilastir(a) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from lora_egit import TUR_SONU, istem_metni
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(a.model)
    hepsi_ayni = True
    for k in (json.loads(s) for s in a.kayit.read_text(encoding="utf-8").splitlines() if s.strip()):
        print(f"\n=== {k['kaynak']} ===")
        egitim_istem = istem_metni(tok, k["messages"])
        egitim_ids = tok(egitim_istem, add_special_tokens=False)["input_ids"]
        sunucu = k["sunucu_istem"]
        if sunucu is None:
            print("Sunucunun istemi bulunamadı (sunucu -v --log-file ile mi çalışıyor?)")
            hepsi_ayni = False
            continue
        # 1) istem metni
        if egitim_istem == sunucu:
            print(f"İstem metni: AYNI ({len(sunucu)} karakter, kaynak: {k['istem_kaynagi']})")
        else:
            hepsi_ayni = False
            print(f"İstem metni: FARKLI (eğitim {len(egitim_istem)}, sunucu {len(sunucu)} karakter)")
            print(_fark(egitim_istem, sunucu, "eğitim", "sunucu") or
                  f"  satır farkı yok; baş: {egitim_istem[:40]!r} / {sunucu[:40]!r}")
        # 2) istem jetonları (sunucunun modele verdiği sayıyla da)
        sj = k["sunucu_istem_jetonlari"]
        if sj == egitim_ids:
            print(f"İstem jetonları: AYNI ({len(sj)}; sunucunun saydığı {k['sunucu_istem_jeton_sayisi']})")
        else:
            hepsi_ayni = False
            i = next((i for i, (x, y) in enumerate(zip(egitim_ids, sj or [])) if x != y),
                     min(len(egitim_ids), len(sj or [])))
            print(f"İstem jetonları: FARKLI (eğitim {len(egitim_ids)}, sunucu {len(sj or [])}, sunucunun saydığı "
                  f"{k['sunucu_istem_jeton_sayisi']}); ilk fark {i}. jetonda: eğitim "
                  f"{tok.convert_ids_to_tokens(egitim_ids[i:i + 3])} sunucu "
                  f"{tok.convert_ids_to_tokens((sj or [])[i:i + 3])}")
        # 3) cevap: biçim (girinti, alan sırası) ve içerik
        cevap = k["sunucu_cevap"]
        try:
            ayni_bicim = json.dumps(json.loads(cevap), ensure_ascii=False, indent=2) == cevap
        except ValueError:
            ayni_bicim = False
        alan_sirasi = re.findall(r'^  "(\w+)":', cevap, re.M) == re.findall(r'^  "(\w+)":', k["hedef"], re.M)
        print(f"Cevap biçimi (2 boşluk girinti, alan sırası): {'AYNI' if ayni_bicim and alan_sirasi else 'FARKLI'}; "
              f"bitiş: {k['bitis']} (eğitimde cevaptan sonra {TUR_SONU})")
        if cevap == k["hedef"]:
            print("Cevap metni: hedefle harfi harfine AYNI")
        else:
            print("Cevap metni: hedeften farklı (biçim aynıysa fark modelin planındadır):")
            print(_fark(k["hedef"], cevap, "hedef", "sunucu"))
        hepsi_ayni &= ayni_bicim and alan_sirasi
    print("\nSONUÇ:", "istem ve cevap biçimi eğitimle aynı" if hepsi_ayni else "FARK VAR (yukarıya bak)")
    return 0 if hepsi_ayni else 1


def main() -> int:
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = p.add_subparsers(dest="is_", required=True)
    t = alt.add_parser("topla")
    t.add_argument("egitim", type=Path)
    t.add_argument("--kayit", type=Path, required=True)
    t.add_argument("--gunluk", type=Path)
    t.add_argument("--en-cok", type=int, default=3)
    k = alt.add_parser("karsilastir")
    k.add_argument("--kayit", type=Path, required=True)
    k.add_argument("--model", required=True)
    a = p.parse_args()
    return topla(a) if a.is_ == "topla" else karsilastir(a)


if __name__ == "__main__":
    raise SystemExit(main())
