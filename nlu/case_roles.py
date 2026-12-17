"""Hâl eki -> plan rolü çıkarımı (Faz 1c) — Katkı 1; kural adayının parçası (tek başına zayıf, P5 oylamasında soru
sayısını azaltıyor; ana katkı P5, ROADMAP "1. Özgün katkı", karar 2026-12-17).

Türkçede hâl ekleri kelimenin cümledeki görevini taşır; bu görev analiz planındaki role karşılık gelir:

    Kalıp                                  Örnek                    Rol
    yönelme (-a/-e) + "göre" / "bazında"    bölgelere göre           boyut
    değer + -daki/-deki / -de / -in         İstanbul'daki            değer filtresi
    ilgi tamlaması (iki kelimeye bakılır)   satışların toplamı       ölçü (tamlayan sayısal sütun)
                                            bölgelerin satış tutarı  boyut (tamlayan kategorik) + ölçü (tamlanan)
                                            İstanbul'un satışları    değer filtresi (tamlayan değer)
                                            müşterilerin sayısı      sayılan (tamlayan kategorik, tamlanan "sayı")
    yıl sayısı + bulunma (-de/-te)          2024'te                  zaman filtresi
    sayı + çıkma (-den) + fazla/az          1000'den fazla           karşılaştırma filtresi
    -lık/-lik (zaman kelimesi) / "göre"     aylık, aylara göre       zaman periyodu

Karar 1a: bu modül karar VERMEZ; her ifade için rol İPUCU ve puanı üretir. Son kararı plan oluşturucu (1f)
sütun eşleşmesi, niyet ve geçerlilik denetimiyle birlikte verir.
Karar 3a: ilgi tamlamasında rol, tamlayanın sütun türüne göre belirlenir (sayısal -> ölçü, kategorik -> boyut).
Karar 4a: tek ölçü kuralı yalnız tabloda tam olarak bir ölçü sütunu varsa çalışır.
Sütunların türü (ölçü / boyut / zaman / kimlik) Faz 1d'den gelir (nlu/roles.py).

Ablasyon (--no-case-roles): ekler_kullanilsin=False ile ekler ve kalıplar yok sayılır; her sütun yalnız
türüne göre düşük puanlı ipucu alır (sayısal -> ölçü, kategorik -> boyut). Zaman ifadeleri ayrı bir bileşenden
(nlu/zaman.py, 1a) geldiği için kalır, ama ek ayrımı yapılmaz: hepsi aynı puanla zamandır, "2024'ten fazla" da
zaman sayılır. Böylece fark yalnız 1c'nin katkısını ölçer. H2 bu iki durumu karşılaştırır.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from nlu.normalizer import KELIME, SAYI, Token
from nlu.roles import Rol, SutunRolu
from nlu.sozluk import ALAN, DEGER, ISLEV, SUTUN
from nlu.stemmer import BULUNMA, CIKMA, COGUL, ILGI, IYELIK, KI, LIK, YONELME, Ek
from nlu.zaman import AY_ARALIGI, ARALIK, DONEM, PERIYOT, YIL, ZamanIfadesi
from ortak.metin import ascii_katla

if TYPE_CHECKING:
    from nlu.column_matcher import Eslesme

# Roller
OLCU, BOYUT, DEGER_FILTRESI, ZAMAN_FILTRESI, PERIYOT_ROLU, KARSILASTIRMA, SAYILAN = (
    "olcu", "boyut", "deger_filtresi", "zaman_filtresi", "periyot", "karsilastirma", "sayilan")

# Puanlar: kanıtın gücü. Ekten gelen kanıt, yalnız sütun türünden gelen kanıttan her zaman güçlüdür.
P_GORE = 0.9                 # bölgelere göre
P_GORE_EKSIZ = 0.7           # "bölge göre" (yazım hatası / konuşma dili)
P_BAZINDA = 0.85             # bölge bazında
P_DAKI = 0.95                # İstanbul'daki
P_DE = 0.9                   # İstanbul'da
P_DEGER_ILGI = 0.85          # İstanbul'un satışları
P_DEGER_YALIN = 0.75         # İstanbul satışları: değerin kendisi filtre olduğunu gösterir
P_TAMLAYAN_OLCU = 0.9        # satışların toplamı; belirtisiz tamlama da aynı: "yaş ortalaması" (karar 2026-12-09)
P_TAMLAYAN_BOYUT = 0.8       # bölgelerin satış tutarı
P_TAMLANAN_OLCU = 0.9        # bölgelerin satış tutarı (tutar)
P_SAYILAN = 0.7              # müşterilerin sayısı
P_ISLEM_SONRASI = 0.7        # ortalama satış adedi
P_ILGI_YALNIZ = 0.6         # ilgi eki var ama ardından tamlanan yok
P_ZAMAN_KESIN = 0.95         # 2024 yılında, son 3 ay, geçen yıl
P_YIL_BULUNMA = 0.85         # 2024'te
P_YIL_ILGI = 0.75            # 2024'ün satışları
P_YIL_YALIN = 0.5            # 2024 satışları (sayı da olabilir)
P_YIL_DIGER = 0.4
P_ARALIK_ADAY = 0.6          # 2023-2024 arası (sayı aralığı da olabilir)
P_PERIYOT = 0.95
P_SAYI_DEGER = 0.9           # 10. sınıflar, 1990 doğumlu (sayı + sayısal boyut/yıl sütunu, D7)
P_KARSILASTIRMA = 0.9
P_TEK_OLCU = 0.6             # Karar 4a
P_TUR_OLCU = 0.4             # ek yok: yalnız sütun türü (ablasyonda tek kanıt)
P_TUR_BOYUT = 0.3
P_TUR_ZAMAN = 0.5            # ablasyonda her zaman ifadesi (ek ayrımı yok)

BUYUK_KELIMELERI = {"fazla", "cok", "buyuk", "yuksek", "yukari", "ust", "uzeri"}
KUCUK_KELIMELERI = {"az", "kucuk", "dusuk", "asagi"}
SAYI_KELIMELERI = {"sayi", "adet", "miktar"}         # tamlanan "sayısı": sayım ipucu (müşterilerin sayısı)
KARSILASTIRMA_PENCERESI = 4  # karşılaştırmanın sütunu en çok bu kadar kelime uzakta aranır


@dataclass
class RolIpucu:
    bas: int                       # token aralığı [bas, bit)
    bit: int
    ifade: str                     # komuttaki yazılışı: "bölgelere göre"
    rol: str                       # OLCU | BOYUT | DEGER_FILTRESI | ZAMAN_FILTRESI | PERIYOT_ROLU | KARSILASTIRMA | SAYILAN
    puan: float
    kanit: str                     # gerekçe: "yönelme eki + göre"
    sutun: str | None = None       # bağlandığı sütun (zaman ifadelerinde None: sütunu 1f seçer)
    deger: object = None           # değer filtresi: verideki değer; karşılaştırma: sayı
    op: str | None = None          # karşılaştırma: ">" ">=" "<" "<="; değer filtresi: "!=" (hariç)
    zaman: ZamanIfadesi | None = None


# ---------------------------------------------------------------------------
def olcu_sutunlari(sutun_rolleri: dict[str, SutunRolu]) -> set[str]:
    """Ana rolü ölçü olan sütunlar (Faz 1d, nlu/roles.py)."""
    return {ad for ad, r in sutun_rolleri.items() if r.ana == Rol.OLCU}


def olcek_sutunlari(sutun_rolleri: dict[str, SutunRolu]) -> set[str]:
    """Ana rolü grup olan ölçekler ("Stress Level", "sınıf"; karar 2026-12-10, B): işlem kelimesinden sonra ya da
    sayı karşılaştırmasında ölçü olurlar."""
    return {ad for ad, r in sutun_rolleri.items() if r.olcek and r.ana != Rol.OLCU}


def rolleri_cikar(tokenler: list[Token], eslesmeler: list[Eslesme], zamanlar: list[ZamanIfadesi],
                  sutun_rolleri: dict[str, SutunRolu], ekler_kullanilsin: bool = True,
                  deger_kumeleri: dict[str, set] | None = None) -> list[RolIpucu]:
    """Her sütun/değer eşleşmesi ve zaman ifadesi için en güçlü rol ipucunu, ayrıca karşılaştırma filtrelerini
    ve tek ölçü kuralının bağladığı kelimeleri döndürür. Sonuç komuttaki sıraya göredir.

    deger_kumeleri: sayısal boyut sütunlarının verideki değerleri ("10. sınıflar": sinif'te 10 var mı?, D7)."""
    olculer = olcu_sutunlari(sutun_rolleri)
    ipuclari: list[RolIpucu] = []
    if not ekler_kullanilsin:
        ipuclari = [_tur_ipucu(e, olculer, sutun_rolleri) for e in eslesmeler if e.deger is None]
        ipuclari += [RolIpucu(e.bas, e.bit, e.ifade, DEGER_FILTRESI, P_DEGER_YALIN, "verideki bir değer",
                              e.sutun, e.degerler if e.ek_degerler else e.deger)
                     for e in eslesmeler if e.deger is not None]
        # Zaman ifadeleri ayrı bir bileşenden (1a) gelir ve kalır; yalnız 1c'nin ek ayrımları kapanır:
        # her ifade aynı puanla zamandır ("2024'te" = "2024"; "2024'ten fazla" de zaman sayılır)
        for z in zamanlar:
            ifade = " ".join(t.yuzey for t in tokenler[z.bas:z.bit])
            if z.tur == PERIYOT:
                ipuclari.append(RolIpucu(z.bas, z.bit, ifade, PERIYOT_ROLU, P_TUR_ZAMAN, "zaman ifadesi (ek yok sayıldı)",
                                         deger=z.periyot, zaman=z))
            else:
                ipuclari.append(RolIpucu(z.bas, z.bit, ifade, ZAMAN_FILTRESI, P_TUR_ZAMAN,
                                         "zaman ifadesi (ek yok sayıldı)", zaman=z))
        return sorted(ipuclari, key=lambda r: (r.bas, r.bit))

    karsilastirmalar = _karsilastirmalar(tokenler, eslesmeler, zamanlar, olculer | olcek_sutunlari(sutun_rolleri))
    karsilastirma_yerleri = {(r.bas, r.bit) for r in karsilastirmalar}
    ipuclari += karsilastirmalar
    kullanilan_sayilar = {i for r in karsilastirmalar for i in range(r.bas, r.bit) if tokenler[i].tur == SAYI}
    esitlikler, esitlik_eslesmeleri = _sayi_esitlikleri(tokenler, eslesmeler, zamanlar, sutun_rolleri, olculer,
                                                        kullanilan_sayilar, deger_kumeleri)
    ipuclari += esitlikler
    esitlikte = {i for r in esitlikler for i in range(r.bas, r.bit)}
    for z in zamanlar:
        if any(i in esitlikte for i in range(z.bas, z.bit)):
            continue                                   # "1990 doğumlu": DogumYili filtresi, tarih değil
        if (z.bas, z.bit) not in karsilastirma_yerleri and (r := _zaman_ipucu(z, tokenler)):
            ipuclari.append(r)
    zaman_filtresinde = {i for z in zamanlar if z.tur != PERIYOT for i in range(z.bas, z.bit)}
    for i, e in enumerate(eslesmeler):
        sonraki = eslesmeler[i + 1] if i + 1 < len(eslesmeler) else None
        onceki = eslesmeler[i - 1] if i > 0 else None
        if any(e is x for x in esitlik_eslesmeleri):
            continue                                   # "10. sınıfların": sinif filtresi, ayrıca boyut değil
        if e.deger is None and all(j in zaman_filtresinde for j in range(e.bas, e.bit)):
            continue                                   # "haziran ayında": zaman bileşeninin, Ay No sütunu değil
        komsular = [k if not any(k is x for x in esitlik_eslesmeleri) else None for k in (onceki, sonraki)]
        if _tek_basina_niteleyici(e, *komsular, olculer, tokenler):
            continue                                   # "siyah ayakkabıların": satırlar, Ayakkabı Numarası değil
        ipuclari.append(_eslesme_ipucu(e, onceki, sonraki, tokenler, olculer, sutun_rolleri))
    ipuclari += _tek_olcu(tokenler, eslesmeler, zamanlar, olculer)
    ipuclari = [_olumsuzla(r, tokenler) if r.rol == DEGER_FILTRESI else r for r in ipuclari]
    _olumsuzlugu_yay(ipuclari, tokenler)
    return sorted(ipuclari, key=lambda r: (r.bas, r.bit))


def _sayi_esitlikleri(tokenler: list[Token], eslesmeler: list[Eslesme], zamanlar: list[ZamanIfadesi],
                      sutun_rolleri: dict[str, SutunRolu], olculer: set[str], kullanilan: set[int],
                      deger_kumeleri: dict[str, set] | None) -> tuple[list[RolIpucu], list[Eslesme]]:
    """D7 (dış paket KS 7): '10. sınıfların' -> sinif == 10, '42 numara' -> Ayakkabı Numarası == 42,
    '1990 doğumlu' -> DogumYili yil== 1990, 'sınıfı 10 olan' -> sinif == 10. Eskiden sayı atlanıyor, sütun boyut
    sayılıyordu. Yalnız sayısal boyut ya da sayısal yıl sütunlarına uygulanır; yıl dışındaki sütunlarda sayı
    verideki değerler arasında olmalıdır ("5 şehir" filtre değildir)."""
    from nlu.roles import Rol
    zaman_kesin = {i for z in zamanlar if z.kesin for i in range(z.bas, z.bit)}
    bas_eslesme = {e.bas: e for e in eslesmeler}
    bit_eslesme = {e.bit: e for e in eslesmeler}
    sonuc, kullanilan_eslesmeler = [], []
    for i, t in enumerate(tokenler):
        if (t.tur != SAYI or t.deger is None or t.deger != int(t.deger) or i in zaman_kesin or i in kullanilan
                or t.ekler):
            continue
        e = bas_eslesme.get(i + 1)
        kalip = "sayı + sütun adı"
        if e is None and (onceki := bit_eslesme.get(i)) is not None and _kok(_al(tokenler, i + 1)).startswith("olan"):
            e, kalip = onceki, "sütun adı + sayı + olan"
        if e is None or e.deger is not None or any(e is x for x in kullanilan_eslesmeler):
            continue
        r = sutun_rolleri.get(e.sutun)
        if r is None or e.sutun in olculer or not r.olabilir(Rol.BOYUT):
            continue
        yil_sutunu = r.ana is Rol.ZAMAN and r.birim == "yil"
        n = int(t.deger)
        if not yil_sutunu and (deger_kumeleri is None or n not in deger_kumeleri.get(e.sutun, ())):
            continue
        bas, bit = min(i, e.bas), max(i + 1, e.bit)
        ifade = " ".join(x.yuzey for x in tokenler[bas:bit])
        sonuc.append(RolIpucu(bas, bit, ifade, DEGER_FILTRESI, P_SAYI_DEGER, f"{kalip}: {e.sutun} = {n}", e.sutun, n,
                              op="yil==" if yil_sutunu else None))
        kullanilan_eslesmeler.append(e)
    return sonuc, kullanilan_eslesmeler


def _tek_basina_niteleyici(e: Eslesme, onceki: Eslesme | None, sonraki: Eslesme | None, olculer: set[str],
                           tokenler: list[Token]) -> bool:
    """D3 (Karar a): sütun adının yalnız niteleyici kelimesine benzeyen, yanında aynı sütunun başka parçası
    olmayan kelime sütun rolü almaz: "ayakkabıların" (Ayakkabı Numarası), "siparişlerin" (sipariş zamanı),
    "personel" (PersonelNo). İstisnalar: ölçü sütunu ("satışların toplamı" -> Satış Tutarı, README kuralı) ve
    yan yana parçalar ("doğalgaz tüketimi") ve açık gruplama kalıbı ("müzelere göre", "her müzede": Müze Adı).
    Eşleşme yine durur: tarih sütunu seçimi onu kullanır (taburcu)."""
    from nlu.column_matcher import ANLAM, NITELEYICI
    if e.deger is not None or e.sutun in olculer or any(k.tur not in (NITELEYICI, ANLAM) for k in e.secilen.kanitlar)            or all(k.tur == ANLAM for k in e.secilen.kanitlar):
        return False
    if _kok(_al(tokenler, e.bit)) in ("gore", "bazinda", "basina") or _kok(_al(tokenler, e.bas - 1)) in ("her", "hangi"):
        return False                                   # "müzelere göre", "her müzede", "hangi ay"
    son = tokenler[e.bit - 1]
    if e.bas == 0 and COGUL in son.ek_turleri and ILGI in son.ek_turleri:
        return False                                   # "Müzelerin ortalama ...": niteleyicisiz, her müze için
    onceki_kelime = _al(tokenler, e.bas - 1)
    yalin = e.bit - e.bas == 1 and not tokenler[e.bas].ekler
    if yalin and onceki_kelime is not None and (
            onceki_kelime.tur == SAYI or ascii_katla(onceki_kelime.yuzey).endswith(("an", "en"))):
        return False                                   # "en çok ziyaret edilen 5 müze", "en az ziyaretçi alan müze"
    sutunlari = {a.sutun for a in [e.secilen, *e.alternatifler]}
    for k in (onceki, sonraki):
        if k is not None and k.deger is None and (k.bit == e.bas or k.bas == e.bit):
            if sutunlari & {a.sutun for a in [k.secilen, *k.alternatifler]}:
                return False
    return True


OLUMSUZ_KELIMELER = {"haric", "haricinde", "disinda", "disindaki", "disindakiler", "olmayan", "olmayanlar",
                     "olmayanlarin", "degil"}


def _olumsuzlugu_yay(ipuclari: list[RolIpucu], tokenler: list[Token]) -> None:
    """D10: "Mocha ve Çay dışındaki": olumsuzluk bağlaçla bağlı aynı sütunun önceki değerlerine de geçer."""
    degerler = sorted((r for r in ipuclari if r.rol == DEGER_FILTRESI), key=lambda r: r.bas)
    for a, b in reversed(list(zip(degerler, degerler[1:]))):
        arada = [ascii_katla(x.yuzey) for x in tokenler[a.bit:b.bas]]
        if b.op == "!=" and a.op is None and a.sutun == b.sutun and arada and all(
                k in ("ve", "veya", "ile", ",", "ya", "da") for k in arada):
            a.op = "!="


def _olumsuzla(r: RolIpucu, tokenler: list[Token]) -> RolIpucu:
    """"Elektronik hariç", "metro dışında", "Kart olmayan": değer filtresi tersine döner (!=)."""
    sonraki = _al(tokenler, r.bit)
    if sonraki is None or ascii_katla(sonraki.yuzey) not in OLUMSUZ_KELIMELER:
        return r
    return replace(r, bit=r.bit + 1, ifade=f"{r.ifade} {sonraki.yuzey}", op="!=",
                   kanit=f"{r.kanit}; '{sonraki.yuzey}': hariç tutulur")


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def _kok(t: Token | None) -> str:
    return ascii_katla(t.kok) if t is not None else ""


def _al(t: list[Token], i: int) -> Token | None:
    return t[i] if 0 <= i < len(t) else None


def _hal(ekler: tuple[Ek, ...]) -> str | None:
    """Son hâl eki (ya da -ki); "bölgelerdekilerin" -> ilgi."""
    for e in reversed(ekler):
        if e.tur in (YONELME, BULUNMA, CIKMA, ILGI, KI, "belirtme", "arac"):
            return e.tur
    return None


def _islem_tamlanani(tokenler: list[Token], i: int) -> bool:
    """i'den başlayan iyelik ekli işlem kelimesi: "ortalaması", "toplamı"; "standart sapması" gibi eksiz işlem
    kelimeleriyle başlayan öbekte son kelime iyelikli olmalı."""
    while (t := _al(tokenler, i)) is not None and _islem_kelimesi(t) and not t.ekler:
        i += 1
    t = _al(tokenler, i)
    return _islem_kelimesi(t) and IYELIK in t.ek_turleri


def _islem_kelimesi(t: Token | None) -> bool:
    return t is not None and any(k.tur == ALAN and k.hedef == "islem" for k in t.kayitlar)


def _niteleyicileri_atla(tokenler: list[Token], i: int) -> int:
    """Tamlayan ile tamlanan arasına giren eksiz işlem kelimelerini atlar: "kliniklerin ortalama yatış süresi".
    Ekli işlem kelimesi ("toplamı") tamlananın kendisidir, atlanmaz."""
    while (t := _al(tokenler, i)) is not None and _islem_kelimesi(t) and not t.ekler:
        i += 1
    return i


def _sutun_turu(sutun: str, olculer: set[str], sutun_rolleri: dict[str, SutunRolu]) -> str:
    """'olcu' | 'tarih' | 'kategorik' (Karar 3a)."""
    if sutun in olculer:
        return "olcu"
    r = sutun_rolleri.get(sutun)
    return "tarih" if r is not None and r.ana == Rol.ZAMAN else "kategorik"


def _ipucu(e: Eslesme, rol: str, puan: float, kanit: str) -> RolIpucu:
    deger = e.degerler if e.ek_degerler else e.deger          # Grup 2: birden çok değer -> in
    return RolIpucu(e.bas, e.bit, e.ifade, rol, puan, kanit, e.sutun, deger)


def _tur_ipucu(e: Eslesme, olculer: set[str], sutun_rolleri: dict[str, SutunRolu]) -> RolIpucu:
    if _sutun_turu(e.sutun, olculer, sutun_rolleri) == "olcu":
        return _ipucu(e, OLCU, P_TUR_OLCU, "ek ipucu yok: sayısal sütun")
    if _sutun_turu(e.sutun, olculer, sutun_rolleri) == "tarih":
        return _ipucu(e, BOYUT, P_TUR_BOYUT, "ek ipucu yok: zaman sütunu")
    return _ipucu(e, BOYUT, P_TUR_BOYUT, "ek ipucu yok: kategorik sütun")


# ---------------------------------------------------------------------------
# Sütun ve değer eşleşmeleri
# ---------------------------------------------------------------------------
def _eslesme_ipucu(e: Eslesme, onceki: Eslesme | None, sonraki: Eslesme | None, tokenler: list[Token],
                   olculer: set[str], sutun_rolleri: dict[str, SutunRolu]) -> RolIpucu:
    hal = _hal(e.ekler)
    arkasi = _al(tokenler, e.bit)

    # 1. Değer: kendisi filtredir; ek, ne kadar emin olduğumuzu belirler
    if e.deger is not None:
        if hal == KI:
            return _ipucu(e, DEGER_FILTRESI, P_DAKI, "bulunma + -ki eki (-daki)")
        if hal == BULUNMA:
            return _ipucu(e, DEGER_FILTRESI, P_DE, "bulunma eki (-da)")
        if hal == ILGI:
            return _ipucu(e, DEGER_FILTRESI, P_DEGER_ILGI, "ilgi tamlamasında tamlayan bir değer (-ın)")
        return _ipucu(e, DEGER_FILTRESI, P_DEGER_YALIN, "verideki bir değer")

    # 2. göre / bazında: boyut
    if _kok(arkasi) == "gore":
        if hal == YONELME:
            return _ipucu(e, BOYUT, P_GORE, "yönelme eki + göre")
        if hal is None:
            return _ipucu(e, BOYUT, P_GORE_EKSIZ, "göre (yönelme eki yok)")
    if _kok(arkasi) == "baz" or _kok(arkasi).startswith("bazin"):
        return _ipucu(e, BOYUT, P_BAZINDA, "bazında")

    tur = _sutun_turu(e.sutun, olculer, sutun_rolleri)

    # 3. Tamlayan (ilgi eki): iki kelimeye de bakılır (Karar 2a)
    if hal == ILGI:
        j = _niteleyicileri_atla(tokenler, e.bit)        # "kliniklerin [ortalama] yatış süresi"
        tamlanan = _al(tokenler, j)
        tamlanan_eslesme = sonraki if sonraki is not None and sonraki.bas == j else None
        iyelikli = tamlanan is not None and IYELIK in tamlanan.ek_turleri
        if tamlanan_eslesme is not None or _islem_kelimesi(tamlanan) or iyelikli:
            sayi_kelimesi = _kok(tamlanan) in SAYI_KELIMELERI
            if tur == "olcu":
                return _ipucu(e, OLCU, P_TAMLAYAN_OLCU, "ilgi tamlamasında tamlayan sayısal sütun")
            if sayi_kelimesi and tamlanan_eslesme is None:
                return _ipucu(e, SAYILAN, P_SAYILAN, f"tamlayan kategorik sütun, tamlanan '{tamlanan.yuzey}'")
            if tamlanan_eslesme is not None or iyelikli:
                return _ipucu(e, BOYUT, P_TAMLAYAN_BOYUT, "ilgi tamlamasında tamlayan kategorik sütun")
        if tur == "olcu":
            return _ipucu(e, OLCU, P_ILGI_YALNIZ, "ilgi eki (tamlanan bulunamadı)")

    # 4. Tamlanan (iyelik eki, önünde ilgi ekli tamlayan): "bölgelerin satış tutarı"
    if (IYELIK in [x.tur for x in e.ekler] and onceki is not None
            and _niteleyicileri_atla(tokenler, onceki.bit) == e.bas
            and _hal(onceki.ekler) == ILGI and tur == "olcu"):
        return _ipucu(e, OLCU, P_TAMLANAN_OLCU, f"ilgi tamlamasında tamlanan sayısal sütun ({onceki.ifade})")

    # 4b. Belirtisiz isim tamlaması: eksiz sayısal sütun + iyelik ekli işlem kelimesi ("yaş ortalaması", "satış
    #     tutarı toplamı", "fiyat medyanı", "not standart sapması"). Türkçede ölçüyü söylemenin en yaygın yolu;
    #     ilgi ekli biçimle ("yaşın ortalaması") aynı güveni alır.
    olcek = e.sutun in olcek_sutunlari(sutun_rolleri)
    if (tur == "olcu" or olcek) and hal is None and _islem_tamlanani(tokenler, e.bit):
        return _ipucu(e, OLCU, P_TAMLAYAN_OLCU, f"belirtisiz tamlamada tamlayan sayısal sütun "
                                                f"({_al(tokenler, e.bit).yuzey} ...)")

    # 5. İşlem kelimesinden hemen sonra sayısal sütun: "ortalama satış adedi", "toplam tutar"
    onu = _al(tokenler, e.bas - 1)
    if (tur == "olcu" or olcek) and _islem_kelimesi(onu) and not onu.ekler:
        return _ipucu(e, OLCU, P_ISLEM_SONRASI, f"'{onu.yuzey}' kelimesinden sonra sayısal sütun")

    # 6. Ek ipucu yok: yalnız sütun türü
    return _tur_ipucu(e, olculer, sutun_rolleri)


# ---------------------------------------------------------------------------
# Zaman ifadeleri
# ---------------------------------------------------------------------------
def _zaman_ipucu(z: ZamanIfadesi, tokenler: list[Token]) -> RolIpucu | None:
    ifade = " ".join(t.yuzey for t in tokenler[z.bas:z.bit])
    if z.tur in (AY_ARALIGI, DONEM):                      # ocak-mart arası, ilk yarı, ikinci çeyrek -> ay_in (D8)
        return RolIpucu(z.bas, z.bit, ifade, ZAMAN_FILTRESI, P_ZAMAN_KESIN, "yıl içi dönem / ay aralığı", zaman=z)
    if z.tur == PERIYOT:
        kanit = "-lık eki" if LIK in [e.tur for e in z.ekler] else "periyot kalıbı (göre / her / bazında)"
        return RolIpucu(z.bas, z.bit, ifade, PERIYOT_ROLU, P_PERIYOT, kanit, deger=z.periyot, zaman=z)
    if z.kesin:
        return RolIpucu(z.bas, z.bit, ifade, ZAMAN_FILTRESI, P_ZAMAN_KESIN, "zaman ifadesi", zaman=z)
    if z.tur == ARALIK:
        return RolIpucu(z.bas, z.bit, ifade, ZAMAN_FILTRESI, P_ARALIK_ADAY,
                        "yıl aralığı (sayı aralığı da olabilir)", zaman=z)
    if z.tur == YIL:
        hal = _hal(z.ekler)
        puan, kanit = {
            BULUNMA: (P_YIL_BULUNMA, "yıl sayısı + bulunma eki (-de)"),
            ILGI: (P_YIL_ILGI, "yıl sayısı + ilgi eki (-in)"),
            None: (P_YIL_YALIN, "yalın yıl sayısı"),
        }.get(hal, (P_YIL_DIGER, "yıl sayısı"))
        return RolIpucu(z.bas, z.bit, ifade, ZAMAN_FILTRESI, puan, kanit, zaman=z)
    return RolIpucu(z.bas, z.bit, ifade, ZAMAN_FILTRESI, P_YIL_DIGER, "zaman adayı", zaman=z)


# ---------------------------------------------------------------------------
# Karşılaştırma: sayı + çıkma eki + fazla/az
# ---------------------------------------------------------------------------
def _karsilastirma_kelimesi(t: Token | None) -> str | None:
    """'ust' (üstü/üzeri/geçen/aşan: ek gerekmez), 'alt' (altında/altı), 'buyuk' (fazla/çok: sayıda ya da
    birimde -den gerekir), 'kucuk' (az/küçük) ya da None. Yazılışa da bakılır: "altı" kök bulucuda 6 olur."""
    if t is None:
        return None
    kok, yazi = _kok(t), ascii_katla(t.yuzey)
    if kok in ("ust", "uzer", "uzeri", "yukari") or yazi.startswith(("ustu", "uzeri", "uzerind", "gecen", "asan")):
        return "ust"
    if kok in ("alt", "asagi") or yazi.startswith(("alti", "altind")):
        return "alt"
    if kok in BUYUK_KELIMELERI:
        return "buyuk"
    if kok in KUCUK_KELIMELERI:
        return "kucuk"
    return None


def _karsilastirma_yonu(tokenler: list[Token], i: int) -> tuple[str, int] | None:
    """Sayının ardındaki karşılaştırma: (op, son token). Araya en çok iki birim kelimesi girebilir ("65 yaş
    üstü", "300 TL'den fazla", "5 günden fazla"); "ve" kapsayıcıdır ("4 ve üzeri" >=, "3 ve altı" <=);
    "daha" yok sayılır. fazla/az için sayıda ya da birimde çıkma eki gerekir ("5 kişiden az")."""
    cikma = CIKMA in tokenler[i].ek_turleri
    kapsayici = False
    j = i + 1
    birim = 0
    while (t := _al(tokenler, j)) is not None:
        k = _kok(t)
        if k == "ve" and not kapsayici:
            kapsayici = True
        elif k == "daha":
            pass
        elif (tur := _karsilastirma_kelimesi(t)) is not None:
            if tur in ("buyuk", "kucuk") and not cikma and not (kapsayici and ascii_katla(t.yuzey).startswith("fazla")):
                return None
            buyuk = tur in ("ust", "buyuk")
            op = (">=" if buyuk else "<=") if kapsayici else (">" if buyuk else "<")
            return op, j
        elif t.tur == KELIME and birim < 2 and not kapsayici:
            birim += 1
            cikma = cikma or CIKMA in t.ek_turleri
        else:
            return None
        j += 1
    return None


def _en_az_esigi(tokenler: list[Token], i: int) -> str | None:
    """"en az 15 adet" -> >=, "en fazla 3 gün" -> <= (sayının önünde)."""
    if _kok(_al(tokenler, i - 2)) != "en":
        return None
    return {"az": ">=", "fazla": "<="}.get(_kok(_al(tokenler, i - 1)))


def _karsilastirmalar(tokenler: list[Token], eslesmeler: list[Eslesme], zamanlar: list[ZamanIfadesi],
                      olculer: set[str]) -> list[RolIpucu]:
    zaman_icinde = {i: z for z in zamanlar if z.kesin for i in range(z.bas, z.bit)}
    sonuc = []
    for i, t in enumerate(tokenler):
        if t.tur != SAYI or i in zaman_icinde:
            continue
        if (op := _en_az_esigi(tokenler, i)) is not None:
            bas, son = i - 2, i
            kanit = f"'{tokenler[i - 2].yuzey} {tokenler[i - 1].yuzey}' + sayı"
        elif (yon := _karsilastirma_yonu(tokenler, i)) is not None:
            (op, son), bas = yon, i
            kanit = f"sayı + {tokenler[son].yuzey}"
        else:
            continue
        sutun, nereden = _karsilastirma_sutunu(i, son, eslesmeler, olculer)
        ifade = " ".join(x.yuzey for x in tokenler[bas:son + 1])
        kanit += f"; sütun: {nereden}" if nereden else ""
        sonuc.append(RolIpucu(bas, i + 1, ifade, KARSILASTIRMA, P_KARSILASTIRMA, kanit, sutun, t.deger, op))
    return sonuc


def _karsilastirma_sutunu(i: int, son: int, eslesmeler: list[Eslesme],
                          olculer: set[str]) -> tuple[str | None, str]:
    """Önce sayı ile karşılaştırma kelimesi arasındaki sütun ("65 yaş üstü"), sonra soldaki en yakın ölçü sütunu
    ("satış tutarı 1000'den fazla"), yoksa sağdaki ("1000'den fazla satış"), o da yoksa tablodaki tek ölçü
    (Karar 4a)."""
    aradakiler = [e for e in eslesmeler if e.deger is None and e.sutun in olculer and i < e.bas and e.bit <= son]
    if aradakiler:
        return aradakiler[0].sutun, "aradaki sayısal sütun"
    soldakiler = [e for e in eslesmeler if e.deger is None and e.sutun in olculer
                  and e.bit <= i and i - e.bit < KARSILASTIRMA_PENCERESI]
    if soldakiler:
        return soldakiler[-1].sutun, "soldaki sayısal sütun"
    sagdakiler = [e for e in eslesmeler if e.deger is None and e.sutun in olculer
                  and e.bas > son and e.bas - son <= KARSILASTIRMA_PENCERESI]
    if sagdakiler:
        return sagdakiler[0].sutun, "sağdaki sayısal sütun"
    if len(olculer) == 1:
        return next(iter(olculer)), "tablodaki tek ölçü"
    return None, ""


# ---------------------------------------------------------------------------
# Tek ölçü kuralı (Karar 4a)
# ---------------------------------------------------------------------------
def _tek_olcu(tokenler: list[Token], eslesmeler: list[Eslesme], zamanlar: list[ZamanIfadesi],
              olculer: set[str]) -> list[RolIpucu]:
    """Tabloda tek ölçü sütunu varsa, ölçü konumundaki ama hiçbir sütuna eşleşmeyen kelime ona bağlanır:
    "ziyaretçilerin toplamı", "toplam ziyaretçi", "ziyaretçi sayısı" -> Değer (geniş tablodan gelen sütun).

    Ölçü konumu: ilgi ekli tamlayan, işlem kelimesinden hemen sonra, ya da iyelik ekli işlem kelimesinden
    hemen önce. Sütun adı, değer, işlev ve alan kelimeleri bu kurala girmez."""
    if len(olculer) != 1:
        return []
    olcu = next(iter(olculer))
    dolu = {i for e in eslesmeler for i in range(e.bas, e.bit)} | {i for z in zamanlar for i in range(z.bas, z.bit)}
    sonuc = []
    for i, t in enumerate(tokenler):
        if i in dolu or t.tur != KELIME:
            continue
        if any(k.tur in (SUTUN, DEGER, ISLEV, ALAN) for k in t.kayitlar):
            continue
        onceki, sonraki = _al(tokenler, i - 1), _al(tokenler, i + 1)
        if _hal(t.ekler) == ILGI and (_islem_kelimesi(sonraki) or (sonraki and IYELIK in sonraki.ek_turleri)):
            neden = "ilgi tamlamasında tamlayan"
        elif _islem_kelimesi(onceki) and not onceki.ekler:
            neden = f"'{onceki.yuzey}' kelimesinden sonra"
        elif _islem_kelimesi(sonraki) and IYELIK in sonraki.ek_turleri:
            neden = f"'{sonraki.yuzey}' kelimesinden önce"
        else:
            continue
        sonuc.append(RolIpucu(i, i + 1, t.yuzey, OLCU, P_TEK_OLCU,
                              f"{neden}; sütuna eşleşmedi, tablodaki tek ölçü olduğu için {olcu}", olcu))
    return sonuc
