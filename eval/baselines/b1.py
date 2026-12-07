"""B1 karşılaştırma yöntemi: anahtar kelimeye dayalı basit kural sistemi.

"Bir günde yazılabilecek ilk sistem". Önerilen yöntemden farkı (Karar 2026-12-07, 1b 2a):
  - Ek ayırmaz, hâl ekinden rol çıkarmaz, eş anlam / İngilizce sözlük / anlam modeli yok, geçerlilik denetimi yok.
  - nlu/ paketinden hiçbir şey kullanmaz; yalnız veri profilinden sütun türlerini ve değerleri alır.

Kurallar:
  1. Komut küçük harfe çevrilir, harf/rakam dışı her şeyden bölünür ("İstanbul'daki" -> "istanbul", "daki").
  2. İşlem: anahtar kelime listesi; bulunamazsa toplam.
  3. Sütun: adındaki her kelime, komuttaki bir kelimenin başında geçiyorsa bulunmuş sayılır
     ("bölge" ⊂ "bölgelere"). Sayısal sütun -> ölçü, metin sütunu -> boyut.
  4. Filtre (1b): metin sütunlarının değerlerinden biri komutta geçiyorsa  sütun == değer (birden çoksa in);
     4 haneli yıl geçiyorsa ilk tarih sütununda yil==.
  5. Zaman: "aylık", "yıllara göre" gibi periyot kelimeleri + ilk tarih sütunu.
  6. Sıralama: "en çok / en fazla / en yüksek" azalan, "en az / en düşük" artan; komuttaki sayı n, yoksa 1.
"""
from __future__ import annotations

import re

from data.profiler import VeriProfili
from nlu.planner import PlanSonucu  # yalnız sonuç kabı (ölçüm betiği aynı arayüzü bekler)
from nlu.schema import AnalizPlani, Filtre, Islem, Periyot, Siralama, Zaman
from ortak.metin import tr_kucuk_harf

# Kelimenin BAŞI eşleşir: "toplamı", "ortalamasını" da yakalanır (ek bilgisi yok, düz önek).
ISLEM_KELIMELERI: list[tuple[str, Islem]] = [
    ("ortalama", Islem.ORTALAMA),
    ("toplam", Islem.TOPLAM),
    ("kaç", Islem.SAYIM),
    ("sayısı", Islem.SAYIM),
    ("sayi", Islem.SAYIM),
    ("adet", Islem.SAYIM),
    ("minimum", Islem.MIN),
    ("maksimum", Islem.MAKS),
    ("dağılım", Islem.DAGILIM),
    ("ilişki", Islem.ILISKI),
    ("listele", Islem.LISTE),
]
PERIYOT_KELIMELERI: list[tuple[str, Periyot]] = [
    ("günlük", Periyot.GUN), ("günlere", Periyot.GUN),
    ("haftalık", Periyot.HAFTA), ("haftalara", Periyot.HAFTA),
    ("aylık", Periyot.AY), ("aylara", Periyot.AY),
    ("çeyrek", Periyot.CEYREK),
    ("yıllık", Periyot.YIL), ("yıllara", Periyot.YIL),
]
AZALAN = [("en", "çok"), ("en", "fazla"), ("en", "yüksek"), ("en", "büyük"), ("en", "iyi")]
ARTAN = [("en", "az"), ("en", "düşük"), ("en", "küçük"), ("en", "kötü")]
DEGER_SINIRI = 200   # bu kadar farklı değerden fazlası olan metin sütununun değerleri filtre için taranmaz


def kelimeler(metin: str) -> list[str]:
    return [k for k in re.split(r"[^0-9a-zçğıöşü]+", tr_kucuk_harf(metin)) if k]


def _gecer(aranan: list[str], komut: list[str]) -> int | None:
    """aranan kelime dizisi komutta art arda, her biri bir kelimenin başı olarak geçiyorsa başlangıç sırası."""
    for i in range(len(komut) - len(aranan) + 1):
        if all(komut[i + j].startswith(a) for j, a in enumerate(aranan)):
            return i
    return None


def _ardisik(komut: list[str], ciftler: list[tuple[str, str]]) -> bool:
    return any(a == x and b == y for a, b in zip(komut, komut[1:]) for x, y in ciftler)


class B1Planlayici:
    """Planlayici ile aynı arayüz: .profil ve .planla(komut) -> PlanSonucu."""

    def __init__(self, profil: VeriProfili) -> None:
        self.profil = profil
        self.sayisal = [ad for ad, s in profil.sutunlar.items() if s.tip == "sayisal"]
        self.metin = [ad for ad, s in profil.sutunlar.items() if s.tip in ("metin", "mantiksal")]
        self.tarih = [ad for ad, s in profil.sutunlar.items() if s.tip == "tarih"]
        self.adlar = {ad: kelimeler(ad) for ad in profil.sutunlar}
        self.degerler: dict[str, list[tuple[list[str], object]]] = {}
        for ad in self.metin:
            if profil.sutunlar[ad].benzersiz_sayi <= DEGER_SINIRI:
                self.degerler[ad] = [(kelimeler(str(d)), d) for d in profil.df[ad].dropna().unique()
                                     if kelimeler(str(d))]

    def planla(self, komut: str) -> PlanSonucu:
        k = kelimeler(komut)

        islem = next((i for anahtar, i in ISLEM_KELIMELERI if any(x.startswith(anahtar) for x in k)), None)

        # Sütunlar: komuttaki sırasına göre
        bulunan = sorted(((sira, ad) for ad, parca in self.adlar.items()
                          if parca and (sira := _gecer(parca, k)) is not None))
        olculer = [ad for _, ad in bulunan if ad in self.sayisal]
        boyutlar = [ad for _, ad in bulunan if ad in self.metin]

        # Filtreler: değerler ve yıl
        filtreler: list[Filtre] = []
        for ad, liste in self.degerler.items():
            eslesen = [d for parca, d in liste if _gecer(parca, k) is not None]
            if len(eslesen) == 1:
                filtreler.append(Filtre(ad, "==", eslesen[0]))
            elif eslesen:
                filtreler.append(Filtre(ad, "in", eslesen))
        filtre_sutunlari = {f.sutun for f in filtreler}
        boyutlar = [b for b in boyutlar if b not in filtre_sutunlari]
        yillar = [int(x) for x in k if re.fullmatch(r"(19|20)\d\d", x)]
        if yillar and self.tarih:
            filtreler.append(Filtre(self.tarih[0], "yil==", yillar[0]) if len(yillar) == 1
                             else Filtre(self.tarih[0], "yil_in", yillar))

        periyot = next((p for anahtar, p in PERIYOT_KELIMELERI if any(x.startswith(anahtar) for x in k)), None)
        zaman = Zaman(self.tarih[0], periyot) if periyot and self.tarih else None

        siralama = None
        if _ardisik(k, AZALAN) or _ardisik(k, ARTAN):
            sayi = next((int(x) for x in k if x.isdigit() and int(x) not in yillar and 0 < int(x) < 1000), 1)
            siralama = Siralama("azalan" if _ardisik(k, AZALAN) else "artan", sayi)

        if not (olculer or boyutlar or filtreler or zaman):
            return PlanSonucu(None, anlasilmadi=True, mesaj="B1: komutta sütun ya da değer bulunamadı")

        olcu = olculer[0] if olculer else None
        if islem is None:
            islem = Islem.TOPLAM
        if islem is Islem.ILISKI:
            if len(olculer) < 2:
                islem = Islem.TOPLAM
        if islem in (Islem.TOPLAM, Islem.ORTALAMA, Islem.MIN, Islem.MAKS, Islem.DAGILIM) and olcu is None:
            islem = Islem.SAYIM
        if islem is Islem.SAYIM:
            olcu = None

        plan = AnalizPlani(
            islem=islem,
            olcu=olcu,
            olcu2=olculer[1] if islem is Islem.ILISKI else None,
            boyut=boyutlar[0] if boyutlar else None,
            zaman=zaman,
            filtreler=filtreler,
            siralama=siralama,
        )
        return PlanSonucu(plan)
