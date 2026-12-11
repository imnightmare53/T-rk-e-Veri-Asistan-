"""Sütun rolü kuralı, SON KURAL SETİ (kullanıcının kararı, 2026-12-11). DENEME: üretim kodu değişmez; etkinlestir()
eski nlu.roles.sutun_rolu'nun yerine bunu koyar (yalnız bu süreçte).

Sıra (rolü ilk tutan kural verir):
  1. Sayı kalıbı -> ölçü (sürüm 2'nin 1. kuralı).
  2. Günün saati -> kategori (sürüm 2'nin 2. kuralı; süre kelimelerine haftalik, gunluk, aylik, yillik, weekly,
     daily, monthly eklendi).
  3. Bugünkü tarih ve sayısal zaman kuralları.
  4. Kimlik: bugünkü kural (bugünkü kelime listesi). İstisna (f): baş kelime name / ad / isim / title (ekli
     biçimleri dahil) ve adda kimlik kelimesi yoksa, kod biçimli değerler kimlik yapmaz: kategori + belirsiz.
  5. Bugünkü diğer kurallar.
Belirsiz (rolü değiştirmez, ölçümde yok sayılır):
  - adda kimlik kelimesiyle birlikte sayı ya da saat kelimesi var ve rol 1. kuraldan gelmedi;
  - rol kimlik, sütunda ondalık değer var;
  - baş kelime saat, 2. kural tutmadı, adda süre kelimesi yok, değerler 23'ü aşmayan tam sayılar;
  - (f) istisnası uygulandı.
"""
from __future__ import annotations

import re
from dataclasses import replace

from nlu import roles as R
from nlu.roles import Rol, SutunRolu
from nlu.sozluk import sutun_adi_kelimeleri
from ortak.metin import ascii_katla

ESKI_SUTUN_ROLU = R.sutun_rolu

SAYI = {"count", "counts", "cnt", "ct", "qty", "quantity", "total", "sum", "amount", "amt", "sayi", "sayisi",
        "sayilari", "sayim", "sayimi", "adet", "adedi", "adetler", "adetleri", "miktar", "miktari", "miktarlar",
        "miktarlari", "toplam", "toplami", "toplamlar", "toplamlari", "tutar", "tutari", "tutarlar", "tutarlari"}
SAAT = {"saat", "saati", "hour"}
SURE = {"sure", "suresi", "duration", "calisma", "mesai", "hours",
        "haftalik", "gunluk", "aylik", "yillik", "weekly", "daily", "monthly"}
AD = {"name", "names", "ad", "adi", "adlari", "isim", "ismi", "isimleri", "title", "titles"}

BELIRSIZ: dict[str, str] = {}
KURAL: dict[str, str] = {}


def _kucuk(s: str) -> str:
    return ascii_katla(s.replace("I", "ı").replace("İ", "i").lower())


def kelimeler(ad: str, parantez: bool = True) -> list[str]:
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


def kimlik_kelimesi(ad: str) -> str | None:
    """Bugünkü kural: bugünkü liste, bugünkü kelime bölme (son kelimeden iyelik eki atılır)."""
    liste = R.ad_ipuclari()["kimlik"]
    return next((ascii_katla(k) for k in sutun_adi_kelimeleri(ad) if ascii_katla(k) in liste), None)


def _tam_en_cok_23(p) -> bool:
    ist = p.istatistik
    return (p.tip == "sayisal" and bool(ist.get("tam_sayi")) and ist.get("min") is not None
            and ist["min"] >= 0 and ist["maks"] <= 23)


def gunun_saati(p) -> bool:
    return (bas_kelime(p.ad) in SAAT and _tam_en_cok_23(p) and p.benzersiz_sayi >= 12
            and not set(kelimeler(p.ad)) & SURE)


def sayi_kalibi(ad: str) -> bool:
    k = kelimeler(ad)
    if "of" in k[1:] and k[k.index("of", 1) - 1] in {"number", "no"} | SAYI:
        return True
    if len(k) >= 2 and k[0] == "num":
        return True
    return bas_kelime(ad) in SAYI


def _rol(p) -> tuple[SutunRolu, str]:
    if p.tip == "sayisal" and sayi_kalibi(p.ad):
        liste = R.ad_ipuclari()["kimlik"]
        kalan = [x for x in sutun_adi_kelimeleri(p.ad) if ascii_katla(x) not in liste]
        r = ESKI_SUTUN_ROLU(replace(p, ad=" ".join(kalan) or "deger"))
        if r.ana is not Rol.OLCU:
            r = SutunRolu(Rol.OLCU, tuple(y for y in (r.ana, *r.yanlar) if y not in (Rol.OLCU, Rol.ZAMAN)),
                          r.gerekce, None, r.yogun, r.olcek)
        return replace(r, gerekce="sayı kalıbı: ölçü (" + r.gerekce + ")"), "1"
    if gunun_saati(p):
        return SutunRolu(Rol.BOYUT, (), f"günün saati ({p.benzersiz_sayi} farklı değer, 0-23)"), "2"
    eski = ESKI_SUTUN_ROLU(p)
    if eski.ana is Rol.ZAMAN:
        return eski, "3"
    if eski.ana is Rol.KIMLIK:
        if kimlik_kelimesi(p.ad) is None and bas_kelime(p.ad) in AD:
            return SutunRolu(Rol.BOYUT, (), "metin sütunu (adı ad/isim diyor; kod biçimli değerler kimlik "
                                            "yapmadı)"), "4f"
        return eski, "4"
    return eski, "5"


def sutun_rolu_son(p, ad_ipuclari_kullanilsin: bool = True) -> SutunRolu:
    if not ad_ipuclari_kullanilsin:
        return ESKI_SUTUN_ROLU(p, False)
    r, kural = _rol(p)
    KURAL[p.ad] = kural
    BELIRSIZ.pop(p.ad, None)
    k = set(kelimeler(p.ad))
    if kural == "4f":
        BELIRSIZ[p.ad] = "adı ad/isim diyor, değerler kod biçimli"
    elif kimlik_kelimesi(p.ad) and k & (SAYI | SAAT) and kural != "1":
        BELIRSIZ[p.ad] = "adda kimlik kelimesiyle birlikte sayı ya da saat kelimesi var"
    elif r.ana is Rol.KIMLIK and p.tip == "sayisal" and not p.istatistik.get("tam_sayi"):
        BELIRSIZ[p.ad] = "rol kimlik ama ondalık değer var"
    elif bas_kelime(p.ad) in SAAT and kural != "2" and not k & SURE and _tam_en_cok_23(p):
        BELIRSIZ[p.ad] = "baş kelime saat ama değerler günün saati koşulunu tutmuyor"
    return r


# --- planlayıcı: "saatlere göre", tarihte saat yoksa günün saati sütunu -----------------------------
def _saat_sutunu(profil) -> str | None:
    return next((ad for ad, sp in profil.sutunlar.items() if gunun_saati(sp)), None)


def _saatsiz(profil, sutun: str | None) -> bool:
    from data.executor import saat_bilgisi_var
    return sutun is None or (sutun in profil.df.columns and not saat_bilgisi_var(profil.df[sutun]))


def etkinlestir() -> None:
    from nlu import planner
    R.sutun_rolu = sutun_rolu_son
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
