"""Hâl eki -> plan rolü çıkarımı (Faz 1c) — Katkı 1, projenin ana yöntemsel katkısı.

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

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nlu.normalizer import KELIME, SAYI, Token
from nlu.roles import Rol, SutunRolu
from nlu.sozluk import ALAN, DEGER, ISLEV, SUTUN
from nlu.stemmer import BULUNMA, CIKMA, ILGI, IYELIK, KI, LIK, YONELME, Ek
from nlu.zaman import AY_ARALIGI, ARALIK, PERIYOT, YIL, ZamanIfadesi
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
P_TAMLAYAN_OLCU = 0.9        # satışların toplamı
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
    op: str | None = None          # karşılaştırma: ">" | "<"
    zaman: ZamanIfadesi | None = None


# ---------------------------------------------------------------------------
def olcu_sutunlari(sutun_rolleri: dict[str, SutunRolu]) -> set[str]:
    """Ana rolü ölçü olan sütunlar (Faz 1d, nlu/roles.py)."""
    return {ad for ad, r in sutun_rolleri.items() if r.ana == Rol.OLCU}


def rolleri_cikar(tokenler: list[Token], eslesmeler: list[Eslesme], zamanlar: list[ZamanIfadesi],
                  sutun_rolleri: dict[str, SutunRolu], ekler_kullanilsin: bool = True) -> list[RolIpucu]:
    """Her sütun/değer eşleşmesi ve zaman ifadesi için en güçlü rol ipucunu, ayrıca karşılaştırma filtrelerini
    ve tek ölçü kuralının bağladığı kelimeleri döndürür. Sonuç komuttaki sıraya göredir."""
    olculer = olcu_sutunlari(sutun_rolleri)
    ipuclari: list[RolIpucu] = []
    if not ekler_kullanilsin:
        ipuclari = [_tur_ipucu(e, olculer, sutun_rolleri) for e in eslesmeler if e.deger is None]
        ipuclari += [RolIpucu(e.bas, e.bit, e.ifade, DEGER_FILTRESI, P_DEGER_YALIN, "verideki bir değer",
                              e.sutun, e.deger) for e in eslesmeler if e.deger is not None]
        # Zaman ifadeleri ayrı bir bileşenden (1a) gelir ve kalır; yalnız 1c'nin ek ayrımları kapanır:
        # her ifade aynı puanla zamandır ("2024'te" = "2024"; "2024'ten fazla" de zaman sayılır)
        for z in zamanlar:
            ifade = " ".join(t.yuzey for t in tokenler[z.bas:z.bit])
            if z.tur == PERIYOT:
                ipuclari.append(RolIpucu(z.bas, z.bit, ifade, PERIYOT_ROLU, P_TUR_ZAMAN, "zaman ifadesi (ek yok sayıldı)",
                                         deger=z.periyot, zaman=z))
            elif z.tur != AY_ARALIGI:
                ipuclari.append(RolIpucu(z.bas, z.bit, ifade, ZAMAN_FILTRESI, P_TUR_ZAMAN,
                                         "zaman ifadesi (ek yok sayıldı)", zaman=z))
        return sorted(ipuclari, key=lambda r: (r.bas, r.bit))

    karsilastirmalar = _karsilastirmalar(tokenler, eslesmeler, zamanlar, olculer)
    karsilastirma_yerleri = {(r.bas, r.bit) for r in karsilastirmalar}
    ipuclari += karsilastirmalar
    for z in zamanlar:
        if (z.bas, z.bit) not in karsilastirma_yerleri and (r := _zaman_ipucu(z, tokenler)):
            ipuclari.append(r)
    for i, e in enumerate(eslesmeler):
        sonraki = eslesmeler[i + 1] if i + 1 < len(eslesmeler) else None
        onceki = eslesmeler[i - 1] if i > 0 else None
        ipuclari.append(_eslesme_ipucu(e, onceki, sonraki, tokenler, olculer, sutun_rolleri))
    ipuclari += _tek_olcu(tokenler, eslesmeler, zamanlar, olculer)
    return sorted(ipuclari, key=lambda r: (r.bas, r.bit))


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
    return RolIpucu(e.bas, e.bit, e.ifade, rol, puan, kanit, e.sutun, e.deger)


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

    # 5. İşlem kelimesinden hemen sonra sayısal sütun: "ortalama satış adedi", "toplam tutar"
    onu = _al(tokenler, e.bas - 1)
    if tur == "olcu" and _islem_kelimesi(onu) and not onu.ekler:
        return _ipucu(e, OLCU, P_ISLEM_SONRASI, f"'{onu.yuzey}' kelimesinden sonra sayısal sütun")

    # 6. Ek ipucu yok: yalnız sütun türü
    return _tur_ipucu(e, olculer, sutun_rolleri)


# ---------------------------------------------------------------------------
# Zaman ifadeleri
# ---------------------------------------------------------------------------
def _zaman_ipucu(z: ZamanIfadesi, tokenler: list[Token]) -> RolIpucu | None:
    ifade = " ".join(t.yuzey for t in tokenler[z.bas:z.bit])
    if z.tur == AY_ARALIGI:
        return None                                       # şemada karşılığı yok (ROADMAP)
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
def _karsilastirma_yonu(tokenler: list[Token], i: int) -> tuple[str, int] | None:
    """Sayının ardında (araya 'daha' girebilir) fazla/az kelimesi var mı? (op, son token)."""
    j = i + 1
    if _kok(_al(tokenler, j)) == "daha":
        j += 1
    kok = _kok(_al(tokenler, j))
    if kok in BUYUK_KELIMELERI:
        return ">", j
    if kok in KUCUK_KELIMELERI:
        return "<", j
    return None


def _karsilastirmalar(tokenler: list[Token], eslesmeler: list[Eslesme], zamanlar: list[ZamanIfadesi],
                      olculer: set[str]) -> list[RolIpucu]:
    zaman_icinde = {i: z for z in zamanlar if z.kesin for i in range(z.bas, z.bit)}
    sonuc = []
    for i, t in enumerate(tokenler):
        if t.tur != SAYI or CIKMA not in t.ek_turleri or i in zaman_icinde:
            continue
        yon = _karsilastirma_yonu(tokenler, i)
        if yon is None:
            continue
        op, son = yon
        sutun, nereden = _karsilastirma_sutunu(i, son, eslesmeler, olculer)
        ifade = " ".join(x.yuzey for x in tokenler[i:son + 1])
        kanit = f"sayı + çıkma eki (-den) + {tokenler[son].yuzey}" + (f"; sütun: {nereden}" if nereden else "")
        sonuc.append(RolIpucu(i, i + 1, ifade, KARSILASTIRMA, P_KARSILASTIRMA, kanit, sutun, t.deger, op))
    return sonuc


def _karsilastirma_sutunu(i: int, son: int, eslesmeler: list[Eslesme],
                          olculer: set[str]) -> tuple[str | None, str]:
    """Önce soldaki en yakın ölçü sütunu ("satış tutarı 1000'den fazla"), yoksa sağdaki ("1000'den fazla
    satış"), o da yoksa tablodaki tek ölçü (Karar 4a)."""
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
