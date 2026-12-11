"""Sütun rolü kuralı: DENEME (2026-12-11; üretim kodu değişmez). Eski nlu.roles.sutun_rolu'nun önüne istisnalar
eklenir; etkinlestir() eski fonksiyonun yerine geçici olarak bunu koyar (yalnız bu süreçte).

Yeni kurallar (sırayla; eski 1-2. adım, tarih ve sayısal zaman, önce gelir):
  d) Saat: adında hour / saat / hr geçen, 0-23 arası tam sayı, en az 16 farklı değer ve en büyüğü en az 20 olan
     sütun -> zaman (birim "saat", yan: boyut). Ölçü değildir. Süre sütunlarından ("Çalışma Saati" 0-12) ayırmak
     için değer koşulu. Planlayıcıda: tarih sütununda saat bilgisi yoksa "saatlere göre" bu sütunla gruplanır.
  a) Sayım / miktar kalıbı kimlik kelimesinden önce gelir: ad number_of_ / no_of_ / num_ ile başlıyor ya da adda
     count, ct, cnt, sayi(sı), adet, adedi, miktar, total, toplam, amount, tutar geçiyorsa kimlik kelimeleri yok
     sayılır (sütun eski kuralla, kimlik kelimesi olmadan değerlendirilir: sayısal ise ölçü).
  c) Değerler tam olarak 1..N ya da 0..N-1 (tam sayı, hepsi farklı, ardışık, en az 10 değer) ise ad ne olursa olsun
     kimlik. Yalnız "her satırda farklı" olmak kimlik demek değildir.
  b) Türkçe ekli biçimler (numarası, kodu, nosu): eski kural zaten yakalıyor (son kelimeden iyelik eki atılıyor);
     ek kural gerekmedi.
  e) Ad ile veri çelişirse sütun "belirsiz" diye işaretlenir (BELIRSIZ sözlüğü; rol yine atanır, gerekçede yazılır):
     - sayım kalıbı var ama değerler 1..N;
     - kimlik kelimesi var ama değerler ondalıklı sayı;
     - saat adı ve 0-23 tam sayı ama (d)'nin değer koşulu tutmuyor;
     - (f) adı "ad / isim" diyor (name, ad, adı, isim, title...), değerler kod biçimli (sabit uzunlukta, rakamlı;
       "Hat A1"): eski kural kimlik yapıyordu, yeni kural kategori yapar ve belirsiz işaretler. Bu (f) kullanıcının
       listesinde yoktu; deneme tablosunda route_name ile ortaya çıktı.
"""
from __future__ import annotations

import re
from dataclasses import replace

from nlu import roles as R
from nlu.roles import Rol, SutunRolu
from nlu.sozluk import sutun_adi_kelimeleri
from ortak.metin import ascii_katla

ESKI_SUTUN_ROLU = R.sutun_rolu
SAYIM_ONEKLERI = ("number_of_", "no_of_", "num_", "numberof", "noof", "numof")
SAYIM_KELIMELERI = {"count", "ct", "cnt", "sayi", "sayisi", "adet", "adedi", "aded", "miktar", "miktari", "total",
                    "toplam", "toplami", "amount", "tutar", "tutari"}
SAAT_KELIMELERI = {"hour", "saat", "hr"}
AD_KELIMELERI = {"name", "ad", "adi", "isim", "ismi", "title", "baslik", "basligi"}
BELIRSIZ: dict[str, str] = {}


def _kelimeler(ad: str) -> set[str]:
    duz = {ascii_katla(k) for k in re.split(r"[^0-9a-zA-ZçğıöşüÇĞİÖŞÜ]+", ad.lower()) if k}
    return duz | {ascii_katla(k) for k in sutun_adi_kelimeleri(ad)}


def _sade(ad: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", ascii_katla(ad.lower())).strip("_")


def _bir_n(p) -> bool:
    ist = p.istatistik
    return (p.tip == "sayisal" and bool(ist.get("tam_sayi")) and "hepsi_benzersiz" in p.ipuclari
            and ist.get("min") in (0, 1) and p.benzersiz_sayi >= 10
            and ist.get("maks") - ist.get("min") + 1 == p.benzersiz_sayi)


def _kimliksiz(p) -> SutunRolu:
    """Eski kural, adın kimlik kelimeleri çıkarılmış hâliyle (sayım kalıbı kimlik kelimesini geçersiz kılar)."""
    kimlik = R.ad_ipuclari()["kimlik"]
    kalan = [k for k in sutun_adi_kelimeleri(p.ad) if ascii_katla(k) not in kimlik]
    return ESKI_SUTUN_ROLU(replace(p, ad=" ".join(kalan) or "deger"))


def sutun_rolu_yeni(p, ad_ipuclari_kullanilsin: bool = True) -> SutunRolu:
    eski = ESKI_SUTUN_ROLU(p, ad_ipuclari_kullanilsin)
    if not ad_ipuclari_kullanilsin or eski.ana is Rol.ZAMAN:          # tarih ve sayısal zaman (eski 1-2) önce
        return eski
    BELIRSIZ.pop(p.ad, None)
    kel, sade, ist = _kelimeler(p.ad), _sade(p.ad), p.istatistik
    tam = p.tip == "sayisal" and bool(ist.get("tam_sayi"))

    # d) saat
    if kel & SAAT_KELIMELERI and tam and ist.get("min") is not None and 0 <= ist["min"] and ist["maks"] <= 23:
        if p.benzersiz_sayi >= 16 and ist["maks"] >= 20:
            return SutunRolu(Rol.ZAMAN, (Rol.BOYUT,), f"saat (adında saat kelimesi, {p.benzersiz_sayi} farklı değer "
                             f"0-23 arasında)", "saat")
        BELIRSIZ[p.ad] = "adı saat diyor, değerler 0-23 ama günün saatleri gibi yayılmıyor"

    # a) sayım / miktar kalıbı kimlik kelimesinden önce
    if sade.startswith(SAYIM_ONEKLERI) or kel & SAYIM_KELIMELERI:
        if _bir_n(p):
            BELIRSIZ[p.ad] = "adı sayım/miktar diyor, değerler 1..N sıra numarası gibi"
        r = _kimliksiz(p)
        return replace(r, gerekce=r.gerekce + "; sayım/miktar kalıbı kimlik kelimesinden önce")

    # c) 1..N
    if _bir_n(p):
        return SutunRolu(Rol.KIMLIK, (), f"değerler 1..{p.benzersiz_sayi} (sıra numarası)")

    # e/f) adı "ad" diyor, değerler kod biçimli: kimlik kelimesi yoksa kategori, belirsiz
    if (eski.ana is Rol.KIMLIK and p.tip == "metin" and "kod_olabilir" in p.ipuclari and kel & AD_KELIMELERI
            and not kel & R.ad_ipuclari()["kimlik"]):
        BELIRSIZ[p.ad] = "adı ad/isim diyor, değerler kod biçimli"
        return SutunRolu(Rol.BOYUT, (), "metin sütunu (adı ad/isim diyor; değerler kod biçimli: belirsiz)")

    # e) kimlik kelimesi ama ondalıklı sayı
    if eski.ana is Rol.KIMLIK and p.tip == "sayisal" and not ist.get("tam_sayi"):
        BELIRSIZ[p.ad] = "adı kimlik diyor, değerler ondalıklı sayı"
        return _kimliksiz(p)
    return eski


# --- planlayıcı: "saatlere göre", tarihte saat yoksa saat sütunu -------------------------------
def _saatli(df, sutun: str) -> bool:
    import pandas as pd
    s = pd.to_datetime(df[sutun], errors="coerce").dropna()
    return bool(len(s)) and bool(((s.dt.hour != 0) | (s.dt.minute != 0)).any())


def etkinlestir() -> None:
    """Bu süreçte nlu.roles.sutun_rolu yerine yeni kural; planlayıcıda saat gruplaması. Geri alınmaz."""
    from nlu import planner
    R.sutun_rolu = sutun_rolu_yeni
    sinif = next(c for c in vars(planner).values() if isinstance(c, type) and hasattr(c, "_periyot_gruplamasi"))
    eski_pg = sinif._periyot_gruplamasi

    def _periyot_gruplamasi(self, periyot, tarih, boyut):
        if periyot == "saat" and tarih and not _saatli(self.pl.profil.df, tarih) and self._sayisal_zaman("saat"):
            return eski_pg(self, periyot, None, boyut)
        return eski_pg(self, periyot, tarih, boyut)

    sinif._periyot_gruplamasi = _periyot_gruplamasi
