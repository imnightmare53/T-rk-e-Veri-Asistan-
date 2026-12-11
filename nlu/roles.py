"""Anlamsal sütun rolü tespiti (Faz 1d): ölçü, boyut, zaman, kimlik.

Her sütun bir ANA rol ve izin verilen YAN roller alır (Karar 1b): `Yıl` ana rolü zaman, yan rolü boyut
("2024'te" filtresi de "yıllara göre" gruplama da çalışır). Her rolün gerekçesi saklanır (açıklama için).

Son kural seti (2026-12-11, eval/rol_deneme/RAPOR.md; SEMA.md "Sütun rolleri"). Bugünkü kuralların önüne:
    S1. sayısal + sayı kalıbı (baş kelime sayı kelimesi; "number/no of X"; "num X")   -> ölçü
         (adında kimlik kelimesi olsa da: No_of_Reviews, "Kod Sayısı"; customer_number değil)
    S2. baş kelime saat + 0-23 tam sayı + en az 12 farklı değer + adda süre kelimesi yok -> kategori (günün saati)
Kimlik kuralına (3) istisna: baş kelimesi ad/isim olan (name, adı, title...) ve adında kimlik kelimesi olmayan
sütunu kod biçimli değerler kimlik yapmaz ("route_name": Hat A1) -> kategori, belirsiz.
Belirsiz işareti (SutunRolu.belirsiz) rolü değiştirmez; arayüz tablo yüklenirken bir kez sorar. Ölçümde yok sayılır.

Bugünkü kurallar (sırayla, ilk uyan kazanır):
    1. tarih tipi                                              -> zaman
    2. sayısal + adında zaman kelimesi + değerler uygun (4a)   -> zaman (yan: boyut)
         yıl: 1900-2100 · ay: 1-12 · çeyrek: 1-4 · hafta: 1-53, en az 40 farklı · gün: 1-31, en az 28 farklı
         (gün/hafta süre birimi de olabilir: "izin günü" 0-25 zaman değildir)
    3. adında kimlik kelimesi (no, kod, id...) ya da kod biçimli metin (3a)   -> kimlik
         (yan: boyut, değerleri tekrar ediyorsa: `ilce_kodu` ile gruplanabilir)
         Değerlerin hepsinin farklı olması tek başına yetmez: `Satış Tutarı` kimlik değildir.
    4. mantıksal tip ya da yalnız 0/1 değerli sayısal          -> boyut
    5. metin                                                   -> boyut
    6. sayısal + adında boyut kelimesi (sınıf, kat...) + az değer (2a)   -> boyut (yan: ölçü)
    7. sayısal                                                 -> ölçü (yan: boyut, en çok 12 farklı değer varsa)

Yoğun ölçü (hata analizi KS 4, RISKLER 11): adında fiyat, puan, not, yaş, oran... geçen ölçüler toplanmaz;
işlem söylenmemişse ortalama alınır, toplam istenirse uyarılır (SutunRolu.yogun).

Ad ipuçları resources/sutun_rolleri.json'dadır. Ablasyon (--no-roles): ad_ipuclari=False ile yalnız veri tipine
bakılır (sayısal -> ölçü, tarih -> zaman, diğerleri -> boyut).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from enum import Enum
from functools import lru_cache
from typing import TYPE_CHECKING

from nlu.sozluk import KAYNAKLAR, sutun_adi_kelimeleri
from ortak.metin import ascii_katla

if TYPE_CHECKING:
    from data.profiler import SutunProfili


class Rol(str, Enum):
    OLCU = "olcu"
    BOYUT = "boyut"
    ZAMAN = "zaman"
    KIMLIK = "kimlik"


@dataclass(frozen=True)
class SutunRolu:
    ana: Rol
    yanlar: tuple[Rol, ...] = ()
    gerekce: str = ""
    birim: str | None = None        # sayısal zaman sütununun birimi: "yil" | "ay" | "ceyrek" | "hafta" | "gun"
    yogun: bool = False             # toplanması anlamsız ölçü: fiyat, puan, yaş, oran (KS 4)
    olcek: bool = False             # ölçek (karar 2026-12-10, B): az değerli tam sayı; ölçü de grup da olur
    gunun_saati: bool = False       # 0-23 saat sütunu (S2): tarihte saat yoksa "saatlere göre" bununla gruplanır
    belirsiz: str | None = None     # ad ile veri çelişiyor (gerekçe); rolü değiştirmez, ölçümde yok sayılır

    def olabilir(self, rol: Rol) -> bool:
        return rol == self.ana or rol in self.yanlar


AZ_DEGER = 12            # bundan az farklı değerli sayısal sütun gruplanabilir (yan rol boyut)
OLCEK_EN_COK = 10        # ölçek: değerleri tam sayı, en çok bu kadar farklı değer (SEMA.md "Sütun rolleri")
BOYUT_EN_COK = 20        # adı boyut diyen sayısal sütunun en çok farklı değeri ("sınıf" 1-4)
# Zaman birimi: (en küçük, en büyük, en az farklı değer)
ZAMAN_ARALIKLARI = {"yil": (1900, 2100, 1), "ay": (1, 12, 1), "ceyrek": (1, 4, 1),
                    "hafta": (1, 53, 40), "gun": (1, 31, 28)}
_BIRIM_ADI = {"yil": "yıl", "ay": "ay", "ceyrek": "çeyrek", "hafta": "hafta", "gun": "gün"}


@lru_cache(maxsize=1)
def ad_ipuclari() -> dict:
    with open(KAYNAKLAR / "sutun_rolleri.json", encoding="utf-8") as f:
        veri = json.load(f)
    return {
        "kimlik": frozenset(veri["kimlik"]),
        "zaman": {kelime: birim for birim, kelimeler in veri["zaman"].items() for kelime in kelimeler},
        "boyut": frozenset(veri["boyut"]),
        "yogun": frozenset(veri.get("yogun", ())),
        "sayi": frozenset(veri["sayi"]),
        "saat": frozenset(veri["saat"]),
        "sure": frozenset(veri["sure"]),
        "ad": frozenset(veri["ad"]),
    }


def rolleri_belirle(profiller: dict[str, SutunProfili], ad_ipuclari_kullanilsin: bool = True) -> dict[str, SutunRolu]:
    return {ad: sutun_rolu(p, ad_ipuclari_kullanilsin) for ad, p in profiller.items()}


def sutun_rolu(p: SutunProfili, ad_ipuclari_kullanilsin: bool = True) -> SutunRolu:
    if not ad_ipuclari_kullanilsin:
        rol = {"sayisal": Rol.OLCU, "tarih": Rol.ZAMAN}.get(p.tip, Rol.BOYUT)
        return SutunRolu(rol, (), f"yalnız veri tipi ({p.tip})")
    rol, kural = _son_kural(p)
    return replace(rol, belirsiz=_belirsiz(p, rol, kural))


# --- son kural seti (2026-12-11) ------------------------------------------------------------------------
def ad_kelimeleri(ad: str, parantez: bool = True) -> list[str]:
    """Ön işlem: bitişik adlar büyük harften bölünür (OrderID -> order, id), Türkçe küçük harf, Türkçe karaktersiz,
    harf ve rakam dışındaki her işaretten bölünür. İyelik eki atılmaz (bugünkü kimlik kuralı atar)."""
    if not parantez:
        ad = re.sub(r"\([^)]*\)", " ", ad)
    s = re.sub(r"([a-zçğıöşü0-9])([A-ZÇĞİÖŞÜ])", r"\1 \2", ad)
    s = re.sub(r"([A-ZÇĞİÖŞÜ]+)([A-ZÇĞİÖŞÜ][a-zçğıöşü])", r"\1 \2", s)
    s = ascii_katla(s.replace("I", "ı").replace("İ", "i").lower())
    return [k for k in re.split(r"[^0-9a-z]+", s) if k]


def bas_kelime(ad: str) -> str | None:
    """Parantez içi ve sayılar atıldıktan sonra kalan son kelime; "X of Y" kalıbında X (hour_of_day -> hour)."""
    k = [x for x in ad_kelimeleri(ad, parantez=False) if not x.isdigit()]
    if "of" in k[1:]:
        return k[k.index("of", 1) - 1]
    return k[-1] if k else None


def sayi_kalibi(ad: str) -> bool:
    sayi = ad_ipuclari()["sayi"]
    k = ad_kelimeleri(ad)
    if "of" in k[1:] and k[k.index("of", 1) - 1] in {"number", "no"} | sayi:
        return True
    if len(k) >= 2 and k[0] == "num":
        return True
    return bas_kelime(ad) in sayi


def _tam_en_cok_23(p: SutunProfili) -> bool:
    ist = p.istatistik
    return (p.tip == "sayisal" and bool(ist.get("tam_sayi")) and ist.get("min") is not None
            and ist["min"] >= 0 and ist["maks"] <= 23)


def gunun_saati(p: SutunProfili) -> bool:
    ipucu = ad_ipuclari()
    return (bas_kelime(p.ad) in ipucu["saat"] and _tam_en_cok_23(p) and p.benzersiz_sayi >= 12
            and not set(ad_kelimeleri(p.ad)) & ipucu["sure"])


def kimlik_kelimesi(ad: str) -> str | None:
    """Bugünkü kimlik kuralının kelimesi (bugünkü liste; son kelimeden iyelik eki atılır)."""
    liste = ad_ipuclari()["kimlik"]
    return next((k for k in (ascii_katla(x) for x in sutun_adi_kelimeleri(ad)) if k in liste), None)


def _son_kural(p: SutunProfili) -> tuple[SutunRolu, str]:
    """(rol, rolü veren kural): "sayi" | "saat" | "ad" | "bugunku"."""
    if p.tip == "sayisal" and sayi_kalibi(p.ad):
        liste = ad_ipuclari()["kimlik"]
        kalan = [x for x in sutun_adi_kelimeleri(p.ad) if ascii_katla(x) not in liste]
        r = _bugunku_rol(replace(p, ad=" ".join(kalan) or "deger"))
        if r.ana is not Rol.OLCU:
            r = SutunRolu(Rol.OLCU, tuple(y for y in (r.ana, *r.yanlar) if y not in (Rol.OLCU, Rol.ZAMAN)),
                          r.gerekce, None, r.yogun, r.olcek)
        return replace(r, gerekce="sayı kalıbı: ölçü (" + r.gerekce + ")"), "sayi"
    if gunun_saati(p):
        return SutunRolu(Rol.BOYUT, (), f"günün saati ({p.benzersiz_sayi} farklı değer, 0-23)",
                         gunun_saati=True), "saat"
    r = _bugunku_rol(p)
    if r.ana is Rol.KIMLIK and kimlik_kelimesi(p.ad) is None and bas_kelime(p.ad) in ad_ipuclari()["ad"]:
        return SutunRolu(Rol.BOYUT, (), "metin sütunu (adı ad/isim diyor; kod biçimli değerler kimlik yapmadı)"), "ad"
    return r, "bugunku"


def _belirsiz(p: SutunProfili, rol: SutunRolu, kural: str) -> str | None:
    ipucu = ad_ipuclari()
    k = set(ad_kelimeleri(p.ad))
    if kural == "ad":
        return "adı ad/isim diyor, değerler kod biçimli"
    if kimlik_kelimesi(p.ad) and k & (ipucu["sayi"] | ipucu["saat"]) and kural != "sayi":
        return "adda kimlik kelimesiyle birlikte sayı ya da saat kelimesi var"
    if rol.ana is Rol.KIMLIK and p.tip == "sayisal" and not p.istatistik.get("tam_sayi"):
        return "rol kimlik ama ondalık değer var"
    if bas_kelime(p.ad) in ipucu["saat"] and kural != "saat" and not k & ipucu["sure"] and _tam_en_cok_23(p):
        return "baş kelime saat ama değerler günün saati gibi yayılmıyor"
    return None


def _bugunku_rol(p: SutunProfili) -> SutunRolu:
    """Son kural setinden önceki kurallar (1-7), değişmeden."""
    ipucu = ad_ipuclari()
    kelimeler = [ascii_katla(k) for k in sutun_adi_kelimeleri(p.ad)]
    tekrarli = "hepsi_benzersiz" not in p.ipuclari

    # 1. tarih
    if p.tip == "tarih":
        return SutunRolu(Rol.ZAMAN, (), "tarih sütunu")

    # 2. sayısal zaman: ad + değer aralığı
    if p.tip == "sayisal":
        for k in kelimeler:
            birim = ipucu["zaman"].get(k)
            if birim and _aralikta(p, birim):
                return SutunRolu(Rol.ZAMAN, (Rol.BOYUT,),
                                 f"adında '{k}' var, değerler {_BIRIM_ADI[birim]} aralığında", birim)

    # 3. kimlik
    kimlik_kelimesi = next((k for k in kelimeler if k in ipucu["kimlik"]), None)
    if kimlik_kelimesi or (p.tip == "metin" and "kod_olabilir" in p.ipuclari):
        gerekce = f"adında '{kimlik_kelimesi}' var" if kimlik_kelimesi else "sabit uzunlukta kod biçimli değerler"
        return SutunRolu(Rol.KIMLIK, (Rol.BOYUT,) if tekrarli else (), gerekce)

    # 4-5. mantıksal, 0/1, metin
    if p.tip == "mantiksal" or "ikili_olabilir" in p.ipuclari:
        return SutunRolu(Rol.BOYUT, (), "iki değerli (evet/hayır) sütun")
    if p.tip != "sayisal":
        return SutunRolu(Rol.BOYUT, (), "metin sütunu")

    # 6-7. sayısal
    boyut_kelimesi = next((k for k in kelimeler if k in ipucu["boyut"]), None)
    yogun_kelimesi = next((k for k in kelimeler if k in ipucu["yogun"]), None)
    yogun_not = f"; adında '{yogun_kelimesi}' var: toplanmaz" if yogun_kelimesi else ""
    # Ölçek (karar 2026-12-10, B): az değerli tam sayı sütunu ölçü de grup da olur. Adında grup kelimesi varsa
    # ("sınıf", "level") ipucusuz grup gibi davranır (ana rol boyut); işlem kelimesi ya da sayı karşılaştırması
    # ölçü yapar (nlu/case_roles.py). Grup kelimesi yoksa ana rol ölçü (eskisi gibi).
    if p.istatistik.get("tam_sayi") and boyut_kelimesi and p.benzersiz_sayi <= BOYUT_EN_COK:
        return SutunRolu(Rol.BOYUT, (Rol.OLCU,), f"ölçek (adında '{boyut_kelimesi}' var, {p.benzersiz_sayi} farklı "
                         f"tam sayı)", olcek=True)
    if p.istatistik.get("tam_sayi") and p.benzersiz_sayi <= OLCEK_EN_COK:
        return SutunRolu(Rol.OLCU, (Rol.BOYUT,), f"ölçek ({p.benzersiz_sayi} farklı tam sayı)" + yogun_not,
                         yogun=yogun_kelimesi is not None, olcek=True)
    if boyut_kelimesi and p.benzersiz_sayi <= BOYUT_EN_COK:
        return SutunRolu(Rol.BOYUT, (Rol.OLCU,), f"adında '{boyut_kelimesi}' var, {p.benzersiz_sayi} farklı değer")
    if p.benzersiz_sayi <= AZ_DEGER:
        return SutunRolu(Rol.OLCU, (Rol.BOYUT,), f"sayısal sütun ({p.benzersiz_sayi} farklı değer: gruplanabilir)"
                         + yogun_not, yogun=yogun_kelimesi is not None)
    return SutunRolu(Rol.OLCU, (), "sayısal sütun" + yogun_not, yogun=yogun_kelimesi is not None)


def _aralikta(p: SutunProfili, birim: str) -> bool:
    alt, ust, en_az = ZAMAN_ARALIKLARI[birim]
    ist = p.istatistik
    if not ist.get("tam_sayi") or ist.get("min") is None:
        return False
    return alt <= ist["min"] and ist["maks"] <= ust and p.benzersiz_sayi >= en_az
