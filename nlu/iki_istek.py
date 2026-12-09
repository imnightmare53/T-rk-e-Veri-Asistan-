"""Tek mesajda iki ayrı istek koruması (karar 2026-12-09): bölme yok, yalnız güvenlik.

"ve" ile bağlanmış iki ayrı istekte ikinci isteğin parçaları (sıralama, ilk N, gruplama, filtre) ilk plana
karışıyor ya da sessizce yutuluyordu. Sınır bulunursa ilk plan yalnız "ve"den önceki kısımdan kurulur, ikinci istek
uyarıyla bildirilir: "Bu ayrı bir istek, uygulamadım: '…'. Ayrıca sorabilirsin."

İki istek işaretleri:
    1. "ve"den hemen önce emir kipinde bir fiil (göster, listele, bul, hesapla …) ve sonraki kısım kendi hedefini
       getiriyor: yeni sütun / değer eşleşmesi, "en …", sayı + ad ("5 şehri") ya da "… göre". Türkçede fiil cümleyi
       kapatır: güvenilir sınır.
    2. "ve"nin iki yanında ayrı "… göre" gruplaması ve iki yanda da ölçü (sayısal sütun, işlem ya da sayım sözü).
Tek istek sayılanlar: ikinci kısım yalnız birinciyi değiştiriyor ("… hesapla ve grafikte göster", "… göster ve
büyükten küçüğe sırala", "… hesapla ve en düşük olanı görüntüle": yeni eşleşme yok, geri gönderme var); tek
gruplamada iki ölçü ("illere göre ortalama fiyatı ve toplam satışı göster"); değer
listesi ("Ankara ve İzmir'deki", "ocak ve şubat aylarında"); bir değerin ya da sütun adının içindeki "ve".

Tam bölücü (ROADMAP) bu sınır tespitini kullanacak.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Iterable

from nlu.normalizer import KELIME, SAYI, Token
from ortak.metin import ascii_katla

if TYPE_CHECKING:
    from nlu.column_matcher import Eslesme

EMIR_FIILLERI = {"goster", "listele", "bul", "hesapla", "getir", "ver", "sirala", "karsilastir", "cikar", "yaz",
                 "ciz", "say", "incele", "belirle", "bak", "ozetle", "raporla", "hesaplat"}
_KIBAR = re.compile(r"(y?[iu]n(iz)?)$")                     # gösterin, listeleyin, bulun, hesaplayınız
GERI_GONDERME = re.compile(r"^(olan(i|lari|larini)?|hangisi|hangileri|tanesi(ni)?|birini)$")
UYARI = "Bu ayrı bir istek, uygulamadım: '{}'. Ayrıca sorabilirsin."


def _y(t: Token) -> str:
    return ascii_katla(t.yuzey).lower()


def emir_mi(t: Token | None) -> bool:
    if t is None or t.tur != KELIME:
        return False
    y = _y(t)
    return y in EMIR_FIILLERI or _KIBAR.sub("", y) in EMIR_FIILLERI


def _gore(t: Token) -> bool:
    return ascii_katla(t.kok) == "gore" or _y(t) == "gore"


def _olcu_var(tokenler: list[Token], eslesmeler: Iterable[Eslesme], bas: int, bit: int,
              olculer: set[str]) -> bool:
    from nlu.intent import ISLEM_KELIMELERI, SAYIM_KELIMELERI
    if any(bas <= e.bas < bit and e.secilen.deger is None and e.sutun in olculer for e in eslesmeler):
        return True
    return any(ascii_katla(t.kok) in ISLEM_KELIMELERI or ascii_katla(t.kok) in SAYIM_KELIMELERI
               or _y(t) in ISLEM_KELIMELERI for t in tokenler[bas:bit])


def _kendi_hedefi(tokenler: list[Token], eslesmeler: Iterable[Eslesme], i: int) -> bool:
    """"ve"den sonraki kısım yeni bir hedef getiriyor mu (yalnız biçim / sıra değiştirmiyor mu)?"""
    if any(e.bas > i for e in eslesmeler):
        return True
    sonra = tokenler[i + 1:]
    if any(GERI_GONDERME.match(_y(t)) for t in sonra):     # "… hesapla ve en düşük olanı görüntüle": ilk isteğin
        return False                                        # sonucuna geri gönderir, yalnız sıralama ekler
    for j, t in enumerate(sonra):
        if _y(t) == "en" or _gore(t):
            return True
        if t.tur == SAYI and j + 1 < len(sonra) and sonra[j + 1].tur == KELIME:
            return True
    return False


def sinir(tokenler: list[Token], eslesmeler: list[Eslesme], olculer: set[str]) -> int | None:
    """İki isteği ayıran "ve" tokeninin sırası; yoksa None."""
    kapali = {k for e in eslesmeler for k in range(e.bas, e.bit)}
    for i, t in enumerate(tokenler):
        if _y(t) != "ve" or i in kapali or i == 0 or i == len(tokenler) - 1:
            continue
        if emir_mi(tokenler[i - 1]) and _kendi_hedefi(tokenler, eslesmeler, i):
            return i                                                            # işaret 1
        if (any(_gore(x) for x in tokenler[:i]) and any(_gore(x) for x in tokenler[i + 1:])
                and _olcu_var(tokenler, eslesmeler, 0, i, olculer)
                and _olcu_var(tokenler, eslesmeler, i + 1, len(tokenler), olculer)):
            return i                                                            # işaret 2
    return None


def metni_bol(komut: str, tokenler: list[Token], i: int) -> tuple[str, str] | None:
    """Sınır tokeni komutun kaçıncı "ve"siyse ham metni oradan böler: (ilk istek, ikinci istek)."""
    kacinci = sum(_y(t) == "ve" for t in tokenler[:i])
    eslesmeler = list(re.finditer(r"(?<!\w)ve(?!\w)", komut, flags=re.IGNORECASE))
    if kacinci >= len(eslesmeler):
        return None
    m = eslesmeler[kacinci]
    ilk, ikinci = komut[:m.start()].strip(" ,"), komut[m.end():].strip(" .,")
    return (ilk, ikinci) if ilk and ikinci else None
