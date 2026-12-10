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

import math
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from nlu.schema import AnalizPlani
from ortak.metin import ascii_katla, tr_kucuk_harf

ALANLAR = ["islem", "olcu", "boyut", "filtreler", "zaman", "siralama", "grafik"]
TAM_PLAN_ALANLARI = [a for a in ALANLAR if a != "grafik"]
ILK_K = 3


@dataclass
class Ornek:
    veri: str
    komut: str
    beklenen: AnalizPlani | None          # anlamamalı komutlarda None
    belirsiz: bool = False
    alternatifler: list[AnalizPlani] = field(default_factory=list)
    anlamamali: bool = False
    olgular: list[str] = field(default_factory=list)
    satir: int = 0                        # dosyadaki satır numarası (hata listesinde)

    @classmethod
    def from_dict(cls, d: dict[str, Any], satir: int = 0) -> "Ornek":
        anlamamali = bool(d.get("anlamamali"))
        beklenen = None if anlamamali else AnalizPlani.from_dict(d["beklenen_plan"])
        return cls(d["veri"], d["komut"], beklenen, bool(d.get("belirsiz")),
                   [AnalizPlani.from_dict(p) for p in d.get("alternatif_planlar", [])],
                   anlamamali, list(d.get("olgular", [])), satir)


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

    def __init__(self, tablo_al=None) -> None:
        self.tablo_al = tablo_al
        self._tablolar: dict = {}

    @staticmethod
    def kati(o: Ornek, p: AnalizPlani | None) -> bool:
        return p is not None and o.beklenen is not None and tam_plan_ayni(o.beklenen, p)

    def dogru(self, o: Ornek, p: AnalizPlani | None) -> bool:
        if p is None or o.beklenen is None:
            return False
        if iliski_simetrik_ayni(o.beklenen, p):
            return True
        if self.tablo_al is None:
            return False
        beklenen = self._tablo(o.veri, o.beklenen)
        if beklenen is None or beklenen.empty:
            return False
        bulunan = self._tablo(o.veri, p)
        return bulunan is not None and tablolar_ayni(beklenen, bulunan)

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
