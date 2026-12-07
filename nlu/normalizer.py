"""Türkçe komut normalizasyonu (Faz 1a): komut -> çözümlenmiş kelimeler (Token).

Akış:
    1. Unicode düzeltme (NFC), kesme işareti çeşitlerini birleştirme, Türkçe küçük harf
    2. Kelimelere ayırma: kelimeler, sayılar (1.000 / 2,5 / 2024'te), işaretler (- % < >)
    3. İşlev kelimeleri (göre, ile, en, ...) çözümlenmeden işaretlenir
    4. Sayı kelimeleri birleştirilir: "on iki" -> 12, "iki bin yirmi dört" -> 2024
    5. Diğer kelimeler çözümleyiciden geçer: kök + ekler (nlu/stemmer.py)
    6. Her kelimenin kökü sözlükte aranır; kayıtları (sütun/değer/alan) Token'a eklenir

Zaman ifadeleri ("son 3 ay", "geçen yıl") bu Token listesi üzerinde ayrıca çözülecek (Faz 1a, ikinci kısım).
"""
from __future__ import annotations

import re
from datetime import date
from dataclasses import dataclass, field

from nlu.sozluk import DEGER, SUTUN, Kayit, Sozluk, alan_sozlugu, islev_kelimeleri, sayi_kelimeleri
from nlu.stemmer import KESMELER, Cozumleme, Ek, cozumle
from ortak.metin import ascii_katla, tr_kucuk_harf  # tr_kucuk_harf: geriye uyumluluk için de burada

KELIME, SAYI, ISLEV, ISARET, TARIH = "kelime", "sayi", "islev", "isaret", "tarih"

_HARF = "a-zçğıöşüâîû"
_DESEN = re.compile(
    rf"(?P<tarih>(?:\d{{1,2}}[./]\d{{1,2}}[./]\d{{4}}|\d{{4}}-\d{{1,2}}-\d{{1,2}})(?:'?[{_HARF}]+)?)"  # 15.03.2024'ten
    rf"|(?P<sayi>\d+(?:[.,]\d+)*(?:'?[{_HARF}]+)?)"     # 1.000, 2,5, 2024'te, 2024te
    rf"|(?P<kelime>[{_HARF}]+(?:'[{_HARF}]+)?)"         # satışların, istanbul'daki
    r"|(?P<isaret>[-%<>=])"
)


@dataclass
class Token:
    yuzey: str                         # komuttaki yazılışı (küçük harf): "bölgelere", "on iki"
    kok: str                           # "bölge", "12", tarihse ISO biçimi "2024-03-15"
    ekler: tuple[Ek, ...] = ()
    tur: str = KELIME                  # KELIME | SAYI | ISLEV | ISARET | TARIH
    deger: float | None = None         # sayıysa değeri
    kaynak: str = ""                   # çözümleyicinin kaynağı: "sozluk" | "kesme" | "kural"
    kayitlar: frozenset[Kayit] = frozenset()
    alternatifler: tuple[Cozumleme, ...] = ()

    @property
    def ek_turleri(self) -> tuple[str, ...]:
        return tuple(e.tur for e in self.ekler)


@dataclass
class NormalMetin:
    ham: str
    tokenler: list[Token] = field(default_factory=list)

    @property
    def sayilar(self) -> list[float]:
        return [t.deger for t in self.tokenler if t.tur == SAYI]


def normalize(metin: str, sozluk: Sozluk | None = None) -> NormalMetin:
    """Komutu çözümlenmiş kelimelere ayırır. sozluk verilmezse yalnızca alan sözlüğü kullanılır."""
    sozluk = sozluk if sozluk is not None else alan_sozlugu()
    temiz = tr_kucuk_harf(metin)
    for k in KESMELER:
        temiz = temiz.replace(k, "'")

    hamlar = [(m.lastgroup, m.group()) for m in _DESEN.finditer(temiz)]
    tokenler = _sayi_kelimelerini_birlestir(hamlar, sozluk)
    return NormalMetin(ham=metin, tokenler=tokenler)


# ---------------------------------------------------------------------------
def _ascii_karsiliklari(kelimeler) -> dict[str, str]:
    """Türkçe karaktersiz yazılış -> kelime. Sıralı kurulur: "mi"/"mı" gibi aynı yazılışa düşen kelimelerde
    sonuç süreçten sürece değişmez (kümenin sırası PYTHONHASHSEED'e bağlı; 2026-12-07'de bulunan hata)."""
    return {ascii_katla(k): k for k in sorted(kelimeler)}


def _turkce_karsilik(kelime: str, tam, sozlukte: dict[str, str], sozluk: Sozluk) -> str | None:
    """Kelime bir işlev/sayı kelimesi mi? Türkçe yazılışla birebir ya da Türkçe karaktersiz yazılışla.

    Karaktersiz eşleşme ("cok" -> "çok", "bes" -> "beş") yalnızca kelime karaktersiz yazılmışsa ve
    verideki bir sütun adı ya da değer değilse kullanılır: "şu" -> "su" ile "Su Tüketimi" sütunu karışmasın.
    """
    if kelime in tam:                              # tam yazılış: bütün kümeye ("mı" de "mi" de işlev kelimesi)
        return kelime
    if ascii_katla(kelime) != kelime:
        return None
    if any(k.tur in (SUTUN, DEGER) for k in sozluk.kayitlar(kelime)):
        return None
    return sozlukte.get(kelime)


def _sayi_kelimelerini_birlestir(hamlar: list[tuple[str, str]], sozluk: Sozluk) -> list[Token]:
    islev_tam = islev_kelimeleri()
    islev = _ascii_karsiliklari(islev_tam)
    sayilar = sayi_kelimeleri()
    sayi_ascii = _ascii_karsiliklari(sayilar)
    tokenler: list[Token] = []
    grup: list[tuple[str, Cozumleme]] = []      # ardışık sayı kelimeleri

    def grubu_bitir() -> None:
        if not grup:
            return
        if len(grup) == 1 and grup[0][1].kok == "bir" and not grup[0][1].ekler:
            tokenler.append(Token(grup[0][0], "bir", tur=ISLEV))      # "bir grafik": sayı değil
        else:
            yuzey = " ".join(y for y, _ in grup)
            deger = _sayi_kelimeleri_degeri([c.kok for _, c in grup], sayilar)
            son = grup[-1][1]
            tokenler.append(Token(yuzey, _sayi_metni(deger), son.ekler, SAYI, deger, son.kaynak))
        grup.clear()

    for tur, yuzey in hamlar:
        islev_karsiligi = _turkce_karsilik(yuzey, islev_tam, islev, sozluk) if tur == "kelime" else None
        if islev_karsiligi and not (grup and islev_karsiligi == "bir"):
            grubu_bitir()
            tokenler.append(Token(yuzey, islev_karsiligi, tur=ISLEV, kayitlar=sozluk.kayitlar(yuzey)))
            continue
        if tur == "kelime":
            adaylar = cozumle(yuzey, sozluk)
            # "bir" buraya yalnızca önünde sayı kelimesi varken gelir ("on bir"); tek başına işlev kelimesidir
            sayi = _turkce_karsilik(adaylar[0].kok, sayilar, sayi_ascii, sozluk)
            onceki = tokenler[-1] if tokenler else None
            if (sayi and sayilar[sayi] >= 1000 and not grup and onceki is not None and onceki.tur == SAYI
                    and not onceki.ekler and onceki.kaynak == "kesme"):
                # rakam + çarpan kelimesi: "100 binden" -> 100000, "2,5 milyon" -> 2500000
                deger = onceki.deger * sayilar[sayi]
                tokenler[-1] = Token(f"{onceki.yuzey} {yuzey}", _sayi_metni(deger), adaylar[0].ekler, SAYI, deger,
                                     "kesme")
                continue
            if sayi:
                grup.append((yuzey, Cozumleme(sayi, adaylar[0].ekler, adaylar[0].kaynak)))
                if adaylar[0].ekler:        # ek almış sayı kelimesi grubu bitirir: "on ikiye"
                    grubu_bitir()
                continue
            grubu_bitir()
            c = adaylar[0]
            tokenler.append(Token(yuzey, c.kok, c.ekler, KELIME, None, c.kaynak,
                                  sozluk.kayitlar(c.kok), tuple(adaylar[1:])))
        elif tur == "sayi":
            grubu_bitir()
            c = cozumle(yuzey, sozluk)[0]
            try:
                tokenler.append(Token(yuzey, c.kok, c.ekler, SAYI, sayi_coz(c.kok), "kesme"))
            except ValueError:                  # "1.2.3" gibi sayı olmayan yazım: olduğu gibi bırak
                tokenler.append(Token(yuzey, yuzey, tur=ISARET))
        elif tur == "tarih":
            grubu_bitir()
            tokenler.append(_tarih_tokeni(yuzey))
        else:
            grubu_bitir()
            tokenler.append(Token(yuzey, yuzey, tur=ISARET))
    grubu_bitir()
    return tokenler


def _tarih_tokeni(yuzey: str) -> Token:
    """'15.03.2024'ten' -> kök '2024-03-15', ek çıkma. Gün.ay.yıl sırası (Türkçe); geçersiz tarih işaret olur."""
    m = re.match(r"(\d+)[./-](\d+)[./-](\d+)'?(.*)", yuzey)
    a, b, c, ek = m.groups()
    gun, ay, yil = (int(c), int(b), int(a)) if len(a) == 4 else (int(a), int(b), int(c))
    try:
        iso = date(yil, ay, gun).isoformat()
    except ValueError:
        return Token(yuzey, yuzey, tur=ISARET)
    ekler = cozumle(f"{yil}'{ek}")[0].ekler if ek else ()      # ek, yıl rakamına göre çözümlenir
    return Token(yuzey, iso, ekler, TARIH, None, "kesme")


def _sayi_kelimeleri_degeri(kokler: list[str], sayilar: dict[str, int]) -> float:
    """'iki bin yirmi dört' -> 2024, 'yüz elli' -> 150, 'on iki' -> 12."""
    toplam, mevcut = 0, 0
    for k in kokler:
        v = sayilar[k]
        if v >= 1000:
            toplam += (mevcut or 1) * v
            mevcut = 0
        elif v == 100:
            mevcut = (mevcut or 1) * 100
        else:
            mevcut += v
    return float(toplam + mevcut)


def sayi_coz(metin: str) -> float:
    """Türkçe sayı yazımı: '1.000' -> 1000, '1.234,5' -> 1234.5, '2,5' -> 2.5, '2.5' -> 2.5.

    Yalnızca nokta varsa: noktadan sonraki gruplar 3 haneliyse binlik ayırıcı (1.000), değilse ondalık (2.5).
    Virgül her zaman ondalıktır (Türkçe yazım).
    """
    if "," in metin:
        return float(metin.replace(".", "").replace(",", "."))
    parcalar = metin.split(".")
    if len(parcalar) > 1 and all(len(p) == 3 for p in parcalar[1:]):
        return float("".join(parcalar))
    return float(metin)


def _sayi_metni(deger: float) -> str:
    return str(int(deger)) if deger == int(deger) else str(deger)
