"""Sayım kuralının benimsenme kararı (kullanıcı kararı 2026-12-11).

Kural (nlu/yerel_model.SAYIM_KURALI): işlem sayım, olcu boş, ek_olculer dolu -> ek_olculer atılır. Kayıtlı cevaplar
kural açık yeniden hesaplanır (model yeniden çalıştırılmaz): kuralsız = 2026-12-11_oturum_*, kurallı =
2026-12-11_kurali_* (aynı model_kaydi.jsonl, kural açık eval.taze_tur, --calistir yok; o gün
kural TVA_SAYIM_KURALI=1 ile açılıyordu, benimsendikten sonra hep açık).

Karar ölçütü: geliştirme kümesi (428 komut: 381 + tur1), kademeli (ana) sistem, model T (ana sistem): kurallıda
doğru sayısı artmalı VE uyarısız yanlış artmamalı. Yalnız model satırı ayrıca; taze_tur3 yalnız kontrol (sayılar).
Bugünkü kararlar değişmez; kural benimsenirse yeni ön kayda sistem değişikliği olarak yazılır.

    python -m eval.egitim.sayim_kurali_karar --cikti <proje dışı>/sayim_kurali.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from eval.taze_klasoru import SONUC_KLASORU, cikti_denetle

KADEMELI, MODEL = "**kademeli (ana)**", "yalnız model (zengin girdi)"


def oku(k: Path) -> list[dict]:
    return [json.loads(s) for s in (k / "komutlar.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]


def ozet(once: list[dict], sonra: list[dict], satir: str) -> dict:
    assert [(x["set"], x["veri"], x["satir"]) for x in once] == [(x["set"], x["veri"], x["satir"]) for x in sonra]
    s = lambda k, c: sum(x[satir]["sinif"] == c for x in k)                           # noqa: E731
    dg = lambda k: sum(x[satir]["sinif"] == "dogru" for x in k)                         # noqa: E731
    return {"dogru": (dg(once), dg(sonra)), "sessiz": (s(once, "sessiz_yanlis"), s(sonra, "sessiz_yanlis")),
            "uyarili": (s(once, "uyarili"), s(sonra, "uyarili")),
            "duzelen": sum(a[satir]["sinif"] != "dogru" and b[satir]["sinif"] == "dogru" for a, b in zip(once, sonra)),
            "bozulan": sum(a[satir]["sinif"] == "dogru" and b[satir]["sinif"] != "dogru" for a, b in zip(once, sonra))}


def kurtulan(once: list[dict], sonra: list[dict]) -> dict:
    k = [(a, b) for a, b in zip(once, sonra) if a["model_hata"] == "sema" and b["model_hata"] == ""]
    return {"n": len(k), "kalan_sema": sum(b["model_hata"] == "sema" for b in sonra),
            **{c: sum(b[MODEL]["sinif"] == c for _, b in k) for c in ("dogru", "uyarili", "sessiz_yanlis")},
            "anlamamali": sum(b["anlamamali"] for _, b in k)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m eval.egitim.sayim_kurali_karar")
    p.add_argument("--cikti", type=Path, default=SONUC_KLASORU / "2026-12-11_sayim_kurali.md")
    a = p.parse_args(argv)
    if (h := cikti_denetle([], [a.cikti])):
        print(h, file=sys.stderr)
        return 2
    gel, tz = Path("eval/results"), SONUC_KLASORU
    t = ["# Sayım kuralı: benimsenme kararı (kayıtlardan; model yeniden çalıştırılmadı)", "",
         "Puanlama kipi: eval.taze_tur komut başına sınıflar (sonuç eşdeğerliği; json_schema kısıtlı; onarım (a) kapalı). "
         "Sayım kuralı: **kuralsız sütunlarda KAPALI, kurallı sütunlarda AÇIK**.", "",
         "Karar ölçütü: geliştirme (428), kademeli (ana), T: doğru artmalı ve uyarısız yanlış artmamalı.", ""]
    karar = None
    for kume, kok, onek in (("geliştirme (428: 381 + tur1)", gel, "gel"), ("taze_tur3 (69; yalnız kontrol)", tz, "taze3")):
        t += [f"## {kume}", "",
              "| model | satır | doğru: kuralsız → kurallı | uyarısız yanlış | uyarılı | düzelen | bozulan |",
              "|---|---|---|---|---|---|---|"]
        kur = {}
        for m in ("T", "L250", "Y"):
            once, sonra = oku(kok / f"2026-12-11_oturum_{onek}_{m}"), oku(kok / f"2026-12-11_kurali_{onek}_{m}")
            for satir, ad in ((KADEMELI, "kademeli (ana)"), (MODEL, "yalnız model")):
                o = ozet(once, sonra, satir)
                t.append(f"| {m} | {ad} | {o['dogru'][0]} → {o['dogru'][1]} | {o['sessiz'][0]} → {o['sessiz'][1]} | "
                         f"{o['uyarili'][0]} → {o['uyarili'][1]} | {o['duzelen']} | {o['bozulan']} |")
                if onek == "gel" and m == "T" and satir == KADEMELI:
                    karar = o
            kur[m] = kurtulan(once, sonra)
        t += ["", "| model | kurtulan plan (yalnız model) | doğru | uyarılı | uyarısız yanlış | bunlardan anlamamalı | "
              "kalan şemaya aykırı |", "|---|---|---|---|---|---|---|"]
        t += [f"| {m} | {k['n']} | {k['dogru']} | {k['uyarili']} | {k['sessiz_yanlis']} | {k['anlamamali']} | "
              f"{k['kalan_sema']} |" for m, k in kur.items()]
        t.append("")
    artti = karar["dogru"][1] > karar["dogru"][0]
    sessiz_ok = karar["sessiz"][1] <= karar["sessiz"][0]
    t += ["## Karar (geliştirme 428, kademeli, T)", "", "| koşul | sayı | geçti mi |", "|---|---|---|",
          f"| doğru artar | {karar['dogru'][0]} → {karar['dogru'][1]} | {'geçti' if artti else 'KALDI'} |",
          f"| uyarısız yanlış artmaz | {karar['sessiz'][0]} → {karar['sessiz'][1]} | {'geçti' if sessiz_ok else 'KALDI'} |",
          "", f"Kural: **{'BENİMSENİR' if artti and sessiz_ok else 'BENİMSENMEZ'}** (bugünkü kararlar değişmez)."]
    a.cikti.write_text("\n".join(t) + "\n", encoding="utf-8")
    print(f"yazıldı: {a.cikti}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
