"""Seçim sistemi P5 (dondurma-4; DONDURMA.md, SEMA.md): uygulamanın tek karar yolu.

Ölçüm betiğindeki mantığın (eval/egitim/secim_simulasyonu.py: politika("P5"), sor_ve_kur, kontrollu; canli_prova.py:
canli_adaylar) asıl koddaki karşılığıdır. Davranış aynıdır; eşdeğerliği eval/egitim/p5_esdegerlik.py denetler.

Akış:
  1. Adaylar: kural (planlayıcının ilk planı), L250 ve Y (kısa istem, adaptör ölçeği istekte). Kural, L250 ve Y her
     parçada anlaşıyorsa T sorulmaz; değilse T (temel model, uzun istem). Okunamayan model cevabı aday değildir.
  2. Bütün adaylar sonuçta anlaşıyorsa sormadan o cevap (plan ya da ret).
  3. Parça bazlı çoğunluk (ret/plan, işlem, ölçü, grup, filtre): oyların yarısından fazlasını alan değer; ret oyları
     çoğunluksa ret; eşitse ret/plan sorulur. Çoğunluğu olmayan parça sorulur.
  4. İkiden fazla soru gerekecekse soru yerine açma isteği ("komutu biraz açar mısınız").
  5. Parçalardan birleştirilen plan çalışmazsa henüz sorulmamış ve oybirliği olmayan parçalar sorulur (yine
     ikiden fazlaysa açma isteği); yine olmazsa cevap yok ("anlayamadım").
  6. Sonuç kontrolü: sonuç boşsa ya da filtre hiçbir satırı elemediyse cevap uyarıyla verilir.
  Her parça sorusunda "Diğer…" seçeneği vardır: kullanıcı o parçayı seçeneklerde olmayan bir değerle verir
  (diger_secenekleri: tablonun sütunlarından kurulan seçenekler).

Tek giriş noktası:

    s = Secici(planlayici, istemci=ModelIstemcisi(), tablo_adi="satis.csv")
    k = s.anla("bölgelere göre ortalama satış")        # Karar: plan | soru | acma | ret | cevapsiz
    while k.tur == "soru":
        k = s.devam(k, {soru.parca: secilen_plan_ya_da_RET_PLAN for soru in k.sorular})

Sorular partiler hâlinde gelir (aynı anda gösterilen sorular; ölçümdeki soru sayısı da böyle sayılır).
"""
from __future__ import annotations

import copy
import json
import logging
import math
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field, replace
from typing import Any, Callable

import pandas as pd

from nlu.schema import AnalizPlani, Filtre, Islem, Siralama
from ortak.metin import ascii_katla, tr_kucuk_harf

log = logging.getLogger(__name__)

RP = "ret/plan"
PARCALAR = {"işlem": ("islem", "pay", "siralama"), "ölçü": ("olcu", "olcu2", "ek_olculer"),
            "grup": ("boyut", "zaman"), "filtre": ("filtreler",)}
PARCA_ADLARI = (RP, *PARCALAR)
RET, PLAN = "ret", "plan"                      # ret/plan sorusunun cevapları
OLCEK = {"T": (0.0, 0.0), "L250": (1.0, 0.0), "Y": (0.0, 1.0)}     # sunucudaki iki adaptörün istek başına ölçeği
SORU_SINIRI = 2


# --- plan karşılaştırma (eval/metrics.py ve eval/egitim/tavan_analizi.py ile aynı; ölçüm kodu değişmesin diye
# kopyadır, eşdeğerlik denetimi ve tests/test_secim.py aynılığı denetler) ---------------------------------------
TEK_ELEMAN_ESDEGERI = {"in": "==", "not in": "!=", "ay_in": "ay==", "yil_in": "yil=="}


def _deger(d: Any) -> Any:
    if isinstance(d, bool):
        return d
    if isinstance(d, (int, float)):
        return float(d)
    if isinstance(d, (list, tuple)):
        return tuple(_deger(x) for x in d)
    if isinstance(d, str):
        if len(d) >= 10 and d[4] == "-" and d[7] == "-":
            return d[:10]
        try:
            return float(d)
        except ValueError:
            return tr_kucuk_harf(d.strip())
    return d


def esdeger_filtre(op: str, deger: Any) -> tuple[str, Any]:
    if op in TEK_ELEMAN_ESDEGERI and isinstance(deger, (list, tuple)):
        tekil = list(dict.fromkeys(deger))
        if len(tekil) == 1:
            return TEK_ELEMAN_ESDEGERI[op], tekil[0]
        return op, tekil
    if op == "gun_in" and isinstance(deger, (list, tuple)):
        return op, list(dict.fromkeys(deger))
    return op, deger


def filtre_kumesi(p: AnalizPlani, filtreler=None) -> frozenset:
    sonuc = set()
    for f in (p.filtreler if filtreler is None else filtreler):
        op, ham = esdeger_filtre(f.op, f.deger)
        f = type(f)(f.sutun, op, ham)
        deger = _deger(f.deger)
        if f.op in ("icerir", "icermez"):
            deger = tuple(sorted(ascii_katla(str(x)) for x in (f.deger if isinstance(f.deger, list) else [f.deger])))
        if f.op in ("in", "not in", "gun_in", "ay_in", "yil_in"):
            deger = tuple(sorted(deger if isinstance(deger, (list, tuple)) else [deger], key=str))
        sonuc.add((f.sutun, f.op, deger))
    return frozenset(sonuc)


def _pay(p: AnalizPlani):
    return None if p.pay is None else filtre_kumesi(p, p.pay.kosul)


def tam_plan_ayni(a: AnalizPlani, b: AnalizPlani | None) -> bool:
    """Grafik dışındaki bütün alanlar aynı (eval.metrics.tam_plan_ayni)."""
    if b is None:
        return False
    return (a.islem == b.islem and _pay(a) == _pay(b)
            and (a.olcu, a.olcu2, frozenset(a.ek_olculer)) == (b.olcu, b.olcu2, frozenset(b.ek_olculer))
            and a.boyut == b.boyut and filtre_kumesi(a) == filtre_kumesi(b) and a.zaman == b.zaman
            and a.siralama == b.siralama)


def iliski_simetrik_ayni(a: AnalizPlani, b: AnalizPlani | None) -> bool:
    if b is None:
        return False
    if tam_plan_ayni(a, b):
        return True
    if a.islem.value == "iliski" and b.islem.value == "iliski":
        ters = copy.deepcopy(a)
        ters.olcu, ters.olcu2 = a.olcu2, a.olcu
        return tam_plan_ayni(ters, b)
    return False


def tablolar_ayni(a: pd.DataFrame, b: pd.DataFrame) -> bool:
    """Sütun adları ve satır sırası dahil aynı; sayılar 1e-9 göreli farkla."""
    if list(a.columns) != list(b.columns) or a.shape != b.shape:
        return False
    for ad in a.columns:
        x, y = a[ad].reset_index(drop=True), b[ad].reset_index(drop=True)
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            for p, q in zip(x, y):
                if pd.isna(p) and pd.isna(q):
                    continue
                if pd.isna(p) or pd.isna(q) or not math.isclose(float(p), float(q), rel_tol=1e-9, abs_tol=1e-9):
                    return False
        elif not x.astype(str).equals(y.astype(str)):
            return False
    return True


def parca_degeri(p: AnalizPlani, parca: str):
    if parca == "işlem":
        return (p.islem, _pay(p), p.siralama)
    if parca == "ölçü":
        if p.islem.value == "iliski":
            return (frozenset((p.olcu, p.olcu2)), frozenset(p.ek_olculer))
        return (p.olcu, p.olcu2, frozenset(p.ek_olculer))
    if parca == "grup":
        return (p.boyut, p.zaman)
    return filtre_kumesi(p)


def kanonik(x) -> str:
    if isinstance(x, (set, frozenset)):
        return "{" + ",".join(sorted(kanonik(e) for e in x)) + "}"
    if isinstance(x, (tuple, list)):
        return "(" + ",".join(kanonik(e) for e in x) + ")"
    return repr(x)


def parca_anahtari(p: AnalizPlani, parca: str) -> str:
    return kanonik(parca_degeri(p, parca))


def birlestir(secim: dict[str, AnalizPlani]) -> AnalizPlani | None:
    """Her parçanın alanlarını seçilen kaynak plandan alıp tek plan kurar (taban: ilk kaynak); kurulamazsa None."""
    d = next(iter(secim.values())).to_dict()
    for pc, kaynak in secim.items():
        k = kaynak.to_dict()
        for alan in PARCALAR[pc]:
            if alan in k:
                d[alan] = k[alan]
            else:
                d.pop(alan, None)
    try:
        return AnalizPlani.from_dict(d)
    except (ValueError, KeyError, TypeError):
        return None


class Yurutucu:
    """Planı tabloda çalıştırır (önbellekli); çalışmayan plan None."""

    def __init__(self, df: pd.DataFrame) -> None:
        self.df = df
        self._tablolar: dict[str, Any] = {}

    def tablo(self, p: AnalizPlani):
        from data.executor import calistir
        k = p.to_json()
        if k not in self._tablolar:
            try:
                self._tablolar[k] = calistir(self.df, p).tablo
            except Exception:                  # çalışmayan plan eşdeğer sayılmaz
                self._tablolar[k] = None
        return self._tablolar[k]

    def calisir(self, p: AnalizPlani | None) -> bool:
        return p is not None and self.tablo(p) is not None

    def ayni_sonuc(self, a: AnalizPlani | None, b: AnalizPlani | None) -> bool:
        if a is None or b is None:
            return a is None and b is None
        if iliski_simetrik_ayni(a, b):
            return True
        ta, tb = self.tablo(a), self.tablo(b)
        return ta is not None and tb is not None and not ta.empty and tablolar_ayni(ta, tb)

    def supheli(self, p: AnalizPlani) -> bool:
        """Sonuç kontrolü: sonuç boş ya da çalışmıyor, ya da filtre hiçbir satırı elemedi (filtresiz aynı sonuç)."""
        t = self.tablo(p)
        if t is None or t.empty:
            return True
        if p.filtreler:
            d = p.to_dict()
            d["filtreler"] = []
            try:
                tf = self.tablo(AnalizPlani.from_dict(d))
            except (ValueError, KeyError, TypeError):
                return False
            return tf is not None and tablolar_ayni(t, tf)
        return False


# --- adaylar ve karar ----------------------------------------------------------------
@dataclass
class Aday:
    ad: str                          # kural | L250 | Y | T kurallı
    plan: AnalizPlani | None         # None: ret
    bozuk: bool = False              # okunamayan cevap (şemaya aykırı, kesik, bağlam taşması): aday sayılmaz
    neden: str = ""                  # modelin ret nedeni
    ham: str = ""


@dataclass
class Secenek:
    etiket: str
    plan: AnalizPlani | None         # parça sorusunda: o parçanın kaynağı; ret/plan sorusunda None


@dataclass
class Soru:
    parca: str                       # RP ya da PARCALAR'dan biri
    metin: str
    secenekler: list[Secenek]
    diger: bool                      # "Diğer…" sunulur (parça sorularında)


@dataclass
class Karar:
    tur: str                         # plan | soru | acma | ret | cevapsiz
    plan: AnalizPlani | None = None
    sorular: list[Soru] = field(default_factory=list)     # tur == "soru": bu partide cevaplanacak sorular
    sorulan: list[str] = field(default_factory=list)      # şimdiye dek sorulan (ve sorulacak) parçalar, sırayla
    uyari: str = ""                  # sonuç kontrolünün uyarısı
    ret_nedeni: str = ""
    adaylar: dict[str, Aday] = field(default_factory=dict)
    cevaplar: dict[str, Any] = field(default_factory=dict)


SUPHELI_UYARI = ("Sonuç boş ya da filtre hiçbir satırı elemedi: komutu doğru anladığımdan emin değilim, "
                 "lütfen kontrol edin.")
SORU_METNI = {RP: "Bu komutu yapabileceğimden emin değilim. Ne yapayım?",
              "işlem": "Hangi hesabı yapayım?", "ölçü": "Hangi sütun üzerinden?",
              "grup": "Neye göre gruplayayım?", "filtre": "Hangi satırlar?"}


def _planli(c: dict[str, AnalizPlani | None]) -> dict[str, AnalizPlani]:
    return {m: p for m, p in c.items() if p is not None}


def secenekler(c: dict[str, AnalizPlani | None], pc: str) -> dict[str, AnalizPlani]:
    """Parçanın değerleri: anahtar -> kaynak plan (ölçümdeki gibi aynı değerin son adayı kaynak olur)."""
    return {parca_anahtari(p, pc): p for p in _planli(c).values()}


def hepsi_anlasti(c: dict, y: Yurutucu) -> bool:
    m = list(c)
    return bool(m) and all(y.ayni_sonuc(c[m[0]], c[x]) for x in m[1:])


def t_beklenmez(c: dict[str, AnalizPlani | None]) -> bool:
    """Kural, L250 ve Y her parçada anlaşıyorsa (hepsi ret ya da her parçada aynı plan) T çoğunluğu değiştiremez."""
    uc = ("kural", "L250", "Y")
    if not all(m in c for m in uc):
        return False
    planlar = [c[m] for m in uc]
    if all(p is None for p in planlar):
        return True
    if any(p is None for p in planlar):
        return False
    return all(len({parca_anahtari(p, pc) for p in planlar}) == 1 for pc in PARCALAR)


def _oylama(c: dict[str, AnalizPlani | None], y: Yurutucu):
    """P5 parça çoğunluğu. Dönüş: ("ret"|"plan", plan) ya da ("sor", sabit, sorulacak, ret_sor)."""
    planli = _planli(c)
    toplam = len(c)
    ret_oy = sum(p is None for p in c.values())
    if toplam and ret_oy > 0.5 * toplam:
        return ("ret", None)
    ret_sor = not (toplam and (toplam - ret_oy) > 0.5 * toplam) and bool(planli) and ret_oy > 0
    if not planli:
        return ("ret", None)
    sabit, sorulacak = {}, []
    for pc in PARCALAR:
        oy: dict[str, float] = {}
        for p in planli.values():
            oy[parca_anahtari(p, pc)] = oy.get(parca_anahtari(p, pc), 0.0) + 1.0
        kazanan = [a for a, v in oy.items() if v > 0.5 * len(planli)]
        if kazanan:
            sabit[pc] = secenekler(c, pc)[kazanan[0]]
        else:
            sorulacak.append(pc)
    if not sorulacak and not ret_sor:
        p = birlestir(sabit)
        if y.calisir(p):
            return ("plan", p)
        sorulacak = [pc for pc in PARCALAR if len(secenekler(c, pc)) > 1]
        sabit = {pc: v for pc, v in sabit.items() if pc not in sorulacak}
    return ("sor", sabit, sorulacak, ret_sor)


def karar_ver(c: dict[str, AnalizPlani | None], y: Yurutucu, cevaplar: dict[str, Any] | None = None,
              etiketle: Callable[[str, AnalizPlani], str] | None = None) -> Karar:
    """P5 + sonuç kontrolü. c: okunabilen adaylar (ad -> plan; None ret), ölçümdeki sırayla. cevaplar: parça ->
    seçilen kaynak plan (ret/plan sorusunda RET ya da PLAN). Aynı adaylar ve cevaplarla her çağrı aynı kararı verir;
    cevaplanmamış soru kaldıysa tur "soru" döner."""
    cevaplar = dict(cevaplar or {})
    etiketle = etiketle or parca_etiketi
    if hepsi_anlasti(c, y):
        return _kontrol(Karar("plan", next(iter(c.values()))), y)
    if not c:
        return Karar("cevapsiz")
    o = _oylama(c, y)
    if o[0] == "ret":
        return Karar("ret")
    if o[0] == "plan":
        return _kontrol(Karar("plan", o[1]), y)
    _, sabit, sorulacak, ret_sor = o
    sorulan = ([RP] if ret_sor else []) + sorulacak
    if len(sorulan) > SORU_SINIRI:
        return Karar("acma", sorulan=sorulan)
    if eksik := [pc for pc in sorulan if pc not in cevaplar]:
        return Karar("soru", sorular=[_soru(c, pc, etiketle) for pc in sorulan], sorulan=sorulan, cevaplar=cevaplar)
    del eksik
    if ret_sor and cevaplar[RP] == RET:
        return Karar("ret", sorulan=sorulan, cevaplar=cevaplar)
    planli = _planli(c)
    secim = dict(sabit)
    for pc in sorulacak:
        secim[pc] = cevaplar[pc]
    for pc in PARCALAR:
        secim.setdefault(pc, next(iter(planli.values())))
    p = birlestir(secim)
    if not y.calisir(p):
        ek = [pc for pc in PARCALAR if pc not in sorulacak and len(secenekler(c, pc)) > 1]
        if ek:
            hepsi = sorulan + ek
            if len(hepsi) > SORU_SINIRI:
                return Karar("acma", sorulan=hepsi, cevaplar=cevaplar)
            if any(pc not in cevaplar for pc in ek):
                return Karar("soru", sorular=[_soru(c, pc, etiketle) for pc in ek], sorulan=hepsi, cevaplar=cevaplar)
            for pc in ek:
                secim[pc] = cevaplar[pc]
            sorulan = hepsi
            p = birlestir(secim)
        if not y.calisir(p):
            return Karar("cevapsiz", sorulan=sorulan, cevaplar=cevaplar)
    return _kontrol(Karar("plan", p, sorulan=sorulan, cevaplar=cevaplar), y)


def _kontrol(k: Karar, y: Yurutucu) -> Karar:
    if k.plan is None:
        k.tur = "ret"
        return k
    if y.supheli(k.plan):
        k.uyari = SUPHELI_UYARI
    return k


def _soru(c: dict, pc: str, etiketle) -> Soru:
    if pc == RP:
        return Soru(RP, SORU_METNI[RP], [Secenek("Bunu yapamam de (ret)", None), Secenek("Bir plan dene", None)],
                    diger=False)
    return Soru(pc, SORU_METNI[pc], [Secenek(etiketle(pc, p), p) for p in secenekler(c, pc).values()], diger=True)


# --- seçenek etiketleri ve "Diğer…" -------------------------------------------------------
_ISLEM_ADI = {Islem.TOPLAM: "toplam", Islem.ORTALAMA: "ortalama", Islem.SAYIM: "kayıt sayısı", Islem.MIN: "en düşük",
              Islem.MAKS: "en yüksek", Islem.DAGILIM: "dağılım", Islem.EGILIM: "zamana göre değişim",
              Islem.LISTE: "satırları listele", Islem.ILISKI: "iki sütunun ilişkisi", Islem.MEDYAN: "medyan",
              Islem.STD_SAPMA: "standart sapma"}


def parca_etiketi(pc: str, p: AnalizPlani) -> str:
    """Parçanın kullanıcıya gösterilen Türkçe adı."""
    from nlu.explain import _PERIYOT, _filtre
    if pc == "işlem":
        t = _ISLEM_ADI.get(p.islem, p.islem.value)
        if p.pay is not None:
            t += " (oran: " + ", ".join(_filtre(f) for f in p.pay.kosul) + ")"
        if p.siralama is not None:
            t += ", " + ("büyükten küçüğe" if p.siralama.yon == "azalan" else "küçükten büyüğe")
            if p.siralama.n:
                t += f", ilk {p.siralama.n}"
        return t
    if pc == "ölçü":
        s = [x for x in (p.olcu, p.olcu2, *p.ek_olculer) if x]
        return " ve ".join(s) if s else "sütun yok (kayıt sayısı)"
    if pc == "grup":
        s = []
        if p.boyut:
            s.append(f"{p.boyut} sütununa göre")
        if p.zaman:
            s.append(f"{p.zaman.sutun}: {_PERIYOT[p.zaman.periyot.value]} göre")
        return " ve ".join(s) if s else "gruplama yok"
    return ", ".join(_filtre(f) for f in p.filtreler) if p.filtreler else "filtre yok (bütün satırlar)"


def diger_secenekleri(pc: str, taban: AnalizPlani, planlayici) -> list[Secenek]:
    """"Diğer…": parçanın seçeneklerde olmayan değerleri, tablonun sütunlarından. Her seçeneğin planı tabanın o
    parçası değiştirilmiş kopyasıdır (karar_ver'e kaynak plan olarak verilir)."""
    from nlu.roles import Rol
    roller = planlayici.roller
    sutunlar = list(planlayici.profil.df.columns)
    sec: list[Secenek] = []

    def ekle(etiket, **alanlar):
        try:
            sec.append(Secenek(etiket, replace(taban, **alanlar)))
        except (ValueError, TypeError):
            pass

    if pc == "işlem":
        for i in Islem:
            if i is Islem.ILISKI:
                continue
            ekle(_ISLEM_ADI[i], islem=i, pay=None, siralama=None)
        ekle("büyükten küçüğe sırala", siralama=Siralama("azalan"))
        ekle("küçükten büyüğe sırala", siralama=Siralama("artan"))
    elif pc == "ölçü":
        for s in sutunlar:
            if roller.get(s) is not None and roller[s].olabilir(Rol.OLCU):
                ekle(s, olcu=s, olcu2=None, ek_olculer=[])
        ekle("sütun yok (kayıt sayısı)", islem=Islem.SAYIM, olcu=None, olcu2=None, ek_olculer=[])
    elif pc == "grup":
        from nlu.explain import _PERIYOT
        from nlu.schema import Periyot, Zaman
        ekle("gruplama yok", boyut=None, zaman=None)
        for s in sutunlar:
            if s in planlayici.tarih_sutunlari:
                per = Periyot(planlayici.profil.sutunlar[s].istatistik.get("onerilen_periyot") or "ay")
                ekle(f"{s}: {_PERIYOT[per.value]} göre", boyut=None, zaman=Zaman(s, per))
            elif roller.get(s) is not None and roller[s].olabilir(Rol.BOYUT):
                ekle(f"{s} sütununa göre", boyut=s, zaman=None)
    else:
        ekle("filtre yok (bütün satırlar)", filtreler=[])
    return sec


# --- modeller -----------------------------------------------------------------------
class SunucuKapali(RuntimeError):
    """Model sunucusuna ulaşılamadı."""


SUNUCU_ACMA = "Model sunucusu kapalı. Başka bir terminalde açın:  python -m nlu.model_sunucu"


class ModelIstemcisi:
    """Tek sunucu, iki adaptör (nlu/model_sunucu.py); adaptör istek başına ölçekle seçilir (ölçümdeki istek)."""

    def __init__(self, adres: str | None = None, zaman_asimi: float = 300.0) -> None:
        from nlu.yerel_model import SUNUCU
        self.adres, self.zaman_asimi = (adres or SUNUCU).rstrip("/"), zaman_asimi

    def hazir_mi(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.adres}/health", timeout=3) as y:
                return y.status == 200
        except (urllib.error.URLError, OSError):
            return False

    def sor(self, mesajlar: list[dict], sema: dict, model: str) -> tuple[str, str]:
        """(ham cevap, finish_reason). Sunucuya ulaşılamazsa SunucuKapali. Bağlam taşmasında (dondurma-5b:
        yalnız HTTP 400 + exceed_context_size_error) ("", BAGLAM_TASMASI): o aday cevap veremedi, komut sürer."""
        from nlu.yerel_model import BAGLAM_TASMASI, baglam_tasmasi_mi, plan_istek_govdesi
        g = {**plan_istek_govdesi(mesajlar, sema),
             "lora": [{"id": 0, "scale": OLCEK[model][0]}, {"id": 1, "scale": OLCEK[model][1]}]}
        istek = urllib.request.Request(f"{self.adres}/v1/chat/completions", json.dumps(g).encode("utf-8"),
                                       {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(istek, timeout=self.zaman_asimi) as y:
                c = json.loads(y.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError) as e:
            if baglam_tasmasi_mi(e):
                log.warning("%s: istem modelin bağlamını aştı; bu aday cevap veremedi sayıldı", model)
                return "", BAGLAM_TASMASI
            raise SunucuKapali(f"{type(e).__name__}: {e}") from e
        return c["choices"][0]["message"].get("content") or "", c["choices"][0].get("finish_reason") or ""


def model_adayi(planlayici, komut: str, ad: str, ham: str, bitis: str) -> Aday:
    """Ham model cevabı -> aday (ölçümdeki yol: cevap_coz, biçim düzeltici, planlayıcının geçerlilik denetimi)."""
    from nlu.yerel_model import BAGLAM_TASMASI, anilma_sirasi, bicim_duzelt, cevap_coz
    if bitis == BAGLAM_TASMASI:                  # dondurma-5b: istem bağlamı aştı, aday cevap veremedi
        return Aday(ad, None, True, "", ham)
    plan, hata, ret, _ = cevap_coz(ham)
    if plan is None and not ret and bitis == "length":
        hata = "kesildi"
    bozuk = bool(hata) and not hata.startswith("ret:")
    if plan is not None:
        plan = planlayici._bitir(bicim_duzelt(plan, anilma_sirasi(planlayici, komut), planlayici.tarih_sutunlari), None)
    return Aday(ad, plan, bozuk, ret if plan is None and not bozuk else "", ham)


# --- kullanıcının sütun rolü kararları (arayüz, sütun onayı ekranı) ----------------------------------------
KULLANICI_ROLLERI = ("olcu", "kategori", "zaman", "kimlik")     # arayüzdeki adlar; kategori = boyut


def kullanici_rolleri(planlayici, rol_uzerine_yaz: dict[str, str] | None = None):
    """Kullanıcının seçtiği rollerle planlayıcı. Verilmezse, boşsa ya da hiçbir rol değişmiyorsa AYNI nesne döner:
    davranış dondurma-4 ile birebir aynıdır. Değişen rol varsa kopya kurulur; kuralların ve modellerin (şema, istem)
    rolden türettiği alanlar yeniden hesaplanır, karar mantığı değişmez. Değerler KULLANICI_ROLLERI'nden biridir."""
    if not rol_uzerine_yaz:
        return planlayici
    from nlu.case_roles import olcu_sutunlari
    from nlu.roles import AZ_DEGER, Rol
    hedef = {"olcu": Rol.OLCU, "kategori": Rol.BOYUT, "zaman": Rol.ZAMAN, "kimlik": Rol.KIMLIK}
    roller, degisti = dict(planlayici.roller), False
    for ad, secilen in rol_uzerine_yaz.items():
        eski, yeni = roller[ad], hedef[secilen]
        if eski.ana is yeni:
            continue
        sp = planlayici.profil.sutunlar[ad]
        if yeni is Rol.ZAMAN and sp.tip != "tarih" and eski.birim is None:
            raise ValueError(f"{ad}: tarih ya da yıl/ay sütunu değil, zaman rolü verilemez")
        yanlar = {Rol.OLCU: (Rol.BOYUT,) if sp.benzersiz_sayi <= AZ_DEGER else (),
                  Rol.BOYUT: (),
                  Rol.ZAMAN: () if sp.tip == "tarih" else (Rol.BOYUT,),
                  Rol.KIMLIK: (Rol.BOYUT,) if sp.benzersiz_oran < 1 else ()}[yeni]
        roller[ad] = replace(eski, ana=yeni, yanlar=yanlar, gerekce="kullanıcı seçti", belirsiz=None,
                             yogun=eski.yogun and yeni is Rol.OLCU, olcek=False,
                             gunun_saati=eski.gunun_saati and yeni is Rol.BOYUT,
                             birim=eski.birim if yeni is Rol.ZAMAN else None)
        degisti = True
    if not degisti:
        return planlayici
    pl = copy.copy(planlayici)
    pl.roller = roller
    pl.olculer = olcu_sutunlari(roller)
    pl.tarih_sutunlari = [ad for ad, r in roller.items() if r.ana is Rol.ZAMAN and pl.profil.sutunlar[ad].tip == "tarih"]
    pl._metinler, pl._deger_dizini, pl._icerme = None, None, None
    pl.deger_kumeleri = pl._deger_kumeleri()
    pl.yer_sutunlari = pl._yer_sutunlari()
    pl.yon_sutunlari = pl._yon_sutunlari()
    return pl


class Secici:
    """Uygulamanın giriş noktası: komut -> Karar (plan, soru, açma isteği, ret ya da cevap yok)."""

    def __init__(self, planlayici, istemci: ModelIstemcisi | None = None, tablo_adi: str = "",
                 hamlar: Callable[[str, str], tuple[str, str]] | None = None,
                 rol_uzerine_yaz: dict[str, str] | None = None) -> None:
        """hamlar: (komut, model) -> (ham, finish_reason); verilirse sunucu yerine kullanılır (kayıttan yeniden).
        rol_uzerine_yaz: {sütun: olcu|kategori|zaman|kimlik}, kullanıcının sütun onayı ekranındaki kararları;
        verilmezse davranış değişmez (kullanici_rolleri)."""
        planlayici = kullanici_rolleri(planlayici, rol_uzerine_yaz)
        self.pl, self.istemci, self.tablo_adi, self.hamlar = planlayici, istemci or ModelIstemcisi(), tablo_adi, hamlar
        self.yurutucu = Yurutucu(planlayici.profil.df)
        self.sure = 0.0

    def adaylar(self, komut: str) -> dict[str, Aday]:
        from nlu.yerel_model import cevap_semasi, kisa_girdi, zengin_girdi
        bas = time.perf_counter()
        ad = {"kural": Aday("kural", self.pl.planla(komut).plan)}
        sema = cevap_semasi(self.pl)
        for m, mes in (("L250", kisa_girdi), ("Y", kisa_girdi), ("T", zengin_girdi)):
            if m == "T" and t_beklenmez({k: a.plan for k, a in ad.items() if not a.bozuk}):
                break
            if self.hamlar is not None:
                ham, bitis = self.hamlar(komut, m)
            else:
                ham, bitis = self.istemci.sor(mes(self.pl, komut, self.tablo_adi), sema, m)
            a = model_adayi(self.pl, komut, m, ham, bitis)
            ad["T kurallı" if m == "T" else m] = replace(a, ad="T kurallı" if m == "T" else m)
        self.sure = time.perf_counter() - bas
        return ad

    def anla(self, komut: str) -> Karar:
        ad = self.adaylar(komut)
        k = karar_ver({m: a.plan for m, a in ad.items() if not a.bozuk}, self.yurutucu)
        return self._ekle(k, ad)

    def devam(self, onceki: Karar, cevaplar: dict[str, Any]) -> Karar:
        """Önceki kararın sorularına verilen cevaplarla karar (önceki partilerin cevapları korunur)."""
        ad = onceki.adaylar
        k = karar_ver({m: a.plan for m, a in ad.items() if not a.bozuk}, self.yurutucu,
                      {**onceki.cevaplar, **cevaplar})
        return self._ekle(k, ad)

    @staticmethod
    def _ekle(k: Karar, ad: dict[str, Aday]) -> Karar:
        k.adaylar = ad
        if k.tur == "ret":
            k.ret_nedeni = next((a.neden for a in ad.values() if a.neden), "")
        return k
