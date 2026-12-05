"""Sütun eşleştirme deneyi (ROADMAP 1b+): kurallar mı, kurallar + anlam modeli mi?

Örnekler: eval/commands/sutun_eslesme_{kullanici,gelistirici}.jsonl ("ifade -> beklenen sütun(lar)").

Sistemler
    K           : bugünkü kural eşleştiricisi (nlu/column_matcher.py)
    K+S         : kurallar; zayıf kalırsa KeNet eş anlamlılarıyla yeniden denenir (model yok)
    K+M         : kurallar; zayıf kalırsa hazır modelin benzerliği (anlam kanıtı = 0,7 × benzerlik)
    K+R[...]    : aynı, ama KeNet ile uyarlanmış (retrofitting) model; ablasyonlar: güvenli, kardeş
    K+R küçük   : yalnız uyarlanmış Türkçe kelime tablosu (float16), hazır modele yedek olarak başvurmaz
    M           : yalnız model (kural yok); modelin tek başına ne yaptığını gösterir
    ... belirsizde: kurallar güçlü ama belirsiz kaldığında da model sıralamayı bozar ("giriş tarihi")
Ablasyonlar: modele kök yerine yüzey biçim ("yüzey"), sütun adına örnek değerler eklenmesi ("+değer").

"Zayıf": kuralların en iyi adayının puanı ZAYIF_ESIK'ten büyük değilse (yalnız niteleyici / bulanık kanıt).
Benzerlik eşiği (τ) yalnız AYAR kümesinde seçilir; SINAMA kümesi --sinama verilene kadar çalıştırılmaz.

Ölçüler (türlere göre de):
    doğruluk      : ilk aday doğru mu (beklenen boşsa: hiçbir sütun önerilmemesi doğrudur)
    MRR           : doğru sütunun sıralamadaki yeri (yalnız beklenen sütunu olan örnekler)
    yanlış alarm  : tabloda karşılığı olmayan örneklerde yine de bir sütun önerme oranı

Kullanım:
    python eval/sutun_deneyi.py                 # ayar kümesi: eşik seçimi + sonuç tablosu
    python eval/sutun_deneyi.py --sinama        # son ölçüm (ayar kümesinde seçilen eşiklerle)
    python eval/sutun_deneyi.py --ayrinti K+R   # bir sistemin örnek örnek çıktısı
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from data.loader import yukle  # noqa: E402
from data.profiler import METIN, profille  # noqa: E402
from data.reshape import duzenle  # noqa: E402
from eval.anlam.kenet import kenet, turkcelestir  # noqa: E402
from eval.anlam.model import AnlamModeli, hazir_model, kucuk_model, temel_model, uyarla  # noqa: E402
from nlu.column_matcher import eslestir  # noqa: E402
from nlu.normalizer import KELIME, normalize  # noqa: E402
from nlu.sozluk import Sozluk, sutun_adi_kelimeleri, veri_sozlugu  # noqa: E402

KOMUTLAR = KOK / "eval" / "commands"
VERI = KOK / "eval" / "datasets"
SONUCLAR = KOK / "eval" / "results"

ZAYIF_ESIK = 0.5
ANLAM_KATSAYI = 0.7
SOZLUK_KATSAYI = 0.7
ESIK_ADAYLARI = [round(x, 2) for x in np.arange(0.20, 0.81, 0.05)]
EN_COK_DEGER = 5
BELIRSIZLIK_FARKI = 0.15      # nlu/column_matcher.py ile aynı
ESITLIK_KATSAYI = 0.1         # belirsizlikte model yalnız sıralamayı bozar (kural puanının önüne geçmez)


@dataclass
class Ornek:
    veri: str
    ifade: str
    beklenen: list[str]
    tur: str
    kume: str
    kaynak: str


@dataclass
class Veri:
    sozluk: Sozluk
    sutunlar: list[str]
    temsil: dict[str, str]          # sütun -> modele verilen metin (ad)
    temsil_degerli: dict[str, str]  # sütun -> ad + örnek değerler


def ornekleri_oku() -> list[Ornek]:
    ornekler = []
    for ad in ("kullanici", "gelistirici"):
        for satir in (KOMUTLAR / f"sutun_eslesme_{ad}.jsonl").read_text(encoding="utf-8").splitlines():
            d = json.loads(satir)
            ornekler.append(Ornek(d["veri"], d["ifade"], d["beklenen"], d["tur"], d["kume"], d["kaynak"]))
    return ornekler


def _ascii_mi(ad: str) -> bool:
    return not re.search(r"[çğıöşüÇĞİÖŞÜâîû]", ad)


def sutun_temsili(ad: str) -> str:
    """Sütun adını modele verilecek metne çevirir: 'CalismaSekli' -> 'çalışma şekil', 'Tutar [TL]' -> 'tutar'."""
    ascii_kaynak = _ascii_mi(ad)
    return " ".join(turkcelestir(k, ascii_kaynak) for k in sutun_adi_kelimeleri(ad))


def veri_hazirla(dosya: str) -> Veri:
    profil = profille(duzenle(yukle(VERI / dosya).df).df)
    temsil, degerli = {}, {}
    for ad, sp in profil.sutunlar.items():
        temsil[ad] = sutun_temsili(ad)
        degerler = ""
        if sp.tip == METIN:
            sik = profil.df[ad].dropna().astype(str).value_counts()
            if len(sik) <= 50:
                degerler = " " + " ".join(sik.index[:EN_COK_DEGER])
        degerli[ad] = (temsil[ad] + degerler).lower()
    return Veri(veri_sozlugu(profil), list(profil.sutunlar), temsil, degerli)


# ---------------------------------------------------------------------------
# Sistemler: her biri ifade için {sütun: puan} döndürür
# ---------------------------------------------------------------------------
def kural_puanlari(ifade: str, sozluk: Sozluk) -> dict[str, float]:
    puanlar: dict[str, float] = {}
    for e in eslestir(normalize(ifade, sozluk).tokenler, sozluk):
        for aday in [e.secilen, *e.alternatifler]:
            puanlar[aday.sutun] = max(puanlar.get(aday.sutun, 0.0), aday.puan)
    return puanlar


def ifade_temsili(ifade: str, sozluk: Sozluk, kok: bool) -> str:
    tokenler = [t for t in normalize(ifade, sozluk).tokenler if t.tur == KELIME]
    if not tokenler:
        return ifade
    return " ".join((t.kok if kok else t.yuzey).replace("'", "") for t in tokenler)


def sozluk_puanlari(ifade: str, sozluk: Sozluk, kardes: bool) -> dict[str, float]:
    """Her kelimeyi KeNet eş anlamlılarıyla değiştirip kuralları yeniden çalıştırır."""
    tokenler = [t for t in normalize(ifade, sozluk).tokenler if t.tur == KELIME]
    puanlar: dict[str, float] = {}
    for i, t in enumerate(tokenler):
        komsular = kenet().esanlamlar(t.kok) | (kenet().kardesler(t.kok) if kardes else set())
        for k in komsular:
            yeni = " ".join([*(x.kok for x in tokenler[:i]), k, *(x.kok for x in tokenler[i + 1:])])
            for sutun, p in kural_puanlari(yeni, sozluk).items():
                puanlar[sutun] = max(puanlar.get(sutun, 0.0), SOZLUK_KATSAYI * p)
    return puanlar


def model_puanlari(ifade_metni: str, veri: Veri, model: AnlamModeli, esik: float, degerli: bool) -> dict[str, float]:
    temsil = veri.temsil_degerli if degerli else veri.temsil
    v = model.vektor(ifade_metni)
    puanlar = {}
    for sutun in veri.sutunlar:
        b = float(v @ model.vektor(temsil[sutun]))
        if b >= esik:
            puanlar[sutun] = ANLAM_KATSAYI * b
    return puanlar


def _belirsiz(puanlar: dict[str, float]) -> bool:
    ilk = sorted(puanlar.values(), reverse=True)
    return len(ilk) > 1 and ilk[0] - ilk[1] < BELIRSIZLIK_FARKI


def _esitlik_boz(kural: dict[str, float], ifade: str, veri: Veri, model: AnlamModeli) -> dict[str, float]:
    en_iyi = max(kural.values())
    esitler = [s for s, p in kural.items() if en_iyi - p < BELIRSIZLIK_FARKI]
    kelimeler = {s: set(veri.temsil[s].split()) for s in esitler}
    ortak = set.intersection(*kelimeler.values())
    ifade_kelimeleri = [k for k in ifade.split() if k not in ortak]
    sonuc = dict(kural)
    for s in esitler:
        ayirt = kelimeler[s] - ortak
        if ifade_kelimeleri and ayirt:
            b = max(model.benzerlik(k, a) for k in ifade_kelimeleri for a in ayirt)
            sonuc[s] = kural[s] + ESITLIK_KATSAYI * b
    return sonuc


def _birlestir(*kaynaklar: dict[str, float]) -> dict[str, float]:
    sonuc: dict[str, float] = {}
    for k in kaynaklar:
        for s, p in k.items():
            sonuc[s] = max(sonuc.get(s, 0.0), p)
    return sonuc


@dataclass
class Sistem:
    ad: str
    kural: bool = True
    sozluk: str | None = None          # None | "es" | "es+kardes"
    model: AnlamModeli | None = None
    kok: bool = True
    degerli: bool = False
    belirsizde: bool = False           # kurallar güçlü ama belirsizse (fark < 0,15) model eşitliği bozar

    @property
    def esikli(self) -> bool:
        return self.model is not None

    def puanla(self, o: Ornek, veri: Veri, esik: float) -> dict[str, float]:
        kural = kural_puanlari(o.ifade, veri.sozluk) if self.kural else {}
        if self.kural and max(kural.values(), default=0.0) > ZAYIF_ESIK:
            if not (self.belirsizde and self.model and _belirsiz(kural)):
                return kural                                  # kurallar güçlü ve net: ek katman yok
            # Güçlü ama belirsiz ("satış sayısı": Satış Tutarı = Satış Adedi = 0,5): sıralamayı model bozar, yeni
            # aday eklenmez. Yalnız AYIRT EDİCİ kelimeler karşılaştırılır: ortak kelime ("satış") farkı boğmasın.
            return _esitlik_boz(kural, ifade_temsili(o.ifade, veri.sozluk, self.kok), veri, self.model)
        ekler = []
        if self.sozluk:
            ekler.append(sozluk_puanlari(o.ifade, veri.sozluk, kardes=self.sozluk == "es+kardes"))
        if self.model:
            metin = ifade_temsili(o.ifade, veri.sozluk, self.kok)
            ekler.append(model_puanlari(metin, veri, self.model, esik, self.degerli))
        return _birlestir(kural, *ekler)


# ---------------------------------------------------------------------------
# Ölçüm
# ---------------------------------------------------------------------------
def _sirala(puanlar: dict[str, float]) -> list[str]:
    return [s for s, _ in sorted(puanlar.items(), key=lambda x: (-x[1], x[0]))]


def degerlendir(sistem: Sistem, ornekler: list[Ornek], veriler: dict[str, Veri], esik: float) -> list[dict]:
    sonuc = []
    for o in ornekler:
        sira = _sirala(sistem.puanla(o, veriler[o.veri], esik))
        tahmin = sira[0] if sira else None
        dogru = (tahmin is None) if not o.beklenen else (tahmin in o.beklenen)
        rr = next((1 / (i + 1) for i, s in enumerate(sira) if s in o.beklenen), 0.0) if o.beklenen else None
        sonuc.append({"ornek": o, "tahmin": tahmin, "sira": sira[:3], "dogru": dogru, "rr": rr})
    return sonuc


def ozet(kayitlar: list[dict]) -> dict[str, float]:
    poz = [k for k in kayitlar if k["ornek"].beklenen]
    neg = [k for k in kayitlar if not k["ornek"].beklenen]
    return {
        "n": len(kayitlar),
        "dogruluk": np.mean([k["dogru"] for k in kayitlar]) if kayitlar else float("nan"),
        "mrr": np.mean([k["rr"] for k in poz]) if poz else float("nan"),
        "yanlis_alarm": np.mean([k["tahmin"] is not None for k in neg]) if neg else float("nan"),
    }


ADAYLAR = ["K+M", "K+R", "K+R küçük"]       # karar kuralına giren sistemler (eval/SUTUN_DENEYI_KARARLAR.md)
ANLAMLILIK = 0.05


def mcnemar(a: list[dict], b: list[dict]) -> tuple[int, int, float]:
    """Aynı örneklerde iki sistem: yalnız a'nın doğru bildiği (n01), yalnız b'nin (n10) ve kesin (binom) p değeri."""
    from scipy.stats import binomtest
    n01 = sum(x["dogru"] and not y["dogru"] for x, y in zip(a, b))
    n10 = sum(y["dogru"] and not x["dogru"] for x, y in zip(a, b))
    p = binomtest(n01, n01 + n10, 0.5).pvalue if n01 + n10 else 1.0
    return n01, n10, p


def karar(satirlar: list[tuple[str, float | None, list[dict]]]) -> str:
    """Önceden yazılmış karar kuralı: en iyi adaydan anlamlı biçimde kötü olmayan en küçük aday seçilir."""
    sonuc = {ad: kay for ad, _, kay in satirlar}
    dogruluk = {ad: ozet(sonuc[ad])["dogruluk"] for ad in ADAYLAR}
    en_iyi = max(ADAYLAR, key=lambda a: dogruluk[a])
    cikti = ["\n## Karar (önceden yazılmış kural)\n",
             "| Karşılaştırma | yalnız 1. doğru | yalnız 2. doğru | p (McNemar) |", "|---|---|---|---|"]
    for ad in ADAYLAR:
        n01, n10, p = mcnemar(sonuc["K"], sonuc[ad])
        cikti.append(f"| K ↔ {ad} | {n01} | {n10} | {p:.3f} |")
    uygun = []
    for ad in ADAYLAR:
        if ad == en_iyi:
            uygun.append(ad)
            continue
        n01, n10, p = mcnemar(sonuc[en_iyi], sonuc[ad])
        cikti.append(f"| {en_iyi} ↔ {ad} | {n01} | {n10} | {p:.3f} |")
        if not (p < ANLAMLILIK and dogruluk[ad] < dogruluk[en_iyi]):
            uygun.append(ad)
    secilen = min(uygun, key=lambda a: BOYUTLAR.get(a, 0.0))
    cikti.append(f"\nEn yüksek doğruluk: **{en_iyi}** (%{100 * dogruluk[en_iyi]:.1f}). Ondan anlamlı biçimde kötü "
                 f"olmayanlar: {', '.join(uygun)}. Seçilen (en küçük): **{secilen}** "
                 f"({BOYUTLAR.get(secilen, 0):.0f} MB, %{100 * dogruluk[secilen]:.1f}).")
    return "\n".join(cikti)


def esik_sec(sistem: Sistem, ayar: list[Ornek], veriler: dict[str, Veri]) -> float:
    """Ayar kümesinde doğruluğu en yüksek eşik; eşitlikte yüksek olan (daha az yanlış alarm)."""
    en_iyi = max(ESIK_ADAYLARI, key=lambda t: (ozet(degerlendir(sistem, ayar, veriler, t))["dogruluk"], t))
    return en_iyi


def sistemler() -> list[Sistem]:
    temel = temel_model()
    hazir = hazir_model(temel)
    retro = uyarla(temel)
    kucuk = kucuk_model(temel)
    return [
        Sistem("K"),
        Sistem("K+S", sozluk="es"),
        Sistem("K+S+kardeş", sozluk="es+kardes"),
        Sistem("M (yalnız model)", kural=False, model=hazir),
        Sistem("K+M", model=hazir),
        Sistem("K+M +değer", model=hazir, degerli=True),
        Sistem("K+R", model=retro),
        Sistem("K+R yüzey", model=retro, kok=False),
        Sistem("K+R +değer", model=retro, degerli=True),
        Sistem("K+R güvenli", model=uyarla(temel, guvenli=True)),
        Sistem("K+R kardeş", model=uyarla(temel, kardes=True)),
        Sistem("K+R güvenli+kardeş", model=uyarla(temel, guvenli=True, kardes=True)),
        Sistem("K+M belirsizde", model=hazir, belirsizde=True),
        Sistem("K+R belirsizde", model=retro, belirsizde=True),
        Sistem("K+R güvenli belirsizde", model=uyarla(temel, guvenli=True), belirsizde=True),
        Sistem("K+R küçük", model=kucuk),
        Sistem("K+R küçük güvenli", model=kucuk_model(temel, guvenli=True)),
    ]


def _yuzde(x: float) -> str:
    return "  -  " if np.isnan(x) else f"{100 * x:5.1f}"


BOYUTLAR: dict[str, float] = {}


def tablo_yaz(baslik: str, satirlar: list[tuple[str, float | None, list[dict]]], turler: list[str]) -> str:
    cikti = [f"\n## {baslik}\n",
             "| Sistem | MB | τ | Doğruluk | MRR | Yanlış alarm | " + " | ".join(turler) + " |",
             "|---|---|---|---|---|---|" + "---|" * len(turler)]
    for ad, esik, kayitlar in satirlar:
        o = ozet(kayitlar)
        tur_dogruluk = []
        for t in turler:
            alt = [k for k in kayitlar if k["ornek"].tur == t]
            tur_dogruluk.append(_yuzde(np.mean([k["dogru"] for k in alt])) if alt else "  -  ")
        mb = BOYUTLAR.get(ad)
        cikti.append(f"| {ad} | {'' if not mb else f'{mb:.0f}'} | {'' if esik is None else f'{esik:.2f}'} | "
                     f"{_yuzde(o['dogruluk'])} | "
                     f"{_yuzde(o['mrr'])} | {_yuzde(o['yanlis_alarm'])} | " + " | ".join(tur_dogruluk) + " |")
    return "\n".join(cikti)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--sinama", action="store_true", help="kilitli sınama kümesinde son ölçüm")
    p.add_argument("--ayrinti", help="bu sistemin örnek örnek çıktısını yaz (ayar kümesi)")
    a = p.parse_args()

    ornekler = ornekleri_oku()
    ayar = [o for o in ornekler if o.kume == "ayar"]
    sinama = [o for o in ornekler if o.kume == "sinama"]
    t0 = time.time()
    veriler = {d: veri_hazirla(d) for d in {o.veri for o in (ornekler if a.sinama else ayar)}}
    print(f"veri hazırlığı {time.time() - t0:.1f} sn")
    t0 = time.time()
    liste = sistemler()
    BOYUTLAR.update({s.ad: s.model.boyut_mb for s in liste if s.model})
    print(f"modeller {time.time() - t0:.1f} sn")

    turler = sorted({o.tur for o in ornekler}, key=lambda t: -sum(o.tur == t for o in ornekler))
    ayar_satirlari, sinama_satirlari, esikler = [], [], {}
    for s in liste:
        esik = esik_sec(s, ayar, veriler) if s.esikli else 0.0
        esikler[s.ad] = esik
        ayar_satirlari.append((s.ad, esik if s.esikli else None, degerlendir(s, ayar, veriler, esik)))
        if a.sinama:
            sinama_satirlari.append((s.ad, esik if s.esikli else None, degerlendir(s, sinama, veriler, esik)))

    rapor = [f"# Sütun eşleştirme deneyi ({time.strftime('%Y-%m-%d %H:%M')})",
             f"Ayar: {len(ayar)} örnek · Sınama: {len(sinama)} örnek "
             f"({'ÖLÇÜLDÜ' if a.sinama else 'kilitli'}). Tür sütunları: o türdeki doğruluk."]
    rapor.append(tablo_yaz("Ayar kümesi (eşikler burada seçildi)", ayar_satirlari, turler))
    for kaynak in ("kullanici", "gelistirici"):
        alt = [(ad, e, [k for k in kay if k["ornek"].kaynak == kaynak]) for ad, e, kay in ayar_satirlari]
        rapor.append(tablo_yaz(f"Ayar kümesi, yalnız {kaynak} örnekleri", alt, turler))
    if a.sinama:
        rapor.append(tablo_yaz("SINAMA kümesi (son ölçüm)", sinama_satirlari, turler))
        for kaynak in ("kullanici", "gelistirici"):
            alt = [(ad, e, [k for k in kay if k["ornek"].kaynak == kaynak]) for ad, e, kay in sinama_satirlari]
            rapor.append(tablo_yaz(f"SINAMA kümesi, yalnız {kaynak} örnekleri", alt, turler))
        rapor.append(karar(sinama_satirlari))
    metin = "\n".join(rapor)
    print(metin)
    SONUCLAR.mkdir(exist_ok=True)
    (SONUCLAR / f"sutun_deneyi_{'sinama' if a.sinama else 'ayar'}.md").write_text(metin, encoding="utf-8")

    if a.ayrinti:
        ad, _, kayitlar = next(x for x in ayar_satirlari if x[0] == a.ayrinti)
        print(f"\n## Ayrıntı: {ad}")
        for k in kayitlar:
            o = k["ornek"]
            print(f"{'✓' if k['dogru'] else '✗'} {o.veri[:18]:<18} {o.ifade:<22} beklenen={o.beklenen or '-'} "
                  f"tahmin={k['tahmin'] or '-'}  sıra={k['sira']}  [{o.tur}]")


if __name__ == "__main__":
    main()
