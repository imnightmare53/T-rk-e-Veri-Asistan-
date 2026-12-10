"""Kavram sözlüğüne dayalı eğitim üreteci (karar 2026-12-10; örnek tasarım kullanıcının uretec_ornek.py'si).

Amaç: model sütun adını ezberlemesin, komuttaki kavramı tablodaki sütuna bağlamayı öğrensin.

  1. Kavram sözlüğü (eval/egitim/kavramlar.yaml): alan başına satır birimi ve kavramlar; her kavramın tablodaki
     ad biçimleri (tr / en / kisa / ascii) ve komuttaki Türkçe ifadeleri (ekleri çekilmiş).
  2. Tablo üretici: alan, ad biçimi, değer dili seçilir; bazı kavramlar düşer (tabloda_yok reddi için); tablo
     eval/datasets/<klasör>/ altına CSV yazılır ve SİSTEMİN YOLUYLA yüklenir (yukle -> duzenle -> profille ->
     Planlayici), böylece istemdeki tablo profili ve kuralların çözümlemesi kullanım anındakinin aynısıdır
     (nlu/yerel_model.py: kisa_girdi).
  3. Komut kalıpları: her işlem türü için 5-10 kalıp; komut ve plan aynı yapıdan kurulur. Plan SEMA.md şemasıdır
     (nlu/schema.py: AnalizPlani).
  4. Doğrulama: eval/egitim/uretec.py: suz (geçerlilik denetimi planı değiştirmemeli, yürütücüde çalışmalı, boş
     sonuç vermemeli) + filtre etkili olmalı (satır sayısını azaltmalı, sıfırlamamalı). Ret örnekleri çalıştırılmaz.
  5. Bölme tablo düzeyinde: doğrulama tabloları eğitimde hiç yoktur.

    python -m eval.egitim.kavram_uretec --tablo 20 --komut 15 --klasor egitim2/pilot \
        --cikti eval/results/2026-12-10_uretec_pilot            # egitim.jsonl, dogrulama.jsonl, rapor.md
    python -m eval.egitim.kavram_uretec --kontrol-listesi eval/egitim/kavram_kontrol.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

KOK = Path(__file__).resolve().parents[2]
SOZLUK = Path(__file__).with_name("kavramlar.yaml")
VERI = KOK / "eval" / "datasets"
BUGUN = date(2026, 12, 6)
STILLER, STIL_AGIRLIK = ["tr", "en", "kisa", "ascii"], [0.4, 0.3, 0.15, 0.15]
BOZUK_ORAN = 0.25
AYRIK_YUZDE = 15                      # kalıpların bu kadarı yalnız doğrulama (kontrol) tablolarında (karar 2026-12-10)
AYRIK_ORAN = 0.5                      # doğrulama tablosunda, ayrık kalıbı olan yerde ayrık kalıp seçme olasılığı
ASCII_BUYUK = 0.4                     # ascii stilli tabloların bu kadarında ad BÜYÜK HARF (ILCE_ADI, OLCUM_TARIHI)
ANLAMLANDIRMA = KOK / "eval" / "egitim" / "anlamlandirma"   # üretilen tabloların sütun karşılıkları (ayrı önbellek)
ANLAMSIZ = ["bana bir şiir yaz", "nasılsın", "merhaba", "asdfgh", "bir fıkra anlat", "saat kaç", "teşekkürler",
            "bugün ne yesem", "kendini tanıt", "qwerty uiop"]
GENEL_YOK = ["telefon numaraları", "e-posta adresleri", "ev adresleri", "doğum günleri"]
# tabloda_yok için başka alanın ölçüsü bu genel kelimeleri taşımamalı: "fiyatı en yüksek giriş" tabloda "Ücret"
# varken belirsizdir (kullanıcı ücreti kastetmiş olabilir)
GENEL_OLCU = ("fiyat", "ucret", "tutar", "bedel", "maliyet", "sure", "zaman", "sayi", "miktar", "adet", "puan",
              "oran", "yas", "sicaklik", "agirlik", "kilo", "uretim", "gelir", "deger")


def sozluk_oku(yol: Path = SOZLUK) -> dict:
    return yaml.safe_load(yol.read_text(encoding="utf-8"))


# --- tablo --------------------------------------------------------------------------------------------------------
@dataclass
class Tablo:
    veri: str                                  # eval/datasets'e göre yol
    alan: str
    stil: str
    deger_dili: str                            # tr | en
    sutun: dict[str, str]                      # kavram -> sütun adı
    dusen: list[str]
    df: pd.DataFrame = field(repr=False, default=None)


def paylar(rng: random.Random, n: int, secenekler: list, agirlik: list[float]) -> list:
    """n tabloya seçenekleri ağırlıkla ORANLI dağıtır (küçük üretimde rastlantı sapmasın), sonra karıştırır."""
    adet = [int(n * w / sum(agirlik)) for w in agirlik]
    for i in sorted(range(len(agirlik)), key=lambda i: -agirlik[i])[:n - sum(adet)]:
        adet[i] += 1
    liste = [s for s, a in zip(secenekler, adet) for _ in range(a)]
    rng.shuffle(liste)
    return liste


def tablo_uret(rng: random.Random, sozluk: dict, alan: str, klasor: str, tid: int, stil: str,
               ters_dil: bool) -> Tablo:
    a = sozluk[alan]
    turkce_ad = stil in ("tr", "ascii", "ascii_buyuk")
    deger_dili = ("en" if turkce_ad else "tr") if ters_dil else ("tr" if turkce_ad else "en")
    dusen = [k for k, kv in a["kavramlar"].items()
             if kv["rol"] not in ("tarih",) and rng.random() < (0.3 if kv["rol"] == "kimlik" else 0.12)]
    secilen = [k for k in a["kavramlar"] if k not in dusen]
    rng.shuffle(secilen)
    n = rng.randint(120, 400)
    nr = np.random.default_rng(rng.randint(0, 10**9))
    veri, sutun = {}, {}
    for k in secilen:
        kv = a["kavramlar"][k]
        ad = kv["ad"]["ascii" if stil == "ascii_buyuk" else stil]
        ad = rng.choice(ad) if isinstance(ad, list) else ad          # en / kisa: 3 seçenek (karar 2026-12-10)
        ad = ad.upper() if stil == "ascii_buyuk" else ad
        sutun[k] = ad
        if kv["rol"] == "kimlik":
            bas = rng.choice([1, 1000, 10000])
            if rng.random() < 0.6:
                onek = "".join(rng.choice("ABCDEFGHKLMNPRSTUVYZ") for _ in range(rng.choice([2, 3])))
                veri[ad] = [f"{onek}-{bas + i:05d}" for i in range(n)]
            else:
                veri[ad] = np.arange(bas, bas + n)
        elif kv["rol"] == "tarih":
            ilk = date(2023, 1, 1)
            veri[ad] = sorted((ilk + timedelta(days=int(g))).isoformat() for g in nr.integers(0, 730, n))
        elif kv["rol"] == "kategori":
            degerler = [d[0 if deger_dili == "tr" else 1] for d in kv["degerler"]]
            veri[ad] = nr.choice(degerler, size=n, p=nr.dirichlet(np.ones(len(degerler)) * 3))
        else:
            lo, hi = kv["aralik"]
            if kv["rol"] == "olcek":
                veri[ad] = nr.integers(lo, hi + 1, size=n)
            else:
                x = np.clip(nr.normal((lo + hi) / 2, (hi - lo) / 5, size=n), lo, hi)
                veri[ad] = np.round(x, kv["ondalik"]) if kv["ondalik"] else np.round(x).astype(int)
    df = pd.DataFrame(veri)
    yol = f"{klasor}/{alan}_{tid:03d}.csv"
    (VERI / yol).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(VERI / yol, index=False, encoding="utf-8")
    return Tablo(yol, alan, stil, deger_dili, sutun, dusen, df)


def _ek_unlu(s: str) -> str:
    """Bulunma ekinin ünlüsü: son ünlü kalınsa 'a', inceyse 'e'."""
    son = next((h for h in reversed(s.lower()) if h in "aıoueiöü"), "e")
    return "a" if son in "aıou" else "e"


# --- yardımcılar --------------------------------------------------------------------------------------------------
class Baglam:
    """Bir tablo için kalıpların ortak verisi."""

    def __init__(self, rng: random.Random, sozluk: dict, t: Tablo, dogrulama: bool = False,
                 kayit: dict | None = None) -> None:
        self.rng, self.sozluk, self.t = rng, sozluk, t
        self.a = sozluk[t.alan]
        self.B = self.a["birim"]
        self.dogrulama, self.kayit, self.yeni_kalip = dogrulama, ({} if kayit is None else kayit), False

    def kalip(self, secenekler: list):
        """Komut kalıbı seçer. Kalıp kimliği: çağıran işlev + işlev içindeki satır + listedeki sıra; kimliklerin
        ~%15'i (özet değerine göre, belirlenimli) AYRIK: eğitim tablolarında hiç seçilmez, doğrulama tablolarında
        %50 olasılıkla seçilir, böylece adım seçimi yeni söyleyişleri de ölçer (karar 2026-12-10). Aynı metin aynı
        kalıptır (ağırlık için yinelenen seçenekler). Her listede en az bir ayrık olmayan kalır."""
        f = sys._getframe(1)
        yer = f"{f.f_code.co_name}:{f.f_lineno - f.f_code.co_firstlineno}"
        ayrik = []
        for i, s in enumerate(secenekler):
            j = next(j for j in range(i + 1) if secenekler[j] == s)
            ayrik.append(ayrik[j] if j < i else
                         int(hashlib.sha1(f"{yer}:{i}".encode()).hexdigest(), 16) % 100 < AYRIK_YUZDE)
        if all(ayrik):
            ayrik = [False if secenekler[i] == secenekler[0] else a for i, a in enumerate(ayrik)]
        for i, a in enumerate(ayrik):
            self.kayit[f"{yer}:{i}"] = a
        yeni = [i for i, a in enumerate(ayrik) if a]
        if self.dogrulama and yeni and self.rng.random() < AYRIK_ORAN:
            self.yeni_kalip = True
            return secenekler[self.rng.choice(yeni)]
        return secenekler[self.rng.choice([i for i, a in enumerate(ayrik) if not a])]

    def kv(self, k):
        return self.a["kavramlar"][k]

    def ifade(self, k) -> dict:
        return self.rng.choice(self.kv(k)["ifade"])

    def roldekiler(self, *roller, yogun: bool | None = None) -> list[str]:
        return [k for k in self.t.sutun if self.kv(k)["rol"] in roller
                and (yogun is None or self.kv(k).get("yogun", True) == yogun)]

    def olculer(self, yogun=None):
        return self.roldekiler("olcu", "olcek", yogun=yogun) if yogun is None else self.roldekiler("olcu", yogun=yogun)

    def gruplar(self):                        # "-e göre" diyebileceğimiz sütunlar
        return self.roldekiler("kategori") + [k for k in self.roldekiler("olcek") if self.rng.random() < 0.3]

    def tarih(self):
        return next(iter(self.roldekiler("tarih")), None)

    def deger(self, k) -> tuple[str, list]:
        """(tablodaki değer, [tr, en, ifade, tür]); tabloda geçen bir değer."""
        mevcut = set(self.t.df[self.t.sutun[k]].unique())
        i = 0 if self.t.deger_dili == "tr" else 1
        adaylar = [d for d in self.kv(k)["degerler"] if d[i] in mevcut]
        d = self.rng.choice(adaylar)
        return d[i], d

    def deger_ilgi(self, d) -> str:
        """'ekspres gönderilerin' / 'buğday tarlalarının'"""
        return f"{d[2]} {self.B['cogul_iyelik_ilgi' if d[3] == 'isim' else 'cogul_ilgi']}"

    def bulunma(self, d=None) -> str:
        """'gönderilerde' / 'ekspres gönderilerde' / 'buğday tarlalarında' (sıfat tamlaması ölçülerle)."""
        if d is not None and d[3] == "isim":
            kok = self.B["cogul_iyelik_ilgi"][:-3]                       # tarlalarının -> tarlaları
            return f"{d[2]} {kok}nd{_ek_unlu(kok)}"
        s = f"{self.B['cogul']}d{_ek_unlu(self.B['cogul'])}"
        return s if d is None else f"{d[2]} {s}"

    def ait(self, O: dict, ara: str = "", d=None, bicim: str = "iyelik") -> str:
        """Birime (ya da bir değerdeki birime) ait ölçü: 'gönderilerin ortalama ağırlığı', 'ekspres gönderilerin
        ağırlığının'. Kullanıcı kuralları (2026-12-10):
        - Sıfat tamlaması ölçü tek başına iyelik eki almaz, birimin ilgi hâline bağlanmaz: 'görevlerde ortalama
          harcanan süre', 'harcanan sürenin medyanı'. ('... olan' kalıbında iyelik ekli biçim doğrudan kullanılır:
          'harcanan süresi 5 üzerinde olan görevler'.)
        - Ölçü adı birimin adını içeriyorsa sahip eklenmez: 'seferlerin ortalama sefer süresi' değil 'ortalama sefer
          süresi' (bir değer verilmişse sahip kalır: 'Sinop limanından çıkan seferlerin ortalama sefer süresi')."""
        bicim_ = "yalin" if O.get("sifat_tamlamasi") and bicim == "iyelik" else bicim
        if d is None and self.birim_adli(O):
            return f"{ara}{O[bicim_]}"
        if O.get("sifat_tamlamasi"):
            return f"{self.bulunma(d)} {ara}{O[bicim_]}"
        return f"{self.B['cogul_ilgi'] if d is None else self.deger_ilgi(d)} {ara}{O[bicim]}"

    def birim_adli(self, O: dict) -> bool:
        """'sefer süresi' (birim sefer), 'başvuran yaşı' (birim başvuru): ilk 5 harfi ortak bir kelime."""
        from ortak.metin import ascii_katla
        b = ascii_katla(self.B["tekil"].lower())
        n = min(5, len(b))
        return any(ascii_katla(w)[:n] == b[:n] and len(w) >= n for w in O["yalin"].lower().split())

    def deger_belirtme(self, d) -> str:
        return f"{d[2]} {self.B['cogul_iyelik_belirtme' if d[3] == 'isim' else 'cogul_belirtme']}"

    def sayi(self, x: float, ondalik: int) -> str:
        s = f"{x:.{ondalik}f}" if ondalik else str(int(x))
        return s.replace(".", ",") if ondalik and self.rng.random() < 0.6 else s

    def esik(self, k) -> tuple[str, float, str]:
        """(op, değer, metin): "500 üzerinde", "en az 3", "20 ve altı"."""
        kv, s = self.kv(k), self.t.df[self.t.sutun[k]]
        ondalik = kv.get("ondalik", 0)
        x = float(s.quantile(self.rng.choice([0.25, 0.5, 0.75])))
        x = round(x, ondalik) if ondalik else int(round(x))
        m = self.sayi(x, ondalik)
        op, metin = self.rng.choice([(">", f"{m} üzerinde"), (">=", f"{m} ve üzeri"), (">=", f"en az {m}"),
                                     ("<", f"{m} altında"), ("<=", f"{m} ve altı"), ("<=", f"en fazla {m}")])
        return op, x, metin

    def S(self, k):
        return self.t.sutun[k]


def plan(islem, olcu=None, olcu2=None, boyut=None, zaman=None, filtreler=None, siralama=None, ek=None, pay=None):
    d = {"islem": islem, "olcu": olcu, "olcu2": olcu2, "boyut": boyut, "zaman": zaman, "filtreler": filtreler or [],
         "siralama": siralama}
    if ek:
        d["ek_olculer"] = ek
    if pay is not None:
        d["pay"] = {"kosul": pay}
    return d


def F(sutun, op, deger):
    return {"sutun": sutun, "op": op, "deger": deger}


# --- kalıplar: her biri (komut, plan | None, ret nedeni) ya da None ------------------------------------------------
def k_ortalama(c: Baglam):
    if not (ol := c.olculer()):
        return None
    o = c.rng.choice(ol)
    O, B = c.ifade(o), c.B
    k = c.kalip([f"ortalama {O['yalin']} nedir", c.ait(O, "ortalama "),
                      f"{O['ilgi']} ortalaması", f"{O['yalin']} ortalaması kaç", f"ortalama {O['yalin']} ne kadar",
                      f"{c.ait(O)} ortalamada ne kadar", f"ortalama {O['yalin']} değerini hesapla"])
    return k, plan("ortalama", c.S(o))


def k_grup_ortalama(c: Baglam):
    gr, ol = c.gruplar(), c.olculer()
    if not gr or not ol:
        return None
    g = c.rng.choice(gr)
    ol = [o for o in ol if o != g]
    if not ol:
        return None
    o = c.rng.choice(ol)
    G, O, B = c.ifade(g), c.ifade(o), c.B
    kaliplar = [f"{G['gore']} ortalama {O['yalin']}", f"{O['ilgi']} ortalamasını {G['gore']} göster",
                f"{G['gore']} {c.ait(O, 'ortalama ')}", f"ortalama {O['yalin']} {G['gore']} nasıl"]
    if c.kv(g)["rol"] == "kategori":
        kaliplar += [f"{G['yalin']} bazında ortalama {O['yalin']}", f"her {G['yalin']} için ortalama {O['yalin']}",
                     ] + ([] if O.get("sifat_tamlamasi") else [f"{G['cogul_ilgi']} ortalama {O['iyelik']}"])
    return c.kalip(kaliplar), plan("ortalama", c.S(o), boyut=c.S(g))


def k_toplam(c: Baglam):
    if not (ol := c.olculer(yogun=False)):
        return None
    o = c.rng.choice(ol)
    O, B = c.ifade(o), c.B
    kat = c.roldekiler("kategori")
    if kat and c.rng.random() < 0.5:
        g = c.rng.choice(kat)
        G = c.ifade(g)
        k = c.kalip([f"{G['gore']} toplam {O['yalin']}", f"{G['yalin']} bazında toplam {O['yalin']}",
                          f"her {G['yalin']} için toplam {O['yalin']}", f"{G['gore']} {c.ait(O, 'toplam ')}",
                          f"{O['ilgi']} toplamını {G['gore']} hesapla"])
        return k, plan("toplam", c.S(o), boyut=c.S(g))
    k = c.kalip([f"toplam {O['yalin']}", c.ait(O, "toplam "), f"{O['ilgi']} toplamı",
                      f"toplam {O['yalin']} ne kadar", f"bütün {c.ait(O, 'toplam ')}"])
    return k, plan("toplam", c.S(o))


def k_sayim(c: Baglam):
    B, kat = c.B, c.roldekiler("kategori")
    r = c.rng.random()
    if kat and r < 0.45:
        g = c.rng.choice(kat)
        G = c.ifade(g)
        k = c.kalip([f"{G['gore']} {B['tekil']} sayısı", f"her {G['yalin']} için kaç {B['tekil']} var",
                          f"{G['gore']} kaç {B['tekil']} var", f"{G['yalin']} başına {B['tekil']} sayısı",
                          f"{G['gore']} {B['cogul_belirtme']} say"])
        return k, plan("sayim", boyut=c.S(g))
    if kat and r < 0.75:
        g = c.rng.choice(kat)
        v, d = c.deger(g)
        k = c.kalip([f"{c.deger_ilgi(d)} sayısı", f"kaç tane {d[2]} {B['tekil']} var"
                          if d[3] == "sifat" else f"{c.deger_ilgi(d)} sayısı kaç",
                          f"{c.deger_belirtme(d)} say"])
        return k, plan("sayim", filtreler=[F(c.S(g), "==", v)])
    k = c.kalip([f"kaç {B['tekil']} var", f"toplam {B['tekil']} sayısı", f"{B['cogul_ilgi']} sayısı",
                      f"tabloda kaç {B['tekil']} kaydı var", f"{B['cogul_belirtme']} say"])
    return k, plan("sayim")


def _uc(c: Baglam, islem, kelimeler):
    if not (ol := c.olculer()):
        return None
    o = c.rng.choice(ol)
    O, B = c.ifade(o), c.B
    w = c.rng.choice(kelimeler)
    kat = c.roldekiler("kategori")
    if kat and c.rng.random() < 0.35:
        g = c.rng.choice(kat)
        G = c.ifade(g)
        k = c.kalip([f"{G['gore']} {w} {O['yalin']}", f"her {G['yalin']} için {w} {O['yalin']}"])
        return k, plan(islem, c.S(o), boyut=c.S(g))
    k = c.kalip([f"{w} {O['yalin']} nedir", f"{w} {O['yalin']} kaç", c.ait(O, w + " "),
                      f"{w} {O['yalin']} değeri ne", f"{w} {O['yalin']}"])
    return k, plan(islem, c.S(o))


def k_maks(c):
    return _uc(c, "maks", ["en yüksek", "en büyük", "maksimum", "en fazla"])


def k_min(c):
    return _uc(c, "min", ["en düşük", "en küçük", "minimum", "en az"])


def k_medyan(c: Baglam):
    if not (ol := c.olculer()):
        return None
    o = c.rng.choice(ol)
    O, B = c.ifade(o), c.B
    kat = c.roldekiler("kategori")
    if kat and c.rng.random() < 0.3:
        g = c.rng.choice(kat)
        G = c.ifade(g)
        return c.kalip([f"{G['gore']} medyan {O['yalin']}", f"{G['gore']} {O['ilgi']} medyanı"]), \
            plan("medyan", c.S(o), boyut=c.S(g))
    k = c.kalip([f"{O['ilgi']} medyanı", f"medyan {O['yalin']}", f"{c.ait(O, bicim='ilgi')} medyanı",
                      f"{O['ilgi']} ortanca değeri", f"medyan {O['yalin']} kaç"])
    return k, plan("medyan", c.S(o))


def k_std(c: Baglam):
    if not (ol := c.olculer()):
        return None
    o = c.rng.choice(ol)
    O = c.ifade(o)
    kat = c.roldekiler("kategori")
    if kat and c.rng.random() < 0.3:
        g = c.rng.choice(kat)
        G = c.ifade(g)
        return f"{G['gore']} {O['ilgi']} standart sapması", plan("std_sapma", c.S(o), boyut=c.S(g))
    k = c.kalip([f"{O['ilgi']} standart sapması", f"{O['ilgi']} standart sapmasını hesapla",
                      f"{O['yalin']} için standart sapma", f"{O['ilgi']} standart sapması ne",
                      f"{O['ilgi']} std sapması"])
    return k, plan("std_sapma", c.S(o))


def k_dagilim(c: Baglam):
    B, kat = c.B, c.roldekiler("kategori")
    if kat and c.rng.random() < 0.6:
        g = c.rng.choice(kat)
        G = c.ifade(g)
        k = c.kalip([f"{G['cogul_ilgi']} dağılımı", f"{B['cogul_ilgi']} {G['gore']} dağılımı",
                          f"{G['gore']} {B['tekil']} dağılımı", f"{G['yalin']} dağılımını göster",
                          f"{B['cogul_ilgi']} {G['yalin']} dağılımı"])
        return k, plan("dagilim", boyut=c.S(g))
    if not (ol := c.olculer()):
        return None
    o = c.rng.choice(ol)
    O = c.ifade(o)
    k = c.kalip([f"{O['ilgi']} dağılımı", f"{O['yalin']} dağılımını göster",
                      f"{c.ait(O)} nasıl dağılıyor", f"{O['ilgi']} dağılımını çiz"])
    return k, plan("dagilim", c.S(o))


def k_egilim(c: Baglam):
    if not (t := c.tarih()) or not (ol := c.olculer()):
        return None
    o = c.rng.choice(ol)
    O, B = c.ifade(o), c.B
    periyot, k = c.kalip([
        ("ay", f"{O['yalin']} zaman içinde nasıl değişti"), ("ay", f"aylara göre {O['yalin']} değişimi"),
        ("ay", f"{O['ilgi']} aylık eğilimi"), ("ay", f"{O['yalin']} trendi"),
        ("ay", f"{c.ait(O)} zamanla nasıl değişmiş"), ("yil", f"yıllara göre {O['yalin']} değişimi"),
        ("ceyrek", f"çeyreklere göre {O['yalin']} eğilimi")])
    return k, plan("egilim", c.S(o), zaman={"sutun": c.S(t), "periyot": periyot})


def k_zaman_gruplu(c: Baglam):
    if not (t := c.tarih()):
        return None
    B, z = c.B, (lambda p: {"sutun": c.S(t), "periyot": p})
    secenek = [("sayim", None, "ay", f"her ay kaç {B['tekil']} var"), ("sayim", None, "yil", f"yıllara göre {B['tekil']} sayısı"),
               ("sayim", None, "ay", f"aylık {B['tekil']} sayısı")]
    if (top := c.olculer(yogun=False)):
        o = c.rng.choice(top)
        O = c.ifade(o)
        secenek += [("toplam", o, "ay", f"aylara göre toplam {O['yalin']}"), ("toplam", o, "ceyrek", f"çeyrek bazında toplam {O['yalin']}"),
                    ("toplam", o, "yil", f"yıllık toplam {O['yalin']}")]
    if (yog := c.olculer(yogun=True)):
        o = c.rng.choice(yog)
        O = c.ifade(o)
        secenek += [("ortalama", o, "ay", f"aylık ortalama {O['yalin']}"), ("ortalama", o, "yil", f"yıllara göre ortalama {O['yalin']}")]
    islem, o, p, k = c.kalip(secenek)
    return k, plan(islem, c.S(o) if o else None, zaman=z(p))


def k_liste_filtre(c: Baglam):
    B = c.B
    if (kat := c.roldekiler("kategori")) and c.rng.random() < 0.4:
        g = c.rng.choice(kat)
        v, d = c.deger(g)
        if c.rng.random() < 0.25:
            k = c.kalip([f"{d[0]} dışındaki {B['cogul_belirtme']} listele", f"{d[0]} olmayan {B['cogul_belirtme']} göster"])
            return k, plan("liste", filtreler=[F(c.S(g), "!=", v)])
        k = c.kalip([f"{c.deger_belirtme(d)} listele", f"{c.deger_belirtme(d)} göster",
                          f"bana {c.deger_belirtme(d)} getir"])
        return k, plan("liste", filtreler=[F(c.S(g), "==", v)])
    if not (ol := c.olculer()):
        return None
    e = c.rng.choice(ol)
    E = c.ifade(e)
    op, x, m = c.esik(e)
    k = c.kalip([f"{E['iyelik']} {m} olan {B['cogul_belirtme']} listele", f"{E['iyelik']} {m} olan {B['cogul']}",
                      f"{E['iyelik']} {m} olan {B['cogul_belirtme']} göster", f"{E['iyelik']} {m} olan kayıtlar"])
    return k, plan("liste", filtreler=[F(c.S(e), op, x)])


def k_esik_toplu(c: Baglam):
    B, ol = c.B, c.olculer()
    if not ol:
        return None
    o = c.rng.choice(ol)
    O = c.ifade(o)
    kat = c.roldekiler("kategori")
    if kat and c.rng.random() < 0.5:
        g = c.rng.choice(kat)
        v, d = c.deger(g)
        if c.rng.random() < 0.2:
            return f"{d[0]} dışındaki {c.ait(O, 'ortalama ')}", \
                plan("ortalama", c.S(o), filtreler=[F(c.S(g), "!=", v)])
        if not c.kv(o).get("yogun", True) and c.rng.random() < 0.4:
            return c.ait(O, "toplam ", d), plan("toplam", c.S(o), filtreler=[F(c.S(g), "==", v)])
        return c.kalip([c.ait(O, "ortalama ", d), f"{c.ait(O, '', d, 'ilgi')} ortalaması"]), \
            plan("ortalama", c.S(o), filtreler=[F(c.S(g), "==", v)])
    diger = [e for e in ol if e != o]
    if not diger:
        return None
    e = c.rng.choice(diger)
    E = c.ifade(e)
    op, x, m = c.esik(e)
    if c.rng.random() < 0.3:
        return f"{E['iyelik']} {m} olan kaç {B['tekil']} var", plan("sayim", filtreler=[F(c.S(e), op, x)])
    return f"{E['iyelik']} {m} olan {c.ait(O, 'ortalama ')}", \
        plan("ortalama", c.S(o), filtreler=[F(c.S(e), op, x)])


def k_ilk_n_grup(c: Baglam):
    """'ortalama X en yüksek 3 Y' / 'ortalama X en yüksek olan Y' (Y grup: toplu + boyut + sıralama)."""
    B, kat = c.B, c.roldekiler("kategori")
    if not kat:
        return None
    g = c.rng.choice(kat)
    G = c.ifade(g)
    ngrup = c.t.df[c.S(g)].nunique()
    n = c.rng.choice([1, 1, 2, 3]) if ngrup > 3 else c.rng.choice([1, 1, 2])
    yon, w = c.rng.choice([("azalan", "en yüksek"), ("artan", "en düşük")])
    sira = {"yon": yon, "n": n}
    nm = "" if n == 1 else f"{n} "
    if c.rng.random() < 0.3:
        w2 = "en çok" if yon == "azalan" else "en az"
        k = c.kalip([f"{w2} {B['tekil']} olan {nm}{G['yalin']}", f"{B['tekil']} sayısı {w} olan {nm}{G['yalin']}"])
        return k, plan("sayim", boyut=c.S(g), siralama=sira)
    if not (ol := c.olculer()):
        return None
    o = c.rng.choice(ol)
    O = c.ifade(o)
    islem = "ortalama" if c.kv(o).get("yogun", True) or c.rng.random() < 0.5 else "toplam"
    k = c.kalip([f"{islem} {O['yalin']} {w} olan {nm}{G['yalin']}", f"{O['ilgi']} {islem}ı {w} {nm}{G['yalin']}"
                      if islem == "toplam" else f"{O['ilgi']} ortalaması {w} {nm}{G['yalin']}",
                      f"{islem} {O['yalin']} değeri {w} olan {nm}{G['yalin']}"]
                     + ([f"hangi {G['yalin']} {islem} {O['yalin']} bakımından {w}"] if n == 1 else []))
    return k, plan(islem, c.S(o), boyut=c.S(g), siralama=sira)


def _yon(c: Baglam, o):
    """(yön, sıfat sözü, fiil sözü | None): azalan 'en yüksek' / 'en çok ödünç alınan', artan 'en düşük' / 'en ucuz'."""
    yon, w = c.rng.choice([("azalan", "en yüksek"), ("artan", "en düşük"), ("azalan", "en fazla"), ("artan", "en az")])
    fiil = c.kv(o).get("fiil")
    return yon, w, (fiil["cok" if yon == "azalan" else "az"] if fiil else None)


def k_ilk_n_satir(c: Baglam):
    if not (ol := c.olculer()):
        return None
    o = c.rng.choice(ol)
    O, B = c.ifade(o), c.B
    n = c.rng.choice([3, 5, 10])
    yon, w, fiil = _yon(c, o)
    w = {"en fazla": "en yüksek", "en az": "en düşük"}.get(w, w)
    kaliplar = [f"{O['iyelik']} {w} {n} {B['tekil']}", f"{O['iyelik']} {w} olan {n} {B['tekil']}",
                f"{O['iyelik']} {w} {n} {B['tekil']} listele", f"{O['yalin']} bakımından {w} {n} {B['tekil']}",
                f"{w} {O['yalin']} değerine sahip {n} {B['tekil']}"]
    if yon == "azalan":
        kaliplar.append(f"{O['yalin']} sıralamasında ilk {n} {B['tekil']}")
    if fiil:
        kaliplar += [f"{fiil} {n} {B['tekil']}", f"{fiil} {n} {B['tekil']} hangileri", f"{fiil} {n} {B['tekil']} listele"] * 2
    return c.kalip(kaliplar), plan("liste", c.S(o), siralama={"yon": yon, "n": n})


def k_tek_satir(c: Baglam):
    """'X'i en yüksek olan gönderi': satırın kendisi (liste + n=1, eşitler dahil)."""
    if not (ol := c.olculer()):
        return None
    o = c.rng.choice(ol)
    O, B = c.ifade(o), c.B
    yon, w, fiil = _yon(c, o)
    kaliplar = [f"{O['iyelik']} {w} olan {B['tekil']}", f"{O['iyelik']} {w} olan {B['tekil_ilgi']} bilgilerini göster",
                f"{w} {O['yalin']} hangi {B['tekil_yonelme']} ait", f"{O['iyelik']} {w} olan {B['tekil']} hangisi",
                f"{O['iyelik']} {w} olan {B['tekil']} kayıtlarını getir", f"{O['iyelik']} {w} olan {B['tekil']} hangisidir",
                f"{w} {O['yalin']} değerine sahip {B['tekil']}"]
    if fiil:
        kaliplar += [f"{fiil} {B['tekil']}", f"{fiil} {B['tekil']} hangisi", f"{fiil} {B['tekil_ilgi']} bilgileri"] * 2
    return c.kalip(kaliplar), plan("liste", c.S(o), siralama={"yon": yon, "n": 1})


def k_grup_karsilastir(c: Baglam):
    B, kat, ol = c.B, c.roldekiler("kategori"), c.olculer()
    if not kat:
        return None
    g = c.rng.choice(kat)
    i = 0 if c.t.deger_dili == "tr" else 1
    mevcut = set(c.t.df[c.S(g)].unique())
    adaylar = [d for d in c.kv(g)["degerler"] if d[i] in mevcut]
    if len(adaylar) < 2:
        return None
    a, b = c.rng.sample(adaylar, 2)
    isim = "isim" in (a[3], b[3])
    ilgi, belirtme = (B["cogul_iyelik_ilgi"], B["cogul_iyelik_belirtme"]) if isim else (B["cogul_ilgi"], B["cogul_belirtme"])
    filtre = [F(c.S(g), "in", [a[i], b[i]])]
    fiil = c.rng.choice(["karşılaştır", "kıyasla"])
    if not ol or c.rng.random() < 0.15:
        return f"{a[2]} ve {b[2]} {B['tekil']} sayısını {fiil}", plan("sayim", boyut=c.S(g), filtreler=filtre)
    o = c.rng.choice(ol)
    O = c.ifade(o)
    if O.get("sifat_tamlamasi"):                     # "ekspres ve standart gönderilerde harcanan süreyi"
        ilgi = belirtme = c.bulunma(["", "", "", "isim" if isim else "sifat"]).strip()
    yogun = c.kv(o).get("yogun", True)
    varsayilan = "ortalama"            # SEMA: grup karşılaştırmada işlem söylenmezse ortalama (ölçü yoğun olmasa da)
    secenek = [("ortalama", f"{a[2]} ve {b[2]} {ilgi} ortalama {O['belirtme']} {fiil}"),
               ("ortalama", f"{a[2]} ile {b[2]} {ilgi} ortalama {O['belirtme']} {fiil}"),
               ("ortalama", f"ortalama {O['yalin']} açısından {a[2]} ve {b[2]} {belirtme} {fiil}"),
               (varsayilan, f"{O['yalin']} bakımından {a[2]} ile {b[2]} {belirtme} {fiil}"),
               (varsayilan, f"{a[2]} ve {b[2]} {ilgi} {O['belirtme']} {fiil}")]
    if not yogun:
        secenek.append(("toplam", f"{a[2]} ve {b[2]} {ilgi} toplam {O['belirtme']} {fiil}"))
    islem, k = c.kalip(secenek)
    return k, plan(islem, c.S(o), boyut=c.S(g), filtreler=filtre)


def k_kat_iliski(c: Baglam):
    """Kategorik-sayısal ilişki -> gruplu ortalama (karar 2026-12-10, C)."""
    kat, ol = c.roldekiler("kategori"), c.olculer()
    if not kat or not ol:
        return None
    g, o = c.rng.choice(kat), c.rng.choice(ol)
    G, O = c.ifade(g), c.ifade(o)
    k = c.kalip([f"{G['yalin']} ile {O['yalin']} arasındaki ilişki", f"{G['yalin']} ile {O['yalin']} arasında ilişki var mı",
                      f"{O['yalin']} {G['gore']} değişiyor mu", f"{G['yalin']} {O['yalin']} üzerinde etkili mi",
                      f"{G['yalin']} ve {O['yalin']} arasındaki korelasyon", f"{O['yalin']} ile {G['yalin']} ilişkisini incele"])
    return k, plan("ortalama", c.S(o), boyut=c.S(g))


def k_iliski(c: Baglam):
    ol = c.olculer()
    if len(ol) < 2:
        return None
    x, y = c.rng.sample(ol, 2)
    X, Y = c.ifade(x), c.ifade(y)
    k = c.kalip([f"{X['yalin']} ile {Y['yalin']} arasındaki ilişki", f"{X['yalin']} ve {Y['yalin']} arasında korelasyon var mı",
                      f"{X['yalin']} arttıkça {Y['yalin']} artıyor mu", f"{X['yalin']} ile {Y['yalin']} arasındaki korelasyonu hesapla",
                      f"{X['yalin']} ve {Y['yalin']} ilişkili mi", f"{X['yalin']} ile {Y['yalin']} arasındaki bağı göster"])
    return k, plan("iliski", c.S(y), olcu2=c.S(x))            # SEMA: önce anılan X ekseni (olcu2)


def k_ek_olculer(c: Baglam):
    kat = c.roldekiler("kategori")
    yogun = c.rng.random() < 0.6
    ol = c.olculer(yogun=yogun)
    if len(ol) < 2:
        yogun = not yogun
        ol = c.olculer(yogun=yogun)
    if len(ol) < 2:
        return None
    sec = c.rng.sample(ol, 3 if len(ol) >= 3 and c.rng.random() < 0.25 else 2)
    I = [c.ifade(k)["yalin"] for k in sec]
    adlar = " ve ".join(I) if len(I) == 2 else f"{I[0]}, {I[1]} ve {I[2]}"
    islem = "ortalama" if yogun else c.rng.choice(["toplam", "ortalama"])
    if kat and c.rng.random() < 0.7:
        g = c.rng.choice(kat)
        G = c.ifade(g)
        k = c.kalip([f"{G['gore']} {islem} {adlar}", f"{G['yalin']} bazında {islem} {adlar}",
                          f"her {G['yalin']} için {islem} {adlar}"])
        return k, plan(islem, c.S(sec[0]), boyut=c.S(g), ek=[c.S(s) for s in sec[1:]])
    return c.kalip([f"{islem} {adlar}", f"{islem} {adlar} değerleri"]), \
        plan(islem, c.S(sec[0]), ek=[c.S(s) for s in sec[1:]])


def k_pay(c: Baglam):
    B, kat = c.B, c.roldekiler("kategori")
    if not kat:
        return None
    g = c.rng.choice(kat)
    G = c.ifade(g)
    r = c.rng.random()
    if r < 0.5:
        v, d = c.deger(g)
        k = c.kalip([f"{c.deger_ilgi(d)} oranı", f"{c.deger_ilgi(d)} yüzdesi", f"{c.deger_ilgi(d)} tüm {B['cogul']} içindeki payı"])
        return k, plan("sayim", pay=[F(c.S(g), "==", v)])
    if r < 0.75 or not (top := c.olculer(yogun=False)):
        return c.kalip([f"{G['cogul_ilgi']} {B['tekil']} sayısındaki payı", f"{G['gore']} {B['cogul_ilgi']} yüzdesi"]), \
            plan("sayim", boyut=c.S(g), pay=[])
    o = c.rng.choice(top)
    O = c.ifade(o)
    return c.kalip([f"{G['cogul_ilgi']} toplam {O['yalin']} içindeki payı", f"{G['gore']} {O['yalin']} payı"]), \
        plan("toplam", c.S(o), boyut=c.S(g), pay=[])


# --- ret (her neden ayrı tür) -----------------------------------------------------------------------------------
def k_ret_veri_degistirme(c: Baglam):
    B, ol, kat = c.B, c.olculer(), c.roldekiler("kategori")
    sec = [f"{B['cogul_belirtme']} sil", f"tabloya yeni bir {B['tekil']} ekle", "tüm kayıtları sil",
           "eksik değerleri ortalamayla doldur", "tekrar eden kayıtları kaldır", "boş satırları sil",
           "tabloya yeni bir sütun ekle", "verideki hataları düzelt", f"ilk 10 {B['tekil']} kaydını sil",
           "tabloyu temizleyip kaydet", f"{B['cogul_belirtme']} yeniden numaralandır"]
    if ol:
        o = c.rng.choice(ol)
        O = c.ifade(o)
        x = c.sayi(float(c.t.df[c.S(o)].median()), c.kv(o).get("ondalik", 0))
        sec += [f"{O['belirtme']} yüzde 10 artır", f"{O['yalin']} değerlerini sıfırla", f"{O['belirtme']} 2 katına çıkar",
                f"bütün {O['yalin']} değerlerini {x} olarak güncelle", f"{O['yalin']} sütunundaki aykırı değerleri sil",
                f"{O['belirtme']} yuvarla ve tabloya yaz", f"{O['yalin']} sütununu sil", f"{O['belirtme']} yüzde 5 düşür",
                f"{O['yalin']} boş olan satırları kaldır"]
    if kat:
        g = c.rng.choice(kat)
        G = c.ifade(g)
        v, d = c.deger(g)
        sec += [f"{G['yalin']} sütununu kaldır", f"{d[0]} olan kayıtları sil", f"{G['yalin']} sütununun adını değiştir",
                f"{d[0]} değerlerini düzelt", f"{c.deger_belirtme(d)} tablodan çıkar"]
        if len(c.kv(g)["degerler"]) > 1:
            d2 = c.rng.choice([e for e in c.kv(g)["degerler"] if e != d])
            sec.append(f"{d[0]} yazan yerleri {d2[0]} olarak değiştir")
    return c.kalip(sec), None, "veri_degistirme"


def k_ret_tahmin(c: Baglam):
    if not (ol := c.olculer()):
        return None
    O, B = c.ifade(c.rng.choice(ol)), c.B
    k = c.kalip([f"gelecek ay {O['yalin']} ne olur", f"önümüzdeki yıl {c.ait(O, bicim='belirtme')} tahmin et",
                      f"{O['yalin']} için gelecek yılın tahminini yap", f"yeni bir {B['tekil']} için {O['belirtme']} tahmin et",
                      f"{O['yalin']} gelecekte artacak mı", f"seneye {O['yalin']} ne kadar olur"])
    return k, None, "tahmin"


def _benzer(a: str, b: str) -> bool:
    from ortak.metin import ascii_katla
    ka = {ascii_katla(w)[:4] for w in a.lower().split() if len(w) >= 3}
    kb = {ascii_katla(w)[:4] for w in b.lower().split() if len(w) >= 3}
    return bool(ka & kb)


def k_ret_tabloda_yok(c: Baglam):
    """Tabloda karşılığı olmayan bilgi. Çoğunlukla (%75) alanın kendi konusundan: bu tablodan düşen ölçü ya da
    alanın 'yok' listesi (hiçbir tabloda sütunu yok); kalanı başka alanın ölçüsü (genel ölçü kelimesi taşımayan) ya
    da genel bilgi (telefon numaraları). Tablodaki bir kavramla kelime paylaşan aday atılır (belirsiz olurdu)."""
    from ortak.metin import ascii_katla
    B = c.B
    mevcut = " ".join(v["yalin"] for k in c.t.sutun for v in c.kv(k).get("ifade", []))
    mevcut += " " + " ".join(c.t.sutun.values())
    ayni = [c.rng.choice(c.kv(k)["ifade"]) for k in c.t.dusen if c.kv(k)["rol"] in ("olcu", "olcek")]
    ayni += c.a.get("yok", [])
    baska = [kv["ifade"][0] for alan, a in c.sozluk.items() if alan != c.t.alan
             for kv in a["kavramlar"].values() if kv["rol"] == "olcu"]
    baska = [X for X in baska if not any(g in ascii_katla(X["yalin"]) for g in GENEL_OLCU)]
    ayni = [X for X in ayni if not _benzer(X["yalin"], mevcut)]
    baska = [X for X in baska if not _benzer(X["yalin"], mevcut)]
    r = c.rng.random()
    if r < 0.75 and ayni:
        X = c.rng.choice(ayni)
    elif r < 0.9 and baska:
        X = c.rng.choice(baska)
    else:
        return f"{B['cogul_ilgi']} {c.kalip(GENEL_YOK)}", None, "tabloda_yok"
    k = c.kalip([f"ortalama {X['yalin']} nedir", f"{X['iyelik']} en yüksek olan {B['tekil']}",
                      f"toplam {X['yalin']}", c.ait(X), f"{X['ilgi']} medyanı", f"{X['yalin']} dağılımı"])
    return k, None, "tabloda_yok"


def k_ret_anlamsiz(c: Baglam):
    return c.kalip(ANLAMSIZ), None, "anlamsiz"


KALIPLAR = [  # (tür, işlev, ağırlık)
    ("ortalama", k_ortalama, 5), ("grup_ortalama", k_grup_ortalama, 8), ("toplam", k_toplam, 6), ("sayim", k_sayim, 7),
    ("min", k_min, 4), ("maks", k_maks, 3), ("medyan", k_medyan, 3), ("std_sapma", k_std, 2), ("dagilim", k_dagilim, 4),
    ("egilim", k_egilim, 4), ("zaman_gruplu", k_zaman_gruplu, 4), ("liste_filtre", k_liste_filtre, 6),
    ("esik_toplu", k_esik_toplu, 6), ("ilk_n_grup", k_ilk_n_grup, 5), ("ilk_n_satir", k_ilk_n_satir, 2),
    ("tek_satir", k_tek_satir, 7), ("grup_karsilastir", k_grup_karsilastir, 7), ("kat_iliski", k_kat_iliski, 4),
    ("iliski", k_iliski, 4), ("ek_olculer", k_ek_olculer, 4.5), ("pay", k_pay, 4.5),
    ("ret_veri_degistirme", k_ret_veri_degistirme, 2.5), ("ret_tahmin", k_ret_tahmin, 2.5),
    ("ret_tabloda_yok", k_ret_tabloda_yok, 4.5), ("ret_anlamsiz", k_ret_anlamsiz, 2.5)]


# --- doğrulama ve çıktı -------------------------------------------------------------------------------------------
def dogrula(c_, t: Tablo, d: dict) -> tuple[object, str]:
    from data.executor import calistir
    from eval.egitim.uretec import Ornek, suz
    p, neden = suz(c_, Ornek(t.veri, "", d, "", ""))
    if p is None:
        return None, neden
    if p.filtreler or (p.pay and p.pay.kosul):
        s = calistir(c_.planlayici(t.veri).profil.df, p)
        if p.filtreler and not (0 < s.satir_sonra < s.satir_once):
            return None, "filtre_etkisiz"
    return p, ""


def rol_uyumu(pl, t: Tablo, sozluk: dict) -> list[str]:
    """Sözlükteki rolle sistemin çıkardığı rol uyuşmuyorsa (bilgi; plan yine süzgeçten geçer)."""
    from nlu.roles import Rol
    beklenen = {"kimlik": Rol.KIMLIK, "tarih": Rol.ZAMAN, "kategori": Rol.BOYUT, "olcu": Rol.OLCU}
    farklar = []
    for k, ad in t.sutun.items():
        rol, r = sozluk[t.alan]["kavramlar"][k]["rol"], pl.roller.get(ad)
        if r is None:
            farklar.append(f"{ad}: profilde yok")
        elif rol == "olcek":
            if not getattr(r, "olcek", False):
                farklar.append(f"{ad}: ölçek bekleniyordu, {r.ana.value}")
        elif r.ana is not beklenen[rol]:
            farklar.append(f"{ad}: {rol} bekleniyordu, {r.ana.value}")
    return farklar


def anlamlandirma_hazirla(veri: str, sunucu: bool) -> str:
    """Kullanım anındaki gibi: Türkçe olmayan sütun adlarının karşılıkları modelden (bir kez; ayrı önbellek)."""
    from data.loader import yukle
    from data.profiler import profille
    from data.reshape import duzenle
    from eval.run_experiments import veri_yolu
    from nlu.anlamlandirma import anlamlandir
    profil = profille(duzenle(yukle(veri_yolu(VERI, veri)).df).df)
    return anlamlandir(profil, klasor=ANLAMLANDIRMA, model_cagir=sunucu).durum


def tablo_plani(rng: random.Random, sozluk: dict, n_tablo: int) -> tuple[list[str], list[str], list[bool]]:
    """Tablo başına alan sırası, sütun adı stili, değer dili tersliği (uret ile önbellek kipi aynı sırayı kullanır)."""
    alanlar = list(sozluk)
    rng.shuffle(alanlar)
    stiller = paylar(rng, n_tablo, STILLER, STIL_AGIRLIK)
    ters = paylar(rng, n_tablo, [True, False], [0.2, 0.8])          # değer dili sütun adı dilinin tersi
    stiller = [("ascii_buyuk" if s == "ascii" and rng.random() < ASCII_BUYUK else s) for s in stiller]
    return alanlar, stiller, ters


def tablolari_kur(n_tablo: int, klasor: str, tohum: int):
    """uret'in kurduğu tabloların aynısı, sırayla (komut üretmeden)."""
    sozluk = sozluk_oku()
    alanlar, stiller, ters = tablo_plani(random.Random(tohum), sozluk, n_tablo)
    for tid in range(n_tablo):
        yield tablo_uret(random.Random(tohum * 1000 + tid), sozluk, alanlar[tid % len(alanlar)], klasor, tid,
                         stiller[tid], ters[tid])


def onbellek_tamamla(n_tablo: int, klasor: str, tohum: int) -> Counter:
    """Yalnız tablolar ve sütun karşılıkları (sunucu açık); eğitim dosyaları sonra sunucusuz yazılabilsin."""
    durum = Counter()
    for t in tablolari_kur(n_tablo, klasor, tohum):
        d = anlamlandirma_hazirla(t.veri, True)
        durum[d] += 1
        print(f"{t.veri}: {d}", flush=True)
    return durum


def uret(n_tablo: int, n_komut: int, klasor: str, tohum: int, dogrulama_orani: float = 0.1, sunucu: bool = False):
    import eval.run_experiments as deney
    from eval.egitim.uretec import bozuk_yaz
    from eval.run_experiments import Calistirici
    from nlu.planner import Ayarlar
    from nlu.yerel_model import anilma_sirasi, hedef_metni, kisa_girdi, ret_metni
    rng = random.Random(tohum)
    sozluk = sozluk_oku()
    eski_klasor, deney.ANLAMLANDIRMA_KLASORU = deney.ANLAMLANDIRMA_KLASORU, ANLAMLANDIRMA   # planlayıcı buradan okur
    c_ = Calistirici(Ayarlar(), bugun=BUGUN)
    n_dog = max(1, round(n_tablo * dogrulama_orani))
    alanlar, stiller, ters = tablo_plani(rng, sozluk, n_tablo)
    ornekler, atilan, rol_farki, tablolar, anl, kalip_kaydi = [], Counter(), {}, [], Counter(), {}
    for tid in range(n_tablo):
        t = tablo_uret(random.Random(tohum * 1000 + tid), sozluk, alanlar[tid % len(alanlar)], klasor, tid,
                       stiller[tid], ters[tid])
        tablolar.append(t)
        anl[anlamlandirma_hazirla(t.veri, sunucu)] += 1
        pl = c_.planlayici(t.veri)
        if (f := rol_uyumu(pl, t, sozluk)):
            rol_farki[t.veri] = f
        bolum = "dogrulama" if tid >= n_tablo - n_dog else "egitim"
        c = Baglam(rng, sozluk, t, bolum == "dogrulama", kalip_kaydi)
        gorulen, deneme = set(), 0
        while len(gorulen) < n_komut and deneme < n_komut * 20:
            deneme += 1
            tur, fn, _ = rng.choices(KALIPLAR, [w for *_, w in KALIPLAR])[0]
            c.yeni_kalip = False
            try:
                r = fn(c)
            except (IndexError, ValueError) as e:            # uygun değer yok
                atilan[f"{tur}: kurulamadı ({type(e).__name__})"] += 1
                continue
            if r is None:
                continue
            komut, d = r[0], r[1]
            ret = r[2] if len(r) > 2 else ""
            stil = "duz"
            if rng.random() < BOZUK_ORAN:
                komut, stil = bozuk_yaz(komut, rng, tek_dolgu=True, tr_kucuk=True), "bozuk"
            if komut in gorulen:
                continue
            p = None
            if d is not None:
                p, neden = dogrula(c_, t, d)
                if p is None:
                    atilan[f"{tur}: {neden.split(':')[0]}"] += 1
                    continue
            gorulen.add(komut)
            mesajlar = kisa_girdi(pl, komut, Path(t.veri).name)
            satir = {"veri": t.veri, "kaynak": f"kavram:{tur}", "bolum": bolum, "alan": t.alan, "stil": t.stil,
                     "deger_dili": t.deger_dili, "komut_stili": stil, "tur": tur, "komut": komut,
                     "yeni_kalip": c.yeni_kalip}
            if bolum == "egitim":
                mesajlar.append({"role": "assistant", "content": ret_metni(ret) if p is None else hedef_metni(p)})
                satir["messages"] = mesajlar
            else:
                satir.update(kume="kavram", messages=mesajlar, sira=anilma_sirasi(pl, komut),
                             tarih_sutunlari=list(pl.tarih_sutunlari), beklenen=None if p is None else p.to_dict())
                if p is None:
                    satir["beklenen_ret"] = ret
            ornekler.append(satir)
    deney.ANLAMLANDIRMA_KLASORU = eski_klasor
    assert not any(o["yeni_kalip"] for o in ornekler if o["bolum"] == "egitim")
    anl["_kalip"] = kalip_kaydi
    return ornekler, atilan, rol_farki, tablolar, anl


def rapor(ornekler, atilan, rol_farki, tablolar, anl, rng: random.Random, n_ornek: int = 50) -> str:
    def tablo(sayac: Counter, baslik: str) -> list[str]:
        top = sum(sayac.values())
        return [f"| {baslik} | sayı | % |", "|---|---|---|"] + [f"| {k} | {v} | {100 * v / top:.1f} |"
                                                                 for k, v in sayac.most_common()] + [""]
    t = [f"# Kavram üreteci pilotu: {len(tablolar)} tablo, {len(ornekler)} örnek "
         f"(eğitim {sum(o['bolum'] == 'egitim' for o in ornekler)}, doğrulama "
         f"{sum(o['bolum'] == 'dogrulama' for o in ornekler)})", ""]
    t += ["## Tür dağılımı"] + tablo(Counter(o["tur"] for o in ornekler), "tür")
    t += ["## Stil dağılımı"] + tablo(Counter(o["stil"] for o in ornekler), "sütun adı stili")
    t += tablo(Counter(o["deger_dili"] for o in ornekler), "değer dili")
    t += tablo(Counter(o["komut_stili"] for o in ornekler), "komut stili")
    t += tablo(Counter(t_.stil for t_ in tablolar), "tablo başına sütun adı stili")
    kk = anl.pop("_kalip", {})
    dog = [o for o in ornekler if o["bolum"] == "dogrulama"]
    t += ["## Ayrık kalıplar (yalnız doğrulama tablolarında)", "",
          f"Görülen kalıp kimliği {len(kk)}, ayrık {sum(kk.values())} (%{100 * sum(kk.values()) / max(1, len(kk)):.1f}). "
          f"Doğrulama örneklerinde ayrık kalıplı: {sum(o['yeni_kalip'] for o in dog)}/{len(dog)}. Eğitimde: 0.", ""]
    t += ["## Sütun karşılıkları (anlamlandırma, tablo başına)"] + tablo(anl, "durum")
    t += ["## Alan dağılımı"] + tablo(Counter(o["alan"] for o in ornekler), "alan")
    t += ["## Doğrulamada atılan"] + (tablo(atilan, "tür: neden") if atilan else ["yok", ""])
    t += ["## Sözlük rolü ile sistemin rolü farklı (bilgi)", ""]
    t += [f"- {v}: {'; '.join(f)}" for v, f in rol_farki.items()] or ["yok"]
    t += ["", f"## Rastgele {n_ornek} komut", "", "| # | tablo (stil) | tür | komut | hedef |", "|---|---|---|---|---|"]
    for i, o in enumerate(rng.sample(ornekler, min(n_ornek, len(ornekler))), 1):
        if o["bolum"] == "egitim":
            hedef = json.loads(o["messages"][-1]["content"])
        else:
            hedef = o["beklenen"] or {"ret": o.get("beklenen_ret")}
        hedef = {k: v for k, v in hedef.items() if v not in (None, [], {})}
        t.append(f"| {i} | {Path(o['veri']).name} ({o['stil']}) | {o['tur']} | {o['komut']} | "
                 f"`{json.dumps(hedef, ensure_ascii=False)}` |")
    return "\n".join(t) + "\n"


def kontrol_listesi(sozluk: dict) -> str:
    """Kullanıcının Türkçe ek denetimi için: her biçim ve nerede kullanıldığı, örnek tamlamayla. Sıfat tamlaması
    olarak işaretlenen ifadeler en başta (kullanıcı kararı 2026-12-10)."""
    def ornek_olcu(c: Baglam, f: dict) -> str:
        return (f"\"{c.ait(f, 'ortalama ')}\", \"{c.ait(f, bicim='ilgi')} medyanı\", \"{f['iyelik']} 5 üzerinde olan "
                f"{c.B['cogul']}\", \"{f['belirtme']} karşılaştır\"")

    def baglam(alan):
        return Baglam(random.Random(0), sozluk, Tablo("", alan, "", "", {}, []))

    t = ["# Kavram sözlüğü: Türkçe ek biçimleri kontrol listesi", "",
         "Kaynak: `eval/egitim/kavramlar.yaml` (bu dosya ondan üretilir: `python -m eval.egitim.kavram_uretec "
         "--kontrol-listesi eval/egitim/kavram_kontrol.md`). Yanlış bir biçimi YAML'da düzeltin; eğitimden önce "
         "veri yeniden üretilir.", "",
         "## 1. Sıfat tamlaması olarak işaretlenenler (iyelik eki almaz)", "",
         "Kural (kullanıcı, 2026-12-10): başta sıfat olan adlar (-an/-en sıfat-fiil, \"tahmini\", \"ekili\", "
         "\"aylık\", \"mevcut\") TEK BAŞINA iyelik eki almaz: \"ortalama harcanan süre\", \"harcanan sürenin "
         "medyanı\", \"harcanan süreyi karşılaştır\". Satırın özelliğini anlatan \"… olan\" kalıbında iyelik ekli "
         "biçim kullanılır: \"harcanan süresi 5 üzerinde olan görevler\", \"ekili alanı en büyük olan tarla\". "
         "Kalıplar bu ifadeleri birimin ilgi hâline bağlamaz, bulunma hâli kullanır: \"görevlerde ortalama harcanan "
         "süre\".", ""]
    for alan, a in sozluk.items():
        c = baglam(alan)
        ifadeler = [(k, f) for k, kv in a["kavramlar"].items() for f in kv.get("ifade", [])]
        ifadeler += [("yok", f) for f in a.get("yok", [])]
        for k, f in ifadeler:
                if f.get("sifat_tamlamasi"):
                    t.append(f"- [ ] {alan} `{k}`: yalın **{f['yalin']}**, iyelik (… olan) **{f['iyelik']}**, belirtme "
                             f"**{f['belirtme']}**, ilgi **{f['ilgi']}**")
                    t.append(f"    - örnek: {ornek_olcu(c, f)}")
    t += ["", "İşaretlenmeyen (kullanıcı kararı 2026-12-10): banka_kredi `yas` \"başvuran yaşı\" isim tamlamasıdır "
          "(başvuran yaşının, ortalama başvuran yaşı); sütun adlarındaki \"Bulunan Hata\", \"Tahmini Arı Sayısı\" komutta kullanılmaz.", "",
          "## 2. Alanlar", "",
          "Biçimlerin kalıplarda kullanımı:",
          "- birim `cogul_ilgi`: \"**gönderilerin** ortalama ağırlığı\"; `cogul_belirtme`: \"**gönderileri** listele\"",
          "- birim `cogul_iyelik_ilgi` / `cogul_iyelik_belirtme`: isim türü değerle \"buğday **tarlalarının**\"",
          "- birim `tekil_ilgi`: \"… olan **gönderinin** bilgilerini göster\"; `tekil_yonelme`: \"hangi **gönderiye** ait\"",
          "- birim bulunma (koddan türetilir, sıfat tamlamasıyla): \"**gönderilerde** ortalama …\", \"buğday **tarlalarında**\"",
          "- ölçü `iyelik`: \"gönderilerin **ağırlığı**\", \"**ağırlığı** 5 üzerinde olan\"; `belirtme`: \"**ağırlığını** "
          "karşılaştır\"; `ilgi`: \"**ağırlığının** medyanı\"",
          "- ölçü `fiil`: \"**en çok ödünç alınan** 3 kitap\" (azalan), \"**en az ödünç alınan** kitap\" (artan)",
          "- kategori `gore`: \"**bölgeye göre** ortalama …\"; `cogul_ilgi`: \"**bölgelerin** dağılımı\"",
          "- değer `sifat`: \"**kuzeydeki** gönderilerin\"; `isim`: \"**buğday** tarlalarının\"",
          "- `yok`: tabloda_yok reddi için alanın konusundan, hiçbir tabloda olmayan ölçüler", ""]
    for alan, a in sozluk.items():
        B, c = a["birim"], baglam(alan)
        t += [f"### {alan}", "", "- [ ] birim: " + ", ".join(f"{k}: **{v}**" for k, v in B.items())
              + f"; bulunma: **{c.bulunma()}**, iyelikli bulunma: **{c.bulunma(['', '', '', 'isim']).strip()}**"]
        for k, kv in a["kavramlar"].items():
            ad = " / ".join(", ".join(x) if isinstance(x, list) else x for x in kv["ad"].values())
            t.append(f"- [ ] `{k}` ({kv['rol']}): {ad}")
            if kv["rol"] in ("kimlik", "tarih"):
                continue
            if "fiil" in kv:
                t.append(f"    - fiil: **{kv['fiil']['cok']}** 3 {B['tekil']} / **{kv['fiil']['az']}** {B['tekil']}")
            for f in kv["ifade"]:
                isaret = " (sıfat tamlaması)" if f.get("sifat_tamlamasi") else ""
                t.append("    - " + ", ".join(f"{x}: **{y}**" for x, y in f.items() if x != "sifat_tamlamasi") + isaret)
                if kv["rol"] in ("olcu", "olcek"):
                    t.append(f"      - örnek: {ornek_olcu(c, f)}")
                else:
                    t.append(f"      - örnek: \"{f['gore']} ortalama …\", \"{f['cogul_ilgi']} dağılımı\"")
            for d in kv.get("degerler", []):
                t.append(f"    - değer {d[0]} / {d[1]}: ifade **{d[2]}** ({d[3]}) → \"{c.deger_ilgi(d)} …\", "
                         f"\"{c.bulunma(d)} …\"")
        for f in a.get("yok", []):
            t.append(f"- [ ] yok: " + ", ".join(f"{x}: **{y}**" for x, y in f.items() if x != "sifat_tamlamasi")
                     + (" (sıfat tamlaması)" if f.get("sifat_tamlamasi") else ""))
        t.append("")
    return "\n".join(t) + "\n"


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m eval.egitim.kavram_uretec")
    p.add_argument("--tablo", type=int, default=20)
    p.add_argument("--komut", type=int, default=15)
    p.add_argument("--tohum", type=int, default=20261210)
    p.add_argument("--klasor", default="egitim2/pilot", help="eval/datasets altında tablo klasörü")
    p.add_argument("--cikti", type=Path)
    p.add_argument("--dogrulama-orani", type=float, default=0.1)
    p.add_argument("--kontrol-listesi", type=Path)
    p.add_argument("--sunucu", action="store_true",
                   help="sütun karşılıklarını yerel modelden üret (önbellekte yoksa); kapalıysa yalnız önbellek")
    p.add_argument("--ornek", type=int, default=50, help="raporda rastgele komut sayısı")
    p.add_argument("--yalniz-onbellek", action="store_true",
                   help="yalnız tabloları ve sütun karşılıklarını üret (sunucu açık); eğitim dosyası yazılmaz")
    a = p.parse_args(argv)
    if a.kontrol_listesi:
        a.kontrol_listesi.write_text(kontrol_listesi(sozluk_oku()), encoding="utf-8")
        print(f"yazıldı: {a.kontrol_listesi}")
        return 0
    if a.yalniz_onbellek:
        print(dict(onbellek_tamamla(a.tablo, a.klasor, a.tohum)))
        return 0
    if a.cikti is None:
        p.error("--cikti gerekli")
    ornekler, atilan, rol_farki, tablolar, anl = uret(a.tablo, a.komut, a.klasor, a.tohum, a.dogrulama_orani,
                                                      a.sunucu)
    a.cikti.mkdir(parents=True, exist_ok=True)
    for bolum in ("egitim", "dogrulama"):
        with (a.cikti / f"{bolum}.jsonl").open("w", encoding="utf-8") as f:
            for o in ornekler:
                if o["bolum"] == bolum:
                    f.write(json.dumps(o, ensure_ascii=False) + "\n")
    metin = rapor(ornekler, atilan, rol_farki, tablolar, anl, random.Random(a.tohum + 1), a.ornek)
    (a.cikti / "rapor.md").write_text(metin, encoding="utf-8")
    print(metin)
    return 0


if __name__ == "__main__":
    sys.exit(main())
