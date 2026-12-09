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
           - kök sözlükte değil ama genel Türkçe kelime listesindeyse (resources/genel_kelimeler.txt, KeNet):
             ses kurallarına tam uyanlar, hiçbir listede olmayan köklerin önünde ("fatura" -> fatura,
             "fatur + a" değil; "şekli" -> şekil + i). Veri ve alan sözlüğü her zaman önce gelir.
           - hiçbir listede değilse: yalnızca ses kurallarına tam uyanlar; en çok eki ayıran önce
    5. Kesme işareti (İstanbul'daki, 2024'te) ya da sayı + harf (2024te) kök sınırını kesin belirler.

Kapsam: ad çekim ekleri, -lık ve sıfat-fiiller. Sıfat-fiil ad gibi çekimlenir, bu yüzden ad eklerinden
sonra kalan gövdede ayrıca aranır:
    fiil kökü + [edilgen -Il/-In/-n] + [-(y)An | -DIK | -mIş] + ad ekleri
    yap         ıl                    dığ                      ı           (yapıldığı)
    sat         ıl                    an                       lar ın      (satılanların)
Yalnızca resources/sozluk.json'daki fiil köklerine uygulanır: "kutu", "satır" gibi adlar bölünmez.
Diğer fiil biçimleri ("göster", "listele") çözümlenmez, sözlükten bütün olarak tanınır.
"-lı/-li" bilerek dışarıda: "Kocaeli", "indirimli" gibi kelimeleri yanlış böler.
"""
from __future__ import annotations

import json
from collections.abc import Container, Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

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
# Fiil ekleri (yalnızca sıfat-fiil üretenler)
EDILGEN = "edilgen"
SIFAT_FIIL_AN, SIFAT_FIIL_DIK, SIFAT_FIIL_MIS = "sifat_fiil_an", "sifat_fiil_dik", "sifat_fiil_mis"
SIFAT_FIILLER = {SIFAT_FIIL_AN, SIFAT_FIIL_DIK, SIFAT_FIIL_MIS}


@dataclass(frozen=True)
class Ek:
    tur: str        # LIK, COGUL, IYELIK, BELIRTME, YONELME, BULUNMA, CIKMA, ILGI, ARAC, KI
    yuzey: str      # kelimede görünen hali: "ler", "nın", "te"


@dataclass(frozen=True)
class Cozumleme:
    kok: str
    ekler: tuple[Ek, ...]
    kaynak: str     # "sozluk": kök sözlükte | "genel": genel kelime listesinde | "kesme": sınır kesme/sayıdan
                    # | "kural": yalnızca ses kuralları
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
        # iyelik: 3. kişi (tutarı, kategorisi, tutarları) ve 1. çoğul (satışlarımız, sattığımız)
        3: i_ekleri(IYELIK, "{}", unsuz) + i_ekleri(IYELIK, "s{}", _unlu_ile_biter)
           + [(IYELIK, i + "m" + i + "z", lambda g, i=i: not _unlu_ile_biter(g) and _uyum_I(g, i), None)
              for i in "ıiuü"]
           + i_ekleri(IYELIK, "m{}z", _unlu_ile_biter)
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


@lru_cache(maxsize=1)
def genel_kelimeler() -> frozenset[str]:
    """Genel Türkçe kelime listesi (KeNet'ten; üretim: python -m eval.anlam.kur kelimeler). Yoksa boş."""
    yol = Path(__file__).resolve().parent.parent / "resources" / "genel_kelimeler.txt"
    if not yol.exists():
        return frozenset()
    return frozenset(s for s in yol.read_text(encoding="utf-8").splitlines() if s and not s.startswith("#"))


def _kaynak(kok: str, sozluk: Container[str]) -> str:
    if kok in sozluk:
        return "sozluk"
    return "genel" if kok in genel_kelimeler() else "kural"


def _kok_adaylari(govde: str, ekler: tuple[Ek, ...], sozluk: Container[str]) -> list[tuple[str, str]]:
    """Gövdeden kök adayları: (kök, kaynak). Ünlüyle başlayan ek gelmişse ses değişmeleri geri alınır."""
    adaylar = [(govde, _kaynak(govde, sozluk))]
    if not ekler or ekler[0].yuzey[0] not in UNLULER or _sayi_mi(govde):
        return adaylar

    # Ünsüz yumuşaması: adedi -> adet, sokağa -> sokak, rengi -> renk
    son = govde[-1]
    if son in _YUMUSAMA:
        sert = govde[:-1] + _YUMUSAMA[son]
        if _kaynak(sert, sozluk) != "kural":
            adaylar = [(sert, _kaynak(sert, sozluk))] + adaylar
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
            if _kaynak(dolu, sozluk) != "kural":
                adaylar = [(dolu, _kaynak(dolu, sozluk))] + adaylar
    return adaylar


# ---------------------------------------------------------------------------
# Sıfat-fiil
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def fiil_kokleri() -> frozenset[str]:
    yol = Path(__file__).resolve().parent.parent / "resources" / "sozluk.json"
    return frozenset(json.loads(yol.read_text(encoding="utf-8"))["fiil_kokleri"])


def _sifat_fiil_bicimleri(unluyle_devam: bool) -> list[tuple[str, str, object]]:
    """(tür, yüzey, gövde koşulu). unluyle_devam: sıfat-fiilden sonra ünlüyle başlayan ek var mı
    (-DIK'in k'si o zaman ğ olur: yapıldık-ı -> yapıldığı)."""
    sert = lambda g: not _unlu_ile_biter(g) and g[-1] in SERT      # noqa: E731
    bicimler = []
    for a in ("a", "e"):
        bicimler.append((SIFAT_FIIL_AN, a + "n", lambda g, a=a: not _unlu_ile_biter(g) and _uyum_A(g, a)))
        bicimler.append((SIFAT_FIIL_AN, "y" + a + "n", lambda g, a=a: _unlu_ile_biter(g) and _uyum_A(g, a)))
    son = "ğ" if unluyle_devam else "k"
    for i in ("ı", "i", "u", "ü"):
        bicimler.append((SIFAT_FIIL_MIS, "m" + i + "ş", lambda g, i=i: _uyum_I(g, i)))
        bicimler.append((SIFAT_FIIL_DIK, "d" + i + son, lambda g, i=i: not sert(g) and _uyum_I(g, i)))
        bicimler.append((SIFAT_FIIL_DIK, "t" + i + son, lambda g, i=i: sert(g) and _uyum_I(g, i)))
    return bicimler


def _fiil_kok_adayi(g: str, unluyle_devam: bool, fiiller: Container[str]) -> str | None:
    """Gövde bir fiil kökü mü? Ünlüyle başlayan ekten önce t -> d yumuşaması geri alınır (ed-en -> et)."""
    if g in fiiller:
        return g
    if unluyle_devam and g.endswith("d") and g[:-1] + "t" in fiiller:
        return g[:-1] + "t"
    return None


def _fiil_govdesi(g: str, unluyle_devam: bool, fiiller: Container[str]) -> list[tuple[str, tuple[Ek, ...]]]:
    """Gövde = fiil kökü + [edilgen]. Edilgen: ünlüden sonra -n (harca-n), l'den sonra -In (al-ın),
    diğer ünsüzlerden sonra -Il (yap-ıl)."""
    sonuc = []
    kok = _fiil_kok_adayi(g, unluyle_devam, fiiller)
    if kok:
        sonuc.append((kok, ()))
    if len(g) >= 3 and g.endswith("n") and _unlu_ile_biter(g[:-1]):
        kok = _fiil_kok_adayi(g[:-1], False, fiiller)
        if kok:
            sonuc.append((kok, (Ek(EDILGEN, "n"),)))
    if len(g) >= 4 and g[-1] in "ln" and g[-2] in "ıiuü":
        govde = g[:-2]
        if not _unlu_ile_biter(govde) and (govde[-1] == "l") == (g[-1] == "n") and _uyum_I(govde, g[-2]):
            kok = _fiil_kok_adayi(govde, True, fiiller)
            if kok:
                sonuc.append((kok, (Ek(EDILGEN, g[-2:]),)))
    return sonuc


def _sifat_fiil_ayir(govde: str, unluyle_devam: bool,
                     fiiller: Container[str]) -> list[tuple[str, tuple[Ek, ...]]]:
    sonuc = []
    for tur, yuzey, kosul in _sifat_fiil_bicimleri(unluyle_devam):
        if not govde.endswith(yuzey) or len(govde) <= len(yuzey):
            continue
        g = govde[: -len(yuzey)]
        if kosul(g):
            sonuc += [(kok, edilgen + (Ek(tur, yuzey),)) for kok, edilgen in _fiil_govdesi(g, yuzey[0] in UNLULER, fiiller)]
    return sonuc


def cozumle(kelime: str, sozluk: Container[str] = frozenset(),
            fiiller: Container[str] | None = None) -> list[Cozumleme]:
    """Kelimenin olası çözümlemelerini en olasıdan başlayarak döndürür. İlk eleman seçilen çözümlemedir.

    sozluk : bilinen kökler (veriden ve alan sözlüğünden; bkz. nlu/sozluk.py). Boşsa yalnızca ses kuralları.
    fiiller: sıfat-fiil ayrılacak fiil kökleri (varsayılan: resources/sozluk.json "fiil_kokleri").
    """
    fiiller = fiil_kokleri() if fiiller is None else fiiller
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
            if anahtar not in adaylar or _ONCELIK[kaynak] < _ONCELIK[adaylar[anahtar].kaynak]:
                adaylar[anahtar] = Cozumleme(kok, ekler, kaynak, uyumlu)
        if uyumlu and govde not in sozluk:
            # Ad eklerinden sonra kalan gövde bir sıfat-fiil olabilir: yapıldığ-ı, satılan-lar-ın
            unluyle_devam = bool(ekler) and ekler[0].yuzey[0] in UNLULER
            for kok, fiil_ekleri in _sifat_fiil_ayir(govde, unluyle_devam, fiiller):
                tum = fiil_ekleri + ekler
                adaylar[(kok, tum)] = Cozumleme(kok, tum, "sozluk")
    if not adaylar:
        adaylar[(kelime, ())] = Cozumleme(kelime, (), "kural")
    return sorted(adaylar.values(), key=lambda c: _siralama(c, kelime))


_ONCELIK = {"sozluk": 0, "kesme": 0, "genel": 1, "kural": 2}


def _siralama(c: Cozumleme, kelime: str = ""):
    # Eşitlikte iyelik belirtmeden önce: "adedi", "şehri" komut ve sütun adlarında çoğunlukla
    # tamlamadır ("satış adedi"), belirtme durumu ("şehri gördüm") komutlarda nadirdir.
    belirtme = BELIRTME in c.ek_turleri
    if c.kaynak == "sozluk":
        return (0, not c.uyumlu, len(c.ekler), belirtme)     # bilinen kök: kurala uyan, en az ek
    if c.kaynak == "genel":
        # Genel kelime: bilinmeyen kökle aynı kural (en çok ek). Liste çekimli girdiler de içerir ("adedi",
        # "şekli"); bu yüzden yalnız "kural" adaylarının önüne geçer: fatur + a yerine fatura
        # Eşitlikte ses değişmesi olmayan kök: "adı" -> ad + ı (at + ı değil; ikisi de listede)
        return (1, -len(c.ekler), not kelime.startswith(c.kok), len(c.kok), belirtme)
    # Bilinmeyen kök: en çok eki ayıran; eşitlikte kısa kök ("kategori+si", "kategoris+i" değil)
    return (2, -len(c.ekler), len(c.kok), belirtme)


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
    if not sonuc and not any(h in "aeıioöuü" for h in kok):
        # Ünlüsüz kısaltma ("TL'den", "kg'dan", "km'ye"): ünlü uyumu ekin kendisinden okunur; okunuştaki ünlü
        # (te-le, ka-ge) yazılmadığı için kök iki ünlüyle denenir ve ekler alınır (karar 2026-12-09)
        for unlu in "ea":
            sonuc += [Cozumleme(kok, ekler, kaynak)
                      for govde, ekler, _ in _ayir(kok + unlu + ek_kismi, 8, None, False, (), True, kosulsuz=True)
                      if govde == kok + unlu]
    if not sonuc:
        return [Cozumleme(kok, (Ek("bilinmiyor", ek_kismi),), kaynak)]
    # Sıra korunarak tekilleştirilir (küme sırası süreçten sürece değişir: "70i" bazen belirtme bazen iyelik
    # çıkıyordu, karar 2026-12-09); eşitlikte iyelik belirtmeden önce (_siralama ile aynı gerekçe).
    return sorted(dict.fromkeys(sonuc), key=lambda c: (len(c.ekler), BELIRTME in c.ek_turleri))


def govde(kelime: str, sozluk: Container[str] = frozenset()) -> str:
    """En olası kök."""
    return cozumle(kelime, sozluk)[0].kok
