"""Tekrar edilebilirlik (kullanıcı kararı 2026-12-11, dondurmadan önce).

Akış dondurulacak sistemdeki gibi: tek sunucu, iki adaptör (istek başına ölçek), istekler sırayla (L250, Y, T).
Burada T her komutta sorulur (tekrarı ölçülen odur). Cevaplar (ham metin) bir JSONL'e yazılır; iki çalıştırma
birbiriyle karşılaştırılır (kayıtla değil).

    python -m eval.egitim.tekrar_olcum calistir --cikti <dosya.jsonl> [--sec <secim.json>] [--onbellek-kapali]
    python -m eval.egitim.tekrar_olcum sec --ilk <calistirma.jsonl> --cikti <secim.json> [--n 30]
    python -m eval.egitim.tekrar_olcum karsilastir <a.jsonl> <b.jsonl>
Kümeler: tur1 + taze_tur3 (116 komut; taze_tur3 komutları açılmaz, yalnız sıra numarası ve sayılar yazılır).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from eval.egitim.gecikme_olcum import OLCEK, SUNUCU
from eval.egitim.tavan_analizi import GEL, GEL_DOSYALARI, OTURUM
from eval.run_experiments import ornekleri_oku
from eval.sanal_kullanici import istem_ozeti
from eval.taze_klasoru import SONUC_KLASORU, komut_yolu
from eval.taze_tur import Olcum, kaydi_oku
from nlu.yerel_model import cevap_semasi, kisa_girdi, plan_istek_govdesi, zengin_girdi


def komutlar():
    """(sıra, örnek, bugün, kayıt klasörleri) — tur1 sonra taze_tur3."""
    t1 = ornekleri_oku(GEL_DOSYALARI[3])
    t3 = ornekleri_oku(komut_yolu(Path("taze_tur3.jsonl")))
    k1 = {m: GEL / f"2026-12-11_oturum_gel_{m}" for m in OTURUM}
    k3 = {m: SONUC_KLASORU / f"2026-12-11_oturum_taze3_{m}" for m in OTURUM}
    return ([(i, o, date(2026, 12, 6), k1) for i, o in enumerate(t1)]
            + [(len(t1) + i, o, date(2026, 12, 10), k3) for i, o in enumerate(t3)])


def sor(govde: dict, olcek, onbellek: bool) -> str:
    import urllib.request
    g = {**govde, "lora": [{"id": 0, "scale": olcek[0]}, {"id": 1, "scale": olcek[1]}]}
    g["cache_prompt"] = onbellek     # plan_istek_govdesi 2026-12-11'den beri False gönderir; burada açıkça seçilir
    istek = urllib.request.Request(f"{SUNUCU}/v1/chat/completions", json.dumps(g).encode("utf-8"),
                                   {"Content-Type": "application/json"})
    with urllib.request.urlopen(istek, timeout=300) as y:
        return json.loads(y.read().decode("utf-8"))["choices"][0]["message"].get("content") or ""


def calistir(a) -> int:
    secili = set(json.loads(Path(a.sec).read_text(encoding="utf-8"))) if a.sec else None
    calistiricilar: dict = {}
    with open(a.cikti, "w", encoding="utf-8") as f:
        for sira, o, bugun, klasor in komutlar():
            if secili is not None and sira not in secili:
                continue
            if bugun not in calistiricilar:
                calistiricilar[bugun] = Olcum([o], None, bugun).calistirici()
            pl = calistiricilar[bugun].planlayici(o.veri)
            sema = cevap_semasi(pl)
            mes = {"L250": kisa_girdi(pl, o.komut, o.veri), "Y": kisa_girdi(pl, o.komut, o.veri),
                   "T": zengin_girdi(pl, o.komut, o.veri)}
            satir = {"sira": sira}
            for m in ("L250", "Y", "T"):
                satir[m] = sor(plan_istek_govdesi(mes[m], sema), OLCEK[m], not a.onbellek_kapali)
                satir[m + "_istem"] = istem_ozeti(mes[m])
            f.write(json.dumps(satir, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{sira}", file=sys.stderr, flush=True)
    return 0


def oku(yol) -> dict[int, dict]:
    return {d["sira"]: d for d in map(json.loads, Path(yol).read_text(encoding="utf-8").splitlines()) if d}


def sec(a) -> int:
    """Kayıttan (2026-12-11 oturumu) farklı çıkan T istemleri önce; 30'a kadar sıra numarasıyla doldurulur."""
    ilk = oku(a.ilk)
    kayit: dict = {}
    for sira, o, bugun, klasor in komutlar():
        if not kayit.get(str(klasor["T"])):
            kayit[str(klasor["T"])] = kaydi_oku(klasor["T"] / "model_kaydi.jsonl")
        d = ilk[sira]
        k = kayit[str(klasor["T"])].get(d["T_istem"])
        d["kayitla_ayni"] = k is not None and k["ham"] == d["T"]
    farkli = [s for s, d in sorted(ilk.items()) if not d["kayitla_ayni"]]
    diger = [s for s, d in sorted(ilk.items()) if d["kayitla_ayni"]]
    secim = farkli[:a.n] + diger[:max(0, a.n - len(farkli))]
    Path(a.cikti).write_text(json.dumps(sorted(secim)), encoding="utf-8")
    print(f"T kayıttan farklı: {len(farkli)}/{len(ilk)}; seçilen {len(secim)} (farklı {min(len(farkli), a.n)})")
    return 0


def karsilastir(a) -> int:
    x, y = oku(a.a), oku(a.b)
    ortak = sorted(set(x) & set(y))
    for m in ("T", "L250", "Y"):
        ayni = sum(x[s][m] == y[s][m] for s in ortak)
        print(f"{m}: iki çalıştırmada aynı {ayni}/{len(ortak)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m eval.egitim.tekrar_olcum")
    alt = p.add_subparsers(dest="komut", required=True)
    c = alt.add_parser("calistir")
    c.add_argument("--cikti", required=True)
    c.add_argument("--sec")
    c.add_argument("--onbellek-kapali", action="store_true")
    s = alt.add_parser("sec")
    s.add_argument("--ilk", required=True)
    s.add_argument("--cikti", required=True)
    s.add_argument("--n", type=int, default=30)
    k = alt.add_parser("karsilastir")
    k.add_argument("a")
    k.add_argument("b")
    a = p.parse_args(argv)
    return {"calistir": calistir, "sec": sec, "karsilastir": karsilastir}[a.komut](a)


if __name__ == "__main__":
    raise SystemExit(main())
