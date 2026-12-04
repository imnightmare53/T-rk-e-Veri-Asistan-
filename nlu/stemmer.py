"""Kurallı Türkçe ad çözümleyici (Faz 1a): kelime -> kök + ekler.

Ekler atılmaz, SAKLANIR: hâl ekleri analiz planındaki rollerin ipucudur (Katkı 1, nlu/case_roles.py).

Yöntem:
    1. Kelime sondan başa doğru, Türkçe ad eklerinin sırasına göre çözülür:
           kök + [-lık] + [-lar] + [iyelik] + [hâl] + [-ki] + [-lar] + [hâl]
           ay    lık                                              (aylık)
           satış         lar               ın                     (satışların)
           bölge         ler               de       ki            (bölgelerdeki)
    2. Her ek biçimi ses kurallarıyla denetlenir: ünlü uyumu, kaynaştırma (y/n/s), d/t benzeşmesi.
    3. Kökte ses değişmesi geri alınır: yumuşama (adedi -> adet), ünlü düşmesi (şehre -> şehir).
    4. Olası bütün çözümlemeler sözlüğe göre sıralanır (veriye duyarlı gövdeleme):
           - kök sözlükteyse: ses kurallarına uyan ve en az eki olan önce
             (sözlükteki köklerde ses kuralları esnektir: yazım hatası ve alıntı kelimeler için)
           - kök sözlükte değilse: yalnızca ses kurallarına tam uyanlar; en çok eki ayıran önce
    5. Kesme işareti (İstanbul'daki, 2024'te) ya da sayı + harf (2024te) kök sınırını kesin belirler.

Kapsam: yalnızca ad çekim ekleri ve -lık. Fiiller çözümlenmez (sözlükten bütün olarak tanınırlar).
"-lı/-li" bilerek dışarıda: "Kocaeli", "indirimli" gibi kelimeleri yanlış böler.
"""
from __future__ import annotations

from collections.abc import Container, Iterator
from dataclasses import dataclass

from ortak.metin import tr_kucuk_harf

UNLULER = set("aeıioöuü")
KALIN = set("aıou")
SERT = set("fstkçşhp")             # "fıstıkçı şahap": d/t benzeşmesinde t gerektirenler
_I_UYUMU = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}
_YUMUSAMA = {"b": "p", "c": "ç", "d": "t", "ğ": "k", "g": "k"}
KESMELER = ("'", "’", "`", "´")

# Ek türleri
LIK, COGUL, IYELIK = "lik", "cogul", "iyelik"
BELIRTME, YONELME, BULUNMA, CIKMA, ILGI, ARAC = "belirtme", "yonelme", "bulunma", "cikma", "ilgi", "arac"
KI = "ki"
HAL_EKLERI = {BELIRTME, YONELME, BULUNMA, CIKMA, ILGI, ARAC}


@dataclass(frozen=True)
class Ek:
    tur: str        # LIK, COGUL, IYELIK, BELIRTME, YONELME, BULUNMA, CIKMA, ILGI, ARAC, KI
    yuzey: str      # kelimede görünen hali: "ler", "nın", "te"


@dataclass(frozen=True)
class Cozumleme:
    kok: str
    ekler: tuple[Ek, ...]
    kaynak: str     # "sozluk": kök sözlükte | "kesme": sınır kesme/sayıdan | "kural": yalnızca ses kuralları
    uyumlu: bool = True   # ses kurallarına tam uyuyor mu (sözlük köklerinde False olabilir)

    @property
    def ek_turleri(self) -> tuple[str, ...]:
        return tuple(e.tur for e in self.ekler)


# ---------------------------------------------------------------------------
# Ek biçimleri
# ---------------------------------------------------------------------------
# Her biçim: (tür, yüzey, koşul, sonraki_zorunlu)
#   koşul           : soldaki gövdenin sağlaması gereken ses kuralı (aşağıdaki fonksiyonlar)
#   sonraki_zorunlu : bu ekin solunda HEMEN hangi tür ek olmalı (n kaynaştırması -> iyelik)
def _unlu_ile_biter(g: str) -> bool:
    return g[-1] in UNLULER


def _son_unlu(g: str) -> str | None:
    return next((h for h in reversed(g) if h in UNLULER), None)


def _uyum_A(g: str, unlu: str) -> bool:
    v = _son_unlu(g)
    return v is not None and (unlu == "a") == (v in KALIN)


def _uyum_I(g: str, unlu: str) -> bool:
    v = _son_unlu(g)
    return v is not None and _I_UYUMU[v] == unlu


def _bicimler() -> dict[int, list[tuple]]:
    A, I = ("a", "e"), ("ı", "i", "u", "ü")
    unsuz = lambda g: not _unlu_ile_biter(g)                       # noqa: E731
    yumusak = lambda g: _unlu_ile_biter(g) or g[-1] not in SERT    # noqa: E731
    sert = lambda g: not _unlu_ile_biter(g) and g[-1] in SERT      # noqa: E731

    def a_ekleri(tur, kalip, kosul=lambda g: True, zorunlu=None):
        return [(tur, kalip.format(a), lambda g, a=a, k=kosul: k(g) and _uyum_A(g, a), zorunlu) for a in A]

    def i_ekleri(tur, kalip, kosul=lambda g: True, zorunlu=None):
        return [(tur, kalip.format(i), lambda g, i=i, k=kosul: k(g) and _uyum_I(g, i), zorunlu) for i in I]

    hal = (
        i_ekleri(BELIRTME, "{}", unsuz) + i_ekleri(BELIRTME, "y{}", _unlu_ile_biter)
        + i_ekleri(BELIRTME, "n{}", zorunlu={IYELIK})
        + a_ekleri(YONELME, "{}", unsuz) + a_ekleri(YONELME, "y{}", _unlu_ile_biter)
        + a_ekleri(YONELME, "n{}", zorunlu={IYELIK})
        + a_ekleri(BULUNMA, "d{}", yumusak) + a_ekleri(BULUNMA, "t{}", sert)
        + a_ekleri(BULUNMA, "nd{}", zorunlu={IYELIK})
        + a_ekleri(CIKMA, "d{}n", yumusak) + a_ekleri(CIKMA, "t{}n", sert)
        + a_ekleri(CIKMA, "nd{}n", zorunlu={IYELIK})
        + i_ekleri(ILGI, "{}n", unsuz) + i_ekleri(ILGI, "n{}n", _unlu_ile_biter)
        + a_ekleri(ARAC, "l{}", unsuz) + a_ekleri(ARAC, "yl{}", _unlu_ile_biter)
    )
    cogul = a_ekleri(COGUL, "l{}r")
    return {
        # Yuva numaraları soldan sağa ek sırasıdır; çözümleme sağdan sola, azalan sırayla ilerler.
        1: i_ekleri(LIK, "l{}k"),
        2: cogul,
        3: i_ekleri(IYELIK, "{}", unsuz) + i_ekleri(IYELIK, "s{}", _unlu_ile_biter)
           + [(IYELIK, "l" + a + "r" + i, lambda g, a=a, i=i: _uyum_A(g, a), None)
              for a, i in (("a", "ı"), ("e", "i"))],
        4: hal,
        5: [(KI, "ki", lambda g: True, {BULUNMA, ILGI})],
        6: cogul,      # -ki'den sonra: bölgedeki-ler
        7: hal,        # -ki'den sonra: bölgedekiler-in
    }


_BICIMLER = _bicimler()
_KI_SONRASI = {6, 7}


# ---------------------------------------------------------------------------
# Çözümleme
# ---------------------------------------------------------------------------
def _ayir(kalan: str, en_buyuk_yuva: int, zorunlu: set[str] | None, ki_gerekli: bool,
          sag: tuple[Ek, ...], uyumlu: bool, kosulsuz: bool) -> Iterator[tuple[str, tuple[Ek, ...], bool]]:
    """Kelimeyi sağdan sola çözer; (gövde, ekler, uyumlu) üçlüleri üretir."""
    if zorunlu is None and not ki_gerekli and _kok_olabilir(kalan):
        yield kalan, sag, uyumlu
    for yuva in range(en_buyuk_yuva - 1, 0, -1):
        if ki_gerekli and yuva not in _KI_SONRASI and yuva != 5:
            continue
        for tur, yuzey, kosul, sonraki in _BICIMLER[yuva]:
            if zorunlu is not None and tur not in zorunlu:
                continue
            if not kalan.endswith(yuzey) or len(kalan) <= len(yuzey):
                continue
            govde = kalan[: -len(yuzey)]
            uyar = kosulsuz or _sayi_mi(govde) or kosul(govde)
            yield from _ayir(govde, yuva, sonraki, (ki_gerekli or yuva in _KI_SONRASI) and yuva != 5,
                             (Ek(tur, yuzey),) + sag, uyumlu and uyar, kosulsuz)


def _kok_olabilir(g: str) -> bool:
    return _sayi_mi(g) or (len(g) >= 2 and any(h in UNLULER for h in g))


def _sayi_mi(g: str) -> bool:
    return g.replace(".", "").replace(",", "").isdigit()


def _hece(g: str) -> int:
    return sum(h in UNLULER for h in g)


def _kok_adaylari(govde: str, ekler: tuple[Ek, ...], sozluk: Container[str]) -> list[tuple[str, str]]:
    """Gövdeden kök adayları: (kök, kaynak). Ünlüyle başlayan ek gelmişse ses değişmeleri geri alınır."""
    adaylar = [(govde, "sozluk" if govde in sozluk else "kural")]
    if not ekler or ekler[0].yuzey[0] not in UNLULER or _sayi_mi(govde):
        return adaylar

    # Ünsüz yumuşaması: adedi -> adet, sokağa -> sokak, rengi -> renk
    son = govde[-1]
    if son in _YUMUSAMA:
        sert = govde[:-1] + _YUMUSAMA[son]
        if sert in sozluk:
            adaylar = [(sert, "sozluk")] + adaylar
        elif govde not in sozluk and (son in "bc" or (son in "dğ" and _hece(govde) >= 2)):
            # Türkçe yazımda kelimeler b/c ile bitmez (grubu -> grup, ucu -> uç); d/ğ ile biten
            # tek heceliler vardır (ad, kod, dağ), bu yüzden d/ğ yalnızca çok hecelilerde sertleştirilir
            adaylar = [(sert, "kural")]
        elif govde not in sozluk and son == "g" and govde.endswith("ng"):
            adaylar = [(sert, "kural")]                       # rengi -> renk

    # Ünlü düşmesi: şehre -> şehir, ismi -> isim (yalnızca sözlükle doğrulanırsa)
    if len(govde) >= 3 and govde[-1] not in UNLULER and govde[-2] not in UNLULER:
        v = _son_unlu(govde)
        if v is not None:
            dolu = govde[:-1] + _I_UYUMU[v] + govde[-1]
            if dolu in sozluk:
                adaylar = [(dolu, "sozluk")] + adaylar
    return adaylar


def cozumle(kelime: str, sozluk: Container[str] = frozenset()) -> list[Cozumleme]:
    """Kelimenin olası çözümlemelerini en olasıdan başlayarak döndürür. İlk eleman seçilen çözümlemedir.

    sozluk: bilinen kökler (veriden ve alan sözlüğünden; bkz. nlu/sozluk.py). Boşsa yalnızca ses kuralları.
    """
    kelime = tr_kucuk_harf(kelime.strip())
    sinir = _kesin_sinir(kelime)
    if sinir is not None:
        return _sinirli_cozumle(kelime, sinir, sozluk)

    adaylar: dict[tuple[str, tuple[Ek, ...]], Cozumleme] = {}
    for govde, ekler, uyumlu in _ayir(kelime, 8, None, False, (), True, kosulsuz=False):
        for kok, kaynak in _kok_adaylari(govde, ekler, sozluk):
            if not uyumlu and kaynak != "sozluk":
                continue                      # ses kuralına uymayan çözümleme ancak kök biliniyorsa
            anahtar = (kok, ekler)
            if anahtar not in adaylar or kaynak == "sozluk":
                adaylar[anahtar] = Cozumleme(kok, ekler, kaynak, uyumlu)
    if not adaylar:
        adaylar[(kelime, ())] = Cozumleme(kelime, (), "kural")
    return sorted(adaylar.values(), key=_siralama)


def _siralama(c: Cozumleme):
    # Eşitlikte iyelik belirtmeden önce: "adedi", "şehri" komut ve sütun adlarında çoğunlukla
    # tamlamadır ("satış adedi"), belirtme durumu ("şehri gördüm") komutlarda nadirdir.
    belirtme = BELIRTME in c.ek_turleri
    if c.kaynak == "sozluk":
        return (0, not c.uyumlu, len(c.ekler), belirtme)     # bilinen kök: kurala uyan, en az ek
    # Bilinmeyen kök: en çok eki ayıran; eşitlikte kısa kök ("kategori+si", "kategoris+i" değil)
    return (1, -len(c.ekler), len(c.kok), belirtme)


def _kesin_sinir(kelime: str) -> int | None:
    """Kök sınırı kesin mi? Kesme işareti (istanbul'daki) ya da sayı + harf (2024te)."""
    for k in KESMELER:
        if k in kelime:
            return kelime.index(k)
    i = 0
    while i < len(kelime) and (kelime[i].isdigit() or (kelime[i] in ".," and 0 < i < len(kelime) - 1
                                                       and kelime[i + 1].isdigit())):
        i += 1
    if 0 < i < len(kelime) and kelime[i].isalpha():
        return i
    return None


def _sinirli_cozumle(kelime: str, sinir: int, sozluk: Container[str]) -> list[Cozumleme]:
    kok = kelime[:sinir]
    ek_kismi = kelime[sinir:].lstrip("".join(KESMELER))
    kaynak = "sozluk" if kok in sozluk else "kesme"
    if not ek_kismi:
        return [Cozumleme(kok, (), kaynak)]
    sonuc = [
        Cozumleme(kok, ekler, kaynak)
        for govde, ekler, _ in _ayir(kok + ek_kismi, 8, None, False, (), True, kosulsuz=True)
        if govde == kok
    ]
    if not sonuc:
        return [Cozumleme(kok, (Ek("bilinmiyor", ek_kismi),), kaynak)]
    return sorted(set(sonuc), key=lambda c: len(c.ekler))


def govde(kelime: str, sozluk: Container[str] = frozenset()) -> str:
    """En olası kök."""
    return cozumle(kelime, sozluk)[0].kok
