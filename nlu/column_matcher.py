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
    4. Anlam katmanı (isteğe bağlı, nlu/anlam.py): kuralların çözemediği kelime dizileri (sözlükte karşılığı
       olmayan ya da yalnız zayıf kanıtı olan) anlam modeline sorulur: "tüketilen gaz" -> gaz_tuketimi.
       Güçlü kural eşleşmelerine dokunulmaz; anlam kanıtı (0,7 × benzerlik) sözlük kanıtlarının altındadır.
    5. Belirsizlik: en iyi iki adayın farkı BELIRSIZLIK_FARKI'ndan küçükse ifade belirsizdir (İG-12).
    6. Değer + sütun adı birleştirme: "Marmara bölgesindeki" -> tek filtre adayı Bölge == "Marmara".

Tamlamada baş kelime / niteleyici ayrımı: Türkçe isim tamlamasında anlamı son kelime taşır.
"Satış Tutarı" bir tutardır, "Ürün Kategorisi" bir kategoridir. Bu yüzden komuttaki "tutar"
güçlü kanıttır (BAS), "satış" ise iki sütunda da geçen zayıf kanıttır (NITELEYICI).

Bu modül ifadenin HANGİ sütun olduğunu bulur; NE rolde olduğuna (ölçü, boyut, filtre) 1c karar verir.
Ekler yorumlanmaz, yalnızca Eslesme.ekler ile aktarılır.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from itertools import product
from typing import TYPE_CHECKING

from nlu.normalizer import ISLEV, KELIME, Token
from nlu.sozluk import (ALAN, DEGER, ESANLAM, ISLEV, SUTUN, Kayit, Sozluk, alan_sozlugu, esanlam_gruplari,
                        sutun_adi_kelimeleri)
from nlu.stemmer import KESMELER, Ek
from ortak.metin import ascii_katla

if TYPE_CHECKING:
    from nlu.anlam import AnlamModeli

# Kanıt türleri
TAM_AD = "tam_ad"            # ifade sütun adının tamamı: "satış tutarı", "bölge"
DEGER_ESLESMESI = "deger"    # ifade kategorik bir değer: "marmara", "iç anadolu"
ESANLAMLI = "esanlam"        # eş anlamlılar sözlüğü: "ciro" -> Satış Tutarı
BAS = "bas"                  # tamlamanın baş (son) kelimesi: "tutar" -> Satış Tutarı
NITELEYICI = "niteleyici"    # tamlamanın niteleyici kelimesi: "satış" -> Satış Tutarı / Satış Adedi
BULANIK = "bulanik"          # yazım hatası: "katagori" -> kategori
DEGER_SUTUN = "deger_sutun"  # değerin hemen ardından sütun adı: "Marmara bölgesi"
ANLAM = "anlam"              # anlam modeli benzerliği: "tüketilen gaz" ~ "gaz tüketim" (nlu/anlam.py)

KANIT_PUANLARI = {TAM_AD: 1.0, DEGER_ESLESMESI: 1.0, ESANLAMLI: 0.9, BAS: 0.8, NITELEYICI: 0.5,
                  DEGER_SUTUN: 0.9}
BULANIK_KATSAYI = 0.6        # bulanık puan = katsayı x benzerlik
BULANIK_ESIK = 0.5           # 3-gram benzerliği bundan küçükse aday sayılmaz
BULANIK_EN_KISA = 4          # bundan kısa kelimelere bulanık eşleştirme yapılmaz ("ay" ~ "aydın")
BELIRSIZLIK_FARKI = 0.15
ZAYIF_PUAN = 0.5             # en iyi kanıtı bundan büyük olmayan eşleşme zayıftır: anlam katmanına da sorulur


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
    ek_degerler: tuple[str, ...] = ()   # değer parçası birden çok değere uyduysa (Grup 2): "Gazhane" -> 4 değer

    @property
    def sutun(self) -> str:
        return self.secilen.sutun

    @property
    def degerler(self) -> list[str]:
        return [self.secilen.deger, *self.ek_degerler] if self.secilen.deger is not None else []

    @property
    def deger(self) -> str | None:
        return self.secilen.deger

    @property
    def puan(self) -> float:
        return self.secilen.puan


def komsu_ile_coz(eslesmeler: list[Eslesme]) -> list[Eslesme]:
    """Belirsiz baş kelimeyi hemen önündeki niteleyici seçer: "kullanıcı sayısı" -> sayısı abone/kullanıcı
    sayısına eşit benziyor; "kullanıcı" niteleyicisi gaz_kullanici_sayisi'ni gösteriyor (D3)."""
    sonuc = []
    for e in eslesmeler:
        onceki = next((x for x in sonuc if x.bit == e.bas and x.deger is None), None)
        if onceki is not None and e.deger is None and e.alternatifler:
            uyan = next((a for a in e.alternatifler if a.sutun == onceki.sutun and a.puan >= e.secilen.puan), None)
            if uyan is not None:
                e = replace(e, secilen=uyan, alternatifler=[a for a in [e.secilen, *e.alternatifler] if a is not uyan],
                            belirsiz=False)
        sonuc.append(e)
    return sonuc


def eslestir(tokenler: list[Token], sozluk: Sozluk, anlam: AnlamModeli | None = None) -> list[Eslesme]:
    """Komuttaki sütun ve değer ifadelerini bulur; eşleşmeyen kelimeler sonuçta yer almaz.
    anlam verilirse kuralların çözemediği kelimeler anlam modeline de sorulur (adım 4)."""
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
    if anlam is not None:
        sonuc = _anlam_katmani(sonuc, tokenler, sozluk, anlam)
    return _deger_sutun_birlestir(sonuc, tokenler)


# ---------------------------------------------------------------------------
# 1. İfade birleştirme
# ---------------------------------------------------------------------------
def _ifade_kayitlari(parca: list[Token], sozluk: Sozluk) -> frozenset[Kayit]:
    """Ardışık kelimeler sözlükte çok kelimeli bir ifade mi? Son kelime kökünden, öncekiler kökünden
    ya da yazıldığı gibi aranır ("satılan ürün sayısı": "satılan" çözümleyicide sat + ıl + an olur)."""
    # İçteki işlev kelimesi ifadenin parçası olabilir ("Kadın Hastalıkları ve Doğum"): uzun eşleşme önceliği,
    # tek kelimelik eşleşme ("kadın" -> Cinsiyet) çok kelimeli değeri bölmez (karar 2026-12-09). Uçlar kelime olmalı.
    if (parca[0].tur != KELIME or parca[-1].tur != KELIME
            or any(t.tur not in (KELIME, ISLEV) for t in parca)):
        return frozenset()
    secenekler = [{ascii_katla(t.kok), ascii_katla(_kesmesiz(t.yuzey))} for t in parca[:-1]]
    son = ascii_katla(parca[-1].kok)
    secenekler.append(({son, son[:-2]} if len(son) >= 6 and son[-2:] in ("li", "lu") else {son})   # D10: sigortalı
                      | ({ascii_katla(_kesmesiz(parca[-1].yuzey))} if len(parca) > 2 else set()))
    kayitlar: set[Kayit] = set()
    for anahtar in product(*secenekler):
        kayitlar |= sozluk.ifadeler.get(anahtar, set())
    return frozenset(kayitlar)


def _kesmesiz(yuzey: str) -> str:
    for k in KESMELER:
        yuzey = yuzey.split(k)[0]
    return yuzey


# ---------------------------------------------------------------------------
# 2-3. Aday toplama ve puanlama (5. belirsizlik: _eslesme)
# ---------------------------------------------------------------------------
class _EsanlamCozucu:
    """Eş anlamlının karşılığını ("satış tutarı") verideki sütuna bağlar ("Satış Tutarı" / "satis_tutari").

    Karar 5b tek yönlüydü (karşılık veride yoksa eş anlamlı kullanılmaz). D5 (dış paket KS 3) ile iki adım
    eklendi: karşılığın baş kelimesi TEK bir sütunun adının baş kelimesiyse ("satış tutarı" -> "tutar (₺)"),
    ya da gruptaki başka bir eş anlamlı bir sütunun tam adıysa ("ciro" -> "Gelir").
    """
    def __init__(self, sozluk: Sozluk) -> None:
        self._sutunlar = {tuple(ascii_katla(k) for k in v): ad for ad, v in sozluk.sutun_kelimeleri.items()}
        for ad, v in sozluk.sutun_cevirileri.items():                       # "revenue" -> ciro
            self._sutunlar.setdefault(tuple(ascii_katla(k) for k in v), ad)
        for ad, liste in sozluk.sutun_karsiliklari.items():                 # Ö1: "uyku süresi" -> Sleep Duration
            for v in liste:
                self._sutunlar.setdefault(tuple(ascii_katla(k) for k in v), ad)
        self._baslar: dict[str, list[str]] = {}
        for anahtar, ad in self._sutunlar.items():
            if ad not in self._baslar.setdefault(anahtar[-1], []):
                self._baslar[anahtar[-1]].append(ad)
        self._onbellek: dict[str, str | None] = {}

    def sutun(self, karsilik: str) -> str | None:
        if karsilik not in self._onbellek:
            self._onbellek[karsilik] = self._bul(karsilik)
        return self._onbellek[karsilik]

    def _anahtar(self, ifade: str) -> tuple[str, ...]:
        return tuple(ascii_katla(k) for k in sutun_adi_kelimeleri(ifade, alan_sozlugu()))

    def _bul(self, karsilik: str) -> str | None:
        anahtar = self._anahtar(karsilik)
        if anahtar in self._sutunlar:
            return self._sutunlar[anahtar]
        if len(anahtar) > 1 and len(self._baslar.get(anahtar[-1], [])) == 1:   # "satış tutarı" -> "tutar"
            return self._baslar[anahtar[-1]][0]
        for es in esanlam_gruplari().get(karsilik, ()):                       # "ciro" -> "Gelir"
            if (sutun := self._sutunlar.get(self._anahtar(es))) is not None:
                return sutun
        return None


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


GENEL_CEVIRI_KELIMELERI = {"sayi", "numara", "ad", "deger", "toplam", "tur", "tarih", "zaman"}


def _sutun_kaniti(sutun: str, token: Token | None, sozluk: Sozluk) -> Kanit:
    kelimeler = sozluk.sutun_kelimeleri.get(sutun, ())
    ceviri = tuple(ascii_katla(k) for k in sozluk.sutun_cevirileri.get(sutun, ()))
    if ceviri and token is not None and ascii_katla(token.kok) in ceviri             and ascii_katla(token.kok) not in {ascii_katla(k) for k in kelimeler}:
        # D4: "yolcu" -> passanger_cnt (yolcu sayı). Çeviride son kelime genelse ("sayı", "ad") asıl anlam
        # niteleyicidedir; bu yüzden genel olmayan kelime baş kelime sayılır.
        kok = ascii_katla(token.kok)
        if len(ceviri) == 1:
            return Kanit(TAM_AD, KANIT_PUANLARI[TAM_AD], f"İngilizce sütun adının Türkçesi ({sutun} = {kok})")
        if kok in GENEL_CEVIRI_KELIMELERI:
            return Kanit(NITELEYICI, KANIT_PUANLARI[NITELEYICI], f"İngilizce adın genel kelimesi ({sutun})")
        return Kanit(BAS, KANIT_PUANLARI[BAS], f"İngilizce sütun adının asıl kelimesi ({sutun} = {' '.join(ceviri)})")
    karsilik = _karsilik_kaniti(sutun, token, sozluk, kelimeler)
    if karsilik is not None:
        return karsilik
    if token is None or len(kelimeler) <= 1:
        return Kanit(TAM_AD, KANIT_PUANLARI[TAM_AD], "sütun adının tamamı")
    if ascii_katla(token.kok) == ascii_katla(kelimeler[-1]):
        return Kanit(BAS, KANIT_PUANLARI[BAS], f"tamlamanın baş kelimesi ({kelimeler[-1]})")
    return Kanit(NITELEYICI, KANIT_PUANLARI[NITELEYICI], "tamlamanın niteleyici kelimesi")


def _karsilik_kaniti(sutun: str, token: Token | None, sozluk: Sozluk, kelimeler) -> Kanit | None:
    """Ö1: kelime sütunun orijinal adında değil, modelin verdiği Türkçe karşılıkta ("uyku" -> Sleep Duration =
    "uyku süresi"). Türkçe tamlama kuralı karşılığa uygulanır: tek kelimelik karşılık ya da baş kelime güçlü,
    niteleyici zayıf. Çok kelimeli ifade eşleşmesi (token None) tam ad sayılır."""
    karsiliklar = sozluk.sutun_karsiliklari.get(sutun)
    if not karsiliklar or token is None:
        return None
    kok = ascii_katla(token.kok)
    if kok in {ascii_katla(k) for k in kelimeler}:
        return None
    ilgili = [v for v in karsiliklar if kok in {ascii_katla(k) for k in v}]
    if not ilgili:
        return None
    if any(len(v) == 1 for v in ilgili):
        return Kanit(TAM_AD, KANIT_PUANLARI[TAM_AD], f"sütunun Türkçe karşılığı ({sutun} = {kok})")
    if any(ascii_katla(v[-1]) == kok for v in ilgili):
        return Kanit(BAS, KANIT_PUANLARI[BAS], f"Türkçe karşılığın baş kelimesi ({sutun} = {' '.join(ilgili[0])})")
    return Kanit(NITELEYICI, KANIT_PUANLARI[NITELEYICI], f"Türkçe karşılığın niteleyicisi ({sutun})")


def _bulanik_kanitlar(t: Token, sozluk: Sozluk, esanlam: _EsanlamCozucu) -> list[tuple[str, str | None, Kanit]]:
    """Sözlükte karşılığı olmayan kelime için yazım hatası araması (Karar 4a): yalnızca sütun adı
    kelimeleri ve kategorik değerlerle karşılaştırılır; işlev ve alan kelimeleri hiç denenmez.

    Genel kelime listesindeki (KeNet) gerçek kelimeler yazım hatası değildir: yalnız biri ötekini içeriyorsa
    (aynı kökten türemiş: "tarihli" ~ tarih, "poliklinik" ~ klinik, "cins" ~ cinsiyet) aday olurlar;
    "satıcı" ~ satış, "fatura" ~ tür olmaz."""
    if t.kayitlar or len(t.kok) < BULANIK_EN_KISA:
        return []
    kokler = {ascii_katla(t.kok)} | {ascii_katla(c.kok) for c in t.alternatifler if len(c.kok) >= BULANIK_EN_KISA}
    gercek_kelime = t.kaynak == "genel"
    sonuc = []
    for kelime in (sozluk.kelimeler(SUTUN) | sozluk.kelimeler(DEGER)) - sozluk.karsilik_kelimeleri:
        # Ö1: modelin karşılıklarına yazım hatası aranmaz ("kıyasla" ~ "asla" -> Never olmasın)
        hedef = ascii_katla(kelime)
        if gercek_kelime and not any(_icerir(k, hedef) for k in kokler):
            continue
        benzerlik = max(trigram_benzerligi(k, hedef) for k in kokler)
        if benzerlik < BULANIK_ESIK:
            continue
        puan = round(BULANIK_KATSAYI * benzerlik, 3)
        for sutun, deger, _ in _kayit_kanitlari(sozluk.kayitlar(kelime), None, sozluk, esanlam):
            sonuc.append((sutun, deger, Kanit(BULANIK, puan, f"yazım benzerliği: {kelime} (%{benzerlik * 100:.0f})")))
    return sonuc


def _icerir(a: str, b: str) -> bool:
    kisa, uzun = sorted((a, b), key=len)
    return len(kisa) >= BULANIK_EN_KISA and kisa in uzun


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
# 4. Anlam katmanı
# ---------------------------------------------------------------------------
ANLAMA_ACIK_ALANLAR = {"zaman"}
EN_UZUN_ANLAM_DIZISI = 4          # anlam modeline sorulan en uzun kelime dizisi   # sene, dönem, gün: sütun adı da olabilir (`yil`, `donem`)


def _sutun_disi(k: Kayit) -> bool:
    """Bu kayıt kelimenin sütun adı olmadığını gösteriyor mu? İşlev kelimeleri ("göre") ve alan kelimeleri
    (toplam, göster, büyük, grafik...) anlam modeline sorulmaz; zaman kelimeleri sorulur."""
    return k.tur == ISLEV or (k.tur == ALAN and k.hedef not in ANLAMA_ACIK_ALANLAR)


def _anlam_katmani(eslesmeler: list[Eslesme], tokenler: list[Token], sozluk: Sozluk,
                   anlam: AnlamModeli) -> list[Eslesme]:
    """Kuralların çözemediği ardışık kelimeleri (bilinmeyen ya da yalnız zayıf eşleşmeli) tek ifade olarak
    anlam modeline sorar. Eşik üstü benzerlik varsa o kelimeler için yeni eşleşme kurulur; içindeki zayıf
    eşleşmelerin kanıtları da korunur ("gaz harcaması": gaz -> 3 sütunda niteleyici + anlam kanıtı).

    Benzerlik eşiği modelden okunur (`anlam.esik`; yoksa KeNet'in ANLAM_ESIK'i): Bilge uyarlayıcısı 0,75 verir
    (nlu/bilge_anlam.py; dondurma-5, kullanıcı kararı K1 2026-12-13). Model yoksa bu katman hiç çalışmaz."""
    from nlu.anlam import ANLAM_ESIK, ANLAM_KATSAYI
    esik = getattr(anlam, "esik", ANLAM_ESIK)

    zayif = {i: e for e in eslesmeler if e.puan <= ZAYIF_PUAN for i in range(e.bas, e.bit)}
    guclu = {i for e in eslesmeler if e.puan > ZAYIF_PUAN for i in range(e.bas, e.bit)}

    def cozulemedi(i: int) -> bool:
        t = tokenler[i]
        if t.tur != KELIME or i in guclu:
            return False
        return i in zayif or not any(_sutun_disi(k) for k in t.kayitlar)

    temsiller = {s: anlam.vektor(anlam.sutun_temsili(k, s)) for s, k in sozluk.sutun_kelimeleri.items()}
    metinler = {s: anlam.sutun_temsili(k, s) for s, k in sozluk.sutun_kelimeleri.items()}

    def kelime(t: Token) -> str:
        """Modelin tanıdığı ilk biçim: kök, kesmesiz yazılış, çözümleyicinin diğer kökleri. Çözümleyici bilinmeyen
        kelimeyi yanlış ayırabilir ("harcama" -> harcam + a); model yazılışı tanıyorsa onu kullanır."""
        for aday in (t.kok, _kesmesiz(t.yuzey), *(c.kok for c in t.alternatifler)):
            if aday.replace("'", "") in anlam.tablo:
                return aday.replace("'", "")
        return t.kok.replace("'", "")

    def metin(a: int, b: int) -> str:
        return " ".join(kelime(t) for t in tokenler[a:b])

    def skor(a: int, b: int) -> float:
        v = anlam.vektor(metin(a, b))
        return max((float(v @ sv) for sv in temsiller.values()), default=0.0)

    def secilen_dizi(i: int, j: int) -> tuple[int, int] | None:
        """Önce dizinin tamamı ("tüketilen gaz"); eşiği geçmezse en az iki kelimelik en iyi alt dizi
        ("tüketilen gaz miktarını" -> "tüketilen gaz"): eklenen dolgu kelimesi benzerliği seyreltmesin.
        Uzun diziden tek kelime seçilmez: "gaz fiyatı" içinden yalnız "gaz" -> gaz_tuketimi yanlış alarmı olur."""
        if skor(i, j) >= esik:
            return i, j
        adaylar = [(skor(a, b), b - a, a, b) for a in range(i, j)
                   for b in range(a + 2, min(j, a + EN_UZUN_ANLAM_DIZISI) + 1) if (a, b) != (i, j)]
        en_iyi = max(adaylar, default=None)
        return (en_iyi[2], en_iyi[3]) if en_iyi and en_iyi[0] >= esik else None

    yeni: list[Eslesme] = []
    bekleyen: list[tuple[int, int]] = []
    i = 0
    while i < len(tokenler):
        if not cozulemedi(i):
            i += 1
            continue
        j = i
        while j < len(tokenler) and cozulemedi(j):
            j += 1
        bekleyen.append((i, j))
        i = j
    while bekleyen:
        i, j = bekleyen.pop()
        bulunan = secilen_dizi(i, j)
        if bulunan is None:
            continue
        a, b = bulunan
        # Alt dizi zayıf bir eşleşmeyi ortadan bölmesin: kısmen içerdiği eşleşmeler alt diziye katılır
        for e in eslesmeler:
            if e.puan <= ZAYIF_PUAN and e.bas < b and a < e.bit:
                a, b = min(a, e.bas), max(b, e.bit)
        icindekiler = [e for e in eslesmeler if e.puan <= ZAYIF_PUAN and a <= e.bas and e.bit <= b]
        ifade = metin(a, b)
        v = anlam.vektor(ifade)
        kanitlar = []
        for sutun, sv in temsiller.items():
            benzerlik = float(v @ sv)
            if benzerlik >= esik:
                kanitlar.append((sutun, None, Kanit(ANLAM, round(ANLAM_KATSAYI * benzerlik, 3),
                                                    f"anlam benzerliği: '{ifade}' ~ '{metinler[sutun]}' "
                                                    f"(%{benzerlik * 100:.0f})")))
        if not kanitlar:
            continue
        for e in icindekiler:
            kanitlar += [(x.sutun, x.deger, k) for x in [e.secilen, *e.alternatifler] for k in x.kanitlar]
        yeni.append(_eslesme(tokenler, a, b, kanitlar))
        eslesmeler = [e for e in eslesmeler if e not in icindekiler]
    return sorted(eslesmeler + yeni, key=lambda e: e.bas)


# ---------------------------------------------------------------------------
# 6. Değer + sütun adı: "Marmara bölgesindeki" (Karar 2a)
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
