"""Seçim ve parça sorusu politikalarının simülasyonu (kullanıcı kararı 2026-12-11; tavan analizinden sonra).

Yalnız 2026-12-11 oturumunun kayıtlı cevapları (model yeniden çalıştırılmaz; eval.egitim.tavan_analizi ile aynı
adaylar). Sayım kuralı AÇIK (benimsendi): T = T kurallı. Adaylar: kural (ilk plan), T, L250, Y; plan kuramayan
model cevabı aday değil. Havuzlar: T'li (kural, T, L250, Y) ve T'siz (kural, L250, Y).

Parçalar: ret/plan, işlem (islem + pay + siralama), ölçü, grup (boyut + zaman), filtre (tavan_analizi.PARCALAR).

Politikalar (hepsinde: bütün adaylar sonuçta anlaşıyorsa sormadan o cevap):
  P1  her anlaşmazlıkta sor: ret ile plan ayrıldıysa ret/plan, artı plan adaylarının ayrıldığı parçalar.
  P2  L250 ve Y sonuçta anlaşıyorsa o cevap; değilse P1 gibi sor.
  P3  kural en az bir modelle sonuçta anlaşıyorsa kuralın cevabı; değilse P1 gibi sor.
  P4  (öneri) L250 ve Y anlaşıyorsa o cevap; değilse kural L250 ya da Y ile anlaşıyorsa o cevap; değilse P6.
  P5  parça başına eşit çoğunluk: her parçada oyların yarısından fazlasını alan değer; yoksa o parça sorulur.
  P6  parça başına ağırlıklı oylama: oy = adayın o parçadaki doğruluğu, değerlendirilen komut hariç aynı kümenin
      diğer komutlarından (ret/plan: bütün komutlar; diğer parçalar: cevaplanmalı, adayın planı olan komutlar).
      Eşik: ağırlıkların yarısından fazlası; 0,6 ve 0,7 yalnız bilgi.
Ortak kurallar: ikiden fazla soru gerekecekse soru yerine "komutu biraz açar mısınız" (açma isteği; cevap yok).
Parçalardan birleştirilen plan önce çalıştırılır; kurulamaz ya da çalışmazsa henüz sorulmamış ve oybirliği olmayan
parçalar sorulur (yine ikiden fazlaysa açma isteği); yine olmazsa cevap yok ("anlayamadım").
Ucuz kontroller (ayrı satırlar): tutarlılık = komuttaki açık işlem kelimesi (ortalama, toplam, medyan, standart
sapma; nlu/yerlesme.py kuralı) planın işlemiyle çelişiyorsa işlem sorulur; sonuç = sonuç boşsa ya da filtre
hiçbir satırı elemediyse (filtresiz plan aynı sonucu verir) cevap uyarıyla verilir.

Sanal kullanıcı doğru planı bilir: ret/plan sorusunda doğru olanı, parça sorusunda beklenen değeri seçer; beklenen
değer seçeneklerde yoksa "Diğer…" ile beklenen değeri verir (ayrı sayılır).

Ölçüler: sorusuz / en çok 1 / en çok 2 soruyla doğru (cevaplanmalı); soru oranı ve ortalama soru (bütün komutlar;
açma isteği 1 etkileşim sayılır); uyarısız yanlış (soru ve uyarı olmadan verilen yanlış cevap; anlamamalıda düz
cevap); "Diğer" ile doğru; doğru cevaba gereksiz uyarı (sonuç kontrolü).

    python -m eval.egitim.secim_simulasyonu --cikti <proje dışı>/secim.md
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from eval.egitim.tavan_analizi import (GEL, GEL_DOSYALARI, OTURUM, PARCALAR, adaylari_topla, ayni_sonuc,
                                       parca_anahtari, parca_degeri)
from eval.egitim.yeniden_egitim_karar import gorulen_157
from eval.metrics import Ornek
from eval.run_experiments import ornekleri_oku
from eval.sanal_kullanici import DEGERLENDIRICI
from eval.taze_klasoru import SONUC_KLASORU, cikti_denetle, komut_yolu
from nlu.schema import AnalizPlani

RP = "ret/plan"
PARCA_ADLARI = (RP, *PARCALAR)
HAVUZLAR = {"T'li": ("kural", "T kurallı", "L250", "Y"), "T'siz": ("kural", "L250", "Y")}


@dataclass
class Cikis:
    plan: AnalizPlani | None          # None: ret ya da cevap yok
    sorulan: list[str] = field(default_factory=list)
    acma: bool = False
    diger: bool = False
    uyari: bool = False
    cevapsiz: bool = False            # birleşik plan kurulamadı / çalışmadı (anlayamadım)


def anahtar(p: AnalizPlani, pc: str) -> str:
    return parca_anahtari(p, pc)


def birlestir(secim: dict[str, AnalizPlani]) -> AnalizPlani | None:
    """Her parçanın alanlarını seçilen kaynak plandan alıp tek plan kurar; kurulamaz ya da çalışmazsa None."""
    kaynaklar = list(secim.values())
    d = kaynaklar[0].to_dict()
    for pc, kaynak in secim.items():
        k = kaynak.to_dict()
        for alan in PARCALAR[pc]:
            if alan in k:
                d[alan] = k[alan]
            else:
                d.pop(alan, None)
    try:
        p = AnalizPlani.from_dict(d)
    except (ValueError, KeyError, TypeError):
        return None
    return p


def calisir(o: Ornek, p: AnalizPlani | None) -> bool:
    return p is not None and DEGERLENDIRICI._tablo(o.veri, p) is not None


class Komut:
    """Bir komut, bir havuz: adayların cevapları ve parça değerleri."""

    def __init__(self, o: Ornek, cevaplar: dict, tokenler=None) -> None:
        """cevaplar: aday adı -> Aday (tavan_analizi) ya da (plan, bozuk)."""
        self.o, self.tokenler = o, tokenler
        cevaplar = {m: (a.plan, a.bozuk, a.neden) if hasattr(a, "plan") else (*a, "") for m, a in cevaplar.items()}
        self.c = {m: p for m, (p, bozuk, _) in cevaplar.items() if not bozuk}      # okunamayan aday değil
        self.neden = {m: n for m, (p, bozuk, n) in cevaplar.items() if not bozuk and p is None}
        self.planli = {m: p for m, p in self.c.items() if p is not None}

    def anlasti(self, a: str, b: str) -> bool:
        return a in self.c and b in self.c and ayni_sonuc(self.o, self.c[a], self.c[b])

    def hepsi_anlasti(self) -> bool:
        m = list(self.c)
        return bool(m) and all(ayni_sonuc(self.o, self.c[m[0]], self.c[x]) for x in m[1:])

    def secenekler(self, pc: str) -> dict[str, AnalizPlani]:
        return {anahtar(p, pc): p for p in self.planli.values()}


# --- sanal kullanıcı ---------------------------------------------------------------
def kullanici_sec(k: Komut, pc: str, cikis: Cikis) -> AnalizPlani:
    """Parça sorusu: beklenen değer seçeneklerdeyse onu, yoksa "Diğer…" ile beklenen planın değerini."""
    s = k.secenekler(pc)
    a = anahtar(k.o.beklenen, pc)
    if a in s:
        return s[a]
    if pc == "işlem" and k.o.n_serbest[:1] == [True] and k.o.beklenen.siralama is not None:
        # n serbest: işlem ve yön tutan seçenek yeter (sistemin n'i yok sayılır)
        b = k.o.beklenen
        for p in s.values():
            if (p.islem, p.pay, p.siralama and p.siralama.yon) == (b.islem, b.pay, b.siralama.yon):
                return p
    cikis.diger = True
    return k.o.beklenen


def sor_ve_kur(k: Komut, sabit: dict[str, AnalizPlani], sorulacak: list[str], ret_sor: bool) -> Cikis:
    """Sabit parçalar + sorulan parçalar -> çıkış. ret_sor: ret/plan sorusu da sorulur."""
    sorulan = ([RP] if ret_sor else []) + sorulacak
    if len(sorulan) > 2:
        return Cikis(None, sorulan, acma=True)
    cikis = Cikis(None, sorulan)
    if ret_sor and k.o.anlamamali:
        return cikis                                         # kullanıcı "ret"i seçer: doğru
    if not k.planli:
        cikis.cevapsiz = True
        return cikis
    secim = dict(sabit)
    for pc in sorulacak:
        secim[pc] = kullanici_sec(k, pc, cikis) if not k.o.anlamamali else next(iter(k.planli.values()))
    for pc in PARCALAR:
        secim.setdefault(pc, next(iter(k.planli.values())))
    p = birlestir(secim)
    if not calisir(k.o, p):
        ek = [pc for pc in PARCALAR if pc not in sorulacak and len(k.secenekler(pc)) > 1]
        if ek:
            if len(sorulan) + len(ek) > 2:
                return Cikis(None, sorulan + ek, acma=True)
            for pc in ek:
                secim[pc] = kullanici_sec(k, pc, cikis)
            cikis.sorulan = sorulan + ek
            p = birlestir(secim)
        if not calisir(k.o, p):
            cikis.cevapsiz = True
            return cikis
    cikis.plan = p
    return cikis


def hemen(k: Komut, p: AnalizPlani | None) -> Cikis:
    """Sormadan cevap (p None: ret)."""
    return Cikis(p)


def herkese_sor(k: Komut) -> Cikis:
    """P1'in anlaşmazlık dalı: ret ile plan ayrıldıysa ret/plan; plan adaylarının ayrıldığı parçalar."""
    ret_var = any(p is None for p in k.c.values())
    ret_sor = ret_var and bool(k.planli)
    if ret_var and not k.planli:
        return hemen(k, None)
    temsil: list[AnalizPlani] = []
    for p in k.planli.values():
        if not any(ayni_sonuc(k.o, p, t) for t in temsil):
            temsil.append(p)
    ayrilan = [pc for pc in PARCALAR if len({anahtar(p, pc) for p in temsil}) > 1]
    sabit = {pc: temsil[0] for pc in PARCALAR if pc not in ayrilan}
    return sor_ve_kur(k, sabit, ayrilan, ret_sor)


def oylama(k: Komut, agirlik: dict[str, dict[str, float]] | None, esik: float = 0.5) -> Cikis:
    """P5 (agirlik None: eşit oy) ve P6. Parça başına: oyların esik'ten fazlasını alan değer, yoksa sorulur."""
    w = (lambda m, pc: 1.0) if agirlik is None else (lambda m, pc: agirlik[m][pc])       # noqa: E731
    toplam = sum(w(m, RP) for m in k.c)
    ret_oy = sum(w(m, RP) for m, p in k.c.items() if p is None)
    if toplam and ret_oy > esik * toplam:
        return hemen(k, None)
    ret_sor = not (toplam and (toplam - ret_oy) > esik * toplam) and bool(k.planli) and ret_oy > 0
    if not k.planli:
        return hemen(k, None)
    sabit, sorulacak = {}, []
    for pc in PARCALAR:
        oy: dict[str, float] = {}
        for m, p in k.planli.items():
            oy[anahtar(p, pc)] = oy.get(anahtar(p, pc), 0.0) + w(m, pc)
        tp = sum(w(m, pc) for m in k.planli)
        kazanan = [a for a, v in oy.items() if tp and v > esik * tp]
        if kazanan:
            sabit[pc] = k.secenekler(pc)[kazanan[0]]
        else:
            sorulacak.append(pc)
    if not sorulacak and not ret_sor:
        p = birlestir(sabit)
        if calisir(k.o, p):
            return hemen(k, p)
        # birleşik plan geçersiz: oybirliği olmayan parçalar sorulur
        sorulacak = [pc for pc in PARCALAR if len(k.secenekler(pc)) > 1]
        sabit = {pc: v for pc, v in sabit.items() if pc not in sorulacak}
    return sor_ve_kur(k, sabit, sorulacak, ret_sor)


def politika(ad: str, k: Komut, agirlik=None, esik: float = 0.5) -> Cikis:
    if k.hepsi_anlasti():
        return hemen(k, next(iter(k.c.values())))
    if not k.c:
        return Cikis(None, cevapsiz=True)
    if ad == "P1":
        return herkese_sor(k)
    if ad == "P2":
        return hemen(k, k.c["L250"]) if k.anlasti("L250", "Y") else herkese_sor(k)
    if ad == "P3":
        m = next((m for m in k.c if m != "kural" and k.anlasti("kural", m)), None)
        return hemen(k, k.c["kural"]) if m else herkese_sor(k)
    if ad == "P4":
        if k.anlasti("L250", "Y"):
            return hemen(k, k.c["L250"])
        if k.anlasti("kural", "L250") or k.anlasti("kural", "Y"):
            return hemen(k, k.c["kural"])
        return oylama(k, agirlik, esik)
    if ad == "P5":
        return oylama(k, None)
    if ad == "P5r":     # L250 ve Y aynı nedenle ret diyorsa o nedenle ret; değilse P5 (karar 2026-12-11)
        if ("L250" in k.c and "Y" in k.c and k.c["L250"] is None and k.c["Y"] is None
                and k.neden.get("L250") and k.neden.get("L250") == k.neden.get("Y")):
            return hemen(k, None)
        return oylama(k, None)
    if ad == "P6":
        return oylama(k, agirlik, esik)
    raise ValueError(ad)


# --- ucuz kontroller ---------------------------------------------------------------
def islem_celiskisi(tokenler, adimlar_eslesme, plan: AnalizPlani) -> bool:
    """nlu/yerlesme.py'deki açık işlem kelimesi kuralı (sütun eşleşmesi aralığı ve pay kelimeleri hariç)."""
    from nlu.intent import ISLEM_KELIMELERI
    from nlu.normalizer import ISLEV, KELIME
    from ortak.metin import ascii_katla
    from nlu.yerlesme import ACIK_ISLEMLER, PAY_KELIMESI, _islem_baska_yerde
    for i, t in enumerate(tokenler or []):
        if i in adimlar_eslesme or t.tur not in (KELIME, ISLEV):
            continue
        y = ascii_katla(t.yuzey).lower()
        if PAY_KELIMESI.match(y):
            continue
        islem = ISLEM_KELIMELERI.get(ascii_katla(t.kok)) or ISLEM_KELIMELERI.get(y)
        islem = islem[0] if isinstance(islem, tuple) else islem
        if islem in ACIK_ISLEMLER and plan.islem is not islem and not _islem_baska_yerde(plan, islem):
            return True
    return False


def sonuc_supheli(o: Ornek, p: AnalizPlani) -> bool:
    t = DEGERLENDIRICI._tablo(o.veri, p)
    if t is None or t.empty:
        return True
    if p.filtreler:
        d = p.to_dict()
        d["filtreler"] = []
        try:
            tf = DEGERLENDIRICI._tablo(o.veri, AnalizPlani.from_dict(d))
        except (ValueError, KeyError, TypeError):
            return False
        from eval.metrics import tablolar_ayni
        return tf is not None and tablolar_ayni(t, tf)
    return False


def kontrollu(k: Komut, c: Cikis, tutarlilik: bool, sonuc: bool, eslesme: set[int]) -> Cikis:
    if c.plan is None or c.acma:
        return c
    if tutarlilik and "işlem" not in c.sorulan and islem_celiskisi(k.tokenler, eslesme, c.plan):
        sorulan = c.sorulan + ["işlem"]
        if len(sorulan) > 2:
            return Cikis(None, sorulan, acma=True, diger=c.diger)
        yeni = Cikis(None, sorulan, diger=c.diger)
        secim = {pc: c.plan for pc in PARCALAR}
        secim["işlem"] = kullanici_sec(k, "işlem", yeni) if not k.o.anlamamali else c.plan
        p = birlestir(secim)
        if not calisir(k.o, p):
            yeni.cevapsiz = True
            return yeni
        yeni.plan = p
        c = yeni
    if sonuc and sonuc_supheli(k.o, c.plan):
        c.uyari = True
    return c


# --- ağırlıklar ve ölçüler -------------------------------------------------------------
def agirliklar(komutlar: list[Komut], havuz: tuple[str, ...]) -> list[dict[str, dict[str, float]]]:
    """Komut başına, o komut hariç doğruluk (Laplace +1/+2: veri azken 0 ya da 1 olmasın)."""
    sayac = {m: {pc: [0, 0] for pc in PARCA_ADLARI} for m in havuz}
    katki = []
    for k in komutlar:
        kk = {m: {} for m in havuz}
        for m in havuz:
            if m not in k.c:
                continue
            kk[m][RP] = (int((k.c[m] is None) == k.o.anlamamali), 1)
            if not k.o.anlamamali and k.c[m] is not None:
                for pc in PARCALAR:
                    kk[m][pc] = (int(parca_degeri(k.c[m], pc) == parca_degeri(k.o.beklenen, pc)), 1)
        for m in kk:
            for pc, (d, n) in kk[m].items():
                sayac[m][pc][0] += d
                sayac[m][pc][1] += n
        katki.append(kk)
    sonuc = []
    for kk in katki:
        w = {}
        for m in havuz:
            w[m] = {}
            for pc in PARCA_ADLARI:
                d, n = sayac[m][pc]
                d0, n0 = kk[m].get(pc, (0, 0))
                w[m][pc] = (d - d0 + 1) / (n - n0 + 2)
        sonuc.append(w)
    return sonuc


def olc(komutlar: list[Komut], cikislar: list[Cikis]) -> dict:
    m = {"n": 0, "an": 0, "s0": 0, "s1": 0, "s2": 0, "soru": 0, "soru_top": 0, "sessiz": 0, "diger": 0,
         "acma": 0, "an_ret": 0, "uyari_dogru": 0}
    for k, c in zip(komutlar, cikislar):
        n_soru = 1 if c.acma else len(c.sorulan)
        m["soru"] += n_soru > 0
        m["soru_top"] += n_soru
        m["acma"] += c.acma
        if k.o.anlamamali:
            m["an"] += 1
            if c.plan is None and not c.cevapsiz:
                m["an_ret"] += 1
            elif c.plan is not None and n_soru == 0 and not c.uyari:
                m["sessiz"] += 1
            continue
        m["n"] += 1
        dogru = not c.acma and DEGERLENDIRICI.dogru(k.o, c.plan)
        if dogru:
            m["s0"] += n_soru == 0
            m["s1"] += n_soru <= 1
            m["s2"] += n_soru <= 2
            m["diger"] += c.diger
            m["uyari_dogru"] += c.uyari
        elif c.plan is not None and n_soru == 0 and not c.uyari:
            m["sessiz"] += 1
    return m


def satir(ad: str, m: dict) -> str:
    t = m["n"] + m["an"]
    return (f"| {ad} | {m['s0']} | {m['s1']} | {m['s2']} | {m['soru']}/{t} (%{100 * m['soru'] / t:.1f}) | "
            f"{m['soru_top'] / t:.2f} | {m['acma']} | {m['sessiz']} | {m['diger']} | {m['an_ret']}/{m['an']} | "
            f"{m['uyari_dogru']} |")


BASLIK = ["| politika | sorusuz doğru | ≤1 soruyla doğru | ≤2 soruyla doğru | soru oranı | ort. soru | açma isteği | "
          "uyarısız yanlış | \"Diğer\" ile doğru | anlamamalı ret | doğruya gereksiz uyarı |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]


def kume_raporu(ad: str, orn: list[Ornek], ad_: dict, idx: list[int], tokenler: list) -> list[str]:
    n_cev = sum(not orn[i].anlamamali for i in idx)
    t = [f"## {ad} (cevaplanmalı {n_cev}, anlamamalı {len(idx) - n_cev})", ""]
    ref = []
    for m in ("L250", "Y", "T kurallı", "kural"):
        ks = [Komut(orn[i], {m: (ad_[m][i].plan, ad_[m][i].bozuk)}) for i in idx]
        ref.append(satir(f"(referans) yalnız {m}, soru yok", olc(ks, [Cikis(k.c.get(m)) for k in ks])))
    for hv, uyeler in HAVUZLAR.items():
        ks = [Komut(orn[i], {m: (ad_[m][i].plan, ad_[m][i].bozuk) for m in uyeler}, tokenler[i][0]) for i in idx]
        es = [tokenler[i][1] for i in idx]
        w = agirliklar(ks, uyeler)
        t += [f"### Havuz: {hv} ({', '.join(uyeler)})", "", *BASLIK]
        for pol in ("P1", "P2", "P3", "P4", "P5", "P6"):
            temel = [politika(pol, k, w[j]) for j, k in enumerate(ks)]
            for kad, tu, so in (("", False, False), (" + tutarlılık", True, False), (" + sonuç", False, True),
                                (" + ikisi", True, True)):
                cs = [kontrollu(k, Cikis(c.plan, list(c.sorulan), c.acma, c.diger, False, c.cevapsiz), tu, so, es[j])
                      for j, (k, c) in enumerate(zip(ks, temel))]
                t.append(satir(f"{'**' + pol + '**' if not kad else pol}{kad}", olc(ks, cs)))
        for e in (0.6, 0.7):
            cs = [politika("P6", k, w[j], e) for j, k in enumerate(ks)]
            t.append(satir(f"P6, eşik {e} (yalnız bilgi)", olc(ks, cs)))
        t.append("")
    t += ["### Referans (tek aday, soru yok)", "", *BASLIK, *ref, ""]
    return t


def tek_alternatifle(o: Ornek, alt: AnalizPlani, serbest: bool) -> Ornek:
    from dataclasses import replace as dc_replace
    return dc_replace(o, beklenen=alt, alternatifler=[], n_serbest=[serbest])


def alternatifli(hesap, k: Komut) -> Cikis:
    """Beklenen cevapta alternatif varsa sanal kullanıcı bir alternatife bağlı kalır: konuşma her alternatif için
    ayrı yürütülür; en az soruyla doğruya ulaşan (eşitlikte "Diğer"siz, sonra dosyadaki sıra) seçilir. hesap(k):
    Komut -> Cikis. Doğruluk bütün alternatiflere göre (Degerlendirici)."""
    bek = k.o.beklenenler()
    if len(bek) <= 1 or not DEGERLENDIRICI.genis:
        return hesap(k)
    en_iyi = None
    for sira, (alt, serbest) in enumerate(bek):
        kk = Komut.__new__(Komut)
        kk.__dict__ = {**k.__dict__, "o": tek_alternatifle(k.o, alt, serbest)}
        c = hesap(kk)
        dogru = not c.acma and DEGERLENDIRICI.dogru(k.o, c.plan)
        anahtar_ = (not dogru, 1 if c.acma else len(c.sorulan), c.diger, sira)
        if en_iyi is None or anahtar_ < en_iyi[0]:
            en_iyi = (anahtar_, c)
    return en_iyi[1]


def t_beklenmez(k: Komut) -> bool:
    """Kural, L250 ve Y her parçada anlaşıyorsa (hepsi ret ya da hepsinin planı her parçada aynı) T'nin oyu
    çoğunluğu değiştiremez: T beklenmez."""
    uc = ("kural", "L250", "Y")
    if not all(m in k.c for m in uc):
        return False
    planlar = [k.c[m] for m in uc]
    if all(p is None for p in planlar):
        return True
    if any(p is None for p in planlar):
        return False
    return all(len({anahtar(p, pc) for p in planlar}) == 1 for pc in PARCALAR)


def ayni_cikis(o: Ornek, a: Cikis, b: Cikis) -> bool:
    return (a.acma == b.acma and len(a.sorulan) == len(b.sorulan) and a.uyari == b.uyari and a.diger == b.diger
            and a.cevapsiz == b.cevapsiz and ayni_sonuc(o, a.plan, b.plan)
            and DEGERLENDIRICI.dogru(o, a.plan) == DEGERLENDIRICI.dogru(o, b.plan))


BASLIK_SECILEN = ["| politika (T'li havuz) | sorusuz doğru | ≤1 soruyla doğru | ≤2 soruyla doğru | soru oranı (payda: "
                  "bütün komutlar) | ort. soru (payda: bütün komutlar) | açma isteği | uyarısız yanlış | \"Diğer\" ile "
                  "doğru | anlamamalı: doğru ret | sonuç kontrolünün doğruya gereksiz uyarısı |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]


def secilen_raporu(ad: str, orn: list[Ornek], ad_: dict, idx: list[int]) -> tuple[list[str], dict]:
    """P5 ve P5r (T'li havuz), sonuç kontrolüyle ve kontrolsüz; T'nin beklenmediği komutlar ve doğrulaması."""
    uyeler = HAVUZLAR["T'li"]
    ks = [Komut(orn[i], {m: ad_[m][i] for m in uyeler}) for i in idx]
    ks3 = [Komut(orn[i], {m: ad_[m][i] for m in uyeler if m != "T kurallı"}) for i in idx]
    n_cev = sum(not k.o.anlamamali for k in ks)
    t = [f"## {ad} (cevaplanmalı {n_cev}, anlamamalı {len(ks) - n_cev}; soru oranı paydası {len(ks)})", "",
         *BASLIK_SECILEN]
    olcumler = {}
    for pol in ("P5", "P5r"):
        for kad, so in (("", False), (" + sonuç kontrolü", True)):
            cs = [alternatifli(lambda kk, pol=pol, so=so: kontrollu(kk, politika(pol, kk), False, so, set()), k)
                  for k in ks]
            m = olc(ks, cs)
            olcumler[pol + kad] = m
            t.append(satir(f"**{pol}{kad}**" if kad else f"{pol}{kad}", m).replace(
                f"| {m['an_ret']}/{m['an']} |", f"| **{m['an_ret']}/{m['an']}** |"))
    bekle = [t_beklenmez(k) for k in ks]
    farkli = {pol: sum(not ayni_cikis(k.o, politika(pol, k), politika(pol, k3))
                       for k, k3, b in zip(ks, ks3, bekle) if b) for pol in ("P5", "P5r")}
    t += ["", f"T beklenmeyen komut (kural, L250, Y her parçada anlaşıyor): **{sum(bekle)}/{len(ks)}** "
          f"(cevaplanmalı {sum(b for b, k in zip(bekle, ks) if not k.o.anlamamali)}, anlamamalı "
          f"{sum(b for b, k in zip(bekle, ks) if k.o.anlamamali)}). Bu komutlarda T'siz çıkışın T'li çıkıştan farklı "
          f"olduğu komut: P5 {farkli['P5']}, P5r {farkli['P5r']} (0 olmalı).", ""]
    return t, {"olc": olcumler, "bekle": bekle, "farkli": farkli}


def tokenleri_al(orn: list[Ornek], ad_: dict) -> list:
    """Komut başına (tokenler, sütun eşleşmesi aralığındaki indisler): kuralların planlayıcısından."""
    from eval.taze_tur import Olcum
    sonuc = []
    o = Olcum(orn, None, date(2026, 12, 6))
    c = o.calistirici()
    for x in orn:
        a = c.planlayici(x.veri).planla(x.komut).adimlar
        es = set()
        for e in a.get("eslesmeler", ()) or ():
            es |= set(range(e.bas, e.bit))
        sonuc.append((a.get("tokenler"), es))
    return sonuc


def main(argv: list[str] | None = None) -> int:
    import nlu.yerel_model as ym
    p = argparse.ArgumentParser(prog="python -m eval.egitim.secim_simulasyonu")
    p.add_argument("--cikti", type=Path, default=SONUC_KLASORU / "2026-12-11_secim.md")
    p.add_argument("--secilen", action="store_true", help="yalnız P5 ve P5r (T'li havuz) ve T'yi beklememe denetimi")
    p.add_argument("--genis", action="store_true",
                   help="2026-12-11 ön kaydının puanlaması (alternatifler, ilk n, eğilim, dağılım; BEKLENEN_BICIM.md)")
    a = p.parse_args(argv)
    taze = komut_yolu(Path("taze_tur3.jsonl"))
    if (h := cikti_denetle(GEL_DOSYALARI + [taze], [a.cikti])):
        print(h, file=sys.stderr)
        return 2
    DEGERLENDIRICI.genis = a.genis
    t = ["# Seçim ve parça sorusu politikaları: simülasyon (2026-12-11 oturumunun kayıtlı cevapları)", "",
         f"Puanlama: **{'geniş (2026-12-11 ön kaydı: alternatifler, ilk n, eğilim, dağılım)' if a.genis else 'eski (yalnız beklenen_plan)'}**.",
         "Puanlama kipi: eval.taze_tur ile aynı (Degerlendirici: sonuç eşdeğerliği); adaylar yalnız model ilk plan "
         "ve kuralların ilk planı; model yeniden çalıştırılmadı. Sayım kuralı: "
         f"**{'AÇIK' if ym.SAYIM_KURALI else 'kapalı'}** (T = T kurallı).",
         "Sanal kullanıcı doğru planı bilir; beklenen değer seçeneklerde yoksa \"Diğer…\" ile verir. Açma isteği: "
         "ikiden fazla soru gerekecekken komutu açması istenir (cevap yok, 1 etkileşim). Soru oranı ve ortalama soru "
         "bütün komutlar üzerinden. Uyarısız yanlış: soru ve uyarı olmadan verilen yanlış cevap (anlamamalıda düz "
         "cevap). Karar kümesi: tur1 + taze_tur3; 208 görülmemiş geliştirme komutu yalnız kontrol (kural sistemi "
         "381'e bakılarak geliştirildi, orada olduğundan iyi görünür).", ""]
    orn = [o for d in GEL_DOSYALARI for o in ornekleri_oku(d)]
    setler = [d.stem for d in GEL_DOSYALARI for _ in ornekleri_oku(d)]
    ad_ = adaylari_topla(orn, date(2026, 12, 6), {m: GEL / f"2026-12-11_oturum_gel_{m}" for m in OTURUM})
    tok = None if a.secilen else tokenleri_al(orn, ad_)
    orn3 = ornekleri_oku(taze)
    ad3 = adaylari_topla(orn3, date(2026, 12, 10), {m: SONUC_KLASORU / f"2026-12-11_oturum_taze3_{m}" for m in OTURUM})
    tok3 = None if a.secilen else tokenleri_al(orn3, ad3)
    it1 = [i for i, s in enumerate(setler) if s == "gelistirme_tur1"]
    orn_ana = [orn[i] for i in it1] + orn3
    ad_ana = {m: [ad_[m][i] for i in it1] + ad3[m] for m in ad_}
    tok_ana = None if a.secilen else [tok[i] for i in it1] + tok3
    gorulen = gorulen_157()
    i208 = [i for i, s in enumerate(setler) if s != "gelistirme_tur1" and (s, orn[i].satir) not in gorulen]
    if a.secilen:
        b, _ = secilen_raporu("**Karar kümesi: tur1 + taze_tur3**", orn_ana, ad_ana, list(range(len(orn_ana))))
        t += b
        b, _ = secilen_raporu("Kontrol: 381'in L250 eğitiminde geçmeyen kısmı (208 + anlamamalı 16)", orn, ad_, i208)
        t += b
    else:
        t += kume_raporu("**Karar kümesi: tur1 + taze_tur3**", orn_ana, ad_ana, list(range(len(orn_ana))), tok_ana)
        t += kume_raporu("Kontrol: 381'in L250 eğitiminde geçmeyen kısmı (208 + anlamamalı 16)", orn, ad_, i208, tok)
    a.cikti.write_text("\n".join(t) + "\n", encoding="utf-8")
    print(f"yazıldı: {a.cikti}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
