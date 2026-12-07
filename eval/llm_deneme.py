"""Yerel dil modeli denemesi: model seçimi ve çalıştığını görmek için (asıl karşılaştırma taze turda).

Kullanım (önce llama-server çalışıyor olmalı, bkz. nlu/yerel_model.py):
    python -m eval.llm_deneme eval/commands/gelistirme_elle.jsonl --etiket qwen --cikti <klasör>

Her komut için üç plan: kurallar, model + ham girdi, model + zengin girdi. Anlamamalı komutlar atlanır
(model şema gereği her zaman plan üretir; reddetme kademeli melez sistemin işi).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from eval.metrics import tam_plan_ayni
from eval.run_experiments import Calistirici, ornekleri_oku
from nlu.planner import Ayarlar
from nlu.yerel_model import YerelModel, ham_girdi, plan_semasi, zengin_girdi


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m eval.llm_deneme")
    p.add_argument("dosyalar", nargs="+", type=Path)
    p.add_argument("--etiket", default="model")
    p.add_argument("--cikti", type=Path, help="komut başına ayrıntının yazılacağı klasör")
    p.add_argument("--en-fazla", type=int, default=0, help="ilk N komut (0: hepsi)")
    a = p.parse_args(argv)
    if any("kilitli" in d.name.lower() for d in a.dosyalar):
        print("Kilitli küme bu betikle ölçülmez.", file=sys.stderr)
        return 2

    model = YerelModel()
    if not model.hazir_mi():
        print("Model sunucusu çalışmıyor.", file=sys.stderr)
        return 1
    c = Calistirici(Ayarlar(anlam=False), None, date(2026, 12, 6))   # geliştirme ölçümleriyle aynı gün
    ornekler = [o for d in a.dosyalar for o in ornekleri_oku(d) if not o.anlamamali]
    if a.en_fazla:
        ornekler = ornekler[:a.en_fazla]

    sayac = {"kurallar": 0, "ham": 0, "zengin": 0}
    sure = {"ham": 0.0, "zengin": 0.0}
    hata = {"ham": 0, "zengin": 0}
    kayitlar = []
    for i, o in enumerate(ornekler, 1):
        pl = c.planlayici(o.veri)
        sema = plan_semasi(pl)
        kural = pl.planla(o.komut).plan
        satir = {"veri": o.veri, "komut": o.komut, "beklenen": o.beklenen.to_dict(),
                 "kurallar": kural.to_dict() if kural else None}
        sayac["kurallar"] += tam_plan_ayni(o.beklenen, kural)
        for ad, girdi in (("ham", ham_girdi), ("zengin", zengin_girdi)):
            cevap = model.plan_uret(girdi(pl, o.komut, o.veri), sema)
            dogru = tam_plan_ayni(o.beklenen, cevap.plan)
            sayac[ad] += dogru
            sure[ad] += cevap.sure_ms
            hata[ad] += bool(cevap.hata)
            satir[ad] = {"plan": cevap.plan.to_dict() if cevap.plan else None, "dogru": dogru,
                         "sure_ms": round(cevap.sure_ms), "hata": cevap.hata}
        kayitlar.append(satir)
        print(f"[{i}/{len(ornekler)}] kural {'✓' if tam_plan_ayni(o.beklenen, kural) else '✗'} "
              f"ham {'✓' if satir['ham']['dogru'] else '✗'} zengin {'✓' if satir['zengin']['dogru'] else '✗'}  "
              f"{o.komut}", flush=True)

    n = len(ornekler)
    metin = [f"## {a.etiket} · {', '.join(d.name for d in a.dosyalar)} · {n} komut (anlamamalılar hariç)", "",
             "| | tam plan | ort. süre | plan kurulamadı |", "|---|---|---|---|",
             f"| kurallar | {sayac['kurallar']} (%{100 * sayac['kurallar'] / n:.1f}) | — | — |"]
    for ad in ("ham", "zengin"):
        metin.append(f"| model, {ad} girdi | {sayac[ad]} (%{100 * sayac[ad] / n:.1f}) | "
                     f"{sure[ad] / n:.0f} ms | {hata[ad]} |")
    print("\n".join(metin))
    if a.cikti:
        a.cikti.mkdir(parents=True, exist_ok=True)
        (a.cikti / f"{a.etiket}.md").write_text("\n".join(metin) + "\n", encoding="utf-8")
        (a.cikti / f"{a.etiket}.jsonl").write_text(
            "\n".join(json.dumps(k, ensure_ascii=False, default=str) for k in kayitlar) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
