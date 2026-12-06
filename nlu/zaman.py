"""Zaman ifadeleri (Faz 1a): Token listesinde zaman ifadelerini bulur ve filtre/periyot karşılığına çevirir.

    2024'te / 2024 yılında        -> yil== 2024
    ocakta / ocak ayında          -> ay== 1          (çok anlamlı ay adları ipucu ister, aşağıda)
    ocak 2024                     -> yil== 2024, ay== 1
    15.03.2024 / 15 mart 2024     -> == 2024-03-15
    son 3 ay / son 2 hafta        -> son_n_ay 3 / son_n_gun 14       (verideki SON tarihe göre)
    geçen yıl / bu ay / dün       -> yil== 2025 / arasi [...]          (BUGÜNÜN tarihine göre)
    2023-2024 arası               -> arasi [2023-01-01, 2024-12-31]
    2024'ten beri / sonra / önce  -> >= 2024-01-01 / >= 2025-01-01 / < 2024-01-01
    2024'e kadar                  -> <= 2024-12-31
    ocak-mart arası / ocaktan marta kadar -> ay_in [1, 2, 3]        (tüm yıllar; yıl varsa ayrıca yil==)
    ilk yarı / ikinci çeyrek / Q3 -> ay_in [1..6] / [4, 5, 6] / [7, 8, 9]
    aylık / aylara göre / her ay  -> periyot ay

Hata analizi (2026-12-06): "2024'ün ilk yarısı", "ocak-mart arası", "2023 ikinci çeyrek" yalnız yıl olarak
okunuyordu. Yıl içi dönem artık ay_in filtresidir; yıl ifadesi ayrı bir yil== filtresi olarak kalır ve ikisi
birlikte (VE) uygulanır. "2024 ocak-mart arası" eskiden "Ocak 2024" + "mart" (ay==1 VE ay==3 → boş sonuç)
okunuyordu: ay aralığı başlıyorsa yıl, ayı yutmaz.

Bu modül hangi SÜTUNA uygulanacağına karar vermez (planlayıcının işi, Faz 1f).
Yalnız başına duran yıl sayısı ("2024'te", "2024'ten fazla") kesin değildir: kesin=False ile aday olarak
döner; zaman mı karşılaştırma mı olduğuna hâl eki -> rol modülü karar verir (Faz 1c, Katkı 1).
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta

from nlu.normalizer import ISARET, KELIME, SAYI, TARIH, Token
from nlu.stemmer import BULUNMA, CIKMA, IYELIK, LIK, YONELME, Ek
from ortak.metin import ascii_katla

# Tür adları
YIL, AY, YIL_AY, TAM_TARIH, GORELI, TAKVIM, ARALIK, SINIR, PERIYOT, AY_ARALIGI, DONEM = (
    "yil", "ay", "yil_ay", "tarih", "goreli", "takvim", "aralik", "sinir", "periyot", "ay_araligi", "donem")
SIRA_SOZCUKLERI = {"ilk": 1, "birinci": 1, "ikinci": 2, "ucuncu": 3, "dorduncu": 4}
DONEM_BOYU = {"yari": 6, "ceyrek": 3}       # yarıyıl 6 ay, çeyrek 3 ay

BIRIMLER = {"gun": "gun", "hafta": "hafta", "ay": "ay", "ceyrek": "ceyrek", "yil": "yil", "sene": "yil"}
_PERIYOT_ADI = {"gun": "günlük", "hafta": "haftalık", "ay": "aylık", "ceyrek": "çeyreklik", "yil": "yıllık"}
_BIRIM_ADI = {"gun": "gün", "hafta": "hafta", "ay": "ay", "ceyrek": "çeyrek", "yil": "yıl"}
AY_ADLARI = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran",
             "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"]
_AYLAR = {ascii_katla(a): i + 1 for i, a in enumerate(AY_ADLARI)}
COK_ANLAMLI_AYLAR = {"ocak", "mayis", "ekim", "aralik"}     # ocak (soba), aralık (fiyat aralığı) ...
YIL_SINIRI = (1900, 2100)


@dataclass
class ZamanIfadesi:
    bas: int                                   # token aralığı [bas, bit)
    bit: int
    tur: str
    kosullar: list[tuple[str, object]] = field(default_factory=list)   # (op, değer); sütunsuz filtreler
    periyot: str | None = None
    kesin: bool = True                         # False: aday; rolüne başka modül karar verir
    aciklama: str = ""
    ekler: tuple[Ek, ...] = ()                 # ifadenin son kelimesinin ekleri (Katkı 1'in girdisi)


@dataclass
class _Nokta:
    """Zamanda bir nokta ya da dönem: '2024' (yıl), 'ocak 2024' (ay), '15.03.2024' (gün)."""
    bas_tarih: date
    bit_tarih: date
    bit: int                                   # sonraki token
    tur: str
    yil: int
    ay: int | None = None
    kelimeli: bool = False                     # "yıl"/"tarih"/"ay" kelimesi var mı (kesinlik)
    aciklama: str = ""


def zaman_ifadeleri(tokenler: list[Token], bugun: date | None = None) -> list[ZamanIfadesi]:
    """Soldan sağa tarar; her konumda kurallar sırayla denenir, ilk eşleşen ifadeyi alır."""
    bugun = bugun or date.today()
    kurallar = (_son_n, _takvim, _mevsim, _yil_ici_donem, _ay_araligi, _aralik, _sinir, _nokta_ifadesi, _ay_ifadesi, _periyot)
    sonuc: list[ZamanIfadesi] = []
    i = 0
    while i < len(tokenler):
        for kural in kurallar:
            z = kural(tokenler, i, bugun)
            if z:
                sonuc.append(z)
                i = z.bit
                break
        else:
            i += 1
    return sonuc


# ---------------------------------------------------------------------------
# Token yardımcıları
# ---------------------------------------------------------------------------
def _al(t: list[Token], i: int) -> Token | None:
    return t[i] if 0 <= i < len(t) else None


def _kok(tok: Token | None) -> str:
    return ascii_katla(tok.kok) if tok and tok.tur != SAYI else ""


def _birim(tok: Token | None) -> str | None:
    return BIRIMLER.get(_kok(tok)) if tok and tok.tur == KELIME else None


def _ay_no(tok: Token | None) -> int | None:
    return _AYLAR.get(_kok(tok)) if tok and tok.tur == KELIME else None


def _yil(tok: Token | None) -> int | None:
    if not tok or tok.tur != SAYI or tok.deger is None or tok.deger != int(tok.deger):
        return None
    if "." in tok.yuzey or "," in tok.yuzey:
        return None
    return int(tok.deger) if YIL_SINIRI[0] <= tok.deger <= YIL_SINIRI[1] else None


def _adet(tok: Token | None) -> int | None:
    if tok and tok.tur == SAYI and tok.deger and tok.deger == int(tok.deger) and tok.deger > 0:
        return int(tok.deger)
    if tok and _kok(tok) == "bir":           # "son bir ay": tek başına "bir" işlev kelimesidir
        return 1
    return None


def _ay_son_gunu(yil: int, ay: int) -> date:
    return date(yil, ay, calendar.monthrange(yil, ay)[1])


def _tarih_yazisi(d: date) -> str:
    return f"{d:%d.%m.%Y}"


# ---------------------------------------------------------------------------
# Noktalar: yıl, ay + yıl, tam tarih
# ---------------------------------------------------------------------------
def _nokta(t: list[Token], i: int, bugun: date) -> _Nokta | None:
    tok = t[i]

    # 15.03.2024 (tarih)
    if tok.tur == TARIH:
        d = date.fromisoformat(tok.kok)
        return _kelime_yut(t, _Nokta(d, d, i + 1, TAM_TARIH, d.year, d.month, aciklama=_tarih_yazisi(d)), "tarih")

    # 15 mart 2024 / 15 mart (yılsız: bu yıl, kesin değil)
    gun = _adet(tok) if tok.tur == SAYI and not tok.ekler else None
    ay = _ay_no(_al(t, i + 1))
    if gun and gun <= 31 and ay and IYELIK not in t[i + 1].ek_turleri:
        yil = _yil(_al(t, i + 2)) if not t[i + 1].ekler else None
        try:
            d = date(yil or bugun.year, ay, gun)
        except ValueError:
            return None
        n = _Nokta(d, d, i + 3 if yil else i + 2, TAM_TARIH, d.year, ay, kelimeli=bool(yil),
                   aciklama=_tarih_yazisi(d) + ("" if yil else " (yıl belirtilmedi: bu yıl varsayıldı)"))
        return _kelime_yut(t, n, "tarih")

    # ocak 2024 / 2024 ocak  ("2024 ocak-mart arası": ay aralığı başlıyorsa yıl ayı yutmaz)
    yil = _yil(tok)
    if ay is not None and yil and _ay_gecerli(t, i + 1, yil_yaninda=True) and _ay_araligi_sonu(t, i + 1) is None:
        return _kelime_yut(t, _ay_noktasi(yil, ay, i + 2), "ay")
    ay = _ay_no(tok)
    yil2 = _yil(_al(t, i + 1))
    if ay and yil2 and _ay_gecerli(t, i, yil_yaninda=True) and not tok.ekler:
        return _kelime_yut(t, _ay_noktasi(yil2, ay, i + 2), "ay")

    # 2024
    if yil:
        n = _Nokta(date(yil, 1, 1), date(yil, 12, 31), i + 1, YIL, yil, aciklama=str(yil))
        return _kelime_yut(t, n, "yil", "sene")
    return None


def _ay_noktasi(yil: int, ay: int, bit: int) -> _Nokta:
    return _Nokta(date(yil, ay, 1), _ay_son_gunu(yil, ay), bit, YIL_AY, yil, ay, kelimeli=True,
                  aciklama=f"{AY_ADLARI[ay - 1].capitalize()} {yil}")


def _kelime_yut(t: list[Token], n: _Nokta, *kokler: str) -> _Nokta:
    """'2024 yılında', '15.03.2024 tarihinde', 'ocak 2024 ayında': ardındaki açıklayıcı kelimeyi de alır."""
    if _kok(_al(t, n.bit)) in kokler:
        n.bit += 1
        n.kelimeli = True
    return n


def _ay_gecerli(t: list[Token], i: int, yil_yaninda: bool = False) -> bool:
    """Çok anlamlı ay adları (ocak, mayıs, ekim, aralık) ancak bir ipucuyla ay sayılır (Karar 3)."""
    tok = t[i]
    if _kok(tok) not in COK_ANLAMLI_AYLAR:
        return True                                       # "2024 martında": iyelikli ay adı da aydır
    if IYELIK in tok.ek_turleri:                          # "fiyat aralığında", "ekimi": ay değil
        return False
    return (yil_yaninda
            or _kok(_al(t, i + 1)) == "ay"                # aralık ayında
            or BULUNMA in tok.ek_turleri                  # aralıkta
            or _yaninda_ay_var(t, i))                     # ocak ve şubat, kasım-aralık


def _yaninda_ay_var(t: list[Token], i: int) -> bool:
    """Bağlaçla ya da tireyle bağlı komşu bir ay adı var mı: 'ocak ve mart', 'mart, ocak'."""
    for yon in (1, -1):
        komsu = _al(t, i + yon)
        if _ay_no(komsu):
            return True
        if komsu and (komsu.yuzey == "-" or _kok(komsu) in ("ve", "ile", "veya")) and _ay_no(_al(t, i + 2 * yon)):
            return True
    return False


# ---------------------------------------------------------------------------
# Kurallar (her biri: konum i'de eşleşirse ZamanIfadesi, değilse None)
# ---------------------------------------------------------------------------
def _son_n(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """son 3 ay, son iki yıl, son bir hafta, son çeyrek -> verideki son tarihe göre."""
    if _kok(t[i]) != "son":
        return None
    j, n = i + 1, 1
    if (a := _adet(_al(t, j))) is not None:
        j, n = j + 1, a
    birim = _birim(_al(t, j))
    if not birim:
        return None                                       # "son 5 şehir": sıralama, zaman değil
    op, deger = {"gun": ("son_n_gun", n), "hafta": ("son_n_gun", 7 * n), "ay": ("son_n_ay", n),
                 "ceyrek": ("son_n_ay", 3 * n), "yil": ("son_n_ay", 12 * n)}[birim]
    return ZamanIfadesi(i, j + 1, GORELI, [(op, deger)],
                        aciklama=f"son {n} {_BIRIM_ADI[birim]} (verideki son tarihe göre)", ekler=t[j].ekler)


def _takvim(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """geçen yıl, bu ay, önceki hafta, bugün, dün -> bugünün tarihine göre (Karar 1)."""
    kok = _kok(t[i])
    if kok in ("bugun", "dun"):
        d = bugun - timedelta(days=int(kok == "dun"))
        return ZamanIfadesi(i, i + 1, TAKVIM, [("arasi", [d.isoformat(), d.isoformat()])],
                            aciklama=f"{t[i].kok} = {_tarih_yazisi(d)}", ekler=t[i].ekler)
    kayma = {"gecen": -1, "onceki": -1, "bu": 0, "simdiki": 0}.get(kok)
    birim = _birim(_al(t, i + 1))
    if kayma is None or not birim:
        return None
    bas, bit = _donem(birim, bugun, kayma)
    ifade = f"{t[i].yuzey} {t[i + 1].kok}"
    if birim == "yil":
        kosul, deger_yazisi = ("yil==", bas.year), str(bas.year)
    else:
        kosul = ("arasi", [bas.isoformat(), bit.isoformat()])
        deger_yazisi = (f"{AY_ADLARI[bas.month - 1].capitalize()} {bas.year}" if birim == "ay"
                        else f"{_tarih_yazisi(bas)} - {_tarih_yazisi(bit)}")
    return ZamanIfadesi(i, i + 2, TAKVIM, [kosul],
                        aciklama=f"{ifade} = {deger_yazisi} (bugünün tarihine göre)", ekler=t[i + 1].ekler)


def _donem(birim: str, bugun: date, kayma: int) -> tuple[date, date]:
    if birim == "gun":
        d = bugun + timedelta(days=kayma)
        return d, d
    if birim == "hafta":                                  # pazartesi - pazar
        bas = bugun - timedelta(days=bugun.weekday()) + timedelta(weeks=kayma)
        return bas, bas + timedelta(days=6)
    if birim == "ay":
        sira = bugun.year * 12 + bugun.month - 1 + kayma
        yil, ay = divmod(sira, 12)
        return date(yil, ay + 1, 1), _ay_son_gunu(yil, ay + 1)
    if birim == "ceyrek":
        sira = bugun.year * 4 + (bugun.month - 1) // 3 + kayma
        yil, c = divmod(sira, 4)
        return date(yil, 3 * c + 1, 1), _ay_son_gunu(yil, 3 * c + 3)
    return date(bugun.year + kayma, 1, 1), date(bugun.year + kayma, 12, 31)


def _arasi_kelimesi(tok: Token | None) -> bool:
    return _kok(tok).startswith("arasi")                  # arası, arasında, arasındaki


def _ay_araligi_sonu(t: list[Token], i: int) -> int | None:
    """i'de bir ay aralığı başlıyorsa bitiş konumu: 'ocak-mart (arası)', 'ocak ile mart arasında',
    'ocaktan marta (kadar)'. 'ocak ve mart' aralık değildir (iki ayrı ay)."""
    if not _ay_no(_al(t, i)) or _yil(_al(t, i + 2)):
        return None
    ayrac = _al(t, i + 1)
    if CIKMA in t[i].ek_turleri and _ay_no(ayrac) and YONELME in ayrac.ek_turleri:     # ocaktan marta kadar
        return i + 3 if _kok(_al(t, i + 2)) == "kadar" else i + 2
    if not ayrac or not (ayrac.yuzey == "-" or _kok(ayrac) in ("ile", "ve")) or not _ay_no(_al(t, i + 2)):
        return None
    bit = i + 4 if _arasi_kelimesi(_al(t, i + 3)) else i + 3
    if ayrac.yuzey != "-" and bit == i + 3:
        return None                                       # "ocak ve mart": iki ayrı ay, aralık değil
    return bit


def _ay_araligi(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """ocak-mart arası -> ay_in [1, 2, 3] (tüm yıllar; yıl söylenmişse ayrıca yil== filtresi gelir).
    Yıl sonunu aşan aralık: 'kasım-şubat' -> [11, 12, 1, 2]."""
    bit = _ay_araligi_sonu(t, i)
    if bit is None:
        return None
    a1 = _ay_no(t[i])
    a2 = _ay_no(t[i + 1]) if CIKMA in t[i].ek_turleri else _ay_no(t[i + 2])
    aylar = list(range(a1, a2 + 1)) if a1 <= a2 else list(range(a1, 13)) + list(range(1, a2 + 1))
    adi = f"{AY_ADLARI[a1 - 1].capitalize()}–{AY_ADLARI[a2 - 1].capitalize()}"
    return ZamanIfadesi(i, bit, AY_ARALIGI, [("ay_in", aylar)], aciklama=f"{adi} ayları (tüm yıllar)",
                        ekler=t[bit - 1].ekler)


MEVSIMLER = {"kis": [12, 1, 2], "ilkbahar": [3, 4, 5], "bahar": [3, 4, 5], "yaz": [6, 7, 8],
             "sonbahar": [9, 10, 11], "guz": [9, 10, 11]}


def _mevsim(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """"kış aylarında", "yaz mevsiminde", "kışın" -> ay_in (tüm yıllar). Yalnız ardından ay/mevsim kelimesi
    geliyorsa ya da kelime bulunma/zaman ekiyle ("kışın", "yazın") kullanılmışsa: "yaz" fiili, "Güz" dönemi değil."""
    tok = t[i]
    if tok.tur != KELIME:
        return None
    yazi = ascii_katla(tok.yuzey.split("'")[0])
    sonraki = _al(t, i + 1)
    for ad, aylar in MEVSIMLER.items():
        if ad == "guz":
            continue                                       # "Güz dönemi" okulda bir değer; ay listesi değil
        if yazi in (ad, ad + "in", ad + "ın") and sonraki is not None and _kok(sonraki) in ("ay", "mevsim"):
            return ZamanIfadesi(i, i + 2, DONEM, [("ay_in", list(aylar))], aciklama=f"{ad} ayları (tüm yıllar)",
                                ekler=sonraki.ekler)
        if yazi in (ad + "in", ad + "ın") and ad in ("kis", "yaz"):
            return ZamanIfadesi(i, i + 1, DONEM, [("ay_in", list(aylar))], aciklama=f"{ad} ayları (tüm yıllar)")
    return None


def _yil_ici_donem(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """ilk yarı, ikinci yarısında, 3. çeyrek, birinci çeyrekte, Q2, ilk 6 ay -> ay_in (tüm yıllar).
    'son çeyrek' göreli kalır (verideki son 3 ay, _son_n)."""
    tok, sonraki = t[i], _al(t, i + 1)
    sira, j = None, i + 1
    if tok.tur == KELIME and _kok(tok) in SIRA_SOZCUKLERI:
        sira = SIRA_SOZCUKLERI[_kok(tok)]
    elif tok.tur == SAYI and not tok.ekler and tok.deger in (1, 2, 3, 4):
        sira = int(tok.deger)                             # "2. çeyrek" (nokta normalizasyonda düşer)
    elif _kok(tok) == "q" and sonraki is not None and sonraki.tur == SAYI and sonraki.deger in (1, 2, 3, 4):
        sira, j = int(sonraki.deger), i + 2               # Q2
        return _donem_ifadesi(i, j, "ceyrek", sira, sonraki.ekler)
    if sira is None or sonraki is None:
        return None
    # "ilk 6 ay" / "ilk altı ay": 1. yarıyıl
    if _kok(tok) == "ilk" and sonraki.tur == SAYI and sonraki.deger == 6 and _birim(_al(t, i + 2)) == "ay":
        return _donem_ifadesi(i, i + 3, "yari", 1, t[i + 2].ekler)
    birim = _kok(sonraki)
    if birim not in DONEM_BOYU and ascii_katla(sonraki.yuzey).startswith("yari"):
        birim = "yari"                                    # "yarıda": çözümleyici yar + ı + da diye ayırıyor
    if birim not in DONEM_BOYU or sira > 12 // DONEM_BOYU[birim]:
        return None
    return _donem_ifadesi(i, j + 1, birim, sira, sonraki.ekler)


def _donem_ifadesi(bas: int, bit: int, birim: str, sira: int, ekler: tuple[Ek, ...]) -> ZamanIfadesi:
    boy = DONEM_BOYU[birim]
    aylar = list(range((sira - 1) * boy + 1, sira * boy + 1))
    adi = f"{sira}. {'yarıyıl' if birim == 'yari' else 'çeyrek'}"
    aralik = f"{AY_ADLARI[aylar[0] - 1].capitalize()}–{AY_ADLARI[aylar[-1] - 1].capitalize()}"
    return ZamanIfadesi(bas, bit, DONEM, [("ay_in", aylar)], aciklama=f"{adi} ({aralik}, tüm yıllar)", ekler=ekler)


def _aralik(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """2023-2024 arası, 2023 ile 2024 arasında, 2023'ten 2024'e kadar, 01.01.2024 - 31.03.2024."""
    a = _nokta(t, i, bugun)
    if not a:
        return None
    ayrac = _al(t, a.bit)
    if ayrac and (ayrac.yuzey == "-" or _kok(ayrac) in ("ile", "ve")):
        b = _nokta(t, a.bit + 1, bugun) if a.bit + 1 < len(t) else None
        if not b:
            return None
        bit = b.bit + 1 if _arasi_kelimesi(_al(t, b.bit)) else b.bit
        if ayrac.yuzey != "-" and bit == b.bit:
            return None                                   # "2023 ve 2024": aralık değil
    elif CIKMA in t[a.bit - 1].ek_turleri and a.bit < len(t):
        b = _nokta(t, a.bit, bugun)
        if not b or YONELME not in t[b.bit - 1].ek_turleri:
            return None
        bit = b.bit + 1 if _kok(_al(t, b.bit)) == "kadar" else b.bit
    else:
        return None
    alt, ust = sorted([a.bas_tarih, b.bit_tarih])
    kesin = a.kelimeli or b.kelimeli or a.tur != YIL or b.tur != YIL
    return ZamanIfadesi(i, bit, ARALIK, [("arasi", [alt.isoformat(), ust.isoformat()])], kesin=kesin,
                        aciklama=f"{a.aciklama} - {b.aciklama}" + ("" if kesin else " (sayı aralığı da olabilir)"),
                        ekler=t[bit - 1].ekler)


def _sinir(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """2024'ten beri/itibaren/sonra/önce, 2024 sonrası/öncesi, 2024'e kadar."""
    a = _nokta(t, i, bugun)
    if not a or a.bit >= len(t):
        return None
    tasiyici, sonraki = t[a.bit - 1].ek_turleri, t[a.bit]
    kok = _kok(sonraki)
    ekli = bool(tasiyici)
    if kok in ("beri", "itibaren") and CIKMA in tasiyici:
        kosul, yazi = (">=", a.bas_tarih), f"{a.aciklama} ve sonrası"
    elif kok == "sonra" and (CIKMA in tasiyici or not ekli):
        kosul, yazi = (">=", a.bit_tarih + timedelta(days=1)), f"{a.aciklama} sonrası"
    elif kok == "once" and (CIKMA in tasiyici or not ekli):
        kosul, yazi = ("<", a.bas_tarih), f"{a.aciklama} öncesi"
    elif kok == "kadar" and YONELME in tasiyici:
        kosul, yazi = ("<=", a.bit_tarih), f"{a.aciklama} dahil, öncesi"
    else:
        return None
    op, d = kosul
    kesin = kok != "kadar" or a.kelimeli or a.tur != YIL
    return ZamanIfadesi(i, a.bit + 1, SINIR, [(op, d.isoformat())], kesin=kesin, aciklama=yazi,
                        ekler=sonraki.ekler)


def _nokta_ifadesi(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """Tek nokta: 2024 (yıl adayı) / 2024 yılında (kesin) / ocak 2024 / 15.03.2024."""
    a = _nokta(t, i, bugun)
    if not a:
        return None
    ekler = t[a.bit - 1].ekler
    if a.tur == TAM_TARIH:
        return ZamanIfadesi(i, a.bit, TAM_TARIH, [("==", a.bas_tarih.isoformat())],
                            kesin=a.kelimeli or "belirtilmedi" not in a.aciklama, aciklama=a.aciklama, ekler=ekler)
    if a.tur == YIL_AY:
        return ZamanIfadesi(i, a.bit, YIL_AY, [("yil==", a.yil), ("ay==", a.ay)], aciklama=a.aciklama, ekler=ekler)
    return ZamanIfadesi(i, a.bit, YIL, [("yil==", a.yil)], kesin=a.kelimeli,
                        aciklama=a.aciklama + ("" if a.kelimeli else " (yıl adayı: rolüne hâl eki karar verir)"),
                        ekler=ekler)


def _ay_ifadesi(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """ocakta, ocak ayında, şubat (her yıl için ay filtresi)."""
    ay = _ay_no(t[i])
    if not ay or not _ay_gecerli(t, i):
        return None
    bit = i + 2 if _kok(_al(t, i + 1)) == "ay" else i + 1
    return ZamanIfadesi(i, bit, AY, [("ay==", ay)], aciklama=f"{AY_ADLARI[ay - 1].capitalize()} ayı (tüm yıllar)",
                        ekler=t[bit - 1].ekler)


def _periyot(t: list[Token], i: int, bugun: date) -> ZamanIfadesi | None:
    """aylık, yıllara göre, her hafta, ay bazında, 3 aylık (= çeyreklik); "hangi ay(da)", "hangi yıl" de dönemleri
    karşılaştırır (hata analizi KS 4: "hangi ay en çok satış yapıldı" en büyük tek satırı veriyordu)."""
    tok = t[i]
    if _kok(tok) in ("her", "hangi") and (b := _birim(_al(t, i + 1))):
        return _periyot_ifadesi(i, i + 2, BIRIMLER[_kok(t[i + 1])], t[i + 1].ekler)
    if tok.tur == SAYI and (b := _birim(_al(t, i + 1))) and LIK in t[i + 1].ek_turleri:
        donusum = {(1, b): b, (3, "ay"): "ceyrek", (12, "ay"): "yil", (7, "gun"): "hafta"}
        p = donusum.get((int(tok.deger or 0), b))
        return _periyot_ifadesi(i, i + 2, p, t[i + 1].ekler) if p else None
    b = _birim(tok)
    if not b:
        return None
    if LIK in tok.ek_turleri:
        return _periyot_ifadesi(i, i + 1, b, tok.ekler)
    if _kok(_al(t, i + 1)) in ("gore", "baz"):
        return _periyot_ifadesi(i, i + 2, b, t[i + 1].ekler or tok.ekler)
    return None


def _periyot_ifadesi(bas: int, bit: int, periyot: str, ekler: tuple[Ek, ...]) -> ZamanIfadesi:
    return ZamanIfadesi(bas, bit, PERIYOT, periyot=periyot, aciklama=f"{_PERIYOT_ADI[periyot]} gruplama",
                        ekler=ekler)
