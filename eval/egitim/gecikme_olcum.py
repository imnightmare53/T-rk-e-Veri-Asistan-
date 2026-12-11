"""T, L250 ve Y'nin tek sunucuda paralel çalışması ve komut başına gecikme (kullanıcı kararı 2026-12-11).

Sunucu iki adaptörle ve --lora-init-without-apply ile başlatılır (diğer ayarlar oturumdakiyle aynı); her istek
adaptör ölçeğini kendisi verir ("lora": [{"id": 0, "scale": ..}, {"id": 1, "scale": ..}]): T iki ölçek 0 (uzun
istem), L250 id 0, Y id 1 (kısa istem). Bir komutun üç isteği aynı anda gönderilir.

1. Doğruluk: canlı cevabın ham metni 2026-12-11 oturum kaydındaki ham metinle karşılaştırılır (aynı istem özeti).
2. Gecikme: komut başına (a) T beklenirken = üç isteğin en geç biteni; (b) T beklenmezken = kural, L250 ve Y her
   parçada anlaşan komutlarda (kayıtlı cevaplardan, secim_simulasyonu.t_beklenmez) L250 ile Y'nin geç biteni,
   diğerlerinde (a). Kuralların planlama süresi ayrıca. Karar kümesi: tur1 + taze_tur3 (116 komut).
taze_tur3 komutları açılmaz: yalnız sayılar yazılır.

    python -m eval.egitim.gecikme_olcum --cikti <proje dışı>/gecikme.md     (sunucu 8080'de iki adaptörle açık)
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from eval.egitim.secim_simulasyonu import HAVUZLAR, Komut, t_beklenmez
from eval.egitim.tavan_analizi import GEL, GEL_DOSYALARI, OTURUM, adaylari_topla
from eval.run_experiments import ornekleri_oku
from eval.sanal_kullanici import istem_ozeti
from eval.taze_klasoru import SONUC_KLASORU, cikti_denetle, komut_yolu
from eval.taze_tur import Olcum, kaydi_oku
from nlu.yerel_model import cevap_semasi, kisa_girdi, plan_istek_govdesi, zengin_girdi

SUNUCU = "http://127.0.0.1:8080"
OLCEK = {"T": (0.0, 0.0), "L250": (1.0, 0.0), "Y": (0.0, 1.0)}


def sor(govde: dict, olcek: tuple[float, float]) -> tuple[str, float]:
    g = {**govde, "lora": [{"id": 0, "scale": olcek[0]}, {"id": 1, "scale": olcek[1]}]}
    istek = urllib.request.Request(f"{SUNUCU}/v1/chat/completions", json.dumps(g).encode("utf-8"),
                                   {"Content-Type": "application/json"})
    bas = time.perf_counter()
    with urllib.request.urlopen(istek, timeout=300) as y:
        c = json.loads(y.read().decode("utf-8"))
    return c["choices"][0]["message"].get("content") or "", time.perf_counter() - bas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m eval.egitim.gecikme_olcum")
    p.add_argument("--cikti", type=Path, default=SONUC_KLASORU / "2026-12-11_gecikme.md")
    p.add_argument("--sirali", action="store_true",
                   help="istekler sırayla (önce L250 ve Y, sonra T); -c 4096 paylaşımlı bağlamda üç istek sığmıyor")
    a = p.parse_args(argv)
    taze = komut_yolu(Path("taze_tur3.jsonl"))
    if (h := cikti_denetle(GEL_DOSYALARI + [taze], [a.cikti])):
        print(h, file=sys.stderr)
        return 2
    with urllib.request.urlopen(f"{SUNUCU}/lora-adapters", timeout=5) as y:
        adaptorler = json.loads(y.read().decode("utf-8"))
    yollar = [Path(x["path"]).name for x in adaptorler]
    assert yollar == ["adaptor_500_en_iyi.gguf", "adaptor_Y_son.gguf"], yollar
    kumeler = []
    t1 = [o for o in ornekleri_oku(GEL_DOSYALARI[3])]
    kumeler.append((t1, date(2026, 12, 6), {m: GEL / f"2026-12-11_oturum_gel_{m}" for m in OTURUM}))
    kumeler.append((ornekleri_oku(taze), date(2026, 12, 10),
                    {m: SONUC_KLASORU / f"2026-12-11_oturum_taze3_{m}" for m in OTURUM}))
    satirlar, ayni, toplam = [], {m: 0 for m in OLCEK}, 0
    havuz = ThreadPoolExecutor(3)
    for orn, bugun, klasor in kumeler:
        ad_ = adaylari_topla(orn, bugun, klasor)
        kayit = {m: kaydi_oku(klasor[m] / "model_kaydi.jsonl") for m in OTURUM}
        c = Olcum(orn, None, bugun).calistirici()
        for i, o in enumerate(orn):
            pl = c.planlayici(o.veri)
            b = time.perf_counter()
            pl.planla(o.komut)
            kural_sn = time.perf_counter() - b
            sema = cevap_semasi(pl)
            mes = {"T": zengin_girdi(pl, o.komut, o.veri), "L250": kisa_girdi(pl, o.komut, o.veri),
                   "Y": kisa_girdi(pl, o.komut, o.veri)}
            if a.sirali:
                sonuc = {m: sor(plan_istek_govdesi(mes[m], sema), OLCEK[m]) for m in ("L250", "Y", "T")}
            else:
                isler = {m: havuz.submit(sor, plan_istek_govdesi(mes[m], sema), OLCEK[m]) for m in OLCEK}
                sonuc = {m: f.result() for m, f in isler.items()}
            for m in OLCEK:
                kay = kayit[m].get(istem_ozeti(mes[m]))
                ayni[m] += kay is not None and kay["ham"] == sonuc[m][0]
            toplam += 1
            k = Komut(o, {m: ad_[m][i] for m in HAVUZLAR["T'li"]})
            sn = {m: s for m, (_, s) in sonuc.items()}
            satirlar.append({"kural": kural_sn, **sn, "bekle": not t_beklenmez(k)})
            print(f"{toplam} komut", file=sys.stderr, flush=True)
    if a.sirali:
        a_ = [r["T"] + r["L250"] + r["Y"] + r["kural"] for r in satirlar]
        b_ = [(r["T"] if r["bekle"] else 0) + r["L250"] + r["Y"] + r["kural"] for r in satirlar]
    else:
        a_ = [max(r["T"], r["L250"], r["Y"]) + r["kural"] for r in satirlar]
        b_ = [(max(r["T"], r["L250"], r["Y"]) if r["bekle"] else max(r["L250"], r["Y"])) + r["kural"]
              for r in satirlar]
    kip = "sırayla (önce L250 ve Y, sonra gerekiyorsa T)" if a.sirali else "üç istek aynı anda"
    ort = lambda x: f"{statistics.mean(x):.2f} sn (medyan {statistics.median(x):.2f}, en çok {max(x):.2f})"  # noqa: E731
    t = [f"# Gecikme: T, L250, Y tek sunucuda, {kip} (2026-12-11)", "",
         "Sunucu: aynı ayarlar (-ngl 99 -c 4096, 4 slot, --jinja --reasoning off), iki adaptör "
         "--lora-init-without-apply ile yüklü; adaptör istek başına ölçekle seçildi. Sayım kuralı açık (çözümlemede; "
         "ham metin karşılaştırmasını etkilemez). Komutlar sırayla; bir komutun istekleri: " + kip + ".", "",
         f"Komut: {toplam} (tur1 47 + taze_tur3 69). T beklenmeyen: {sum(not r['bekle'] for r in satirlar)}.", "",
         "## Doğruluk: canlı ham cevap = oturum kaydındaki ham cevap", "",
         "| model | aynı | toplam |", "|---|---|---|"]
    t += [f"| {m} | {ayni[m]} | {toplam} |" for m in OLCEK]
    t += ["", "## Komut başına süre", "", "| durum | ortalama |", "|---|---|",
          f"| T beklenirken | {ort(a_)} |",
          f"| T beklenmezken (kural, L250, Y her parçada anlaşınca T sorulmaz/beklenmez) | {ort(b_)} |",
          "", "| tek istek | ortalama |", "|---|---|"]
    t += [f"| {m} | {ort([r[m] for r in satirlar])} |" for m in ("T", "L250", "Y", "kural")]
    a.cikti.write_text("\n".join(t) + "\n", encoding="utf-8")
    print(f"yazıldı: {a.cikti}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
