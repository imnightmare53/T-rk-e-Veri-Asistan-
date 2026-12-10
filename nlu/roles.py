"""Anlamsal sütun rolü tespiti (Faz 1d): ölçü, boyut, zaman, kimlik.

Her sütun bir ANA rol ve izin verilen YAN roller alır (Karar 1b): `Yıl` ana rolü zaman, yan rolü boyut
("2024'te" filtresi de "yıllara göre" gruplama da çalışır). Her rolün gerekçesi saklanır (açıklama için).

Kurallar (sırayla, ilk uyan kazanır):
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
from dataclasses import dataclass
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
    }


def rolleri_belirle(profiller: dict[str, SutunProfili], ad_ipuclari_kullanilsin: bool = True) -> dict[str, SutunRolu]:
    return {ad: sutun_rolu(p, ad_ipuclari_kullanilsin) for ad, p in profiller.items()}


def sutun_rolu(p: SutunProfili, ad_ipuclari_kullanilsin: bool = True) -> SutunRolu:
    if not ad_ipuclari_kullanilsin:
        rol = {"sayisal": Rol.OLCU, "tarih": Rol.ZAMAN}.get(p.tip, Rol.BOYUT)
        return SutunRolu(rol, (), f"yalnız veri tipi ({p.tip})")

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
