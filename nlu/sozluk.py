"""Veriye duyarlı sözlük (Faz 1a, Katkı 2'nin parçası).

Üç katman:
    1. Veriden otomatik  : sütun adlarının kelimeleri + kategorik sütunların değerleri (her yüklemede kurulur)
    2. Alan sözlüğü      : işlem, zaman, grafik kelimeleri, fiiller, işlev kelimeleri (resources/sozluk.json)
    3. Eşanlamlılar      : ciro -> satış tutarı ... (resources/esanlam.json)

Her kayıt KAYNAĞINI taşır: "istanbul" -> değer:Şehir, "bölge" -> sütun:Bölge, "ortalama" -> alan:islem.
Arama Türkçe karaktersiz yazılışla da çalışır ("sehir" -> Şehir).

Çözümleyici (nlu/stemmer.py) sözlüğü "bu kök biliniyor mu?" sorusu için kullanır;
sütun eşleştirici (Faz 1b) ise kayıtların kaynağını kullanır.
"""
from __future__ import annotations

import difflib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from nlu.stemmer import IYELIK, cozumle
from ortak.metin import ascii_katla, tr_kucuk_harf

if TYPE_CHECKING:
    from data.profiler import VeriProfili
    from nlu.anlamlandirma import Anlamlandirma

KAYNAKLAR = Path(__file__).resolve().parent.parent / "resources"
DEGER_SINIRI = 500          # bundan çok farklı değeri olan metin sütunlarının değerleri alınmaz (serbest metin)

SUTUN, DEGER, ALAN, ISLEV, ESANLAM = "sutun", "deger", "alan", "islev", "esanlam"


@dataclass(frozen=True)
class Kayit:
    tur: str        # SUTUN | DEGER | ALAN | ISLEV | ESANLAM
    hedef: str      # sütun adı (sutun/deger) | kategori (alan: "islem", "zaman"...) | eşanlamın karşılığı
    deger: str | None = None    # yalnızca DEGER: verideki özgün yazılış ("İç Anadolu"), filtre için


class Sozluk:
    def __init__(self) -> None:
        self._tam: dict[str, set[Kayit]] = defaultdict(set)
        self._ascii: dict[str, set[Kayit]] = defaultdict(set)
        self._ascii_yazilan: dict[str, set[Kayit]] = defaultdict(set)   # Türkçe karaktersiz yazılmış kaynaklar
        self.ifadeler: dict[tuple[str, ...], set[Kayit]] = defaultdict(set)   # çok kelimeli (ascii)
        self.sutun_cevirileri: dict[str, tuple[str, ...]] = {}   # İngilizce ad -> Türkçesi: passanger_cnt -> yolcu sayı
        self.sutun_kelimeleri: dict[str, tuple[str, ...]] = {}   # sütun adı -> kökleri ("Satış Tutarı" -> satış, tutar)
        self.sutun_karsiliklari: dict[str, list[tuple[str, ...]]] = {}   # Ö1: modelin Türkçe karşılıkları (kökler)
        self.karsilik_kelimeleri: set[str] = set()   # Ö1: YALNIZ karşılıktan gelen kelimeler (yazım hatası aranmaz)

    # --- ekleme ------------------------------------------------------------
    def ekle(self, kelime: str, kayit: Kayit) -> None:
        kelime = tr_kucuk_harf(kelime)
        self._tam[kelime].add(kayit)
        self._ascii[ascii_katla(kelime)].add(kayit)
        if kelime == ascii_katla(kelime):
            self._ascii_yazilan[kelime].add(kayit)

    def ifade_ekle(self, kelimeler: tuple[str, ...], kayit: Kayit) -> None:
        self.ifadeler[tuple(ascii_katla(k) for k in kelimeler)].add(kayit)

    def birlestir(self, diger: Sozluk) -> Sozluk:
        yeni = Sozluk()
        for kaynak in (self, diger):
            for k, v in kaynak._tam.items():
                yeni._tam[k] |= v
            for k, v in kaynak._ascii.items():
                yeni._ascii[k] |= v
            for k, v in kaynak._ascii_yazilan.items():
                yeni._ascii_yazilan[k] |= v
            for k, v in kaynak.ifadeler.items():
                yeni.ifadeler[k] |= v
            yeni.sutun_kelimeleri.update(kaynak.sutun_kelimeleri)
            yeni.sutun_cevirileri.update(kaynak.sutun_cevirileri)
            yeni.sutun_karsiliklari.update(kaynak.sutun_karsiliklari)
            yeni.karsilik_kelimeleri |= kaynak.karsilik_kelimeleri
        return yeni

    # --- sorgu -------------------------------------------------------------
    def __contains__(self, kelime: object) -> bool:
        if not isinstance(kelime, str):
            return False
        k = tr_kucuk_harf(kelime)
        return k in self._tam or ascii_katla(k) in self._ascii

    def kayitlar(self, kelime: str) -> frozenset[Kayit]:
        """Önce tam yazılış, bulunamazsa Türkçe karaktersiz yazılış. Tam yazılış bulunsa da Türkçe karaktersiz
        yazılmış kaynakların kayıtları eklenir: "yıl" alan sözlüğünde var, ama `yil` sütununu da bulmalı."""
        k = tr_kucuk_harf(kelime)
        if k in self._tam:
            return frozenset(self._tam[k] | self._ascii_yazilan.get(ascii_katla(k), set()))
        return frozenset(self._ascii.get(ascii_katla(k), ()))

    def __len__(self) -> int:
        return len(self._tam) + len(self.ifadeler)

    def kelimeler(self, tur: str | None = None) -> set[str]:
        return {k for k, v in self._tam.items() if tur is None or any(x.tur == tur for x in v)}


# ---------------------------------------------------------------------------
# Katman 2-3: alan sözlüğü ve eşanlamlılar (sabit)
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _alan_verisi() -> dict:
    return json.loads((KAYNAKLAR / "sozluk.json").read_text(encoding="utf-8"))


def islev_kelimeleri() -> frozenset[str]:
    return frozenset(_alan_verisi()["islev"])


def sayi_kelimeleri() -> dict[str, int]:
    return dict(_alan_verisi()["sayilar"])


@lru_cache(maxsize=1)
def alan_sozlugu() -> Sozluk:
    veri = _alan_verisi()
    s = Sozluk()
    for k in veri["islev"]:
        s.ekle(k, Kayit(ISLEV, "islev"))
    for k in veri["sayilar"]:
        s.ekle(k, Kayit(ALAN, "sayi"))
    for kategori, kelimeler in veri["kategoriler"].items():
        for k in kelimeler:
            s.ekle(k, Kayit(ALAN, kategori))
    for k in veri["fiil_kokleri"]:          # sıfat-fiillerin kökü: yapıldığı -> yap
        s.ekle(k, Kayit(ALAN, "fiil"))

    esanlam = json.loads((KAYNAKLAR / "esanlam.json").read_text(encoding="utf-8"))
    for karsilik, esler in esanlam.items():
        kendisi = tuple(sutun_adi_kelimeleri(karsilik))
        if len(kendisi) > 1:          # D5: "satış adedi" bütün olarak da aranır; yoksa "satış" tek başına
            s.ifade_ekle(kendisi, Kayit(ESANLAM, karsilik))   # eş anlamlı olarak "satış tutarı"na giderdi
        for es in esler:
            kelimeler = tuple(sutun_adi_kelimeleri(es))     # tamlama kuralı: "satılan ürün sayısı" -> sayı
            if len(kelimeler) == 1:
                s.ekle(kelimeler[0], Kayit(ESANLAM, karsilik))
            else:
                s.ifade_ekle(kelimeler, Kayit(ESANLAM, karsilik))
    return s


# ---------------------------------------------------------------------------
# Katman 1: veriden otomatik
# ---------------------------------------------------------------------------
def veri_sozlugu(profil: VeriProfili, ingilizce: bool = True, karsiliklar: Anlamlandirma | None = None) -> Sozluk:
    """Yüklenen verinin sütun adları ve kategorik değerlerinden sözlük kurar; alan sözlüğüyle birleştirir.
    ingilizce=False: İngilizce sütun adları çevrilmez (D4 ablasyonu).
    karsiliklar: Ö1 sütun anlamlandırma (nlu/anlamlandirma.py); orijinal adlara EK olarak girer."""
    from data.profiler import METIN

    alan = alan_sozlugu()
    s = Sozluk()
    for ad, sp in profil.sutunlar.items():
        kayit = Kayit(SUTUN, ad)
        kelimeler = sutun_adi_kelimeleri(ad, alan)
        s.sutun_kelimeleri[ad] = tuple(kelimeler)
        for k in kelimeler:
            s.ekle(k, kayit)
        if len(kelimeler) > 1:
            s.ifade_ekle(tuple(kelimeler), kayit)
        ceviri = sutun_adi_cevirisi(ad) if ingilizce else None
        if ceviri:                                           # passanger_cnt -> yolcu sayı
            s.sutun_cevirileri[ad] = tuple(ceviri)
            for k in ceviri:
                s.ekle(k, kayit)
            if len(ceviri) > 1:
                s.ifade_ekle(tuple(ceviri), kayit)

        if sp.tip != METIN or sp.benzersiz_sayi > DEGER_SINIRI:
            continue
        if {"kod_olabilir", "tarih_olabilir", "tamamen_bos"} & set(sp.ipuclari):
            continue
        degerler = [str(d) for d in profil.df[ad].dropna().unique()]
        for deger in degerler:
            kayit = Kayit(DEGER, ad, deger)
            kelimeler = _kelimeler(deger)
            if len(kelimeler) == 1:
                s.ekle(kelimeler[0], kayit)
            elif kelimeler:
                s.ifade_ekle(tuple(kelimeler), kayit)   # "iç anadolu": parçaları tek başına eklenmez
                kok = _iyelik_ayir(kelimeler[-1], alan)
                if kok:                                 # D10: "Yemek Kartı" -> (yemek, kart) da: komuttaki
                    s.ifade_ekle(tuple(kelimeler[:-1]) + (kok,), kayit)   # "kartıyla" köke indirilir
        for kelime, deger in deger_takma_adlari(ad, degerler).items():   # D10: cinsiyet 'K' -> "kız", "kadın"
            s.ekle(kelime, Kayit(DEGER, ad, deger))
    if karsiliklar is not None:
        onceki = set(s._tam)
        _karsiliklari_ekle(s, profil, karsiliklar, alan)
        s.karsilik_kelimeleri = set(s._tam) - onceki
    return alan.birlestir(s)


def _karsiliklari_ekle(s: Sozluk, profil: VeriProfili, a: Anlamlandirma, alan: Sozluk) -> None:
    """Ö1: karşılık Türkçe sütun adı gibi girer ("uyku süresi" -> uyku, süre; ifade olarak da). Tek başına
    alan/işlev kelimesi olan parça ("sayı", "toplam") tek kelime olarak eklenmez; ifadenin içinde kalır."""
    for ad, liste in a.sutunlar.items():
        if ad not in profil.sutunlar:
            continue
        kayit = Kayit(SUTUN, ad)
        for karsilik in liste:
            kelimeler = tuple(sutun_adi_kelimeleri(karsilik, alan))
            if not kelimeler:
                continue
            s.sutun_karsiliklari.setdefault(ad, []).append(kelimeler)
            for k in kelimeler:
                if not any(x.tur in (ALAN, ISLEV) for x in alan.kayitlar(k)):
                    s.ekle(k, kayit)
            if len(kelimeler) > 1:
                s.ifade_ekle(kelimeler, kayit)
    for ad, d in a.degerler.items():
        if ad not in profil.sutunlar:
            continue
        for deger, liste in d.items():
            kayit = Kayit(DEGER, ad, deger)
            for karsilik in liste:
                kelimeler = _kelimeler(karsilik)
                if len(kelimeler) == 1:
                    if not any(x.tur in (ALAN, ISLEV) for x in alan.kayitlar(kelimeler[0])):
                        s.ekle(kelimeler[0], kayit)
                elif kelimeler:
                    s.ifade_ekle(tuple(kelimeler), kayit)
                    kok = _iyelik_ayir(kelimeler[-1], alan)
                    if kok:
                        s.ifade_ekle(tuple(kelimeler[:-1]) + (kok,), kayit)


@lru_cache(maxsize=1)
def esanlam_gruplari() -> dict[str, tuple[str, ...]]:
    """resources/esanlam.json: karşılık -> eş anlamlılar ("satış tutarı" -> ciro, gelir, ...)."""
    veri = json.loads((KAYNAKLAR / "esanlam.json").read_text(encoding="utf-8"))
    return {k: tuple(v) for k, v in veri.items() if not k.startswith("_")}


@lru_cache(maxsize=1)
def _ingilizce() -> dict:
    return json.loads((KAYNAKLAR / "ingilizce.json").read_text(encoding="utf-8"))


def sutun_adi_cevirisi(ad: str) -> list[str] | None:
    """D4: İngilizce sütun adının Türkçe kelimeleri: 'passanger_cnt' -> ['yolcu', 'sayı'], 'line' -> ['hat'].
    Adın BÜTÜN kelimeleri çevrilebiliyorsa döner (Türkçe ya da karışık adlar çevrilmez: 'ogr_no', 'BrutMaas').
    Yazım hatası için yakın yazım (en az 6 harf, benzerlik >= 0,85): 'passanger' -> passenger."""
    veri = _ingilizce()
    sozluk, kisaltma = veri["kelimeler"], veri["kisaltmalar"]
    birimsiz = re.sub(r"[(\[][^)\]]*[)\]]", " ", ad)
    if re.search(r"[çğıöşüÇĞİÖŞÜ]", birimsiz):
        return None                                          # Türkçe karakter: Türkçe ad
    # İngilizce adda büyük I, i'dir (Türkçe küçük harfe çevirme "Id" -> "ıd" yapardı)
    birimsiz = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", birimsiz).replace("I", "i")
    kelimeler = [ascii_katla(k) for k in _kelimeler(birimsiz) if not k.isdigit()]
    if not kelimeler:
        return None
    sonuc = []
    for k in kelimeler:
        k = kisaltma.get(k, k)
        if k not in sozluk and len(k) >= 6:
            yakin = difflib.get_close_matches(k, list(sozluk), n=1, cutoff=0.85)
            k = yakin[0] if yakin else k
        if k not in sozluk:
            return None
        sonuc.append(sozluk[k])
    return sonuc


def sutun_adi_kelimeleri(ad: str, alan: Sozluk | None = None) -> list[str]:
    """Sütun adını köklerine ayırır: 'Satış Tutarı' -> ['satış', 'tutar'], 'satis_tutari' -> ['satis', 'tutar'].

    Türkçe isim tamlamasında ("Satış Tutarı", "Ürün Kategorisi") iyelik eki yalnızca SON kelimede bulunur.
    Bu yüzden yalnızca son kelimeden, yalnızca tek bir iyelik eki ayrılır; diğer kelimeler olduğu gibi kalır
    ("Müşteri No" -> müşteri, "müşter + i" değil).

    Parantez içi (genellikle birim) atılır: "Dogalgaz Tüketim Miktarı (m3)" -> dogalgaz, tüketim, miktar.
    Atılmazsa tamlamanın baş kelimesi yanlışlıkla "m3" olur.
    """
    birimsiz = re.sub(r"[(\[][^)\]]*[)\]]", " ", ad)
    kelimeler = _kelimeler(birimsiz if _kelimeler(birimsiz) else ad, buyuk_harf_bol=True)
    if len(kelimeler) > 1:
        kok = _iyelik_ayir(kelimeler[-1], alan or frozenset())
        if kok:
            kelimeler[-1] = kok
    return kelimeler


def _iyelik_ayir(kelime: str, alan) -> str | None:
    """Kelimede tek bir iyelik eki varsa kökü döndürür: 'tutarı' -> 'tutar', 'kategorisi' -> 'kategori'.

    Türkçe karaktersiz yazılışta ünlü uyumu bozulur ('tutari': tutar + i?). Bu durumda son ünlünün
    Türkçe karşılıkları (ı, i, u, ü) denenir: 'tutarı' çözülür, kök yine karaktersiz döndürülür: 'tutar'.
    """
    adaylar = [kelime]
    if ascii_katla(kelime) == kelime and kelime[-1] == "i":
        adaylar += [kelime[:-1] + u for u in "ıuü"]
    for aday in adaylar:
        iyelikli = [c for c in cozumle(aday, alan) if c.ek_turleri == (IYELIK,)]
        if iyelikli:
            kok = iyelikli[0].kok
            return kok if aday == kelime else ascii_katla(kok)
    return None


def _kelimeler(metin: str, buyuk_harf_bol: bool = False) -> list[str]:
    """Metni kelimelere ayırır. buyuk_harf_bol: 'SatisTutari' -> ['satis', 'tutari']."""
    if buyuk_harf_bol:
        metin = re.sub(r"(?<=[a-zçğıöşü])(?=[A-ZÇĞİÖŞÜ])", " ", metin)
    return [tr_kucuk_harf(k) for k in re.findall(r"[^\W_]+", metin)]


# D10 (dış paket KS 10): kodlu değerlerin takma adları
@lru_cache(maxsize=1)
def _takma_ad_gruplari() -> list[dict]:
    return json.loads((KAYNAKLAR / "deger_takma_adlari.json").read_text(encoding="utf-8"))["gruplar"]


def deger_takma_adlari(sutun: str, degerler: list[str]) -> dict[str, str]:
    """{komuttaki kelime: verideki değer}. Sütunun adı grubun sütun kelimelerinden birini içermeli ve
    her grup sütunda tam bir değere karşılık gelmeli (cinsiyet K/E ya da Kadın/Erkek)."""
    ad_kelimeleri = {ascii_katla(k) for k in _kelimeler(sutun, buyuk_harf_bol=True)}
    sonuc: dict[str, str] = {}
    for kural in _takma_ad_gruplari():
        if not ad_kelimeleri & {ascii_katla(k) for k in kural["sutun"]}:
            continue
        for grup in kural["degerler"]:
            grup_k = {tr_kucuk_harf(g) for g in grup}
            karsilik = [d for d in degerler if tr_kucuk_harf(d) in grup_k]
            if len(karsilik) != 1:
                continue
            for kelime in grup:
                if len(kelime) >= 3 and tr_kucuk_harf(kelime) != tr_kucuk_harf(karsilik[0]):
                    sonuc[tr_kucuk_harf(kelime)] = karsilik[0]
    return sonuc
