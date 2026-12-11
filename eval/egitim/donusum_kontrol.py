"""Dönüşüm kontrolü (karar 2026-12-11): Kaggle'da ölçülen bir adaptörün GGUF'a dönüştürülmüş hâli yerel sunucuda
aynı kontrol örneklerinde çalıştırılır; düşüş, aynı örneklerde L250'nin düşüşüyle karşılaştırılır.

Puanlama kipi: Kaggle doğrulamasıyla AYNI (eval/egitim/dogrulama.py degerlendir): kısıtsız üretim (json_schema
YOK, Kaggle'daki gibi), sıcaklık 0, en çok CEVAP_JETON jeton; "dogru" = yürütme doğruluğu (sonuç tablosu
beklenenle aynı), ret beklenen örnekte ret nedeni de aynı. Yerel tarafta fark yalnız temel modelin nicemlenmesi
(Q4_K_M) ve adaptörün GGUF dönüşümü; L250 aynı farkın kontrolüdür.

Örnekler: kontrol kümesinden (340) tohum 0 ile seçilen sabit 100 örnek (kaynak sırası korunur).

    python -m eval.egitim.donusum_kontrol --ad Y --kaggle <adaptor_Y>/dogrulama/adim_765.jsonl --cikti <klasör>
    python -m eval.egitim.donusum_kontrol --rapor <klasör>      # iki çalıştırma da bittiyse karşılaştırma
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
import urllib.request
from pathlib import Path

from eval.egitim.dogrulama import degerlendir, tablo_yukle
from nlu.yerel_model import CEVAP_JETON, SUNUCU

KONTROL = Path("C:/Users/Tunahan/yerel_modeller/egitim/kaggle_yukle2/dogrulama.jsonl")
VERI = Path(__file__).resolve().parents[1] / "datasets"
PUANLAMA = ("Puanlama kipi: Kaggle doğrulamasıyla aynı (eval/egitim/dogrulama.py): kısıtsız üretim (json_schema "
            "yok), sıcaklık 0; doğru = sonuç eşdeğerliği, ret beklenen örnekte ret nedeni de aynı.")


def ornekler(n: int = 100, tohum: int = 0) -> list[tuple[int, dict]]:
    satirlar = [json.loads(s) for s in KONTROL.read_text(encoding="utf-8").splitlines() if s.strip()]
    secilen = sorted(random.Random(tohum).sample(range(len(satirlar)), n))
    return [(i, satirlar[i]) for i in secilen]


def uret(mesajlar: list[dict]) -> str:
    govde = {"messages": mesajlar, "temperature": 0, "max_tokens": CEVAP_JETON,
             "chat_template_kwargs": {"enable_thinking": False}}
    istek = urllib.request.Request(f"{SUNUCU.rstrip('/')}/v1/chat/completions", json.dumps(govde).encode("utf-8"),
                                   {"Content-Type": "application/json"})
    with urllib.request.urlopen(istek, timeout=300) as y:
        return json.loads(y.read().decode("utf-8"))["choices"][0]["message"]["content"]


def calistir(ad: str, kaggle: Path, cikti: Path) -> None:
    with urllib.request.urlopen(f"{SUNUCU.rstrip('/')}/lora-adapters", timeout=5) as y:
        adaptorler = json.loads(y.read().decode("utf-8"))
    print(f"sunucudaki adaptörler: {adaptorler}", file=sys.stderr)
    kag = [json.loads(s) for s in kaggle.read_text(encoding="utf-8").splitlines() if s.strip()]
    cikti.mkdir(parents=True, exist_ok=True)
    tablolar: dict = {}
    sonuc = []
    t0 = time.time()
    for k, (i, satir) in enumerate(ornekler(), 1):
        assert kag[i]["kaynak"] == satir["kaynak"], "Kaggle kaydı kontrol sırasıyla eşleşmiyor"
        if satir["veri"] not in tablolar:
            tablolar[satir["veri"]] = tablo_yukle(VERI / satir["veri"])
        ham = uret(satir["messages"])
        try:
            d = degerlendir(ham, satir, tablolar[satir["veri"]])
        except TypeError as e:          # kısıtsız üretimde şemaya aykırı alan (ör. ek_olculer'de nesne): yanlış
            d = {"kume": satir.get("kume", ""), "kaynak": satir["kaynak"], "json": True, "tam": False,
                 "yurutme": False, "dogru": False, "yeni_kalip": bool(satir.get("yeni_kalip")),
                 "hata": f"kıyaslanamayan plan: {e}"}
        sonuc.append({"sira": i, **d, "kaggle_dogru": bool(kag[i]["dogru"]), "ham": ham})
        if k % 20 == 0:
            print(f"  {k}/100 ({time.time() - t0:.0f} sn)", file=sys.stderr, flush=True)
    (cikti / f"{ad}.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sonuc),
                                       encoding="utf-8")
    print(ozet_satiri(ad, sonuc))


def ozet_satiri(ad: str, s: list[dict]) -> str:
    yerel, kag = sum(x["dogru"] for x in s), sum(x["kaggle_dogru"] for x in s)
    ayrik = [x for x in s if x["yeni_kalip"]]
    return (f"| {ad} | {kag} | {yerel} | {yerel - kag:+d} | {sum(x['kaggle_dogru'] and not x['dogru'] for x in s)} | "
            f"{sum(x['dogru'] and not x['kaggle_dogru'] for x in s)} | "
            f"{sum(x['kaggle_dogru'] for x in ayrik)} -> {sum(x['dogru'] for x in ayrik)} ({len(ayrik)}) | "
            f"{sum(x['json'] for x in s)} |")


def rapor(klasor: Path) -> str:
    t = ["# Dönüşüm kontrolü (100 kontrol örneği, tohum 0)", "", PUANLAMA, "",
         "| adaptör | Kaggle doğru | yerel doğru | fark | yalnız Kaggle'da doğru | yalnız yerelde doğru | "
         "ayrık: Kaggle -> yerel (n) | yerel geçerli JSON |", "|---|---|---|---|---|---|---|---|"]
    for ad in ("L250", "Y"):
        yol = klasor / f"{ad}.jsonl"
        if yol.exists():
            t.append(ozet_satiri(ad, [json.loads(s) for s in yol.read_text(encoding="utf-8").splitlines() if s]))
    return "\n".join(t)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m eval.egitim.donusum_kontrol")
    p.add_argument("--ad", choices=["Y", "L250"])
    p.add_argument("--kaggle", type=Path, help="Kaggle doğrulama kaydı (aynı adaptör, 340 satır)")
    p.add_argument("--cikti", type=Path)
    p.add_argument("--rapor", type=Path)
    a = p.parse_args(argv)
    if a.rapor:
        metin = rapor(a.rapor)
        (a.rapor / "rapor.md").write_text(metin + "\n", encoding="utf-8")
        print(metin)
        return 0
    calistir(a.ad, a.kaggle, a.cikti)
    return 0


if __name__ == "__main__":
    sys.exit(main())
