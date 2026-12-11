"""Tavan analizi (ROADMAP bölüm 7, karar 2026-12-11; kullanıcı eklemeleri 2026-12-11).

Yalnız 2026-12-11 ölçüm oturumunun kayıtları (T, L250, Y aynı oturumda); eski kayıtlar kullanılmaz. Model yeniden
çalıştırılmaz: kayıtlı cevaplar kayıttan okunur (eval.sanal_kullanici.KayitliModel), planlar tabloda çalıştırılır.

Adaylar (yalnız model, ilk plan; kademeli değil): kural (ilk plan ve ilk seçeneği), T kuralsız ya da T kurallı (sayım
kuralı, nlu/yerel_model.SAYIM_KURALI), L250, Y. Ölçüt eval.taze_tur ile aynı (Degerlendirici: sonuç eşdeğerliği).

Bölümler:
  1. Beş grup (cevaplanmalı): a) adaylar anlaştı, doğru; b) anlaştı, yanlış; c) ayrıldı, doğru parça adaylardan
     birinde var ve en çok 2 soru yetiyor; d) ayrıldı, doğru parça hiçbir adayda yok; e) 2'den fazla soru gerekir.
     Anlaşma sonuca göre: aynı boş olmayan sonuç tablosu ya da aynı plan. Soru sayısı: ret ile plan arasında
     ayrılık varsa 1, artı plan adaylarının (sonuç grubu başına bir temsilci) ayrıldığı parça sayısı. c için:
     ayrılan her parçada beklenen değer adaylardan birinde olmalı ve anlaşılan parçalarla birleşen plan doğru
     olmalı. Plan kuramayan (okunamayan) model cevabı aday sayılmaz; kuralın planı yoksa ret sayılır.
     Her adayın katkısı: o aday çıkarılınca gruplar.
  2. Tamamlayıcılık: model çiftleri (ikisi de doğru / yalnız biri / en az biri / ikisi de yanlış); T, L250, Y'den
     kaçının doğru olduğu (0-3).
  3. Parça başına düzeltme: yanlış plandaki tek parça beklenenle değiştirilip yeniden çalıştırılır; parça başına
     doğruya dönen komut. Plan kuramayan ve ret veren ayrı. Parça doğruluğu: işlem, ölçü, grup, filtre.

Parçalar (soru sırası, ROADMAP): işlem = islem + pay + siralama; ölçü (sütunlar) = olcu, olcu2, ek_olculer
(ilişkide sırasız); grup = boyut + zaman; filtre = filtreler (eşdeğer filtre biçimleri aynı). grafik sayılmaz.

taze_tur3 komutları açılmaz: yalnız sayılar yazılır.

    python -m eval.egitim.tavan_analizi --cikti <proje dışı>/tavan.md
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from eval.egitim.yeniden_egitim_karar import gorulen_157
from eval.metrics import Ornek, _filtreler, _pay, iliski_simetrik_ayni, tablolar_ayni
from eval.run_experiments import ornekleri_oku
from eval.sanal_kullanici import DEGERLENDIRICI, KayitliModel
from eval.taze_klasoru import SONUC_KLASORU, cikti_denetle, komut_yolu
from eval.taze_tur import Olcum, kaydi_oku
from nlu.schema import AnalizPlani

GEL = Path("eval/results")
GEL_DOSYALARI = [Path(f"eval/commands/gelistirme_{s}.jsonl") for s in ("sablon", "elle", "kullanici", "tur1")]
OTURUM = {"T": "T", "L250": "L250", "Y": "Y"}           # 2026-12-11_oturum_{gel,taze3}_<ad>
LORA = {"T": False, "L250": True, "Y": True}
PARCALAR = {"işlem": ("islem", "pay", "siralama"), "ölçü": ("olcu", "olcu2", "ek_olculer"),
            "grup": ("boyut", "zaman"), "filtre": ("filtreler",)}
MODELLER = ("T", "T kurallı", "L250", "Y")
TABLOLAR: dict = {}                                 # veri adı -> tablo (geliştirme ve taze_tur3 ortak)


def parca_degeri(p: AnalizPlani, parca: str):
    if parca == "işlem":
        return (p.islem, _pay(p), p.siralama)
    if parca == "ölçü":
        if p.islem.value == "iliski":
            return (frozenset((p.olcu, p.olcu2)), frozenset(p.ek_olculer))
        return (p.olcu, p.olcu2, frozenset(p.ek_olculer))
    if parca == "grup":
        return (p.boyut, p.zaman)
    return _filtreler(p)


def kanonik(x) -> str:
    """Sıradan bağımsız metin: kümelerin öğeleri sıralanır (repr(frozenset) sırası süreçten sürece değişir;
    2026-12-11 düzeltmesi: aynı değer farklı anahtar alıp sahte ayrılık sayılıyordu)."""
    if isinstance(x, (set, frozenset)):
        return "{" + ",".join(sorted(kanonik(e) for e in x)) + "}"
    if isinstance(x, (tuple, list)):
        return "(" + ",".join(kanonik(e) for e in x) + ")"
    return repr(x)


def parca_anahtari(p: AnalizPlani, parca: str) -> str:
    return kanonik(parca_degeri(p, parca))


def parca_koy(p: AnalizPlani, kaynak: AnalizPlani, parcalar) -> AnalizPlani | None:
    """p'nin verilen parçalarını kaynaktakiyle değiştirir; kurulamazsa None."""
    d, k = p.to_dict(), kaynak.to_dict()
    for parca in parcalar:
        for alan in PARCALAR[parca]:
            if alan in k:
                d[alan] = k[alan]
            else:
                d.pop(alan, None)
    try:
        return AnalizPlani.from_dict(d)
    except (ValueError, KeyError, TypeError):
        return None


class Aday:
    """Bir komut için bir adayın cevabı: plan, ret (plan None) ya da okunamayan (bozuk; aday sayılmaz)."""

    def __init__(self, ad: str, plan: AnalizPlani | None, bozuk: bool = False, neden: str = "") -> None:
        self.ad, self.plan, self.bozuk, self.neden = ad, plan, bozuk, neden      # neden: modelin ret nedeni


def ayni_sonuc(o: Ornek, a: AnalizPlani | None, b: AnalizPlani | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if iliski_simetrik_ayni(a, b):
        return True
    ta, tb = DEGERLENDIRICI._tablo(o.veri, a), DEGERLENDIRICI._tablo(o.veri, b)
    return ta is not None and tb is not None and not ta.empty and tablolar_ayni(ta, tb)


def grup(o: Ornek, adaylar: list[Aday]) -> str:
    """Cevaplanmalı komutun beş gruptan biri (ayrıca "adaysız": hiçbir aday okunabilir cevap vermedi)."""
    temsil: list[AnalizPlani | None] = []
    for a in adaylar:
        if a.bozuk:
            continue
        if not any(ayni_sonuc(o, a.plan, t) for t in temsil):
            temsil.append(a.plan)
    if not temsil:
        return "adaysız"
    if len(temsil) == 1:
        return "a" if DEGERLENDIRICI.dogru(o, temsil[0]) else "b"
    planlar = [t for t in temsil if t is not None]
    soru = int(len(planlar) < len(temsil))                 # ret mi plan mı
    if not planlar:
        return "b"
    ayrilan = [pc for pc in PARCALAR if len({parca_anahtari(p, pc) for p in planlar}) > 1]
    soru += len(ayrilan)
    if soru > 2:
        return "e"
    for pc in ayrilan:
        if not any(parca_degeri(p, pc) == parca_degeri(o.beklenen, pc) for p in planlar):
            return "d"
    birlesik = parca_koy(planlar[0], o.beklenen, ayrilan)
    return "c" if birlesik is not None and DEGERLENDIRICI.dogru(o, birlesik) else "d"


def an_grup(adaylar: list[Aday]) -> str:
    """Anlamamalı komut: hepsi ret | ret ile plan karışık (ret/plan sorusu) | hiçbiri ret değil."""
    cev = [a for a in adaylar if not a.bozuk]
    retler = sum(a.plan is None for a in cev)
    if cev and retler == len(cev):
        return "hepsi ret"
    return "ret ile plan karışık" if retler else "hiçbiri ret değil"


def adaylari_topla(ornekler: list[Ornek], bugun: date, klasor: dict[str, Path]) -> dict[str, list[Aday]]:
    """Aday adı -> komut başına Aday. Kural: ilk plan ve ilk seçenek; modeller: yalnız model (ilk plan)."""
    import nlu.yerel_model as ym
    sonuc: dict[str, list[Aday]] = {}
    eski = ym.SAYIM_KURALI
    for ad in ("T", "L250", "Y"):
        kayit = kaydi_oku(klasor[ad] / "model_kaydi.jsonl")
        for kurali in ((False, True) if ad == "T" else (False,)):
            ym.SAYIM_KURALI = kurali
            o = Olcum(ornekler, KayitliModel(None, kayit, LORA[ad]), bugun)
            for v in {x.veri for x in ornekler}:
                TABLOLAR.setdefault(v, o.calistirici().planlayici(v).profil.df)
            DEGERLENDIRICI.tablo_al = TABLOLAR.__getitem__
            s = o.yalniz_model()
            sonuc["T kurallı" if kurali else ad] = [
                Aday(ad, x.plan, x.bozuk, h[5:] if (h := x.ek.get("hata", "")).startswith("ret: ") else "") for x in s]
    ym.SAYIM_KURALI = eski
    k = o.kural()
    sonuc["kural"] = [Aday("kural", x.plan) for x in k]
    sonuc["kural seçeneği"] = [Aday("kural seçeneği", x.ikinci, x.ikinci is None) for x in k]   # yoksa aday değil
    return sonuc


def yuzde(a: int, n: int) -> str:
    return f"{a}/{n}" if n else "0/0"


def bolumler(ad: str, ornekler: list[Ornek], ad_: dict[str, list[Aday]], idx: list[int]) -> list[str]:
    cev = [i for i in idx if not ornekler[i].anlamamali]
    an = [i for i in idx if ornekler[i].anlamamali]
    d = lambda m, i: DEGERLENDIRICI.dogru(ornekler[i], ad_[m][i].plan)     # noqa: E731
    t = [f"## {ad} (cevaplanmalı {len(cev)}, anlamamalı {len(an)})", ""]
    # --- 1. beş grup
    havuzlar = {"kural + T + L250 + Y": ("kural", "kural seçeneği", "T", "L250", "Y"),
                "kural + T kurallı + L250 + Y": ("kural", "kural seçeneği", "T kurallı", "L250", "Y")}
    for hv, uyeler in havuzlar.items():
        tm = [m for m in uyeler if m.startswith("T")][0]
        cikar = {"(tam havuz)": uyeler, "- kural": tuple(m for m in uyeler if not m.startswith("kural")),
                 f"- {tm}": tuple(m for m in uyeler if m != tm), "- L250": tuple(m for m in uyeler if m != "L250"),
                 "- Y": tuple(m for m in uyeler if m != "Y")}
        t += [f"### Beş grup, havuz: {hv}", "",
              "| havuz | a) anlaştı, doğru | b) anlaştı, yanlış | c) ayrıldı, ≤2 soruyla doğru | d) ayrıldı, doğru parça "
              "yok | e) 2'den fazla soru | adaysız |", "|---|---|---|---|---|---|---|"]
        for c_ad, h in cikar.items():
            g = [grup(ornekler[i], [ad_[m][i] for m in h]) for i in cev]
            t.append(f"| {c_ad} | " + " | ".join(str(g.count(x)) for x in ("a", "b", "c", "d", "e", "adaysız")) + " |")
        ga = [an_grup([ad_[m][i] for m in uyeler]) for i in an]
        t += ["", f"Anlamamalı ({len(an)}): hepsi ret {ga.count('hepsi ret')}, ret ile plan karışık "
              f"{ga.count('ret ile plan karışık')}, hiçbiri ret değil {ga.count('hiçbiri ret değil')}.", ""]
    # --- 2. tamamlayıcılık
    adaylar = ("kural", "T", "T kurallı", "L250", "Y")
    dg = {m: {i: d(m, i) for i in cev} for m in adaylar}
    t += ["### Tamamlayıcılık (yalnız model, ilk plan; kural: ilk plan)", "",
          "| çift (A–B) | A doğru | B doğru | ikisi de doğru | yalnız A doğru | yalnız B doğru | en az biri doğru | "
          "ikisi de yanlış |", "|---|---|---|---|---|---|---|---|"]
    for a, b in [("T", "L250"), ("T", "Y"), ("L250", "Y"), ("T kurallı", "L250"), ("T kurallı", "Y"),
                 ("T", "T kurallı"), ("kural", "T"), ("kural", "T kurallı"), ("kural", "L250"), ("kural", "Y")]:
        x = [(dg[a][i], dg[b][i]) for i in cev]
        t.append(f"| {a}–{b} | {sum(p for p, _ in x)} | {sum(q for _, q in x)} | {sum(p and q for p, q in x)} | "
                 f"{sum(p and not q for p, q in x)} | {sum(q and not p for p, q in x)} | {sum(p or q for p, q in x)} | "
                 f"{sum(not (p or q) for p, q in x)} |")
    t += ["", "| üçlü | 0 model doğru | 1 | 2 | 3 | en az biri |", "|---|---|---|---|---|---|"]
    for tm in ("T", "T kurallı"):
        k = [dg[tm][i] + dg["L250"][i] + dg["Y"][i] for i in cev]
        t.append(f"| {tm}, L250, Y | " + " | ".join(str(k.count(j)) for j in range(4)) + f" | {sum(j > 0 for j in k)} |")
    t.append("")
    # --- 3. parça düzeltme ve parça doğruluğu
    t += ["### Parça başına düzeltme (yanlış planlarda tek parça beklenenle değiştirilince doğruya dönen)", "",
          "| aday | doğru | yanlış plan | ret | plan kuramadı | işlem | ölçü | grup | filtre | tek parça yetmez |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for m in adaylar:
        dogru = ret = bozuk = 0
        yanlis: list[int] = []
        for i in cev:
            x = ad_[m][i]
            if x.bozuk:
                bozuk += 1
            elif x.plan is None:
                ret += 1
            elif dg[m][i]:
                dogru += 1
            else:
                yanlis.append(i)
        duz = {pc: 0 for pc in PARCALAR}
        hic = 0
        for i in yanlis:
            ok = False
            for pc in PARCALAR:
                p = parca_koy(ad_[m][i].plan, ornekler[i].beklenen, [pc])
                if p is not None and DEGERLENDIRICI.dogru(ornekler[i], p):
                    duz[pc] += 1
                    ok = True
            hic += not ok
        t.append(f"| {m} | {dogru} | {len(yanlis)} | {ret} | {bozuk} | " + " | ".join(str(duz[pc]) for pc in PARCALAR)
                 + f" | {hic} |")
    t += ["", "| aday | plan var | işlem doğru | ölçü doğru | grup doğru | filtre doğru |", "|---|---|---|---|---|---|"]
    for m in adaylar:
        pl = [i for i in cev if ad_[m][i].plan is not None]
        t.append(f"| {m} | {len(pl)} | " + " | ".join(
            str(sum(parca_degeri(ad_[m][i].plan, pc) == parca_degeri(ornekler[i].beklenen, pc) for i in pl))
            for pc in PARCALAR) + " |")
    return t + [""]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m eval.egitim.tavan_analizi")
    p.add_argument("--cikti", type=Path, default=SONUC_KLASORU / "2026-12-11_tavan.md")
    a = p.parse_args(argv)
    taze = komut_yolu(Path("taze_tur3.jsonl"))
    if (h := cikti_denetle(GEL_DOSYALARI + [taze], [a.cikti])):
        print(h, file=sys.stderr)
        return 2
    gorulen = gorulen_157()
    t = ["# Tavan analizi (2026-12-11 oturumunun cevaplarıyla; eski kayıtlar kullanılmadı)", "",
         "Puanlama kipi: eval.taze_tur ile aynı (Degerlendirici: beklenen plan, ilişkide sırasız, ya da aynı boş olmayan "
         "sonuç tablosu); yalnız model ilk plan; model cevabı json_schema kısıtlı, onarım (a) kapalı.",
         "Sayım kuralı: **T kuralsız** sütun/satırlarında KAPALI, **T kurallı** sütun/satırlarında AÇIK (kayıtlı ham "
         "cevaplara uygulandı, model yeniden çalıştırılmadı); L250, Y ve kural adaylarında KAPALI.",
         "Parçalar: işlem = islem + pay + siralama; ölçü = olcu, olcu2, ek_olculer; grup = boyut + zaman; filtre = "
         "filtreler. Anlaşma sonuca göre (aynı boş olmayan sonuç tablosu ya da aynı plan).", ""]
    # geliştirme (381 + tur1)
    orn = [o for d in GEL_DOSYALARI for o in ornekleri_oku(d)]
    setler = [d.stem for d in GEL_DOSYALARI for _ in ornekleri_oku(d)]
    ad_ = adaylari_topla(orn, date(2026, 12, 6), {m: GEL / f"2026-12-11_oturum_gel_{m}" for m in OTURUM})
    i381 = [i for i, s in enumerate(setler) if s != "gelistirme_tur1"]
    t += bolumler("381: L250 eğitiminde geçen", orn, ad_, [i for i in i381 if (setler[i], orn[i].satir) in gorulen])
    t += bolumler("381: L250 eğitiminde geçmeyen (208 + anlamamalı 16)", orn, ad_,
                  [i for i in i381 if (setler[i], orn[i].satir) not in gorulen])
    t += bolumler("tur1", orn, ad_, [i for i, s in enumerate(setler) if s == "gelistirme_tur1"])
    # taze_tur3 (komutlar açılmaz; yalnız sayılar)
    orn3 = ornekleri_oku(taze)
    ad3 = adaylari_topla(orn3, date(2026, 12, 10), {m: SONUC_KLASORU / f"2026-12-11_oturum_taze3_{m}" for m in OTURUM})
    t += bolumler("taze_tur3", orn3, ad3, list(range(len(orn3))))
    # ana küme: tur1 + taze_tur3 birlikte
    it1 = [i for i, s in enumerate(setler) if s == "gelistirme_tur1"]
    orn_ana = [orn[i] for i in it1] + orn3
    ad_ana = {m: [ad_[m][i] for i in it1] + ad3[m] for m in ad_}
    t += bolumler("**Ana küme: tur1 + taze_tur3**", orn_ana, ad_ana, list(range(len(orn_ana))))
    a.cikti.write_text("\n".join(t) + "\n", encoding="utf-8")
    print(f"yazıldı: {a.cikti}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
