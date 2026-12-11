"""Değerlendirme ölçütleri (Faz 2).

Her komut için bulunan plan beklenen planla alan alan karşılaştırılır:

    işlem · ölçü (olcu + olcu2) · boyut · filtreler · zaman · sıralama · grafik
    TAM PLAN  = grafik dışındaki bütün alanlar doğru (Karar 2a: grafik seçimi 2. dönemin konusu, ayrı raporlanır)
    İLK 3     = beklenen plan, ana plan ya da ilk 2 seçenekten biriyle aynı (Karar 1a; H4)
    YÜRÜTME   = plan farklı olsa da iki plan çalıştırılınca sonuç tablosu aynı (Karar 3a)
    ANLAMAMALI = "anlamamali": true komutlarda sistem "anlayamadım" demeli

Kapsam genişletmesi (2026-12-08): ek ölçüler "olcu" alanında sırasız karşılaştırılır; pay "islem" alanının
parçasıdır (pay koşulu filtreler gibi karşılaştırılır); döngüsel periyot "zaman" alanındadır.

Karşılaştırma kuralları: filtrelerin sırası önemsizdir; sayılar 2024 ile 2024.0 aynıdır; metin değerleri Türkçe
küçük harfe göre karşılaştırılır; tarihler gün çözünürlüğündedir.
"""
from __future__ import annotations

import itertools
import math
import re
from dataclasses import dataclass, field, replace
from typing import Any

import pandas as pd

from nlu.schema import AnalizPlani
from ortak.metin import ascii_katla, tr_kucuk_harf

ALANLAR = ["islem", "olcu", "boyut", "filtreler", "zaman", "siralama", "grafik"]
TAM_PLAN_ALANLARI = [a for a in ALANLAR if a != "grafik"]
ILK_K = 3


# --- beklenen cevap biçimi (eval/BEKLENEN_BICIM.md, karar 2026-12-11) ----------------------------------
EN_COK_ALTERNATIF = 32
_AYRAC = re.compile(r"(?<!\\)\|")


def _ayir(s: str) -> list[str]:
    """"A|B" -> ["A", "B"]; "\\|" gerçek "|" karakteridir."""
    return [x.replace("\\|", "|") for x in _AYRAC.split(s)]


def _ac(x: Any) -> list[Any]:
    """Bir JSON değerindeki "|" alternatiflerinin bütün birleşimleri (metin değerlerinde)."""
    if isinstance(x, str):
        return _ayir(x)
    if isinstance(x, dict):
        anahtarlar = list(x)
        return [dict(zip(anahtarlar, k)) for k in itertools.product(*(_ac(x[a]) for a in anahtarlar))]
    if isinstance(x, list):
        return [list(k) for k in itertools.product(*(_ac(e) for e in x))]
    return [x]


def beklenenleri_ac(d: dict[str, Any]) -> list[tuple[dict, bool]]:
    """beklenen_plan (tek plan ya da liste) ve alternatif_planlar -> [(plan sözlüğü, n serbest mi)], dosyadaki sırayla.
    "n": "*" -> n yok sayılır (serbest). EN_COK_ALTERNATIF aşılırsa ValueError."""
    bp = d.get("beklenen_plan")
    planlar = (bp if isinstance(bp, list) else [bp]) + list(d.get("alternatif_planlar", []))
    sonuc = []
    for p in planlar:
        for a in _ac(p):
            s = a.get("siralama") if isinstance(a, dict) else None
            serbest = isinstance(s, dict) and s.get("n") == "*"
            if serbest:
                a = {**a, "siralama": {**s, "n": None}}
            sonuc.append((a, serbest))
            if len(sonuc) > EN_COK_ALTERNATIF:
                raise ValueError(f"komut başına en çok {EN_COK_ALTERNATIF} alternatif")
    return sonuc


@dataclass
class Ornek:
    veri: str
    komut: str
    beklenen: AnalizPlani | None          # anlamamalı komutlarda None; alternatif varsa ilki
    belirsiz: bool = False
    alternatifler: list[AnalizPlani] = field(default_factory=list)
    anlamamali: bool = False
    olgular: list[str] = field(default_factory=list)
    satir: int = 0                        # dosyadaki satır numarası (hata listesinde)
    n_serbest: list[bool] = field(default_factory=list)       # [beklenen] + alternatifler sırasıyla
    ret_nedenleri: list[str] = field(default_factory=list)    # anlamamalıda kabul edilen ret nedenleri

    def beklenenler(self) -> list[tuple[AnalizPlani, bool]]:
        planlar = ([self.beklenen] if self.beklenen is not None else []) + list(self.alternatifler)
        serbest = self.n_serbest or [False] * len(planlar)
        return list(zip(planlar, serbest))

    @classmethod
    def from_dict(cls, d: dict[str, Any], satir: int = 0) -> "Ornek":
        anlamamali = bool(d.get("anlamamali"))
        nedenler = _ayir(d["ret"]) if isinstance(d.get("ret"), str) else []
        if anlamamali:
            return cls(d["veri"], d["komut"], None, bool(d.get("belirsiz")), [], True,
                       list(d.get("olgular", [])), satir, [], nedenler)
        acik = beklenenleri_ac(d)
        planlar = [AnalizPlani.from_dict(p) for p, _ in acik]
        return cls(d["veri"], d["komut"], planlar[0], bool(d.get("belirsiz")), planlar[1:], False,
                   list(d.get("olgular", [])), satir, [s for _, s in acik], nedenler)


@dataclass
class KomutSonucu:
    ornek: Ornek
    bulunan: AnalizPlani | None
    secenekler: list[AnalizPlani]
    anlasilmadi: bool
    sure_ms: float
    alanlar: dict[str, bool] = field(default_factory=dict)
    tam: bool = False
    ilk3: bool = False
    yurutme: bool | None = None           # None: hesaplanmadı (anlamamalı komut)
    hata: str = ""                        # beklenen plan çalışmıyorsa (etiket hatası) ya da sistem hatası

    @property
    def dogru(self) -> bool:
        return self.anlasilmadi if self.ornek.anlamamali else self.tam


# ---------------------------------------------------------------------------
# Plan karşılaştırma
# ---------------------------------------------------------------------------
def _deger(d: Any) -> Any:
    """Karşılaştırma için tek biçim: sayı -> float, metin -> Türkçe küçük harf, tarih -> 'YYYY-AA-GG', liste -> demet."""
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


# Aynı anlamı farklı yazan filtreler (ön kayıt, karar 2026-12-09): tek elemanlı liste op'u, eşitlik op'una eşittir.
# Yalnız yazım farkı; sonucu değiştirebilecek hiçbir şey eşit sayılmaz.
TEK_ELEMAN_ESDEGERI = {"in": "==", "not in": "!=", "ay_in": "ay==", "yil_in": "yil=="}


def esdeger_filtre(op: str, deger: Any) -> tuple[str, Any]:
    """Filtrenin tek biçimi: tek elemanlı in / not in / ay_in / yil_in -> == / != / ay== / yil==;
    listelerde tekrar eden değerler bir kez sayılır."""
    if op in TEK_ELEMAN_ESDEGERI and isinstance(deger, (list, tuple)):
        tekil = list(dict.fromkeys(deger))
        if len(tekil) == 1:
            return TEK_ELEMAN_ESDEGERI[op], tekil[0]
        return op, tekil
    if op == "gun_in" and isinstance(deger, (list, tuple)):
        return op, list(dict.fromkeys(deger))
    return op, deger


def _filtreler(p: AnalizPlani, filtreler=None) -> frozenset:
    sonuc = set()
    for f in (p.filtreler if filtreler is None else filtreler):
        op, ham = esdeger_filtre(f.op, f.deger)
        f = type(f)(f.sutun, op, ham)
        deger = _deger(f.deger)
        if f.op in ("icerir", "icermez"):                 # yürütücü gibi Türkçe karaktersiz karşılaştırır
            deger = tuple(sorted(ascii_katla(str(x)) for x in (f.deger if isinstance(f.deger, list) else [f.deger])))
        if f.op in ("in", "not in", "gun_in", "ay_in", "yil_in"):
            # model tek değer ya da null yazabilir (2026-12-09, LoRA: 'not in' + null kademeliyi çökertti)
            deger = tuple(sorted(deger if isinstance(deger, (list, tuple)) else [deger], key=str))
        sonuc.add((f.sutun, f.op, deger))
    return frozenset(sonuc)


def _pay(p: AnalizPlani):
    return None if p.pay is None else _filtreler(p, p.pay.kosul)


def alanlari_karsilastir(beklenen: AnalizPlani, bulunan: AnalizPlani | None) -> dict[str, bool]:
    if bulunan is None:
        return {a: False for a in ALANLAR}
    return {
        "islem": beklenen.islem == bulunan.islem and _pay(beklenen) == _pay(bulunan),
        "olcu": ((beklenen.olcu, beklenen.olcu2, frozenset(beklenen.ek_olculer))
                 == (bulunan.olcu, bulunan.olcu2, frozenset(bulunan.ek_olculer))),
        "boyut": beklenen.boyut == bulunan.boyut,
        "filtreler": _filtreler(beklenen) == _filtreler(bulunan),
        "zaman": beklenen.zaman == bulunan.zaman,
        "siralama": beklenen.siralama == bulunan.siralama,
        "grafik": beklenen.grafik is None or beklenen.grafik == bulunan.grafik,
    }


def tam_plan_ayni(beklenen: AnalizPlani, bulunan: AnalizPlani | None) -> bool:
    alanlar = alanlari_karsilastir(beklenen, bulunan)
    return all(alanlar[a] for a in TAM_PLAN_ALANLARI)


# ---------------------------------------------------------------------------
# Yürütme doğruluğu
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Ölçüm ölçütü (karar 2026-12-10): kademeli ölçümün (taze_tur, sanal kullanıcı) "doğru"su
# ---------------------------------------------------------------------------
def iliski_simetrik_ayni(beklenen: AnalizPlani, bulunan: AnalizPlani | None) -> bool:
    """Kural 1: ilişkide sütun sırası önemsiz (olcu ile olcu2 yer değiştirmiş plan da aynı). tam_plan_ayni
    değişmez: sistem (kademeli, 'ayni_plan') onu kullanır; bu yalnız ölçüm içindir."""
    if bulunan is None:
        return False
    if tam_plan_ayni(beklenen, bulunan):
        return True
    if beklenen.islem.value == "iliski" and bulunan.islem.value == "iliski":
        import copy
        ters = copy.deepcopy(beklenen)
        ters.olcu, ters.olcu2 = beklenen.olcu2, beklenen.olcu
        return tam_plan_ayni(ters, bulunan)
    return False


class Degerlendirici:
    """Ölçümün doğru ölçütü (karar 2026-12-10, bütün kümelere):
      1. ilişki simetrik (iliski_simetrik_ayni);
      2. sonuç eşdeğerliği: plan farklı ama ikisi de çalışıp aynı sonuç tablosunu veriyorsa doğru
         (tablolar_ayni; beklenen tablo boşsa sayılmaz: iki boş tablo rastlantıyla aynı olur).
    tablo_al: veri adı -> DataFrame (planlayıcının profil.df'i); None ise yalnız kural 1.
    kati(): eski ölçüt (tam_plan_ayni), yan yana raporlamak için."""

    def __init__(self, tablo_al=None, genis: bool = False) -> None:
        self.tablo_al = tablo_al
        self.genis = genis          # 2026-12-11 ön kaydı: alternatifler, ilk n, eğilim ve dağılım kuralları
        self._tablolar: dict = {}
        self._sonuclar: dict = {}

    @staticmethod
    def kati(o: Ornek, p: AnalizPlani | None) -> bool:
        return p is not None and o.beklenen is not None and tam_plan_ayni(o.beklenen, p)

    def dogru(self, o: Ornek, p: AnalizPlani | None) -> bool:
        if p is None or o.beklenen is None:
            return False
        if not self.genis:              # eski ölçüt: yalnız beklenen_plan (alternatif_planlar sayılmaz)
            return self._tek(o.veri, o.beklenen, p)
        return any(self._genis_tek(o.veri, b, p, serbest) for b, serbest in o.beklenenler())

    def _tek(self, veri: str, beklenen_plan: AnalizPlani, p: AnalizPlani) -> bool:
        if iliski_simetrik_ayni(beklenen_plan, p):
            return True
        if self.tablo_al is None:
            return False
        beklenen = self._tablo(veri, beklenen_plan)
        if beklenen is None or beklenen.empty:
            return False
        bulunan = self._tablo(veri, p)
        return bulunan is not None and tablolar_ayni(beklenen, bulunan)

    def _genis_tek(self, veri: str, b: AnalizPlani, p: AnalizPlani, n_serbest: bool) -> bool:
        """2026-12-11 ön kaydının puanlama kuralları (ana doğruluk yine sonuç eşdeğerliği)."""
        if n_serbest and b.siralama is not None:            # n serbest: sistemin n'i yok sayılır
            if p.siralama is None:
                return False
            p = replace(p, siralama=replace(p.siralama, n=None))
        if self._tek(veri, b, p):
            return True
        if b.islem.value == "egilim" and p.islem.value == "egilim":       # zaman ayrıntısı serbest
            return (b.zaman is not None and p.zaman is not None and b.zaman.sutun == p.zaman.sutun
                    and (b.olcu, frozenset(b.ek_olculer)) == (p.olcu, frozenset(p.ek_olculer))
                    and b.boyut == p.boyut and _filtreler(b) == _filtreler(p))
        if b.islem.value == "dagilim" and p.islem.value == "dagilim":     # aralık sayısı serbest
            return (b.olcu or b.boyut) == (p.olcu or p.boyut) and _filtreler(b) == _filtreler(p)
        if not n_serbest and b.siralama is not None and b.siralama.n:      # ilk n: sıralama sütununun değerleri
            return self._ilk_n_ayni(veri, b, p)
        return False

    def _sonuc(self, veri: str, plan: AnalizPlani):
        from data.executor import calistir
        if self.tablo_al is None:
            return None
        try:
            df = self.tablo_al(veri)
        except Exception:
            return None
        k = (id(df), plan.to_json())
        if k not in self._sonuclar:
            try:
                self._sonuclar[k] = calistir(df, plan)
            except Exception:
                self._sonuclar[k] = None
        return self._sonuclar[k]

    def _ilk_n_ayni(self, veri: str, b: AnalizPlani, p: AnalizPlani) -> bool:
        """Satırlar değil, sıralama sütununun adı ve sıralı ilk n değeri (sınırdaki eşitlikte hangi satırın
        seçildiği önemsiz)."""
        if p.siralama is None or p.siralama.yon != b.siralama.yon:
            return False
        sb, sp = self._sonuc(veri, b), self._sonuc(veri, p)
        if sb is None or sp is None:
            return False
        sutun = lambda plan, s: plan.olcu if plan.islem.value == "liste" else s.y      # noqa: E731
        cb, cp = sutun(b, sb), sutun(p, sp)
        if not cb or cb != cp or cb not in sb.tablo.columns or cp not in sp.tablo.columns:
            return False
        n = b.siralama.n
        x, y = sb.tablo[cb].head(n).reset_index(drop=True), sp.tablo[cp].head(n).reset_index(drop=True)
        if len(x) == 0 or len(x) != len(y):
            return False
        return tablolar_ayni(x.to_frame(), y.to_frame())

    def _tablo(self, veri: str, plan: AnalizPlani):
        from data.executor import calistir
        try:
            df = self.tablo_al(veri)
        except Exception:                      # veri yüklenemiyor: yalnız plan karşılaştırması (kural 1)
            return None
        k = (id(df), plan.to_json())
        if k not in self._tablolar:
            try:
                self._tablolar[k] = calistir(df, plan).tablo
            except Exception:                  # çalışmayan plan eşdeğer sayılmaz
                self._tablolar[k] = None
        return self._tablolar[k]


# ---------------------------------------------------------------------------
# Özet
# ---------------------------------------------------------------------------
@dataclass
class Ozet:
    toplam: int = 0                       # beklenen planı olan komutlar
    alanlar: dict[str, int] = field(default_factory=dict)
    tam: int = 0
    ilk3: int = 0
    yurutme: int = 0
    belirsiz_toplam: int = 0
    belirsiz_tam: int = 0
    belirsiz_ilk3: int = 0
    anlamamali_toplam: int = 0
    anlamamali_dogru: int = 0
    yanlis_anlasilmadi: int = 0           # anlaşılması gereken komutta "anlayamadım"
    sistem_hatasi: int = 0                # planlayıcı çöktü
    etiket_hatasi: int = 0                # beklenen plan veride çalışmıyor
    calismayan_plan: int = 0              # sistemin planı veride çalışmıyor (H3)
    ort_sure_ms: float = 0.0
    en_uzun_sure_ms: float = 0.0


def ozetle(sonuclar: list[KomutSonucu]) -> Ozet:
    o = Ozet(alanlar={a: 0 for a in ALANLAR})
    for s in sonuclar:
        if s.ornek.anlamamali:
            o.anlamamali_toplam += 1
            o.anlamamali_dogru += s.anlasilmadi
            continue
        o.toplam += 1
        for a in ALANLAR:
            o.alanlar[a] += s.alanlar.get(a, False)
        o.tam += s.tam
        o.ilk3 += s.ilk3
        o.yurutme += bool(s.yurutme)
        o.yanlis_anlasilmadi += s.anlasilmadi
        o.etiket_hatasi += s.hata.startswith("beklenen")
        o.sistem_hatasi += s.hata.startswith("sistem")
        o.calismayan_plan += s.hata.startswith("bulunan")
        if s.ornek.belirsiz:
            o.belirsiz_toplam += 1
            o.belirsiz_tam += s.tam
            o.belirsiz_ilk3 += s.ilk3
    sureler = [s.sure_ms for s in sonuclar]
    if sureler:
        o.ort_sure_ms = sum(sureler) / len(sureler)
        o.en_uzun_sure_ms = max(sureler)
    return o
