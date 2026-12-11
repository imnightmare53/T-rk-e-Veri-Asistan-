"""Sütun rolü kuralı, SÜRÜM 2 (kullanıcının tanımı, 2026-12-11). DENEME: üretim kodu değişmez; etkinlestir() eski
nlu.roles.sutun_rolu'nun yerine bunu koyar (yalnız bu süreçte).

Sıra (rolü ilk tutan kural verir):
  1. Sayı kalıbı -> ölçü ("X of Y" ve X number/no/sayı kelimesi; "num" + kelime ile başlayan ad; baş kelime sayı
     kelimesi).
  2. Günün saati -> kategori (baş kelime saat kelimesi; dolu değerler 0-23 tam sayı; en az 12 farklı değer; adda
     süre kelimesi yok).
  3. Adda kimlik kelimesi ya da kod biçimli değerler -> kimlik (bugünkü kural; liste genişletildi).
  4. Ardışık sayı (1..N ya da 0..N-1, N = satır sayısı > 20, boş yok; adda sayı, zaman, grup kelimesi yok) -> kimlik.
  5. Bugünkü kurallar.
Belirsiz işareti rolü değiştirmez (BELIRSIZ sözlüğü). Ölçümde yok sayılır.

Yorum (tanımda açık değildi, raporda yazılı): 1. kural yalnız sayısal sütunda uygulanır (metin sütun ölçü olmaz).
1. kuralda ölçünün ayrıntısı (yoğun, ölçek, yan grup) bugünkü kuralın, adın kimlik kelimeleri atılmış hâline göre
verdiğidir; ana rol her durumda ölçü.
"""
from __future__ import annotations

import os
import re
from dataclasses import replace

from nlu import roles as R
from nlu.roles import Rol, SutunRolu
from ortak.metin import ascii_katla

ESKI_SUTUN_ROLU = R.sutun_rolu

KIMLIK = {"no", "numara", "id", "kod", "tc", "kimlik", "sicil", "protokol", "number", "code",
          "numarasi", "numaralari", "nosu", "kodu", "kodlari", "kimligi", "kimlikleri", "sicili", "sicilleri",
          "protokolu", "ids", "numbers", "codes", "uuid", "guid", "serial", "ref", "reference", "identifier",
          "identifiers"}
SAYI = {"count", "counts", "cnt", "ct", "qty", "quantity", "total", "sum", "amount", "amt", "sayi", "sayisi",
        "sayilari", "sayim", "sayimi", "adet", "adedi", "adetler", "adetleri", "miktar", "miktari", "miktarlar",
        "miktarlari", "toplam", "toplami", "toplamlar", "toplamlari", "tutar", "tutari", "tutarlar", "tutarlari"}
SAAT = {"saat", "saati", "hour"}
SURE = {"sure", "suresi", "duration", "calisma", "mesai", "hours"}
ZAMAN = {"ay", "month", "hafta", "week", "gun", "day", "yil", "year", "ceyrek", "quarter", "saat", "hour"}
GRUP = {"sinif", "kat", "seviye", "kademe", "grup", "bolum", "derece", "sube", "donem", "blok", "level", "grade"}

# Değişken s2z (TVA_S2Z=1): bugünkü kuralın 1-2. adımı (tarih, sayısal zaman: "Ay No" 1-12) 3. kuraldan önce.
ZAMAN_KIMLIKTEN_ONCE = os.environ.get("TVA_S2Z") == "1"
BELIRSIZ: dict[str, str] = {}
KURAL: dict[str, str] = {}          # sütun -> rolü veren kural ("1".."5"), rapor için


def _kucuk(s: str) -> str:
    return ascii_katla(s.replace("I", "ı").replace("İ", "i").lower())


def kelimeler(ad: str, parantez: bool = True) -> list[str]:
    """Ön işlem: bitişik adlar büyük harften bölünür (OrderID -> order id), Türkçe küçük harf, sadeleştirme,
    harf ve rakam dışındaki her işaretten bölme (boşluk, _, ., -, parantez, kesme dahil)."""
    if not parantez:
        ad = re.sub(r"\([^)]*\)", " ", ad)
    s = re.sub(r"([a-zçğıöşü0-9])([A-ZÇĞİÖŞÜ])", r"\1 \2", ad)
    s = re.sub(r"([A-ZÇĞİÖŞÜ]+)([A-ZÇĞİÖŞÜ][a-zçğıöşü])", r"\1 \2", s)
    return [k for k in re.split(r"[^0-9a-z]+", _kucuk(s)) if k]


def bas_kelime(ad: str) -> str | None:
    k = [x for x in kelimeler(ad, parantez=False) if not x.isdigit()]
    if "of" in k[1:]:
        return k[k.index("of", 1) - 1]
    return k[-1] if k else None


def _tam_0_23(p) -> bool:
    ist = p.istatistik
    return (p.tip == "sayisal" and bool(ist.get("tam_sayi")) and ist.get("min") is not None
            and ist["min"] >= 0 and ist["maks"] <= 23)


def gunun_saati(p) -> bool:
    """2. kural."""
    return (bas_kelime(p.ad) in SAAT and _tam_0_23(p) and p.benzersiz_sayi >= 12
            and not set(kelimeler(p.ad)) & SURE)


def _sayi_kalibi(ad: str) -> bool:
    k = kelimeler(ad)
    if "of" in k[1:] and k[k.index("of", 1) - 1] in {"number", "no"} | SAYI:
        return True
    if len(k) >= 2 and k[0] == "num":
        return True
    return bas_kelime(ad) in SAYI


def _ardisik(p) -> bool:
    ist = p.istatistik
    n = p.benzersiz_sayi
    return (p.tip == "sayisal" and bool(ist.get("tam_sayi")) and p.eksik_sayi == 0 and p.benzersiz_oran == 1.0
            and ist.get("min") in (0, 1) and ist["maks"] - ist["min"] + 1 == n and n > 20
            and not set(kelimeler(p.ad)) & (SAYI | ZAMAN | GRUP))


def _rol(p, ad_ipuclari_kullanilsin: bool = True) -> tuple[SutunRolu, str]:
    k = set(kelimeler(p.ad))
    tekrarli = "hepsi_benzersiz" not in p.ipuclari
    if p.tip == "sayisal" and _sayi_kalibi(p.ad):
        kalan = [x for x in kelimeler(p.ad) if x not in KIMLIK and x not in R.ad_ipuclari()["kimlik"]]
        r = ESKI_SUTUN_ROLU(replace(p, ad=" ".join(kalan) or "deger"))
        if r.ana is not Rol.OLCU:
            r = SutunRolu(Rol.OLCU, tuple(y for y in (r.ana, *r.yanlar) if y not in (Rol.OLCU, Rol.ZAMAN)),
                          r.gerekce, None, r.yogun, r.olcek)
        return replace(r, gerekce="1. kural: sayı kalıbı -> ölçü (" + r.gerekce + ")"), "1"
    if gunun_saati(p):
        return SutunRolu(Rol.BOYUT, (), f"2. kural: günün saati ({p.benzersiz_sayi} farklı değer, 0-23)"), "2"
    eski = ESKI_SUTUN_ROLU(p, ad_ipuclari_kullanilsin)
    if ZAMAN_KIMLIKTEN_ONCE and eski.ana is Rol.ZAMAN:      # değişken "s2z": bugünkü tarih ve sayısal zaman önce
        return replace(eski, gerekce="5. kural (bugünkü zaman, kimlikten önce): " + eski.gerekce), "5"
    kelime = next((x for x in kelimeler(p.ad) if x in KIMLIK), None)
    if kelime or eski.ana is Rol.KIMLIK:
        if eski.ana is Rol.KIMLIK:
            return replace(eski, gerekce="3. kural: " + eski.gerekce), "3"
        return SutunRolu(Rol.KIMLIK, (Rol.BOYUT,) if tekrarli else (), f"3. kural: adında '{kelime}' var"), "3"
    if _ardisik(p):
        return SutunRolu(Rol.KIMLIK, (), f"4. kural: değerler ardışık ({p.istatistik['min']}.."
                         f"{p.istatistik['maks']})"), "4"
    return replace(eski, gerekce="5. kural (bugünkü): " + eski.gerekce), "5"


def sutun_rolu_s2(p, ad_ipuclari_kullanilsin: bool = True) -> SutunRolu:
    if not ad_ipuclari_kullanilsin:
        return ESKI_SUTUN_ROLU(p, False)
    r, kural = _rol(p)
    KURAL[p.ad] = kural
    BELIRSIZ.pop(p.ad, None)
    k = set(kelimeler(p.ad))
    if k & KIMLIK and k & (SAYI | SAAT) and kural != "1":
        BELIRSIZ[p.ad] = "adda kimlik kelimesiyle birlikte sayı ya da saat kelimesi var"
    elif r.ana is Rol.KIMLIK and p.tip == "sayisal" and not p.istatistik.get("tam_sayi"):
        BELIRSIZ[p.ad] = "rol kimlik ama ondalık değer var"
    elif bas_kelime(p.ad) in SAAT and kural != "2" and not k & SURE:
        BELIRSIZ[p.ad] = "baş kelime saat ama değerler günün saati koşulunu tutmuyor"
    return r


# --- planlayıcı: "saatlere göre" ve günün saati filtresi ----------------------------------------------
def _saat_sutunu(profil) -> str | None:
    return next((ad for ad, sp in profil.sutunlar.items() if gunun_saati(sp)), None)


def _saatsiz(profil, sutun: str | None) -> bool:
    from data.executor import saat_bilgisi_var
    return sutun is None or (sutun in profil.df.columns and not saat_bilgisi_var(profil.df[sutun]))


def etkinlestir() -> None:
    """Bu süreçte: yeni rol kuralı; "saatlere göre" tarihte saat yoksa günün saati sütunu; saat_arasi filtresi
    tarihte saat yoksa günün saati sütununda iki karşılaştırma. Geri alınmaz."""
    from nlu import kademeli, planner, validator
    from nlu.schema import Filtre
    R.sutun_rolu = sutun_rolu_s2
    sinif = next(c for c in vars(planner).values() if isinstance(c, type) and hasattr(c, "_periyot_gruplamasi"))
    eski_pg = sinif._periyot_gruplamasi

    def _periyot_gruplamasi(self, periyot, tarih, boyut):
        saat = _saat_sutunu(self.pl.profil) if periyot == "saat" else None
        if saat and _saatsiz(self.pl.profil, tarih):
            if boyut is None or boyut == saat:
                return None, saat, None
            self.uyarilar.append(f"Günün saati gruplaması için {saat} sütunu da seçenek olarak sunuldu.")
            return None, boyut, saat
        return eski_pg(self, periyot, tarih, boyut)

    sinif._periyot_gruplamasi = _periyot_gruplamasi
    eski_denetle = validator.denetle

    def denetle(plan, roller, profil=None):
        if profil is not None and (saat := _saat_sutunu(profil)):
            yeni = []
            for f in plan.filtreler:
                if f.op == "saat_arasi" and _saatsiz(profil, f.sutun):
                    alt, ust = f.deger
                    yeni += [Filtre(saat, ">=", alt), Filtre(saat, "<=", ust)]
                else:
                    yeni.append(f)
            plan = replace(plan, filtreler=yeni) if yeni != plan.filtreler else plan
        return eski_denetle(plan, roller, profil)

    validator.denetle = denetle
    planner.denetle = denetle
    kademeli.denetle = denetle
