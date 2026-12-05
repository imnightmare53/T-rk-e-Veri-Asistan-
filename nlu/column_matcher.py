"""Komuttaki ifadeleri veri sütunlarıyla ve değerleriyle eşleştirme (Faz 1b, Katkı 2, İG-9).

Girdi: normalizer'ın çözümlediği Token listesi + veriye duyarlı sözlük (nlu/sozluk.py).
Çıktı: her ifade için seçilen sütun (ya da sütun + değer), puan, gerekçeler ve alternatifler.

Akış:
    1. İfade birleştirme: soldan sağa, sözlükteki en uzun çok kelimeli ifade önce denenir
           [iç anadolu]'daki, [satış tutar]larının, [satılan ürün sayı]sı
       İfadenin ekleri son kelimenin ekleridir. İlk kelimeler de ek alabilir (esnek; Karar 3b).
    2. Aday toplama: her ifadenin sözlük kayıtlarından sütun/değer adayları çıkarılır.
       Sözlükte karşılığı olmayan kelimeler bulanık eşleştirmeye girer (karakter 3-gram).
    3. Puanlama: her kanıt türünün sabit puanı vardır (KANIT_PUANLARI); aday, kanıtlarının
       en yükseğini alır. Bütün kanıtlar gerekçe olarak saklanır (açıklama için).
    4. Belirsizlik: en iyi iki adayın farkı BELIRSIZLIK_FARKI'ndan küçükse ifade belirsizdir (İG-12).
    5. Değer + sütun adı birleştirme: "Marmara bölgesindeki" -> tek filtre adayı Bölge == "Marmara".

Tamlamada baş kelime / niteleyici ayrımı: Türkçe isim tamlamasında anlamı son kelime taşır.
"Satış Tutarı" bir tutardır, "Ürün Kategorisi" bir kategoridir. Bu yüzden komuttaki "tutar"
güçlü kanıttır (BAS), "satış" ise iki sütunda da geçen zayıf kanıttır (NITELEYICI).

Bu modül ifadenin HANGİ sütun olduğunu bulur; NE rolde olduğuna (ölçü, boyut, filtre) 1c karar verir.
Ekler yorumlanmaz, yalnızca Eslesme.ekler ile aktarılır.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product

from nlu.normalizer import KELIME, Token
from nlu.sozluk import DEGER, ESANLAM, SUTUN, Kayit, Sozluk, alan_sozlugu, sutun_adi_kelimeleri
from nlu.stemmer import KESMELER, Ek
from ortak.metin import ascii_katla

# Kanıt türleri
TAM_AD = "tam_ad"            # ifade sütun adının tamamı: "satış tutarı", "bölge"
DEGER_ESLESMESI = "deger"    # ifade kategorik bir değer: "marmara", "iç anadolu"
ESANLAMLI = "esanlam"        # eş anlamlılar sözlüğü: "ciro" -> Satış Tutarı
BAS = "bas"                  # tamlamanın baş (son) kelimesi: "tutar" -> Satış Tutarı
NITELEYICI = "niteleyici"    # tamlamanın niteleyici kelimesi: "satış" -> Satış Tutarı / Satış Adedi
BULANIK = "bulanik"          # yazım hatası: "katagori" -> kategori
DEGER_SUTUN = "deger_sutun"  # değerin hemen ardından sütun adı: "Marmara bölgesi"

KANIT_PUANLARI = {TAM_AD: 1.0, DEGER_ESLESMESI: 1.0, ESANLAMLI: 0.9, BAS: 0.8, NITELEYICI: 0.5,
                  DEGER_SUTUN: 0.9}
BULANIK_KATSAYI = 0.6        # bulanık puan = katsayı x benzerlik
BULANIK_ESIK = 0.5           # 3-gram benzerliği bundan küçükse aday sayılmaz
BULANIK_EN_KISA = 4          # bundan kısa kelimelere bulanık eşleştirme yapılmaz ("ay" ~ "aydın")
BELIRSIZLIK_FARKI = 0.15


@dataclass(frozen=True)
class Kanit:
    tur: str
    puan: float
    aciklama: str


@dataclass
class Aday:
    sutun: str
    deger: str | None              # değer eşleşmesiyse verideki özgün yazılış ("İç Anadolu")
    puan: float
    kanitlar: tuple[Kanit, ...]


@dataclass
class Eslesme:
    bas: int                       # token aralığı [bas, bit)
    bit: int
    ifade: str                     # komuttaki yazılışı: "iç anadolu'daki"
    ekler: tuple[Ek, ...]          # son kelimenin ekleri (1c'nin girdisi)
    secilen: Aday
    alternatifler: list[Aday] = field(default_factory=list)
    belirsiz: bool = False

    @property
    def sutun(self) -> str:
        return self.secilen.sutun

    @property
    def deger(self) -> str | None:
        return self.secilen.deger

    @property
    def puan(self) -> float:
        return self.secilen.puan


def eslestir(tokenler: list[Token], sozluk: Sozluk) -> list[Eslesme]:
    """Komuttaki sütun ve değer ifadelerini bulur; eşleşmeyen kelimeler sonuçta yer almaz."""
    esanlam = _EsanlamCozucu(sozluk)
    en_uzun = max((len(k) for k in sozluk.ifadeler), default=1)
    sonuc: list[Eslesme] = []
    i = 0
    while i < len(tokenler):
        n, kanitlar = 1, []
        for uzunluk in range(min(en_uzun, len(tokenler) - i), 1, -1):
            kayitlar = _ifade_kayitlari(tokenler[i:i + uzunluk], sozluk)
            if kayitlar:
                n, kanitlar = uzunluk, _kayit_kanitlari(kayitlar, None, sozluk, esanlam)
                break
        if n == 1 and tokenler[i].tur == KELIME:
            t = tokenler[i]
            kanitlar = _kayit_kanitlari(t.kayitlar, t, sozluk, esanlam) or _bulanik_kanitlar(t, sozluk, esanlam)
        if kanitlar:
            sonuc.append(_eslesme(tokenler, i, i + n, kanitlar))
        i += n
    return _deger_sutun_birlestir(sonuc, tokenler)


# ---------------------------------------------------------------------------
# 1. İfade birleştirme
# ---------------------------------------------------------------------------
def _ifade_kayitlari(parca: list[Token], sozluk: Sozluk) -> frozenset[Kayit]:
    """Ardışık kelimeler sözlükte çok kelimeli bir ifade mi? Son kelime kökünden, öncekiler kökünden
    ya da yazıldığı gibi aranır ("satılan ürün sayısı": "satılan" çözümleyicide sat + ıl + an olur)."""
    if any(t.tur != KELIME for t in parca):
        return frozenset()
    secenekler = [{ascii_katla(t.kok), ascii_katla(_kesmesiz(t.yuzey))} for t in parca[:-1]]
    secenekler.append({ascii_katla(parca[-1].kok)})
    kayitlar: set[Kayit] = set()
    for anahtar in product(*secenekler):
        kayitlar |= sozluk.ifadeler.get(anahtar, set())
    return frozenset(kayitlar)


def _kesmesiz(yuzey: str) -> str:
    for k in KESMELER:
        yuzey = yuzey.split(k)[0]
    return yuzey


# ---------------------------------------------------------------------------
# 2-3. Aday toplama ve puanlama
# ---------------------------------------------------------------------------
class _EsanlamCozucu:
    """Eş anlamlının karşılığını ("satış tutarı") verideki sütuna bağlar ("Satış Tutarı" / "satis_tutari").

    Tek yönlü (Karar 5b): karşılık veride sütun olarak yoksa eş anlamlı kullanılmaz.
    """
    def __init__(self, sozluk: Sozluk) -> None:
        self._sutunlar = {tuple(ascii_katla(k) for k in v): ad for ad, v in sozluk.sutun_kelimeleri.items()}
        self._onbellek: dict[str, str | None] = {}

    def sutun(self, karsilik: str) -> str | None:
        if karsilik not in self._onbellek:
            anahtar = tuple(ascii_katla(k) for k in sutun_adi_kelimeleri(karsilik, alan_sozlugu()))
            self._onbellek[karsilik] = self._sutunlar.get(anahtar)
        return self._onbellek[karsilik]


def _kayit_kanitlari(kayitlar, token: Token | None, sozluk: Sozluk,
                     esanlam: _EsanlamCozucu) -> list[tuple[str, str | None, Kanit]]:
    """Kayıtlardan (sütun, değer, kanıt) üçlüleri. token None ise çok kelimeli ifadedir."""
    sonuc = []
    for k in kayitlar:
        if k.tur == SUTUN:
            sonuc.append((k.hedef, None, _sutun_kaniti(k.hedef, token, sozluk)))
        elif k.tur == DEGER:
            sonuc.append((k.hedef, k.deger, Kanit(DEGER_ESLESMESI, KANIT_PUANLARI[DEGER_ESLESMESI],
                                                   f"'{k.deger}' {k.hedef} sütununun bir değeri")))
        elif k.tur == ESANLAM:
            sutun = esanlam.sutun(k.hedef)
            if sutun:
                sonuc.append((sutun, None, Kanit(ESANLAMLI, KANIT_PUANLARI[ESANLAMLI],
                                                 f"eş anlamlı: {k.hedef}")))
    return sonuc


def _sutun_kaniti(sutun: str, token: Token | None, sozluk: Sozluk) -> Kanit:
    kelimeler = sozluk.sutun_kelimeleri.get(sutun, ())
    if token is None or len(kelimeler) <= 1:
        return Kanit(TAM_AD, KANIT_PUANLARI[TAM_AD], "sütun adının tamamı")
    if ascii_katla(token.kok) == ascii_katla(kelimeler[-1]):
        return Kanit(BAS, KANIT_PUANLARI[BAS], f"tamlamanın baş kelimesi ({kelimeler[-1]})")
    return Kanit(NITELEYICI, KANIT_PUANLARI[NITELEYICI], "tamlamanın niteleyici kelimesi")


def _bulanik_kanitlar(t: Token, sozluk: Sozluk, esanlam: _EsanlamCozucu) -> list[tuple[str, str | None, Kanit]]:
    """Sözlükte karşılığı olmayan kelime için yazım hatası araması (Karar 4a): yalnızca sütun adı
    kelimeleri ve kategorik değerlerle karşılaştırılır; işlev ve alan kelimeleri hiç denenmez."""
    if t.kayitlar or len(t.kok) < BULANIK_EN_KISA:
        return []
    kokler = {ascii_katla(t.kok)} | {ascii_katla(c.kok) for c in t.alternatifler if len(c.kok) >= BULANIK_EN_KISA}
    sonuc = []
    for kelime in sozluk.kelimeler(SUTUN) | sozluk.kelimeler(DEGER):
        benzerlik = max(trigram_benzerligi(k, ascii_katla(kelime)) for k in kokler)
        if benzerlik < BULANIK_ESIK:
            continue
        puan = round(BULANIK_KATSAYI * benzerlik, 3)
        for sutun, deger, _ in _kayit_kanitlari(sozluk.kayitlar(kelime), None, sozluk, esanlam):
            sonuc.append((sutun, deger, Kanit(BULANIK, puan, f"yazım benzerliği: {kelime} (%{benzerlik * 100:.0f})")))
    return sonuc


def trigram_benzerligi(a: str, b: str) -> float:
    """Karakter 3-gram Dice benzerliği; kelime sınırları '#' ile işaretlenir: katagori ~ kategori = 0.62."""
    def gramlar(s: str) -> set[str]:
        s = f"#{s}#"
        return {s[i:i + 3] for i in range(len(s) - 2)}
    ga, gb = gramlar(a), gramlar(b)
    return 2 * len(ga & gb) / (len(ga) + len(gb)) if ga and gb else 0.0


def _eslesme(tokenler: list[Token], bas: int, bit: int,
             kanitlar: list[tuple[str, str | None, Kanit]]) -> Eslesme:
    """Kanıtları adaylarda toplar (aday puanı = en güçlü kanıtı), sıralar ve belirsizliğe karar verir."""
    gruplar: dict[tuple[str, str | None], list[Kanit]] = {}
    for sutun, deger, kanit in kanitlar:
        gruplar.setdefault((sutun, deger), [])
        if kanit not in gruplar[(sutun, deger)]:
            gruplar[(sutun, deger)].append(kanit)
    adaylar = [
        Aday(sutun, deger, max(k.puan for k in ks), tuple(sorted(ks, key=lambda k: -k.puan)))
        for (sutun, deger), ks in gruplar.items()
    ]
    # Eşitlikte ada göre: aynı girdiye her zaman aynı çıktı (Katkı 4)
    adaylar.sort(key=lambda a: (-a.puan, a.sutun, a.deger or ""))
    belirsiz = len(adaylar) > 1 and adaylar[0].puan - adaylar[1].puan < BELIRSIZLIK_FARKI
    return Eslesme(bas, bit, " ".join(t.yuzey for t in tokenler[bas:bit]), tokenler[bit - 1].ekler,
                   adaylar[0], adaylar[1:], belirsiz)


# ---------------------------------------------------------------------------
# 5. Değer + sütun adı: "Marmara bölgesindeki" (Karar 2a)
# ---------------------------------------------------------------------------
def _deger_sutun_birlestir(eslesmeler: list[Eslesme], tokenler: list[Token]) -> list[Eslesme]:
    """Değerin hemen ardından aynı sütunun adı geliyorsa ikisi tek filtre adayı olur; sütun adı
    ayrıca boyut adayı olarak kalmaz."""
    sonuc: list[Eslesme] = []
    i = 0
    while i < len(eslesmeler):
        e = eslesmeler[i]
        f = eslesmeler[i + 1] if i + 1 < len(eslesmeler) else None
        if f is not None and f.bas == e.bit:
            sutun_adlari = {a.sutun for a in [f.secilen, *f.alternatifler] if a.deger is None}
            kanitlar = [
                (a.sutun, a.deger, k)
                for a in [e.secilen, *e.alternatifler] if a.deger is not None and a.sutun in sutun_adlari
                for k in (*a.kanitlar, Kanit(DEGER_SUTUN, KANIT_PUANLARI[DEGER_SUTUN],
                                              f"ardından sütun adı geliyor ({f.ifade})"))
            ]
            if kanitlar:
                sonuc.append(_eslesme(tokenler, e.bas, f.bit, kanitlar))
                i += 2
                continue
        sonuc.append(e)
        i += 1
    return sonuc
