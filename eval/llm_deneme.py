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
from nlu.yerel_model import YerelModel, anilma_sirasi, bicim_duzelt, ham_girdi, cevap_semasi, zengin_girdi


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m eval.llm_deneme")
    p.add_argument("dosyalar", nargs="+", type=Path)
    p.add_argument("--etiket", default="model")
    p.add_argument("--cikti", type=Path, help="komut başına ayrıntının yazılacağı klasör")
    p.add_argument("--en-fazla", type=int, default=0, help="ilk N komut (0: hepsi)")
    a = p.parse_args(argv)
    if any(("kilitli" in d.name.lower() or "taze" in d.name.lower()) for d in a.dosyalar):
        print("Kilitli küme ve taze tur bu betikle ölçülmez (komut başına çıktı yazar).", file=sys.stderr)
        return 2

    model = YerelModel()
    if not model.hazir_mi():
        print("Model sunucusu çalışmıyor.", file=sys.stderr)
        return 1
    c = Calistirici(Ayarlar(anlam=False), None, date(2026, 12, 6))   # geliştirme ölçümleriyle aynı gün
    ornekler = [o for d in a.dosyalar for o in ornekleri_oku(d) if not o.anlamamali]
    if a.en_fazla:
        ornekler = ornekler[:a.en_fazla]

    sayac = {"kurallar": 0, "ham": 0, "zengin": 0, "ham_cikti": 0, "zengin_cikti": 0}
    sure = {"ham": 0.0, "zengin": 0.0}
    hata = {"ham": 0, "zengin": 0}
    kayitlar = []
    kural_sonuclari = {}                      # komut -> (planlayıcı, kural sonucu): kademeli özet için
    for i, o in enumerate(ornekler, 1):
        pl = c.planlayici(o.veri)
        sema = cevap_semasi(pl)
        ks = pl.planla(o.komut)
        kural_sonuclari[o.komut] = (pl, ks)
        kural = ks.plan
        sira = anilma_sirasi(pl, o.komut)
        satir = {"veri": o.veri, "komut": o.komut, "beklenen": o.beklenen.to_dict(),
                 "kurallar": kural.to_dict() if kural else None, "aciklanamayan": ks.aciklanamayan,
                 "kural_dogru": tam_plan_ayni(o.beklenen, kural)}
        sayac["kurallar"] += tam_plan_ayni(o.beklenen, kural)
        for ad, girdi in (("ham", ham_girdi), ("zengin", zengin_girdi)):
            cevap = model.plan_uret(girdi(pl, o.komut, o.veri), sema)
            sayac[ad + "_cikti"] += tam_plan_ayni(o.beklenen, cevap.plan)      # biçim düzelticiden önce
            duz = bicim_duzelt(cevap.plan, sira, pl.tarih_sutunlari) if cevap.plan else None
            dogru = tam_plan_ayni(o.beklenen, duz)
            sayac[ad] += dogru
            sure[ad] += cevap.sure_ms
            hata[ad] += bool(cevap.hata)
            satir[ad] = {"plan": duz.to_dict() if duz else None, "dogru": dogru, "istem_jeton": cevap.istem_jeton,
                         "cikti": cevap.plan.to_dict() if cevap.plan else None,
                         "sure_ms": round(cevap.sure_ms), "hata": cevap.hata}
        kayitlar.append(satir)
        print(f"[{i}/{len(ornekler)}] kural {'✓' if tam_plan_ayni(o.beklenen, kural) else '✗'} "
              f"ham {'✓' if satir['ham']['dogru'] else '✗'} zengin {'✓' if satir['zengin']['dogru'] else '✗'}  "
              f"{o.komut}", flush=True)

    n = len(ornekler)
    metin = [f"## {a.etiket} · {', '.join(d.name for d in a.dosyalar)} · {n} komut (anlamamalılar hariç)", "",
             "| | tam plan | (biçim düzelticisiz) | ort. süre | plan kurulamadı |", "|---|---|---|---|---|",
             f"| kurallar | {sayac['kurallar']} (%{100 * sayac['kurallar'] / n:.1f}) | | — | — |"]
    for ad in ("ham", "zengin"):
        metin.append(f"| model, {ad} girdi | {sayac[ad]} (%{100 * sayac[ad] / n:.1f}) | {sayac[ad + '_cikti']} | "
                     f"{sure[ad] / n:.0f} ms | {hata[ad]} |")
    # Kademeli düzen (nlu/kademeli.py): model, kural planı yoksa ya da açıklanamayan kelime varsa çağrılır;
    # kural planı ilk plan, modelin planı elenmezse seçenek (soru). Denetimler tek tek açılarak ölçülür.
    from nlu.kademeli import KademeAyarlari, elenme_nedenleri
    from nlu.schema import AnalizPlani
    giden = [k for k in kayitlar if k["kurallar"] is None or k["aciklanamayan"]]
    kalan_dogru = sum(k["kural_dogru"] for k in kayitlar if k not in giden)
    metin += ["", f"Kademeli (zengin girdi): modele giden {len(giden)} komut (%{100 * len(giden) / n:.0f}); bunlarda "
              f"kurallar {sum(k['kural_dogru'] for k in giden)}, model {sum(k['zengin']['dogru'] for k in giden)} doğru. "
              f"İlk plan her satırda kuralların: {sayac['kurallar']}/{n}. \"İlk 2'de\" kullanıcının her soruda doğru "
              f"seçeneği seçtiğini varsayar.", "",
              "| denetimler | soru | ilk 2'de doğru | kural✗ model✓ | kural✓ model✗ | ikisi✗ |", "|---|---|---|---|---|---|"]
    kapali = dict(tablo_ayni=False, gecerlilik=False, toplanabilirlik=False, hal_eki=False)
    for ad, ayar in (("yok (yalnız aynı plan elenir)", KademeAyarlari(**kapali)),
                     ("+ aynı tablo, geçerlilik", KademeAyarlari(**{**kapali, "tablo_ayni": True, "gecerlilik": True})),
                     ("+ toplanabilirlik", KademeAyarlari(hal_eki=False)),
                     ("+ hâl eki (hepsi)", KademeAyarlari())):
        dokum = {"kural✗ model✓": 0, "kural✓ model✗": 0, "ikisi✗": 0}
        ilk2 = kalan_dogru
        for k in giden:
            pl, ks = kural_sonuclari[k["komut"]]
            mp = k["zengin"]["plan"]
            if ks.plan is None:              # kural planı yok: model tek seçenek
                ilk2 += k["zengin"]["dogru"]
                continue
            if mp is None or elenme_nedenleri(pl, ks, AnalizPlani.from_dict(mp), k["komut"], ayar):
                ilk2 += k["kural_dogru"]
                continue
            kd, md = k["kural_dogru"], k["zengin"]["dogru"]
            ilk2 += kd or md
            dokum["kural✗ model✓" if md and not kd else "kural✓ model✗" if kd and not md else "ikisi✗"] += 1
        soru = sum(dokum.values())
        metin.append(f"| {ad} | {soru} (%{100 * soru / n:.1f}) | {ilk2} | " + " | ".join(map(str, dokum.values())) + " |")
    jetonlar = [k["zengin"]["istem_jeton"] for k in kayitlar if k["zengin"].get("istem_jeton")]
    if jetonlar:
        metin += ["", f"İstem uzunluğu (zengin): en çok {max(jetonlar)} jeton, ortalama {sum(jetonlar) / len(jetonlar):.0f}."]
    print("\n".join(metin))
    if a.cikti:
        a.cikti.mkdir(parents=True, exist_ok=True)
        (a.cikti / f"{a.etiket}.md").write_text("\n".join(metin) + "\n", encoding="utf-8")
        (a.cikti / f"{a.etiket}.jsonl").write_text(
            "\n".join(json.dumps(k, ensure_ascii=False, default=str) for k in kayitlar) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
