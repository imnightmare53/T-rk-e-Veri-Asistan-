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
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from eval.anlam.model import kucuk_model, temel_model  # noqa: E402
from eval.sutun_deneyi import (ESIK_ADAYLARI, ZAYIF_ESIK, Sistem, degerlendir, ifade_temsili,  # noqa: E402
                               kural_puanlari, mcnemar, ornekleri_oku, ozet, tablo_yaz, veri_hazirla,
                               BOYUTLAR, SONUCLAR)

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

    def __init__(self, ad: str, kume: str, ek: str = ""):
        veri = np.load(ONBELLEK / f"{ad}_{kume}{ek}.npz", allow_pickle=False)
        self.tablo = {_duz(str(m)): v for m, v in zip(veri["metinler"], veri["vektorler"])}
        self.bilgi = json.loads((ONBELLEK / f"{ad}_{kume}{ek}.json").read_text(encoding="utf-8"))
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


def damga() -> str:
    """Raporu üreten kodun commit kimliği; deney kodunda commit'lenmemiş değişiklik varsa belirtilir."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=KOK, capture_output=True, text=True).stdout.strip()
    kirli = git("status", "--porcelain", "--", "eval/embedding_deneyi.py", "eval/embedding_kodla.py",
                "eval/sutun_deneyi.py", "eval/anlam", "nlu", "data")
    return f"Kod: commit `{git('rev-parse', 'HEAD')[:12]}`" + (" (+ commit'lenmemiş değişiklik)" if kirli else "")


def sayilar(satirlar) -> str:
    cikti = ["\n## Sayılarla\n", "| Sistem | Doğru / örnek | Yanlış alarm / karşılığı olmayan |", "|---|---|---|"]
    for ad, _, kay in satirlar:
        neg = [k for k in kay if not k["ornek"].beklenen]
        cikti.append(f"| {ad} | {sum(k['dogru'] for k in kay)} / {len(kay)} | "
                     f"{sum(k['tahmin'] is not None for k in neg)} / {len(neg)} |")
    return "\n".join(cikti)


def tani(model, ornekler, veriler, esik: float, kok: bool, kayit: list[dict], k_kayit: list[dict]) -> dict:
    """Modelin kaç örnekte devreye girdiği: kurallar zayıf (en iyi ≤ 0,5) -> modele sorulur; sorulanlarda
    eşiği geçen sütun çıktı mı; ilk tahmin K'ninkinden farklı mı."""
    soruldu, katki, sifir, en_yuksekler = 0, 0, 0, []
    for o in ornekler:
        veri = veriler[o.veri]
        if max(kural_puanlari(o.ifade, veri.sozluk).values(), default=0.0) > ZAYIF_ESIK:
            continue
        soruldu += 1
        v = model.vektor(ifade_temsili(o.ifade, veri.sozluk, kok))
        if not np.any(v):
            sifir += 1
        b = [float(v @ model.vektor(veri.temsil[s])) for s in veri.sutunlar]
        en_yuksekler.append(max(b))
        katki += max(b) >= esik
    degisti = sum(x["tahmin"] != y["tahmin"] for x, y in zip(kayit, k_kayit))
    return {"soruldu": soruldu, "katki": katki, "degisti": degisti, "sifir": sifir,
            "ortanca": statistics.median(en_yuksekler) if en_yuksekler else float("nan")}


def tani_yaz(baslik: str, tanilar: dict[str, dict], esikler: dict[str, float], n: int) -> str:
    cikti = [f"\n## {baslik}\n",
             "| Sistem | τ | Modele soruldu (kurallar zayıf) | Eşiği geçen sütun çıktı | İlk tahmin K'den farklı | "
             "Sıfır vektör (bilinmeyen kelime) | Sorulanlarda en yüksek benzerlik, ortanca |",
             "|---|---|---|---|---|---|---|"]
    for ad, d in tanilar.items():
        cikti.append(f"| {ad} | {esikler[ad]:.2f} | {d['soruldu']} / {n} | {d['katki']} | {d['degisti']} | "
                     f"{d['sifir']} | {d['ortanca']:.3f} |")
    return "\n".join(cikti)


def esik_egrisi(modeller, secim, ayar, veriler) -> str:
    adlar = list(modeller)
    cikti = ["\n## Ayar doğruluğu, τ'ya göre (seçilen giriş biçimiyle; seçilen τ kalın)\n",
             "| τ | " + " | ".join(f"{a} ({'kök' if secim[a][1] else 'yüzey'})" for a in adlar) + " |",
             "|---|" + "---|" * len(adlar)]
    for t in ESIK_ADAYLARI:
        hucre = []
        for a in adlar:
            d = 100 * ozet(degerlendir(Sistem(a, model=modeller[a], kok=secim[a][1]), ayar, veriler, t))["dogruluk"]
            hucre.append(f"**{d:.1f}**" if abs(t - secim[a][0]) < 1e-9 else f"{d:.1f}")
        cikti.append(f"| {t:.2f} | " + " | ".join(hucre) + " |")
    return "\n".join(cikti)


def cpu_karsilastir(sinama, veriler, secim, bf16_kayit) -> str | None:
    """Bilge, sınamada CPU float32 vektörleriyle; ayarda (bfloat16 ile) seçilen τ ve biçim. Yalnız tahminlerin
    bfloat16 ile aynı olup olmadığı raporlanır; hiçbir seçime girmez."""
    if not (ONBELLEK / "bilge_sinama_cpu_float32.npz").exists():
        return None
    model = OnbellekModeli("bilge", "sinama", "_cpu_float32")
    t, kok = secim["K+Bilge"]
    kay = degerlendir(Sistem("K+Bilge cpu", model=model, kok=kok), sinama, veriler, t)
    farkli = [(x, y) for x, y in zip(bf16_kayit, kay) if x["tahmin"] != y["tahmin"]]
    sira_farkli = sum(x["sira"] != y["sira"] for x, y in zip(bf16_kayit, kay))
    cikti = ["\n## Bilge: CPU float32 ile bfloat16 tahminleri (sınama; seçime girmez)\n",
             f"τ = {t:.2f}, biçim {'kök' if kok else 'yüzey'} (ayarda bfloat16 ile seçilenler). "
             f"İlk tahmini aynı: **{len(kay) - len(farkli)} / {len(kay)}**; ilk 3 sıralaması aynı: "
             f"{len(kay) - sira_farkli} / {len(kay)}."]
    for x, y in farkli:
        cikti.append(f"- {x['ornek'].veri}: \"{x['ornek'].ifade}\": bfloat16 {x['tahmin'] or '-'}, "
                     f"float32 {y['tahmin'] or '-'}")
    return "\n".join(cikti)


def degisim_notu(k_kayit, b_kayit) -> str:
    """Bilge'nin kuralların ilk tahminini değiştirdiği örnekler: düzeltti / bozdu / yanlış kaldı."""
    ch = [(k, b) for k, b in zip(k_kayit, b_kayit) if k["tahmin"] != b["tahmin"]]
    duzeltti = sum((not k["dogru"]) and b["dogru"] for k, b in ch)
    bozdu = sum(k["dogru"] and not b["dogru"] for k, b in ch)
    kaldi = sum((not k["dogru"]) and not b["dogru"] for k, b in ch)
    return (f"Bilge {len(ch)} örnekte kuralların cevabını değiştirdi: {duzeltti}'ünde yanlışı düzeltti, "
            f"{bozdu}'inde doğruyu bozdu, {kaldi}'sinde yanlış kaldı.")


BGE_ESIK_NOTU = ("BGE-m3'ün eşiği: ayarda τ = 0,75 ve 0,80 aynı doğruluğu verdi (%73,8). Eşitlikte yüksek τ'nun "
                 "seçilmesi kuralı ölçümden önce yazılmıştı (kararlar belgesi, commit 9dbc1f6: \"eşitlikte yüksek τ\"); "
                 "0,80 bu kuralla seçildi. 0,75 sınamada denenmedi.")


def yakin_aday_notu(sinama, veriler, secim, ek: str = "", ad: str = "bfloat16") -> list[tuple]:
    """Bilge'nin en yüksek iki sütun benzerliği arasındaki fark (yalnız kurallar zayıfken, eşiği geçenlerde)."""
    model = OnbellekModeli("bilge", "sinama", ek)
    t, kok = secim["K+Bilge"]
    sonuc = []
    for o in sinama:
        v = veriler[o.veri]
        if max(kural_puanlari(o.ifade, v.sozluk).values(), default=0.0) > ZAYIF_ESIK:
            continue
        q = model.vektor(ifade_temsili(o.ifade, v.sozluk, kok))
        b = sorted(((float(q @ model.vektor(v.temsil[s])), s) for s in v.sutunlar), reverse=True)
        if b[0][0] >= t:
            sonuc.append((o, b[0], b[1]))
    return sonuc


def koordinat_notu(sinama, veriler, secim) -> str:
    satirlar = []
    for ek, ad in (("", "bfloat16"), ("_cpu_float32", "float32")):
        if not (ONBELLEK / f"bilge_sinama{ek}.npz").exists():
            continue
        for o, (b1, s1), (b2, s2) in yakin_aday_notu(sinama, veriler, secim, ek, ad):
            if o.ifade == "koordinat":
                satirlar.append(f"{ad}: {s1} {b1:.4f}, {s2} {b2:.4f} (fark {b1 - b2:.4f})")
    if not satirlar:
        return ""
    return ("\n## Yakın adaylar: kullanıcıya sorma gerekçesi\n\n"
            "\"koordinat\" (raylı sistem tablosu; beklenen latitude ya da longitude, tür: belirsiz) örneğinde Bilge'nin "
            "iki adayı neredeyse eşit: " + "; ".join(satirlar) + ". Veri türü değişince ilk aday yer değiştirdi "
            "(CPU float32 karşılaştırmasındaki tek fark). Bu kadar küçük bir farkla verilen ilk tahmin rastlantıdır; "
            "iki aday çok yakınken sistemin seçmek yerine kullanıcıya sorması gerekir (sütun eşleştiricinin "
            "belirsizlik farkı 0,15; buradaki fark bunun yüzde birinden de küçük). İlk-1 ölçütü bu örnekte iki "
            "cevabı da doğru sayar.")


ILK_CALISTIRMA_NOTU = ("Not: bu raporun ilk üretimi (kod commit 1307c42) gecikme kapısındaki model adı eşleme "
                       "hatası yüzünden BGE-m3 ve Bilge'yi \"ölçülmedi\" sayıp eledi ve K+R küçük'ü seçti; hata "
                       "641dd10'da düzeltildi, doğruluk sayıları değişmedi.")


def gecikme_yaz(kucuk_ms: float) -> str:
    cikti = ["\n## Gecikme (ayar kümesinin ifadeleri; ilk 5 ısınma)\n",
             "| Model | Aygıt | dtype | Gemma | Yükleme (sn) | Tek ifade ortanca (ms) | p90 (ms) | "
             "Bir tablonun sütunları, ortanca (ms) |", "|---|---|---|---|---|---|---|---|"]
    yol = SONUCLAR / "embedding_gecikme.jsonl"
    satirlar = [json.loads(s) for s in yol.read_text(encoding="utf-8").splitlines()] if yol.exists() else []
    for d in sorted(satirlar, key=lambda d: (d["model"], d["aygit"], d["kosul"], d["dtype"])):
        cikti.append(f"| {d['model']} | {d['aygit']} | {d['dtype']} | {'açık' if d['kosul'] == 'gemma_acik' else 'kapalı'} "
                     f"| {d['yukleme_sn']} | {d['tek_ifade_ortanca_ms']} | {d['tek_ifade_p90_ms']} "
                     f"| {d['tablo_sutunlari_ortanca_ms']} |")
    cikti.append(f"| K+R küçük | cpu | float32 | kapalı | – | {kucuk_ms:.3g} | – | – |")
    cikti.append("\nÖlçüm sırasında Ollama'da yüklü model yoktu (sunucu günlüğünde 10:25'ten sonra model yükleme "
                 "ya da üretim isteği yok; görev listesinde model çalıştıran süreç yok). Gemma açık koşulunda "
                 "sunucu boştaydı (istek gönderilmedi).")
    return "\n".join(cikti)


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

    turler = sorted({o.tur for o in ornekler}, key=lambda t: (-sum(o.tur == t for o in ornekler), t))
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

    rapor = [f"# Embedding deneyi ({time.strftime('%Y-%m-%d %H:%M')})", damga(),
             f"Ayar: {len(ayar)} örnek · Sınama: {len(sinama)} örnek ({'ÖLÇÜLDÜ' if a.sinama else 'kilitli'}). "
             "Kararlar: eval/EMBEDDING_DENEYI_KARARLAR.md. Birincil ölçüt: sınamada ilk-1 doğruluk.",
             "Modeller: Bilge-embedding-1B (TÜBİTAK BİLGEM; 1.268.058.112 parametre, ağırlık dosyasının başlığından "
             "sayıldı; lisans bilge-community-1.0, licenses/bilge/) · BGE-m3 (BAAI, MIT) · K+R küçük (KeNet ile uyarlanmış "
             "Türkçe kelime vektörleri).",
             "\n## Ayarda seçilenler\n", "| Sistem | τ | giriş biçimi | MB |", "|---|---|---|---|"]
    for ad, (t, kok) in secim.items():
        rapor.append(f"| {ad} | {t:.2f} | {'kök' if kok else 'yüzey'} | {BOYUTLAR[ad]:.0f} |")
    for ad in CUMLE_MODELLERI:
        b = modeller[ad].bilgi
        rapor.append(f"\n{ad}: dtype {b['dtype']}, sürümler {b['surumler']}")
    rapor.append(tablo_yaz("Ayar kümesi (seçimler burada yapıldı)", ayar_s, turler))
    rapor.append(sayilar(ayar_s))
    esikler = {ad: secim[ad][0] for ad in modeller}
    k_ayar = ayar_s[0][2]
    rapor.append(tani_yaz("Tanı: ayar kümesi", {ad: tani(modeller[ad], ayar, veriler, *secim[ad], kay, k_ayar)
                                                for ad, _, kay in ayar_s[1:]}, esikler, len(ayar)))
    rapor.append(esik_egrisi(modeller, secim, ayar, veriler))
    if a.sinama:
        rapor.append(tablo_yaz("SINAMA kümesi (son ölçüm; 5 Aralık'ta bir kez görüldü)", sinama_s, turler))
        for kaynak in ("kullanici", "gelistirici"):
            alt = [(ad, e, [k for k in kay if k["ornek"].kaynak == kaynak]) for ad, e, kay in sinama_s]
            rapor.append(tablo_yaz(f"SINAMA kümesi, yalnız {kaynak} örnekleri", alt, turler))
        rapor.append(sayilar(sinama_s))
        k_sin = sinama_s[0][2]
        rapor.append(tani_yaz("Tanı: sınama kümesi (ayarda seçilen τ ile; yeniden seçim yok)",
                              {ad: tani(modeller[ad], sinama, veriler, *secim[ad], kay, k_sin)
                               for ad, _, kay in sinama_s[1:]}, esikler, len(sinama)))
        rapor.append(karar(sinama_s, ms))
        rapor.append("\n" + degisim_notu(k_sin, next(k for ad, _, k in sinama_s if ad == "K+Bilge")))
        rapor.append("\n" + BGE_ESIK_NOTU)
        rapor.append("\n" + ILK_CALISTIRMA_NOTU)
        cpu = cpu_karsilastir(sinama, veriler, secim, next(k for ad, _, k in sinama_s if ad == "K+Bilge"))
        if cpu:
            rapor.append(cpu)
        rapor.append(koordinat_notu(sinama, veriler, secim))
        gecikme_tablosu = gecikme_yaz(ms["K+R küçük"])
        rapor.append(gecikme_tablosu)
        (SONUCLAR / "embedding_gecikme.md").write_text(
            f"# Embedding deneyi: gecikme ({time.strftime('%Y-%m-%d %H:%M')})\n{damga()}\n" + gecikme_tablosu,
            encoding="utf-8")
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
