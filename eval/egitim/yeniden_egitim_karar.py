"""Yeniden eğitim deneyinin karar kuralları (DONDURMA.md "Yeniden eğitim deneyi ön kaydı", karar 2026-12-10).

Girdi: eval.taze_tur ölçüm klasörlerinin komutlar.jsonl dosyaları (her biri bir model kaydından hesaplanmış):
  geliştirme (381 + tur1, 428 komut) ve taze_tur3 (69 komut) için T, L250, Y.
Çıktı: yalnız sayılar (komut metni yazılmaz; taze_tur3 dosyası açılmaz, satırları programla sayılır).

Kurallar (ön kayıttaki sırayla):
  Ana ölçüt   tur1 + taze_tur3, cevaplanmalı (39 + 63), yalnız model, ilk planda doğru; Y ile L250 McNemar (tam,
              iki yönlü, α = 0,05); birleşik ana sayı, setler ayrıca; T karşılaştırmasız.
  381 ölçütü  L250 eğitiminde geçen 157 komut (eğitim dosyasının kaynak alanı: dosya:satır) raporlanır, test
              edilmez; geçmeyen 208 cevaplanmalı komutta McNemar p < 0,05 ve kayıp > kazanç ise tutmamış.
  Devam       1. ana ölçütte Y ≥ L250; 2. 208 ölçütü tutmuş; 3a. kademeli uyarısız yanlış (tüm komutlar, süzgeçli =
              ana sınıf) Y ≤ L250; 3b. yalnız model şemaya aykırı cevap (tüm komutlar) Y ≤ L250; 4. taze_tur3'te
              tek başına (yalnız model, ilk) Y ≥ L250.
  İddia       ana ölçütte Y > L250, p < 0,05 ve 208 ölçütü tutmuş; değilse "eğilim".
  Ana sistem  kademeli T ile Y; sanal kullanıcı (a) başarısı (doğru, 0 ya da 1 tık; cevaplanmalı komutlar) Y > T;
              koşullar: kademeli uyarısız yanlış Y ≤ T; soru oranı (tüm komutlar) Y ≤ %40 ve Y − T ≤ 5 puan;
              taze_tur3'te sanal başarı Y ≥ T; Y devam kuralını geçmiş. McNemar sanal başarıda (anlamsızsa "eğilim").

    python -m eval.egitim.yeniden_egitim_karar --gelistirme T=<klasör> L250=<klasör> Y=<klasör> \\
        --taze T=<klasör> L250=<klasör> Y=<klasör> --cikti <proje dışı klasör>/karar.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MODEL = "yalnız model (zengin girdi)"
KADEMELI = "**kademeli (ana)**"
SANAL = "a (gerçekçi, ana)"
TUR1 = "gelistirme_tur1"
GELISTIRME_381 = ("gelistirme_sablon", "gelistirme_elle", "gelistirme_kullanici")
EGITIM_L250 = Path("C:/Users/Tunahan/yerel_modeller/egitim/tam/egitim.jsonl")
PUANLAMA = ("Puanlama kipi: eval.taze_tur komut başına sonuçları (sonuç eşdeğerliği, eval/metrics.py Degerlendirici; "
            "json_schema kısıtlı; model onarımı kapalı; ret nedeni sayılmaz, anlamamalı komutta ret = plan da seçenek de "
            "yok; yalnız modelde okunamayan cevap ret sayılmaz). Sanal kullanıcı başarısı: politika a, doğru 0 ya da 1 "
            "tıkla, cevaplanmalı komutlar (anlamamalılar ayrı). Şemaya aykırı cevap: plan kurulamadı ya da 400 jetonda "
            "kesildi (sunucu hatası ayrı, kurala girmez); payda tüm komutlar.")
# Doğrulama 2026-12-11: adaptor_500/en_iyi yeniden dönüştürüldü, sha256 adaptor_500_en_iyi.gguf ile aynı (941ed9eb…);
# en_iyi = adım 250 (adaptor_500/rapor.json en_iyi.adim; safetensors 20:58 = dogrulama/adim_250.jsonl).
L250_NOTU = ("L250 dosyası: adaptor_500_en_iyi.gguf. Adındaki 500, eğitimin toplam adım sayısıdır; dosya 250. adımın "
             "ağırlıkları (eğitim raporunda en iyi adım 250; en_iyi kaydı yeniden dönüştürüldü, sha256 birebir aynı "
             "941ed9eb…; 500. adımın dosyası adaptor_500_son.gguf, cfb7d481…, burada kullanılmadı).")


def oku(klasor: Path) -> dict[tuple, dict]:
    satirlar = [json.loads(s) for s in (klasor / "komutlar.jsonl").read_text(encoding="utf-8").splitlines() if s]
    if satirlar and ("set" not in satirlar[0] or "model_hata" not in satirlar[0]):
        raise SystemExit(f"{klasor}: komutlar.jsonl eski biçimde (set/model_hata yok); kayıttan yeniden hesaplayın")
    return {(d["set"], d["veri"], d["satir"]): d for d in satirlar}


def gorulen_157(yol: Path = EGITIM_L250) -> set[tuple[str, int]]:
    """L250'nin eğitiminde geçen geliştirme komutları: (set, satır)."""
    sonuc = set()
    for s in yol.read_text(encoding="utf-8").splitlines():
        k = json.loads(s)["kaynak"]
        if k.startswith("gelistirme"):
            dosya, satir = k.split(":")
            sonuc.add((Path(dosya).stem, int(satir)))
    return sonuc


def mcnemar(a: list[bool], b: list[bool]) -> tuple[int, int, float]:
    from scipy.stats import binomtest
    ya = sum(x and not y for x, y in zip(a, b))
    yb = sum(y and not x for x, y in zip(a, b))
    return ya, yb, (binomtest(ya, ya + yb, 0.5).pvalue if ya + yb else 1.0)


def yuzde(a: int, n: int) -> str:
    return f"{a}/{n} (%{100 * a / n:.1f})" if n else "-"


class Kume:
    """Aynı komutlar üzerinde üç modelin satırları (anahtar sırası T'ninki)."""

    def __init__(self, modeller: dict[str, dict[tuple, dict]], secici) -> None:
        anahtarlar = [k for k in modeller["T"] if secici(k, modeller["T"][k])]
        for ad, m in modeller.items():
            eksik = [k for k in anahtarlar if k not in m]
            if eksik:
                raise SystemExit(f"{ad}: {len(eksik)} komut eksik")
        self.m, self.k = modeller, anahtarlar

    def deger(self, ad: str, f) -> list:
        return [f(self.m[ad][k]) for k in self.k]

    def cevaplanmali(self) -> "Kume":
        return self.alt(lambda k, d: not d["anlamamali"])

    def alt(self, secici) -> "Kume":
        y = object.__new__(Kume)
        y.m, y.k = self.m, [k for k in self.k if secici(k, self.m["T"][k])]
        return y


ilk_model = lambda d: d[MODEL]["ilk"]                                         # noqa: E731
sessiz = lambda d: d[KADEMELI]["sinif"] == "sessiz_yanlis"                    # noqa: E731
# Şemaya aykırı cevap (kullanıcı kararı 2026-12-11): plan kurulamadı (şemaya aykırı alan, geçersiz JSON) ya da
# 400 jetonda kesildi; gerçek sunucu hataları (bağlantı, çökme) kurala girmez, ayrı raporlanır. Payda: tüm komutlar.
sema = lambda d: d["model_hata"] in ("sema", "kesik")                         # noqa: E731
sunucu = lambda d: d["model_hata"] == "sunucu"                                # noqa: E731
soru = lambda d: d[KADEMELI]["soru"]                                          # noqa: E731
sanal_basari = lambda d: d["sanal"][SANAL] in ("dogru_0", "dogru_1")          # noqa: E731


def karar(gel: dict[str, Path], taze: dict[str, Path], egitim: Path = EGITIM_L250,
          eski_gel: dict[str, Path] | None = None, eski_taze: dict[str, Path] | None = None) -> str:
    G = {ad: oku(k) for ad, k in gel.items()}
    Z = {ad: oku(k) for ad, k in taze.items()}
    birlesik = {ad: {**{k: v for k, v in G[ad].items() if k[0] == TUR1}, **Z[ad]} for ad in G}
    ana = Kume(birlesik, lambda k, d: True)                  # tur1 + taze_tur3, bütün komutlar
    tur1 = ana.alt(lambda k, d: k[0] == TUR1)
    tz = ana.alt(lambda k, d: k[0] != TUR1)
    gel381 = Kume(G, lambda k, d: k[0] in GELISTIRME_381)
    gorulen = gorulen_157(egitim)
    gor = gel381.cevaplanmali().alt(lambda k, d: (k[0], k[2]) in gorulen)
    gormeyen = gel381.cevaplanmali().alt(lambda k, d: (k[0], k[2]) not in gorulen)

    t = ["# Yeniden eğitim deneyi: karar kuralları (DONDURMA.md ön kaydı, 2026-12-10)", "", PUANLAMA, "", L250_NOTU, "",
         f"Komutlar: tur1 {len(tur1.k)} (cevaplanmalı {len(tur1.cevaplanmali().k)}), taze_tur3 {len(tz.k)} "
         f"(cevaplanmalı {len(tz.cevaplanmali().k)}); 381: cevaplanmalı {len(gel381.cevaplanmali().k)} = L250 "
         f"eğitiminde geçen {len(gor.k)} + geçmeyen {len(gormeyen.k)}.", ""]

    # --- ana ölçüt
    t += ["## Ana ölçüt: yalnız model, ilk planda doğru (cevaplanmalı)", "",
          "| küme | T | L250 | Y | Y'nin düzelttiği (L250 yanlış, Y doğru) | Y'nin bozduğu (L250 doğru, Y yanlış) | p (Y-L250) |", "|---|---|---|---|---|---|---|"]
    sonuc = {}
    for ad, k in (("**tur1 + taze_tur3 (ana)**", ana), ("tur1", tur1), ("taze_tur3", tz)):
        c = k.cevaplanmali()
        v = {m: c.deger(m, ilk_model) for m in ("T", "L250", "Y")}
        ya, yl, p = mcnemar(v["Y"], v["L250"])
        sonuc[ad] = (sum(v["Y"]), sum(v["L250"]), p)
        n = len(c.k)
        t.append(f"| {ad} | {yuzde(sum(v['T']), n)} | {yuzde(sum(v['L250']), n)} | {yuzde(sum(v['Y']), n)} | "
                 f"{ya} | {yl} | {p:.3f} |")
    y_ana, l_ana, p_ana = sonuc["**tur1 + taze_tur3 (ana)**"]
    y_tz, l_tz, _ = sonuc["taze_tur3"]

    # --- 381
    t += ["", "## 381 geliştirme komutu: yalnız model, ilk planda doğru (Y ile L250)", "",
          "| parça | L250 | Y | Y'nin düzelttiği (L250 yanlış, Y doğru) | Y'nin bozduğu (L250 doğru, Y yanlış) | p |", "|---|---|---|---|---|---|"]
    olcut208 = True
    for ad, c in (("L250 eğitiminde geçen (raporlanır, test edilmez)", gor), ("**geçmeyen (ölçüt)**", gormeyen)):
        y, l = c.deger("Y", ilk_model), c.deger("L250", ilk_model)
        ya, yl, p = mcnemar(y, l)
        t.append(f"| {ad} ({len(c.k)}) | {yuzde(sum(l), len(c.k))} | {yuzde(sum(y), len(c.k))} | {ya} | {yl} | {p:.3f} |")
        if c is gormeyen:
            olcut208 = not (p < 0.05 and yl > ya)
            k208 = (ya, yl, p)
    t += ["", f"208 ölçütü (anlamlı kayıp yok): **{'tuttu' if olcut208 else 'TUTMADI'}**"]

    # --- devam kuralı
    s = {m: sum(ana.deger(m, sessiz)) for m in ("T", "L250", "Y")}
    e = {m: sum(ana.deger(m, sema)) for m in ("T", "L250", "Y")}
    kosullar = [
        ("1. ana ölçütte Y ≥ L250", f"{y_ana} / {l_ana}", y_ana >= l_ana),
        ("2. 208 görülmemiş komutta anlamlı kayıp yok", f"düzeltilen {k208[0]}, bozulan {k208[1]}, p = {k208[2]:.3f}",
         olcut208),
        (f"3a. kademeli uyarısız yanlış (tüm {len(ana.k)} komut) Y ≤ L250", f"{s['Y']} / {s['L250']}",
         s["Y"] <= s["L250"]),
        (f"3b. yalnız model şemaya aykırı cevap (tüm {len(ana.k)} komut) Y ≤ L250", f"{e['Y']} / {e['L250']}",
         e["Y"] <= e["L250"]),
        ("4. taze_tur3'te tek başına Y ≥ L250", f"{y_tz} / {l_tz}", y_tz >= l_tz)]
    devam = all(k[2] for k in kosullar)
    t += ["", "## Devam kuralı (Y, L250'nin yerini alır mı)", "", "| koşul | sayı (Y / L250) | geçti mi |", "|---|---|---|"]
    t += [f"| {a} | {b} | {'geçti' if c else 'KALDI'} |" for a, b, c in kosullar]
    t += ["", f"Devam: **{'Y' if devam else 'L250 kalır'}**. (T için: uyarısız yanlış {s['T']}, şemaya aykırı "
              f"{e['T']}.)"]
    ik = [("Y > L250 (ana ölçüt)", f"{y_ana} / {l_ana}", y_ana > l_ana),
          ("McNemar p < 0,05 (ana ölçüt)", f"p = {p_ana:.3f}", p_ana < 0.05),
          ("208 ölçütü tutmuş", f"düzeltilen {k208[0]}, bozulan {k208[1]}, p = {k208[2]:.3f}", olcut208)]
    iddia = all(k[2] for k in ik)
    t += ["", "## İddia kuralı (raporda \"Y daha iyi\" demek için)", "", "| koşul | sayı | geçti mi |", "|---|---|---|"]
    t += [f"| {a} | {b} | {'geçti' if c else 'KALDI'} |" for a, b, c in ik]
    t += ["", f"İddia: **{'Y daha iyi (anlamlı)' if iddia else ('eğilim (Y önde, anlamlı değil)' if y_ana > l_ana else 'iddia yok')}**"]

    # --- ana sistem
    c = ana.cevaplanmali()
    b = {m: c.deger(m, sanal_basari) for m in ("T", "Y")}
    ya, yt, p = mcnemar(b["Y"], b["T"])
    sr = {m: sum(ana.deger(m, soru)) for m in ("T", "Y")}
    n = len(ana.k)
    oran = {m: sr[m] / n for m in sr}
    tzc = tz.cevaplanmali()
    btz = {m: sum(tzc.deger(m, sanal_basari)) for m in ("T", "Y")}
    ak = [("Y devam kuralını geçti", "", devam),
          ("sanal kullanıcı başarısı Y > T", f"{sum(b['Y'])} / {sum(b['T'])} ({len(c.k)})", sum(b["Y"]) > sum(b["T"])),
          ("kademeli uyarısız yanlış Y ≤ T", f"{s['Y']} / {s['T']}", s["Y"] <= s["T"]),
          ("soru oranı Y ≤ %40", f"{yuzde(sr['Y'], n)}", oran["Y"] <= 0.40),
          ("soru oranı Y − T ≤ 5 puan", f"{100 * (oran['Y'] - oran['T']):+.1f} puan (T {yuzde(sr['T'], n)})",
           oran["Y"] - oran["T"] <= 0.05 + 1e-12),
          ("taze_tur3'te sanal başarı Y ≥ T", f"{btz['Y']} / {btz['T']} ({len(tzc.k)})", btz["Y"] >= btz["T"])]
    secim = all(k[2] for k in ak)
    t += ["", "## Ana sistem seçimi (kademeli T ile Y; tur1 + taze_tur3)", "", "| koşul | Y / T | tuttu mu |",
          "|---|---|---|"]
    t += [f"| {a} | {b_} | {'evet' if c_ else 'HAYIR'} |" for a, b_, c_ in ak]
    t += ["", f"McNemar (sanal başarı, Y-T): Y'nin düzelttiği (T yanlış, Y doğru) {ya}, bozduğu (T doğru, Y yanlış) {yt}, p = {p:.3f}"
              + ("" if p < 0.05 else " (anlamlı değil: raporda \"eğilim\")"),
          "", f"Ana sistem: **{'Y' if secim else 'T kalır'}**"]

    # --- yan ölçütler
    t += ["", "## Yan ölçütler (tur1 + taze_tur3)", "",
          "| model | yalnız model ilk | kademeli ilk | kademeli ilk 2 | sanal a başarı | kademeli uyarısız yanlış | "
          "soru | anlamamalı ret: yalnız model / kademeli | şemaya aykırı (kesik dahil) | sunucu hatası |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    an = ana.alt(lambda k, d: d["anlamamali"])
    for m in ("T", "L250", "Y"):
        t.append(f"| {m} | {yuzde(sum(c.deger(m, ilk_model)), len(c.k))} | "
                 f"{yuzde(sum(c.deger(m, lambda d: d[KADEMELI]['ilk'])), len(c.k))} | "
                 f"{yuzde(sum(c.deger(m, lambda d: d[KADEMELI]['ilk2'])), len(c.k))} | "
                 f"{yuzde(sum(c.deger(m, sanal_basari)), len(c.k))} | {yuzde(sum(ana.deger(m, sessiz)), n)} | "
                 f"{yuzde(sum(ana.deger(m, soru)), n)} | "
                 f"{sum(an.deger(m, lambda d: d[MODEL]['sinif'] == 'dogru'))} / "
                 f"{sum(an.deger(m, lambda d: d[KADEMELI]['sinif'] == 'dogru'))} ({len(an.k)}) | "
                 f"{sum(ana.deger(m, sema))} | {sum(ana.deger(m, sunucu))} |")
    if eski_gel is not None:
        t += eski_t_bolumu(G, {ad: oku(k) for ad, k in eski_gel.items()}, egitim)
    if eski_taze is not None:
        EZ = {ad: oku(k) for ad, k in eski_taze.items()}
        EG = {ad: oku(k) for ad, k in eski_gel.items()} if eski_gel else None
        t += ["", "## Ana ölçüt, eski kayıtlardan (karar için KULLANILMAZ; DONDURMA.md ayar aynılığı kontrolü)", "",
              "T'nin eski kayıtları bugünkü ayarlarla tekrar edilemedi (geliştirme: eski şema; taze_tur3: 19/69 farklı).",
              "", "| küme | T (eski kayıt) | L250 (eski kayıt) |", "|---|---|---|"]
        for ad, kume in (("taze_tur3", EZ), ("tur1", {a: {k: v for k, v in EG[a].items() if k[0] == TUR1}
                                                       for a in EG} if EG else None)):
            if kume is None:
                continue
            c = Kume({**kume, "Y": kume["L250"]}, lambda k, d: not d["anlamamali"])
            t.append(f"| {ad} | {yuzde(sum(c.deger('T', ilk_model)), len(c.k))} | "
                     f"{yuzde(sum(c.deger('L250', ilk_model)), len(c.k))} |")
    return "\n".join(t)


# Eski şemalı T cevaplarına dayanan önceki sonuçlar (kullanıcı isteği 2026-12-11): ilk raporlandıkları biçimde
# (eski ölçüt/kod; notlar 2026-12-10), yanlarında aynı karşılaştırma eski kayıtlardan bugünkü kodla ve yeni oturumla.
ONCEKI = {"381 cevaplanmalı (365)": "292 -> 312; düzelttiği 40, bozduğu 20; p=.013",
          "L250 eğitiminde geçen (157)": "135 -> 140; düzelttiği 12, bozduğu 7",
          "geçmeyen (208)": "157 -> 172; düzelttiği 28, bozduğu 13; p=.028",
          "geçmeyen, tablosu eğitimde olmayan": "(191) 149 -> 160; p=.090 (düzelten/bozan notlarda yok)",
          "tur1 (39)": "19 -> 19"}


def eski_t_bolumu(G: dict, E: dict, egitim: Path) -> list[str]:
    gorulen = gorulen_157(egitim)
    tablolar = {Path(json.loads(s)["veri"]).name for s in egitim.read_text(encoding="utf-8").splitlines() if s}
    parcalar = [("381 cevaplanmalı (365)", lambda k, d: k[0] in GELISTIRME_381),
                ("L250 eğitiminde geçen (157)", lambda k, d: k[0] in GELISTIRME_381 and (k[0], k[2]) in gorulen),
                ("geçmeyen (208)", lambda k, d: k[0] in GELISTIRME_381 and (k[0], k[2]) not in gorulen),
                ("geçmeyen, tablosu eğitimde olmayan", lambda k, d: k[0] in GELISTIRME_381
                 and (k[0], k[2]) not in gorulen and Path(k[1]).name not in tablolar),
                ("tur1 (39)", lambda k, d: k[0] == TUR1)]
    t = ["", "## Eski şemalı T'ye dayanan önceki sonuçlar: L250 ile T, yalnız model, ilk planda doğru", "",
         "Önceki geliştirme ölçümlerinde T'nin cevapları kapsam genişletmesinden (2026-12-08) önceki şemayla "
         "üretilmişti (DONDURMA.md, ayar aynılığı kontrolü). Raporda **yeni oturumun** sayıları kullanılır; eskiler "
         "yalnız karşılaştırma için. Her hücrede L250'nin T'ye göre düzelttiği (T yanlış, L250 doğru) ve bozduğu "
         "(T doğru, L250 yanlış) komut sayısı; McNemar p bu iki sayıdan.", "",
         "| parça | önce raporlanan (T -> L250) | eski kayıtlar, bugünkü kod: T -> L250 | "
         "**yeni oturum: T -> L250** |", "|---|---|---|---|"]
    for ad, sec in parcalar:
        hucre = []
        for M in (E, G):
            c = Kume({"T": M["T"], "L250": M["L250"], "Y": M["L250"]}, sec).cevaplanmali()
            tv, lv = c.deger("T", ilk_model), c.deger("L250", ilk_model)
            ya, yt, p = mcnemar(lv, tv)
            hucre.append(f"({len(c.k)}) {sum(tv)} -> {sum(lv)}; düzelttiği {ya}, bozduğu {yt}; p={p:.3f}")
        t.append(f"| {ad} | {ONCEKI[ad]} | {hucre[0]} | **{hucre[1]}** |")
    t += ["", "Önce raporlanan sayılar eski ölçütle (sonuç eşdeğerliği öncesi, 2026-12-10 öğlen) hesaplanmıştı; "
          "orta sütun aynı eski kayıtları bugünkü ölçüt ve kodla verir (fark ölçütten ve aradaki tur değişikliklerinden), "
          "sağ sütun yeni oturumun cevaplarıyla."]
    return t


def _ciftler(degerler: list[str], adlar=("T", "L250", "Y")) -> dict[str, Path]:
    d = dict(x.split("=", 1) for x in degerler)
    if set(d) != set(adlar):
        raise SystemExit(" ve ".join(a + "=" for a in adlar) + " verilmeli")
    from eval.taze_klasoru import sonuc_yolu
    return {k: sonuc_yolu(Path(v)) for k, v in d.items()}


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m eval.egitim.yeniden_egitim_karar")
    p.add_argument("--gelistirme", nargs=3, required=True)
    p.add_argument("--taze", nargs=3, required=True)
    p.add_argument("--cikti", type=Path, required=True, help="proje dışında (taze girdi)")
    p.add_argument("--eski-gelistirme", nargs=2, help="T=<klasör> L250=<klasör>: eski kayıtlar (yalnız karşılaştırma)")
    p.add_argument("--eski-taze", nargs=2, help="T=<klasör> L250=<klasör>: eski kayıtlar (yalnız karşılaştırma)")
    a = p.parse_args(argv)
    from eval.taze_klasoru import KOK
    if KOK in a.cikti.resolve().parents:
        print("Taze girdili rapor proje dışına yazılır (taze_testler/sonuclar/).", file=sys.stderr)
        return 2
    eski = lambda x: _ciftler(x, ("T", "L250")) if x else None          # noqa: E731
    metin = karar(_ciftler(a.gelistirme), _ciftler(a.taze), EGITIM_L250, eski(a.eski_gelistirme), eski(a.eski_taze))
    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    a.cikti.write_text(metin + "\n", encoding="utf-8")
    print(metin)
    return 0


if __name__ == "__main__":
    sys.exit(main())
