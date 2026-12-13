"""Embedding deneyi, puanlama tarafı (eval/EMBEDDING_DENEYI_KARARLAR.md): K, K+R küçük, K+BGE-m3, K+Bilge.

Sütun eşleştirme düzeneği eval/sutun_deneyi.py'nin aynısıdır; yalnız anlam modeli değişir. Cümle modellerinin
vektörleri torch'lu ortamda önceden hesaplanır (eval/embedding_kodla.py) ve buradan önbellekten okunur.

Kullanım (proje ortamı):
    python eval/embedding_deneyi.py --metinler            # ayar kümesinin metinlerini yazar
    python eval/embedding_deneyi.py                       # ayar kümesi: τ ve giriş biçimi seçimi
    python eval/embedding_deneyi.py --metinler --sinama   # sınama metinleri (son ölçümden hemen önce)
    python eval/embedding_deneyi.py --sinama              # son ölçüm + karar
    python eval/embedding_deneyi.py --ayrinti K+Bilge     # ayar kümesinde örnek örnek çıktı
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from eval.anlam.model import kucuk_model, temel_model  # noqa: E402
from eval.sutun_deneyi import (ESIK_ADAYLARI, Sistem, degerlendir, ifade_temsili, mcnemar,  # noqa: E402
                               ornekleri_oku, ozet, tablo_yaz, veri_hazirla, BOYUTLAR, SONUCLAR)

ONBELLEK = KOK / "models" / "embedding"
ADAYLAR = ["K+R küçük", "K+BGE-m3", "K+Bilge"]
CUMLE_MODELLERI = {"K+BGE-m3": "bge-m3", "K+Bilge": "bilge"}
ANLAMLILIK = 0.05
GECIKME_SINIRI_MS = 300.0
LISANS = {"K+R küçük": "proje içi (KeNet + potion, önceki deney)", "K+BGE-m3": "MIT: izinli",
          "K+Bilge": "bilge-community-1.0: izinli, \"Bilge ile geliştirilmiştir\" atfı şart (Madde 2, 6)"}


def _duz(metin: str) -> str:
    return " ".join(metin.split())


class OnbellekModeli:
    """Önceden hesaplanmış cümle vektörleri. Listede olmayan metin hata verir (sessizce sıfır dönmez)."""

    def __init__(self, ad: str, kume: str):
        veri = np.load(ONBELLEK / f"{ad}_{kume}.npz", allow_pickle=False)
        self.tablo = {_duz(str(m)): v for m, v in zip(veri["metinler"], veri["vektorler"])}
        self.bilgi = json.loads((ONBELLEK / f"{ad}_{kume}.json").read_text(encoding="utf-8"))
        self.boyut_mb = self.bilgi["boyut_mb"]

    def vektor(self, ifade: str) -> np.ndarray:
        return self.tablo[_duz(ifade)]

    def benzerlik(self, a: str, b: str) -> float:
        return float(self.vektor(a) @ self.vektor(b))


def metinleri_yaz(ornekler, veriler, kume: str) -> None:
    ifadeler = {"kok": [], "yuzey": []}
    for o in ornekler:
        sozluk = veriler[o.veri].sozluk
        ifadeler["kok"].append(_duz(ifade_temsili(o.ifade, sozluk, True)))
        ifadeler["yuzey"].append(_duz(ifade_temsili(o.ifade, sozluk, False)))
    sutunlar = {d: [_duz(v.temsil[s]) for s in v.sutunlar] for d, v in sorted(veriler.items())}
    ONBELLEK.mkdir(parents=True, exist_ok=True)
    yol = ONBELLEK / f"metinler_{kume}.json"
    yol.write_text(json.dumps({"ifadeler": ifadeler, "sutunlar": sutunlar}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"{yol}: {len(ornekler)} örnek, {sum(map(len, sutunlar.values()))} sütun, {len(sutunlar)} tablo")


def sec(ad: str, model, ayar, veriler) -> tuple[float, bool]:
    """Ayar kümesinde (τ, biçim): doğruluk en yüksek; eşitlikte yüksek τ, sonra kök."""
    adaylar = [(t, kok) for kok in (True, False) for t in ESIK_ADAYLARI]

    def anahtar(x):
        t, kok = x
        return ozet(degerlendir(Sistem(ad, model=model, kok=kok), ayar, veriler, t))["dogruluk"], t, kok
    return max(adaylar, key=anahtar)


def kucuk_gecikme(model, ifadeler: list[str]) -> float:
    sureler = []
    for m in ifadeler:
        t = time.perf_counter()
        model.vektor(m)
        sureler.append(1000 * (time.perf_counter() - t))
    return statistics.median(sureler)


def gecikmeler() -> dict[str, float]:
    """Koşul (c): CPU, Gemma açık; model başına dtype'lar arasında en hızlı ortanca."""
    yol = SONUCLAR / "embedding_gecikme.jsonl"
    sistem_adi = {m: s for s, m in CUMLE_MODELLERI.items()}       # "bilge" -> "K+Bilge"
    en_iyi: dict[str, float] = {}
    if yol.exists():
        for satir in yol.read_text(encoding="utf-8").splitlines():
            d = json.loads(satir)
            if d["aygit"] == "cpu" and d["kosul"] == "gemma_acik":
                ad = sistem_adi[d["model"]]
                en_iyi[ad] = min(en_iyi.get(ad, float("inf")), d["tek_ifade_ortanca_ms"])
    return en_iyi


def karar(satirlar, gecikme_ms: dict[str, float]) -> str:
    sonuc = {ad: kay for ad, _, kay in satirlar}
    dogruluk = {ad: ozet(sonuc[ad])["dogruluk"] for ad in ADAYLAR}
    cikti = ["\n## Kapılar\n", "| Aday | Lisans | Tek ifade, CPU, Gemma açık (ms) | Geçti |", "|---|---|---|---|"]
    gecen = []
    for ad in ADAYLAR:
        ms = gecikme_ms.get(ad)
        ok = ms is not None and ms <= GECIKME_SINIRI_MS
        cikti.append(f"| {ad} | {LISANS[ad]} | {'ölçülmedi' if ms is None else f'{ms:.3g}'} | {'evet' if ok else 'HAYIR'} |")
        if ok:
            gecen.append(ad)
    cikti += ["\n## Karar (önceden yazılmış kural)\n",
              "| Karşılaştırma | yalnız 1. doğru | yalnız 2. doğru | p (McNemar) |", "|---|---|---|---|"]
    for ad in ADAYLAR:
        n01, n10, p = mcnemar(sonuc["K"], sonuc[ad])
        cikti.append(f"| K ↔ {ad} | {n01} | {n10} | {p:.3f} |")
    if not gecen:
        cikti.append("\nKapıyı geçen aday yok: seçim yapılmadı.")
        return "\n".join(cikti)
    en_iyi = max(gecen, key=lambda a: dogruluk[a])
    uygun = [en_iyi]
    for ad in gecen:
        if ad == en_iyi:
            continue
        n01, n10, p = mcnemar(sonuc[en_iyi], sonuc[ad])
        cikti.append(f"| {en_iyi} ↔ {ad} | {n01} | {n10} | {p:.3f} |")
        if not (p < ANLAMLILIK and dogruluk[ad] < dogruluk[en_iyi]):
            uygun.append(ad)
    secilen = min(uygun, key=lambda a: BOYUTLAR.get(a, 0.0))
    cikti.append(f"\nEn yüksek doğruluk (kapıyı geçenler): **{en_iyi}** (%{100 * dogruluk[en_iyi]:.1f}). Ondan anlamlı "
                 f"biçimde kötü olmayanlar: {', '.join(uygun)}. Seçilen (en küçük): **{secilen}** "
                 f"({BOYUTLAR.get(secilen, 0):.0f} MB, %{100 * dogruluk[secilen]:.1f}).")
    cikti.append("\nBu seçim **geçicidir**: 116'lık sınama kümesi 5 Aralık 2026'da önceki deneyde bir kez görüldü. "
                 "Kesin hüküm taze_tur5 ablasyonunda verilir.")
    return "\n".join(cikti)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--metinler", action="store_true", help="kodlanacak metinleri yaz ve çık")
    p.add_argument("--sinama", action="store_true", help="sınama kümesinde son ölçüm")
    p.add_argument("--ayrinti", help="bu sistemin ayar kümesindeki örnek örnek çıktısı")
    a = p.parse_args()

    ornekler = ornekleri_oku()
    ayar = [o for o in ornekler if o.kume == "ayar"]
    sinama = [o for o in ornekler if o.kume == "sinama"]
    kume = "sinama" if a.sinama else "ayar"
    veriler = {d: veri_hazirla(d) for d in {o.veri for o in (ornekler if a.sinama else ayar)}}
    if a.metinler:
        metinleri_yaz(ornekler if a.sinama else ayar, veriler, kume)
        return

    kucuk = kucuk_model(temel_model())
    modeller = {"K+R küçük": kucuk, **{s: OnbellekModeli(m, kume) for s, m in CUMLE_MODELLERI.items()}}
    BOYUTLAR.update({s: m.boyut_mb for s, m in modeller.items()})
    ms = gecikmeler()
    ms["K+R küçük"] = kucuk_gecikme(kucuk, [ifade_temsili(o.ifade, veriler[o.veri].sozluk, True) for o in ayar])

    turler = sorted({o.tur for o in ornekler}, key=lambda t: -sum(o.tur == t for o in ornekler))
    ayar_s, sinama_s, secim = [("K", None, degerlendir(Sistem("K"), ayar, veriler, 0.0))], [], {}
    if a.sinama:
        sinama_s.append(("K", None, degerlendir(Sistem("K"), sinama, veriler, 0.0)))
    for ad, model in modeller.items():
        t, kok = sec(ad, model, ayar, veriler)
        secim[ad] = (t, kok)
        s = Sistem(ad, model=model, kok=kok)
        ayar_s.append((ad, t, degerlendir(s, ayar, veriler, t)))
        if a.sinama:
            sinama_s.append((ad, t, degerlendir(s, sinama, veriler, t)))

    rapor = [f"# Embedding deneyi ({time.strftime('%Y-%m-%d %H:%M')})",
             f"Ayar: {len(ayar)} örnek · Sınama: {len(sinama)} örnek ({'ÖLÇÜLDÜ' if a.sinama else 'kilitli'}). "
             "Kararlar: eval/EMBEDDING_DENEYI_KARARLAR.md. Birincil ölçüt: sınamada ilk-1 doğruluk.",
             "\n## Ayarda seçilenler\n", "| Sistem | τ | giriş biçimi | MB |", "|---|---|---|---|"]
    for ad, (t, kok) in secim.items():
        rapor.append(f"| {ad} | {t:.2f} | {'kök' if kok else 'yüzey'} | {BOYUTLAR[ad]:.0f} |")
    for ad in CUMLE_MODELLERI:
        b = modeller[ad].bilgi
        rapor.append(f"\n{ad}: dtype {b['dtype']}, sürümler {b['surumler']}")
    rapor.append(tablo_yaz("Ayar kümesi (seçimler burada yapıldı)", ayar_s, turler))
    if a.sinama:
        rapor.append(tablo_yaz("SINAMA kümesi (son ölçüm; 5 Aralık'ta bir kez görüldü)", sinama_s, turler))
        for kaynak in ("kullanici", "gelistirici"):
            alt = [(ad, e, [k for k in kay if k["ornek"].kaynak == kaynak]) for ad, e, kay in sinama_s]
            rapor.append(tablo_yaz(f"SINAMA kümesi, yalnız {kaynak} örnekleri", alt, turler))
        rapor.append(karar(sinama_s, ms))
    metin = "\n".join(rapor)
    print(metin)
    SONUCLAR.mkdir(exist_ok=True)
    (SONUCLAR / f"embedding_deneyi_{kume}.md").write_text(metin, encoding="utf-8")

    if a.ayrinti:
        ad, _, kayitlar = next(x for x in ayar_s if x[0] == a.ayrinti)
        print(f"\n## Ayrıntı: {ad}")
        for k in kayitlar:
            o = k["ornek"]
            print(f"{'✓' if k['dogru'] else '✗'} {o.veri[:18]:<18} {o.ifade:<22} beklenen={o.beklenen or '-'} "
                  f"tahmin={k['tahmin'] or '-'}  sıra={k['sira']}  [{o.tur}]")


if __name__ == "__main__":
    main()
