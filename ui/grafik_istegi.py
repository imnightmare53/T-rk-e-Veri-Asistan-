"""Komuttaki grafik isteği (arayüz katmanı): P5'ten önce ayıklanır, P5'in sonucuna sonra uygulanır.

nlu/ ve P5 değişmez: P5'e grafik ifadesi çıkarılmış komut gider. Ayıklama kuraldır ve temkinlidir; emin olunmayan
durumda komut olduğu gibi kalır.

    ayikla("bölgelere göre toplam satış pasta grafikle göster", sutunlar)
        -> ("bölgelere göre toplam satış", Istek("halka", "pasta", "pasta grafikle göster"))
    uygula(istek, plan, sonuc) -> Uygulama(tur, gorunum, not_)

Kalıplar (yalnız bunlar istek sayılır; ekler serbest: grafik, grafiği, grafikle, grafiğiyle, grafikte, grafiğinde,
grafiği ile, grafik olarak; haritası, haritasıyla, haritasında):
    <tür> grafik…           pasta/daire/halka, (yatay) çubuk/bar/sütun, dikey çubuk/bar/sütun, çizgi, alan,
                            histogram, kutu, nokta/serpme/saçılım, treemap
    <tür> olarak (göster/çiz)   yalnız pasta, halka, çizgi, histogram, treemap, tablo
    <tür> haritası…         ısı haritası, ağaç haritası
    yıl yıl karşılaştır…    yıl karşılaştırması
Ayıklanmayanlar: "dağılım" (dağılım işlemi; "dağılım grafiği" dahil, NLU yorumlar), tek başına "sütun" ("Bölge
sütununa göre"), tür kelimesi tek başına ("alan", "kutu"); eşleşen ifadedeki bir kelime bir sütun adıyla çakışırsa
("Alan" sütunu ve "alan grafiği"); iki farklı tür istenirse; kalan komut boş kalacaksa.
Ayıklanan ifadeyle birlikte hemen ardındaki fiil ("göster", "çiz", "gösterir misin") ve önündeki bağlaç (",", "ve",
"ile") silinir.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from nlu.schema import AnalizPlani, Islem
from ortak.metin import ascii_katla
from viz import gorunum as G
from viz.gorunum import Tur

HARF = "a-zçğıöşüâîû0-9"
_K = rf"(?<![{HARF}])"                  # kelime başı
_S = rf"(?![{HARF}])"                   # kelime sonu
GRAFIK = rf"grafi[kğ][{HARF}]*(?:\s+(?:ile|olarak){_S})?"
HARITA = rf"haritas[{HARF}]*(?:\s+(?:ile|olarak){_S})?"

# (istek türü, kalıp); sıra önemli: "dikey çubuk" "çubuk"tan önce
KALIPLAR: list[tuple[str, str]] = [
    ("dikey", rf"dikey\s+(?:çubuk|bar|sütun)\s+{GRAFIK}"),
    ("yatay", rf"(?:yatay\s+)?(?:çubuk|bar|sütun)\s+{GRAFIK}"),
    ("halka", rf"(?:pasta|daire|halka)\s+{GRAFIK}"),
    ("halka", r"(?:pasta|halka)\s+olarak"),
    ("cizgi", rf"çizgi\s+{GRAFIK}"),
    ("cizgi", r"çizgi\s+olarak"),
    ("alan", rf"alan\s+{GRAFIK}"),
    ("histogram", rf"histogram\s+{GRAFIK}"),
    ("histogram", r"histogram\s+olarak"),
    ("kutu", rf"kutu\s+{GRAFIK}"),
    ("nokta", rf"(?:nokta|serpme|saçılım)\s+{GRAFIK}"),
    ("isi", rf"ısı\s+{HARITA}"),
    ("treemap", rf"ağaç\s+{HARITA}"),
    ("treemap", rf"treemap\s+{GRAFIK}"),
    ("treemap", r"treemap\s+olarak"),
    ("yil", rf"yıl\s+yıl\s+karşılaştır[{HARF}]*"),
    ("tablo", r"tablo\s+olarak"),
]
_DERLI = [(t, re.compile(rf"{_K}(?:bir\s+)?{k}{_S}")) for t, k in KALIPLAR]
_FIIL = re.compile(rf"^\s*(?:göster|çiz)[{HARF}]*(?:\s+(?:m[iıuü]s[iıuü]n(?:[iıuü]z)?|lütfen){_S})?")
_BAGLAC = re.compile(r"(?:\s*,\s*|\s+(?:ve|ile)\s*)$")
_GENEL = {"grafik", "grafigi", "grafikle", "grafigiyle", "grafikte", "grafiginde", "grafigini", "grafige",
          "olarak", "ile", "bir", "haritasi", "haritasiyla", "haritasinda"}
DOLGU = {"ile", "ve", "goster", "gosterir", "gosterin", "ciz", "cizer", "cizin", "lutfen", "misin", "bunu"}

TUR_KARSILIGI = {"halka": Tur.HALKA, "yatay": Tur.YATAY, "dikey": Tur.DIKEY, "cizgi": Tur.CIZGI, "alan": Tur.ALAN,
                 "histogram": Tur.HISTOGRAM, "kutu": Tur.KUTU, "nokta": Tur.NOKTA, "isi": Tur.ISI,
                 "treemap": Tur.TREEMAP, "yil": Tur.YIL, "tablo": None}


@dataclass(frozen=True)
class Istek:
    tur: str            # TUR_KARSILIGI anahtarı
    kelime: str         # kullanıcının yazdığı tür kelimesi ("pasta", "ısı haritası"); notlarda kullanılır
    ifade: str          # komuttan silinen metin


def _kucuk(metin: str) -> str:
    """Uzunluğu koruyan Türkçe küçük harf (konumlar özgün komutla aynı kalsın)."""
    return "".join("ı" if c == "I" else "i" if c == "İ" else (c.lower() if len(c.lower()) == 1 else c) for c in metin)


def _kelimeler(metin: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", ascii_katla(metin))


def _cakisir(ifade: str, sutunlar) -> bool:
    """İfadedeki (genel kelimeler dışındaki) bir kelime, bir sütun adının kelimesiyle aynı ya da onun kökü mü."""
    sutun_kelimeleri = {k for s in sutunlar for k in _kelimeler(str(s))}
    for k in _kelimeler(ifade):
        if k in _GENEL or k.startswith(("grafi", "harita")):
            continue
        if any(s == k or (s.startswith(k) and len(s) - len(k) <= 4) for s in sutun_kelimeleri):
            return True
    return False


def ayikla(komut: str, sutunlar=()) -> tuple[str, Istek | None]:
    """(kalan komut, istek). İstek yoksa ya da emin olunamazsa komut olduğu gibi döner."""
    kucuk = _kucuk(komut)
    eslesmeler: list[tuple[int, int, str]] = []
    for tur, desen in _DERLI:
        for m in desen.finditer(kucuk):
            if not any(m.start() < b and a < m.end() for a, b, _ in eslesmeler):
                eslesmeler.append((m.start(), m.end(), tur))
    if not eslesmeler or len({t for _, _, t in eslesmeler}) > 1:
        return komut, None
    eslesmeler.sort()
    kalan, son = "", 0
    for a, b, _ in eslesmeler:
        if _cakisir(komut[a:b], sutunlar):
            return komut, None
        fiil = _FIIL.match(kucuk[b:])
        if fiil:
            b += fiil.end()
        on = _BAGLAC.sub("", komut[son:a])
        kalan += on + " "
        son = b
    kalan = re.sub(r"\s+", " ", kalan + komut[son:]).strip(" ,;:.")
    kalan = re.sub(r"\s+,", ",", kalan)
    kalan = re.sub(r"(?:^(?:ve|ile)\s+|\s+(?:ve|ile)$)", "", kalan, flags=re.IGNORECASE).strip(" ,;:.")
    if not kalan or all(k in DOLGU for k in _kelimeler(kalan)):
        return komut, None
    a, b, tur = eslesmeler[0]
    ilk = _kucuk(komut[a:b]).split()
    ilk = ilk[1:] if ilk[0] == "bir" else ilk
    kelime = {"isi": "ısı haritası", "yil": "yıl karşılaştırması"}.get(tur) or (
        "ağaç haritası" if ilk[0] == "ağaç" else " ".join(ilk[:2]) if ilk[0] in ("dikey", "yatay") else ilk[0])
    ifade = " ".join(komut[x:y].strip() for x, y, _ in eslesmeler)
    return kalan, Istek(tur, kelime, ifade)


# --- uygulama ------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Uygulama:
    tur: Tur | None             # çizilecek tür (None: sonuçta grafik yok)
    gorunum: str                # "Grafik" | "Tablo"
    not_: str | None = None     # uygun değilse tek satırlık açıklama


COGUL = {Islem.ORTALAMA: "Ortalamalar", Islem.MEDYAN: "Medyanlar", Islem.MIN: "En küçük değerler",
         Islem.MAKS: "En büyük değerler", Islem.STD_SAPMA: "Standart sapmalar"}
NOT_ADI = {Tur.YATAY: "çubuk", Tur.DIKEY: "dikey çubuk", Tur.LOLLIPOP: "lollipop", Tur.CIZGI: "çizgi",
           Tur.COK_CIZGI: "çizgi", Tur.ALAN: "alan grafik", Tur.YIL: "yıl karşılaştırması",
           Tur.ISI: "ısı haritası", Tur.HISTOGRAM: "histogram", Tur.KUTU: "kutu grafiği",
           Tur.NOKTA: "nokta grafiği", Tur.SAYI: "tek sayı", Tur.YUZDE: "yüzde çubuğu", Tur.HALKA: "halka",
           Tur.TREEMAP: "treemap"}
ISTEK_ADI = {"cizgi": "Çizgi grafik", "alan": "Alan grafik", "histogram": "Histogram", "kutu": "Kutu grafiği",
             "nokta": "Nokta grafiği", "isi": "Isı haritası", "yil": "Yıl karşılaştırması"}


def _buyuk(s: str) -> str:
    return s[:1].upper() + s[1:]


def _ad(i: Istek) -> str:
    if i.tur in ("halka", "yatay", "dikey"):
        return f"{_buyuk(i.kelime)} grafik"
    if i.tur == "treemap":
        return _buyuk(i.kelime)
    return ISTEK_ADI[i.tur]


def uygula(istek: Istek, plan: AnalizPlani, sonuc) -> Uygulama:
    """İstenen türü sonuca uygular; uygun değilse en yakın uygun tür ve not."""
    secenek = G.secenekler(plan, sonuc)
    sinif = G.sinif(plan, sonuc)
    varsayilan = G.varsayilan(plan, sonuc)
    if istek.tur == "tablo":
        return Uygulama(varsayilan, "Tablo")
    if not secenek:
        return Uygulama(None, "Tablo", "Satır listesi için grafik çizilmez; tablo gösterdim.")
    if secenek == [Tur.SAYI]:
        return Uygulama(Tur.SAYI, "Grafik", "Sonuç tek bir sayı olduğu için grafik yerine sayıyı gösterdim.")
    istenen = TUR_KARSILIGI[istek.tur]
    if istenen is Tur.CIZGI and Tur.COK_CIZGI in secenek:
        istenen = Tur.COK_CIZGI
    if istenen in secenek:
        return Uygulama(istenen, "Grafik")

    def yerine(tur: Tur, not_: str | None) -> Uygulama:
        return Uygulama(tur if tur in secenek else varsayilan, "Grafik", not_)

    zamanli = sinif in ("zaman", "grup_zaman")
    cizgi = Tur.COK_CIZGI if Tur.COK_CIZGI in secenek else Tur.CIZGI if Tur.CIZGI in secenek else varsayilan
    v_adi = NOT_ADI[varsayilan]
    # Oranda çubuk isteği: yüzde çubuğu (not gerekmez)
    if sinif == "oran" and istek.tur in ("yatay", "dikey"):
        return Uygulama(Tur.YUZDE, "Grafik")
    if istek.tur in ("halka", "treemap"):
        k = istek.kelime
        if zamanli:
            return yerine(cizgi, f"{_ad(istek)} zaman içindeki değişimi göstermez; {NOT_ADI[cizgi]} kullandım.")
        if sinif == "gruplu_ozet":
            cogul = COGUL.get(plan.islem, "Oranlar" if plan.pay is not None else "Bu değerler")
            return yerine(Tur.YATAY, f"{cogul} bir bütünün parçası olmadığı için {k} yerine çubuk grafik kullandım.")
        if sinif == "gruplu_toplam":
            d = G.degerler(sonuc)
            if len(d) > 1:
                return yerine(Tur.YATAY, f"{_ad(istek)} birden çok ölçüyü bir arada gösteremez; çubuk kullandım.")
            if istek.tur == "halka" and len(sonuc.tablo) > G.HALKA_EN_COK:
                return yerine(Tur.YATAY, f"{_buyuk(k)} en fazla {G.HALKA_EN_COK} dilimde okunur; "
                                         f"{len(sonuc.tablo)} grup olduğu için çubuk kullandım.")
            return yerine(Tur.YATAY, f"{_ad(istek)} negatif ya da boş değer gösteremez; çubuk kullandım.")
    if istek.tur in ("cizgi", "alan", "yil"):
        if not zamanli:
            return yerine(varsayilan, f"{_ad(istek)} zaman gerektirir; bu sonuçta zaman olmadığı için {v_adi} "
                                      "kullandım.")
        if istek.tur == "cizgi":                 # grup + zamanda 6'dan çok grup: çok çizgili sunulmaz
            return yerine(Tur.ISI, f"{G.grup_sayisi(sonuc)} grup olduğu için çizgiler yerine ısı haritası kullandım; "
                                   f"çizgi en fazla {G.COK_CIZGI_EN_COK} grupta okunur.")
        if istek.tur == "alan":
            return yerine(Tur.CIZGI, "Alan grafik toplanabilir değerler (toplam, sayım) ve tek seri içindir; "
                                     f"{NOT_ADI[cizgi]} kullandım.")
        return yerine(cizgi, "Yıl karşılaştırması aylık ve en az iki takvim yılını kapsayan tek seri gerektirir; "
                             f"{NOT_ADI[cizgi]} kullandım.")
    if istek.tur in ("yatay", "dikey"):
        if sinif == "zaman" and Tur.DIKEY in secenek:          # zamanda çubuk: dikey (dönemler soldan sağa)
            return Uygulama(Tur.DIKEY, "Grafik")
        if zamanli:
            return yerine(cizgi, f"Zaman sonucunda çubuk yerine {NOT_ADI[cizgi]} kullandım; değişim çizgide daha iyi "
                                 "okunur.")
        if sinif == "dagilim":
            return yerine(Tur.HISTOGRAM, "Değerlerin dağılımı histogramla gösterilir; çubuk yerine histogram "
                                         "kullandım.")
    if istek.tur == "isi":
        return yerine(varsayilan, f"Isı haritası grup ve dönemi birlikte gerektirir; bu sonuç için {v_adi} kullandım.")
    if istek.tur in ("histogram", "kutu"):
        return yerine(varsayilan, f"{_ad(istek)} tek tek değerlerin dağılımını gösterir; bu sonuç bir özet olduğu "
                                  f"için {v_adi} kullandım.")
    if istek.tur == "nokta":
        return yerine(varsayilan, f"Nokta grafiği iki sayısal sütunun ilişkisi içindir; {v_adi} kullandım.")
    return yerine(varsayilan, f"{_ad(istek)} bu sonuca uygun değil; {v_adi} kullandım.")


def cumle_parcasi(tur: Tur | None, gorunum: str) -> str:
    """"Anladığım" cümlesinin sonundaki değiştirilebilir parça: "halka grafikle", "tablo olarak"."""
    if gorunum == "Tablo" or tur is None:
        return "tablo olarak"
    return G.TUR_ILE[tur]
