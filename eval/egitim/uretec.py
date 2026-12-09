"""Eğitim verisi üreteci (karar 2026-12-09; tasarım eval/egitim/URETEC_TASARIM.md, şema SEMA.md).

Komut şablonlarıyla (komut, plan) çiftleri üretir. Her plan yürütücüde çalıştırılır: hata, filtre sonrası 0 satır,
boş sonuç ya da geçerlilik denetiminin değiştirdiği plan atılır ve sayılır. Komutların ~%25'i gerçek kullanıcı gibi
bozulur (yazım hatası, Türkçe karaktersiz, küçük harf, günlük dil). ~%5 kapsam dışı örneğin hedefi ret biçimidir.

Alan kuralı: taze, doğrulama (ayakkabı, müze), tur 1 ve kilitli küme tabloları girmez; sigorta_hasar yalnız
doğrulamadadır.

    python -m eval.egitim.uretec --cikti <klasör>       # egitim.jsonl, dogrulama_sentetik.jsonl, rapor.txt
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from data.executor import PlanHatasi, calistir
from eval.metrics import tam_plan_ayni
from eval.run_experiments import Calistirici, ornekleri_oku
from nlu.planner import Ayarlar
from nlu.schema import AnalizPlani
from nlu.validator import denetle
from nlu.yerel_model import anilma_sirasi, hedef_metni, kisa_girdi, ret_metni
from ortak.metin import ascii_katla

KOK = Path(__file__).resolve().parents[2]
YASAK_VERI = ("gorulmemis_ayakkabi", "ibb_muze_ziyaretci", "tur1/", "taze", "kilitli")
DOGRULAMA_TABLOLARI = ("egitim/sigorta_hasar.csv",)
GELISTIRME = ("gelistirme_elle.jsonl", "gelistirme_sablon.jsonl")   # kullanıcı, tur 1, kapsam, çoklu girmez
BUGUN = date(2026, 12, 6)
AYLAR = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım",
         "aralık"]


# --- Türkçe ek yardımcıları -----------------------------------------------------------------------------------
def _son_unlu(s: str) -> str:
    for h in reversed(s.lower()):
        if h in "aeıioöuü":
            return h
    return "e"


def bulunma(ad: str) -> str:
    """Ankara -> Ankara'da, İzmir -> İzmir'de, Bursa -> Bursa'da, Kadıköy -> Kadıköy'de, Eskişehir -> Eskişehir'de."""
    sert = ad[-1].lower() in "fstkçşhp"
    unlu = "a" if _son_unlu(ad) in "aıou" else "e"
    return f"{ad}'{'t' if sert else 'd'}{unlu}"


# --- Tablo tanımları ---------------------------------------------------------------------------------------------
@dataclass
class Tablo:
    veri: str
    satir: tuple[str, str, str, str]                 # tekil, çoğul, çoğul ilgi, çoğul bulunma
    olcu: dict[str, tuple[str, str, bool]]           # sütun -> (ad, iyelikli ad, yoğun mu)
    kat: dict[str, tuple[str, str, str, bool]]       # sütun -> (tekil ad, "… göre", iyelikli ad, yer adı mı)
    tarih: str | None = None
    saatli: bool = False
    boole: dict[str, tuple[str, object]] = field(default_factory=dict)   # sütun -> (ifade, değer)
    icerir: dict[str, tuple[str, list[str]]] = field(default_factory=dict)   # sütun -> (ad, kelimeler)
    fiil: str = ""                                   # olay sıfat-fiili: "hafta sonu {gelen} çağrılarda"


T = Tablo
TABLOLAR = [
    T("egitim/otel_konaklama.csv", ("rezervasyon", "rezervasyonlar", "rezervasyonların", "rezervasyonlarda"),
      {"Gecelik Fiyat (TL)": ("gecelik fiyat", "gecelik fiyatı", True),
       "Toplam Tutar (TL)": ("toplam tutar", "toplam tutarı", False),
       "Gece Sayısı": ("gece sayısı", "gece sayısı", False), "Kişi Sayısı": ("kişi sayısı", "kişi sayısı", False)},
      {"Otel": ("otel", "otellere göre", "oteli", False), "Şehir": ("şehir", "şehirlere göre", "şehri", True),
       "Oda Tipi": ("oda tipi", "oda tiplerine göre", "oda tipi", False),
       "Rezervasyon Kanalı": ("kanal", "rezervasyon kanallarına göre", "rezervasyon kanalı", False)},
      "Giriş Tarihi", False, {"İptal": ("iptal edilen", "Evet")}, {"Otel": ("otel adında", ["Palas", "Suites", "Otel"])}),
    T("egitim/online_kurs_kayitlari.csv", ("kayıt", "kayıtlar", "kayıtların", "kayıtlarda"),
      {"ucret_tl": ("ücret", "ücreti", True), "ilerleme_yuzde": ("ilerleme yüzdesi", "ilerleme yüzdesi", True),
       "puan": ("puan", "puanı", True)},
      {"kategori": ("kategori", "kategorilere göre", "kategorisi", False),
       "egitmen": ("eğitmen", "eğitmenlere göre", "eğitmeni", False),
       "seviye": ("seviye", "seviyelere göre", "seviyesi", False), "cihaz": ("cihaz", "cihazlara göre", "cihazı", False),
       "sehir": ("şehir", "şehirlere göre", "şehri", True)},
      "kayit_tarihi", True, {"tamamlandi": ("tamamlanan", "Evet")},
      {"kurs_adi": ("kurs adında", ["Python", "Tasarım", "İngilizce", "Yönetim"])}, "yapılan"),
    T("egitim/spor_salonu_uyelik.csv", ("üye", "üyeler", "üyelerin", "üyelerde"),
      {"MonthlyFee": ("aylık ücret", "aylık ücreti", True), "Age": ("yaş", "yaşı", True),
       "WeeklyVisits": ("haftalık ziyaret sayısı", "haftalık ziyaret sayısı", True)},
      {"MembershipType": ("üyelik tipi", "üyelik tiplerine göre", "üyelik tipi", False),
       "Branch": ("şube", "şubelere göre", "şubesi", True), "Gender": ("cinsiyet", "cinsiyete göre", "cinsiyeti", False)},
      "LastCheckIn", True, {"PersonalTrainer": ("kişisel antrenörü olan", "Yes")}, {}, "giriş yapan"),
    T("egitim/cagri_merkezi.csv", ("çağrı", "çağrılar", "çağrıların", "çağrılarda"),
      {"Bekleme Süresi (sn)": ("bekleme süresi", "bekleme süresi", True),
       "Görüşme Süresi (dk)": ("görüşme süresi", "görüşme süresi", True),
       "Memnuniyet Puanı": ("memnuniyet puanı", "memnuniyet puanı", True)},
      {"Konu": ("konu", "konulara göre", "konusu", False), "Kanal": ("kanal", "kanallara göre", "kanalı", False),
       "Şehir": ("şehir", "şehirlere göre", "şehri", True)},
      "Çağrı Zamanı", True, {"Çözüldü": ("çözülen", "Evet")}, {"Konu": ("konusunda", ["Talebi", "Arıza"])}, "gelen"),
    T("egitim/sigorta_hasar.csv", ("hasar dosyası", "hasar dosyaları", "hasar dosyalarının", "hasar dosyalarında"),
      {"claimed_amount_tl": ("talep tutarı", "talep tutarı", False),
       "paid_amount_tl": ("ödenen tutar", "ödenen tutarı", False),
       "adjuster_days": ("eksper süresi", "eksper süresi", True)},
      {"policy_type": ("poliçe türü", "poliçe türlerine göre", "poliçe türü", False),
       "claim_type": ("hasar türü", "hasar türlerine göre", "hasar türü", False),
       "province": ("il", "illere göre", "ili", True)},
      "incident_date"),
    T("satis.csv", ("satış", "satışlar", "satışların", "satışlarda"),
      {"Satış Tutarı": ("satış tutarı", "satış tutarı", False), "Satış Adedi": ("satış adedi", "satış adedi", False)},
      {"Bölge": ("bölge", "bölgelere göre", "bölgesi", False), "Şehir": ("şehir", "şehirlere göre", "şehri", True),
       "Ürün Kategorisi": ("kategori", "kategorilere göre", "kategorisi", False)},
      "Tarih"),
    T("sentetik_hastane.csv", ("hasta", "hastalar", "hastaların", "hastalarda"),
      {"Tedavi Maliyeti (TL)": ("tedavi maliyeti", "tedavi maliyeti", True),
       "Yatış Süresi (gün)": ("yatış süresi", "yatış süresi", True), "Yaş": ("yaş", "yaşı", True)},
      {"Klinik": ("klinik", "kliniklere göre", "kliniği", False), "İlçe": ("ilçe", "ilçelere göre", "ilçesi", True),
       "Cinsiyet": ("cinsiyet", "cinsiyete göre", "cinsiyeti", False),
       "Sigorta Türü": ("sigorta türü", "sigorta türlerine göre", "sigorta türü", False)},
      "Yatış Tarihi", False, {}, {"Klinik": ("kliniğin adında", ["Hastalıkları", "Cerrahi"])}),
    T("sentetik_ik.xlsx", ("çalışan", "çalışanlar", "çalışanların", "çalışanlarda"),
      {"BrutMaas": ("maaş", "maaşı", True), "PerformansPuani": ("performans puanı", "performans puanı", True),
       "KullanilanIzinGun": ("kullanılan izin günü", "kullanılan izin günü", True)},
      {"Departman": ("departman", "departmanlara göre", "departmanı", False),
       "Unvan": ("unvan", "unvanlara göre", "unvanı", False), "Sehir": ("şehir", "şehirlere göre", "şehri", True)},
      "IseGirisTarihi", False, {}, {"Unvan": ("unvanında", ["Uzman", "Müdür", "Yardımcısı"])}),
    T("sentetik_okul.csv", ("öğrenci kaydı", "öğrenci kayıtları", "öğrencilerin", "öğrencilerde"),
      {"vize_notu": ("vize notu", "vize notu", True), "final_notu": ("final notu", "final notu", True),
       "devamsizlik_gun": ("devamsızlık günü", "devamsızlık günü", True)},
      {"ders": ("ders", "derslere göre", "dersi", False), "sube": ("şube", "şubelere göre", "şubesi", False),
       "cinsiyet": ("cinsiyet", "cinsiyete göre", "cinsiyeti", False)}),
    T("gorulmemis_emlak.csv", ("ilan", "ilanlar", "ilanların", "ilanlarda"),
      {"Fiyat (TL)": ("fiyat", "fiyatı", True), "Brüt m²": ("metrekare", "metrekaresi", True),
       "Bina Yaşı": ("bina yaşı", "bina yaşı", True)},
      {"İlçe": ("ilçe", "ilçelere göre", "ilçesi", True), "Isınma": ("ısınma türü", "ısınma türlerine göre",
                                                                     "ısınma türü", False),
       "Oda Sayısı": ("oda sayısı", "oda sayısına göre", "oda sayısı", False)},
      "İlan Tarihi"),
    T("gorulmemis_kafe.csv", ("sipariş", "siparişler", "siparişlerin", "siparişlerde"),
      {"tutar (₺)": ("tutar", "tutarı", False), "adet": ("adet", "adedi", False), "bahşiş": ("bahşiş", "bahşişi", False)},
      {"şube": ("şube", "şubelere göre", "şubesi", True), "kategori": ("kategori", "kategorilere göre", "kategorisi",
                                                                       False),
       "ödeme yöntemi": ("ödeme yöntemi", "ödeme yöntemlerine göre", "ödeme yöntemi", False)},
      "sipariş zamanı", True, {}, {"ürün": ("ürün adında", ["Kahve", "Çay", "Latte"])}, "verilen"),
    T("gorulmemis_kargo.csv", ("gönderi", "gönderiler", "gönderilerin", "gönderilerde"),
      {"ucret_tl": ("ücret", "ücreti", True), "agirlik_kg": ("ağırlık", "ağırlığı", True),
       "teslim_suresi_saat": ("teslim süresi", "teslim süresi", True)},
      {"firma": ("firma", "firmalara göre", "firması", False), "cikis_sehri": ("çıkış şehri", "çıkış şehirlerine göre",
                                                                             "çıkış şehri", True),
       "durum": ("durum", "durumlara göre", "durumu", False)},
      "cikis_zamani", True, {}, {}, "çıkan"),
    T("gorulmemis_kutuphane.xlsx", ("ödünç kaydı", "ödünç kayıtları", "ödünçlerin", "ödünçlerde"),
      {"SayfaSayisi": ("sayfa sayısı", "sayfa sayısı", True), "GecikmeGun": ("gecikme günü", "gecikme günü", True),
       "GecikmeCezasi": ("gecikme cezası", "gecikme cezası", False)},
      {"KitapTuru": ("kitap türü", "kitap türlerine göre", "kitap türü", False),
       "UyeTipi": ("üye tipi", "üye tiplerine göre", "üye tipi", False), "Sube": ("şube", "şubelere göre", "şubesi", True)},
      "OduncTarihi"),
    T("ibb_dogalgaz_musteri.csv", ("kayıt", "kayıtlar", "kayıtların", "kayıtlarda"),
      {"gaz_tuketimi": ("gaz tüketimi", "gaz tüketimi", False),
       "gaz_abone_sayisi": ("abone sayısı", "abone sayısı", False)},
      {"ilce": ("ilçe", "ilçelere göre", "ilçesi", True), "musteri_tipi": ("müşteri tipi", "müşteri tiplerine göre",
                                                                         "müşteri tipi", False)}),
    T("ibb_dogalgaz_aylik.xlsx", ("kayıt", "kayıtlar", "kayıtların", "kayıtlarda"),
      {"Dogalgaz Tüketim Miktarı (m3)": ("doğalgaz tüketimi", "doğalgaz tüketimi", False)},
      {"İlçe": ("ilçe", "ilçelere göre", "ilçesi", True)}),
    T("ibb_rayli_sistem_2023.csv", ("kayıt", "kayıtlar", "kayıtların", "kayıtlarda"),
      {"passanger_cnt": ("yolcu sayısı", "yolcu sayısı", False), "passage_cnt": ("geçiş sayısı", "geçiş sayısı", False)},
      {"line": ("hat", "hatlara göre", "hattı", False), "town": ("ilçe", "ilçelere göre", "ilçesi", True)}),
]


# --- Şablonlar ---------------------------------------------------------------------------------------------------
@dataclass
class Ornek:
    veri: str
    komut: str
    plan: dict | None          # None: ret
    tur: str                   # dağılım raporu için örnek türü
    ret: str = ""


class Uretec:
    def __init__(self, c: Calistirici, rng: random.Random) -> None:
        self.c, self.rng = c, rng
        self._degerler: dict = {}

    def degerler(self, t: Tablo, sutun: str) -> list:
        k = (t.veri, sutun)
        if k not in self._degerler:
            df = self.c.planlayici(t.veri).profil.df
            self._degerler[k] = [v for v in df[sutun].dropna().value_counts().index[:8]]
        return self._degerler[k]

    # yardımcılar
    def _sec(self, d: dict, n: int = 1):
        return self.rng.sample(list(d), min(n, len(d)))

    def _plan(self, **k) -> dict:
        d = {"islem": "toplam", "olcu": None, "olcu2": None, "boyut": None, "zaman": None, "filtreler": [],
             "siralama": None}
        d.update(k)
        return d

    def filtre(self, t: Tablo, sutun_disi: set[str] = frozenset()) -> tuple[str, list[dict], str] | None:
        """(ifade, filtreler, bağlaç): bağlaç "ilgi" (… olan Xlerin) ya da "bulunma" (…'deki)."""
        r = self.rng.random()
        if t.boole and r < .12:
            s = self.rng.choice(list(t.boole))
            ifade, deger = t.boole[s]
            return ifade, [{"sutun": s, "op": "==", "deger": deger}], "sifat"
        if r < .6:
            adaylar = [s for s in t.kat if s not in sutun_disi]
            if not adaylar:
                return None
            s = self.rng.choice(adaylar)
            tekil, _, iyelik, yer = t.kat[s]
            degerler = [str(v) for v in self.degerler(t, s)]
            if self.rng.random() < .25 and len(degerler) >= 2:
                a, b = self.rng.sample(degerler, 2)
                if yer:
                    return f"{a} ve {bulunma(b)}ki", [{"sutun": s, "op": "in", "deger": [a, b]}], "sifat"
                return f"{iyelik} {a} ya da {b} olan", [{"sutun": s, "op": "in", "deger": [a, b]}], "sifat"
            v = self.rng.choice(degerler)
            if self.rng.random() < .15:
                return f"{iyelik} {v} olmayan", [{"sutun": s, "op": "!=", "deger": v}], "sifat"
            if yer:
                return f"{bulunma(v)}ki", [{"sutun": s, "op": "==", "deger": v}], "sifat"
            return f"{iyelik} {v} olan", [{"sutun": s, "op": "==", "deger": v}], "sifat"
        if r < .82 or not t.tarih:
            s = self.rng.choice(list(t.olcu))
            ad, iyelik, _ = t.olcu[s]
            df = self.c.planlayici(t.veri).profil.df
            esik = float(df[s].dropna().quantile(self.rng.choice([.3, .5, .7])))
            esik = int(round(esik, -1)) if esik > 50 else int(round(esik))
            if self.rng.random() < .6:
                return f"{iyelik} {esik} üzeri olan", [{"sutun": s, "op": ">", "deger": esik}], "sifat"
            return f"{iyelik} {esik} altında olan", [{"sutun": s, "op": "<", "deger": esik}], "sifat"
        df = self.c.planlayici(t.veri).profil.df
        yillar = sorted(df[t.tarih].dropna().dt.year.unique())
        r = self.rng.random()
        if r < .35:
            y = int(self.rng.choice(yillar))
            return f"{y} yılında", [{"sutun": t.tarih, "op": "yil==", "deger": y}], "zarf"
        if r < .75:
            ay = self.rng.randrange(12)
            return f"{AYLAR[ay]} ayında", [{"sutun": t.tarih, "op": "ay==", "deger": ay + 1}], "zarf"
        n = self.rng.choice([2, 3, 6])
        return f"son {n} ayda", [{"sutun": t.tarih, "op": "son_n_ay", "deger": n}], "zarf"

    def _onek(self, t: Tablo, f) -> tuple[str, list[dict]]:
        """Filtre ifadesi + satır adı (çoğul bulunma): "Antalya'daki rezervasyonlarda"."""
        if f is None:
            return "", []
        ifade, filtreler, tur = f
        if tur == "zarf":
            return ifade + " ", filtreler
        return f"{ifade} {t.satir[3]} ", filtreler

    # --- örnek türleri ---
    def toplu(self, t: Tablo, islem: str | None = None, **ek) -> Ornek:
        havuz = list(t.olcu)
        if islem == "toplam":                    # yoğun ölçü (fiyat, yaş, puan) toplanmaz
            havuz = [x for x in havuz if not t.olcu[x][2]] or havuz
        elif islem == "ortalama":
            havuz = [x for x in havuz if t.olcu[x][2]] or havuz
        s = self.rng.choice(havuz)
        ad, iyelik, yogun = t.olcu[s]
        if islem == "toplam" and yogun:          # tabloda toplanabilir ölçü yok
            islem = "ortalama"
        islem = islem or ("ortalama" if yogun else "toplam")
        kelime = {"toplam": ["toplam", "toplam"], "ortalama": ["ortalama", "ort."],
                  "medyan": ["medyan", "ortanca"], "std_sapma": ["standart sapma", "std"],
                  "min": ["en düşük", "minimum"], "maks": ["en yüksek", "maksimum"]}[islem]
        k = self.rng.choice(kelime) if islem not in ("toplam", "ortalama") or self.rng.random() < .15 else kelime[0]
        boyut = None
        gore = ""
        if islem not in ("min", "maks") and self.rng.random() < .55:
            boyut = self.rng.choice(list(t.kat))
            gore = t.kat[boyut][1] + " "
        f = self.filtre(t, {boyut} if boyut else set()) if self.rng.random() < .65 else None
        onek, filtreler = self._onek(t, f)
        if islem in ("medyan", "std_sapma"):
            govde = f"{ad} için {k}" if self.rng.random() < .5 else f"{k} {ad}"
        else:
            govde = f"{k} {ad}"
        siralama = None
        if boyut and self.rng.random() < .35:
            n = self.rng.choice([1, 3, 5])
            yon = self.rng.choice(["azalan", "artan"])
            sira = ("en yüksek" if yon == "azalan" else "en düşük")
            tekil = t.kat[boyut][0]
            komut = f"{onek}{k} {ad} {'değeri ' if islem in ('medyan', 'std_sapma') else ''}{sira} " + \
                    (f"{tekil}" if n == 1 else f"{n} {tekil}")
            siralama = {"yon": yon, "n": n}
        else:
            fiil = self.rng.choice(["", "", " göster", " hesapla", " nedir", " bul"])
            komut = f"{onek}{gore}{govde}{fiil}"
        plan = self._plan(islem=islem, olcu=s, boyut=boyut, filtreler=filtreler, siralama=siralama, **ek)
        return Ornek(t.veri, komut, plan, islem)

    def sayim(self, t: Tablo) -> Ornek:
        boyut = self.rng.choice(list(t.kat)) if self.rng.random() < .5 else None
        f = self.filtre(t, {boyut} if boyut else set()) if (boyut is None or self.rng.random() < .6) else None
        filtreler = f[1] if f else []
        if boyut:
            komut = f"{(f[0] + ' ') if f else ''}{t.kat[boyut][1]} {t.satir[0]} sayısı"
        elif f and f[2] == "zarf":
            komut = self.rng.choice([f"{f[0]} kaç {t.satir[0]} var", f"{f[0]} {t.satir[0]} sayısı"])
        elif f:
            komut = self.rng.choice([f"{f[0]} {t.satir[0]} sayısı", f"{f[0]} kaç {t.satir[0]} var"])
        else:
            komut = f"toplam kaç {t.satir[0]} var"
        return Ornek(t.veri, komut, self._plan(islem="sayim", boyut=boyut, filtreler=filtreler), "sayim")

    def liste(self, t: Tablo) -> Ornek:
        if self.rng.random() < .5:
            s = self.rng.choice(list(t.olcu))
            ad, iyelik, _ = t.olcu[s]
            n = self.rng.choice([3, 5, 10])
            yon = self.rng.choice(["azalan", "artan"])
            sira = "en yüksek" if yon == "azalan" else "en düşük"
            komut = f"{iyelik} {sira} {n} {t.satir[0]}" + self.rng.choice(["", "i listele", " hangileri"])
            if komut.endswith("i listele") and t.satir[0][-1] in "aeıioöuü":
                komut = komut[:-len("i listele")] + "yı listele"
            plan = self._plan(islem="liste", olcu=s, siralama={"yon": yon, "n": n})
        else:
            f = self.filtre(t)
            if f is None or f[2] == "zarf":
                return self.sayim(t)
            belirtme = t.satir[1] + ("ı" if _son_unlu(t.satir[1]) in "aıou" else "i")
            komut = self.rng.choice([f"{f[0]} {belirtme} listele", f"{f[0]} {belirtme} göster", f"{f[0]} {t.satir[1]}"])
            plan = self._plan(islem="liste", filtreler=f[1])
        return Ornek(t.veri, komut, plan, "liste")

    def dagilim(self, t: Tablo) -> Ornek:
        if self.rng.random() < .5:
            b = self.rng.choice(list(t.kat))
            return Ornek(t.veri, f"{t.kat[b][0]} dağılımı", self._plan(islem="dagilim", boyut=b), "dagilim")
        s = self.rng.choice(list(t.olcu))
        return Ornek(t.veri, f"{t.olcu[s][0]} dağılımı" + self.rng.choice(["", " nasıl", "nı göster"]).replace(
            "nı göster", " grafiği"), self._plan(islem="dagilim", olcu=s), "dagilim")

    def egilim(self, t: Tablo) -> Ornek | None:
        if not t.tarih:
            return None
        s = self.rng.choice(list(t.olcu))
        ad = t.olcu[s][0]
        komut = self.rng.choice([f"{ad} zaman içinde nasıl değişti", f"{ad} trendi", f"{ad} eğilimi nasıl"])
        return Ornek(t.veri, komut, self._plan(islem="egilim", olcu=s, zaman={"sutun": t.tarih, "periyot": "ay"}),
                     "egilim")

    def iliski(self, t: Tablo) -> Ornek | None:
        if len(t.olcu) < 2:
            return None
        a, b = self.rng.sample(list(t.olcu), 2)
        kelime = self.rng.choice(["arasındaki ilişki", "arasında ilişki var mı", "arasındaki korelasyon"])
        return Ornek(t.veri, f"{t.olcu[a][0]} ile {t.olcu[b][0]} {kelime}",
                     self._plan(islem="iliski", olcu=b, olcu2=a), "iliski")

    def takvim(self, t: Tablo) -> Ornek | None:
        if not t.tarih:
            return None
        s = self.rng.choice(list(t.olcu))
        ad, _, yogun = t.olcu[s]
        islem = "ortalama" if yogun else "toplam"
        periyot, ifade = self.rng.choice([("ay", "aylık"), ("ay", "aylara göre"), ("hafta", "haftalık"),
                                          ("ceyrek", "çeyreklere göre"), ("yil", "yıllara göre")])
        return Ornek(t.veri, f"{ifade} {islem} {ad}",
                     self._plan(islem=islem, olcu=s, zaman={"sutun": t.tarih, "periyot": periyot}), "takvim")

    def dongusel(self, t: Tablo) -> Ornek | None:
        if not t.tarih:
            return None
        r = self.rng.random()
        s = self.rng.choice(list(t.olcu))
        ad, _, yogun = t.olcu[s]
        islem = "ortalama" if yogun else "toplam"
        if r < .3:
            return Ornek(t.veri, f"haftanın günlerine göre {islem} {ad}",
                         self._plan(islem=islem, olcu=s, zaman={"sutun": t.tarih, "periyot": "haftanin_gunu"}),
                         "dongusel")
        if r < .5:
            return Ornek(t.veri, f"hangi gün en çok {t.satir[0]} var",
                         self._plan(islem="sayim", zaman={"sutun": t.tarih, "periyot": "haftanin_gunu"},
                                    siralama={"yon": "azalan", "n": 1}), "dongusel")
        if r < .75 and t.saatli:
            return Ornek(t.veri, self.rng.choice([f"saatlere göre {t.satir[0]} sayısı",
                                                  f"günün saatlerine göre {t.satir[0]} sayısı"]),
                         self._plan(islem="sayim", zaman={"sutun": t.tarih, "periyot": "saat"}), "dongusel")
        return Ornek(t.veri, f"hangi ayda en yüksek {islem} {ad} görülmüş",
                     self._plan(islem=islem, olcu=s, zaman={"sutun": t.tarih, "periyot": "ay_adi"},
                                siralama={"yon": "azalan", "n": 1}), "dongusel")

    def gun_saat(self, t: Tablo) -> Ornek | None:
        if not t.tarih or not t.saatli:
            return None
        secim = self.rng.choice([("hafta sonu", "gun_in", [6, 7]), ("hafta sonları", "gun_in", [6, 7]),
                                 ("hafta içi", "gun_in", [1, 2, 3, 4, 5]), ("cuma günleri", "gun_in", [5]),
                                 ("pazartesi günleri", "gun_in", [1]), ("cumartesi ve pazar", "gun_in", [6, 7]),
                                 ("akşam 18'den sonra", "saat_arasi", [18, 23]),
                                 ("saat 20'den sonra", "saat_arasi", [20, 23]),
                                 ("öğleden önce", "saat_arasi", [0, 11]), ("saat 10'dan önce", "saat_arasi", [0, 9]),
                                 ("saat 12 ile 14 arasında", "saat_arasi", [12, 14])])
        filtre = [{"sutun": t.tarih, "op": secim[1], "deger": secim[2]}]
        on = f"{secim[0]} {t.fiil + ' ' if t.fiil else ''}"
        if self.rng.random() < .3:
            boyut = self.rng.choice(list(t.kat)) if self.rng.random() < .4 else None
            gore = t.kat[boyut][1] + " " if boyut else ""
            return Ornek(t.veri, f"{on}{t.satir[0]} sayısı {gore}".strip() if not boyut else
                         f"{gore}{on}{t.satir[0]} sayısı",
                         self._plan(islem="sayim", boyut=boyut, filtreler=filtre), "gun_saat")
        s = self.rng.choice(list(t.olcu))
        ad, _, yogun = t.olcu[s]
        islem = "ortalama" if yogun else "toplam"
        boyut = self.rng.choice(list(t.kat)) if self.rng.random() < .35 else None
        gore = t.kat[boyut][1] + " " if boyut else ""
        return Ornek(t.veri, f"{on}{t.satir[3]} {gore}{islem} {ad}",
                     self._plan(islem=islem, olcu=s, boyut=boyut, filtreler=filtre), "gun_saat")

    def ek_olcu(self, t: Tablo) -> Ornek | None:
        yogunlar = [s for s, v in t.olcu.items() if v[2]]
        toplamlar = [s for s, v in t.olcu.items() if not v[2]]
        havuz, islem = (yogunlar, "ortalama") if len(yogunlar) >= 2 else (toplamlar, "toplam")
        if len(havuz) < 2:
            return None
        a, b = self.rng.sample(havuz, 2)
        boyut = self.rng.choice(list(t.kat))
        komut = f"{t.kat[boyut][1]} {islem} {t.olcu[a][0]} ve {t.olcu[b][0]}"
        return Ornek(t.veri, komut, self._plan(islem=islem, olcu=a, ek_olculer=[b], boyut=boyut), "ek_olculer")

    def pay(self, t: Tablo) -> Ornek:
        r = self.rng.random()
        if r < .4:
            boyut = self.rng.choice(list(t.kat))
            komut = self.rng.choice([f"{t.kat[boyut][1]} {t.satir[1]}ın yüzdesi",
                                     f"{t.kat[boyut][1]} {t.satir[0]} payı"])
            komut = komut.replace("ın yüzdesi", "ın yüzdesi" if _son_unlu(t.satir[1]) in "aıou" else "in yüzdesi")
            return Ornek(t.veri, komut, self._plan(islem="sayim", boyut=boyut, pay={"kosul": []}), "pay")
        if r < .65:
            toplamlar = [s for s, v in t.olcu.items() if not v[2]] or list(t.olcu)
            s = self.rng.choice(toplamlar)
            if t.olcu[s][2]:
                return self.pay(t) if self.rng.random() < .5 else self.toplu(t)
            boyut = self.rng.choice(list(t.kat))
            komut = f"{t.kat[boyut][0]} bazında toplam {t.olcu[s][0]} payı"
            return Ornek(t.veri, komut, self._plan(islem="toplam", olcu=s, boyut=boyut, pay={"kosul": []}), "pay")
        f = self.filtre(t)
        if f is None or f[2] == "zarf":
            return self.pay(t)
        komut = f"{f[0]} {t.satir[1]}ın oranı".replace("ın oranı", "ın oranı" if _son_unlu(t.satir[1]) in "aıou"
                                                       else "in oranı")
        return Ornek(t.veri, komut, self._plan(islem="sayim", pay={"kosul": f[1]}), "pay")

    def icerir(self, t: Tablo) -> Ornek | None:
        if not t.icerir:
            return None
        s = self.rng.choice(list(t.icerir))
        ad, kelimeler = t.icerir[s]
        k = self.rng.choice(kelimeler)
        if self.rng.random() < .25:
            return Ornek(t.veri, f"{ad} {k} geçmeyen {t.satir[0]} sayısı",
                         self._plan(islem="sayim", filtreler=[{"sutun": s, "op": "icermez", "deger": k}]), "icerir")
        return Ornek(t.veri, f"{ad} {k} geçen {t.satir[0]} sayısı",
                     self._plan(islem="sayim", filtreler=[{"sutun": s, "op": "icerir", "deger": k}]), "icerir")

    def ret(self, t: Tablo) -> Ornek:
        s = self.rng.choice(list(t.olcu))
        ad = t.olcu[s][0]
        kat = self.rng.choice(list(t.kat))
        v = str(self.rng.choice(self.degerler(t, kat)))
        secim = self.rng.choice([
            ("veri_degistirme", f"{ad} değerlerini %10 artır"),
            ("veri_degistirme", f"{v} olan kayıtları sil"),
            ("veri_degistirme", f"{t.kat[kat][0]} değeri {v} olanları güncelle"),
            ("tahmin", f"gelecek yıl {ad} ne olur"),
            ("tahmin", f"önümüzdeki ay kaç {t.satir[0]} olacak tahmin et"),
            ("tabloda_yok", f"{t.satir[1]}ın telefon numaralarını göster"),
            ("tabloda_yok", f"{t.satir[0]} başına kâr marjı nedir"),
            ("anlamsiz", "bugün hava nasıl"),
            ("anlamsiz", "bana bir fıkra anlat"),
            ("anlamsiz", "merhaba nasılsın"),
        ])
        return Ornek(t.veri, secim[1], None, "ret", ret=secim[0])


# --- gerçek kullanıcı gibi yazım ----------------------------------------------------------------------------------
GUNLUK_ON = ["", "bi ", "acaba ", "şunu bul: ", "lütfen ", "hocam ", "bakar mısın "]
GUNLUK_SON = ["", " lütfen", " ya", " acaba", "?", " bakalım"]


def bozuk_yaz(komut: str, rng: random.Random) -> str:
    """Yazım hatası, Türkçe karaktersiz yazım, küçük harf, günlük dil (bir ya da birkaçı)."""
    k = komut
    if rng.random() < .6:
        k = ascii_katla(k) if rng.random() < .7 else k
    if rng.random() < .7:
        k = k.lower()
    if rng.random() < .5:
        kelimeler = k.split()
        adaylar = [i for i, w in enumerate(kelimeler) if len(w) >= 5 and w.isalpha()]
        if adaylar:
            i = rng.choice(adaylar)
            w = kelimeler[i]
            j = rng.randrange(1, len(w) - 1)
            kelimeler[i] = rng.choice([w[:j] + w[j + 1:], w[:j] + w[j + 1] + w[j] + w[j + 2:]])   # silme / yer değişimi
            k = " ".join(kelimeler)
    if rng.random() < .6:
        k = rng.choice(GUNLUK_ON) + k + rng.choice(GUNLUK_SON)
    return k.strip()


# --- süzgeç -------------------------------------------------------------------------------------------------------
def suz(c: Calistirici, o: Ornek) -> tuple[AnalizPlani | None, str]:
    """(plan, atılma nedeni). Ret örnekleri çalıştırılmaz."""
    if o.plan is None:
        return None, ""
    try:
        plan = AnalizPlani.from_dict(o.plan)
    except (ValueError, KeyError, TypeError) as e:
        return None, f"plan_kurulamadi: {e}"
    pl = c.planlayici(o.veri)
    duz = denetle(plan, pl.roller, pl.profil)
    if not tam_plan_ayni(plan, duz):
        return None, "denetim_degistirdi"
    try:
        s = calistir(pl.profil.df, plan)
    except PlanHatasi as e:
        return None, f"yurutucu_hatasi: {e}"
    except Exception as e:  # noqa: BLE001 — her hata atılma nedenidir
        return None, f"yurutucu_hatasi: {type(e).__name__}"
    if s.satir_sonra == 0:
        return None, "filtre_sonrasi_bos"
    if s.tablo is None or s.tablo.empty or s.tablo.drop(columns=[c_ for c_ in s.tablo.columns
                                                                if s.tablo[c_].dtype == object],
                                                       errors="ignore").isna().all(axis=None):
        return None, "bos_sonuc"
    return plan, ""


# --- dağılım (onaylı tasarım, 2026-12-09) ---------------------------------------------------------------------------
TURLER = {  # tür -> pay (yüzde); toplam ve ortalamadan modele giden işlere pay aktarıldı
    "ek_olculer": 10, "pay": 8, "dongusel": 8, "gun_saat": 6, "ret": 5, "liste": 10,
    "min": 3, "maks": 3, "dagilim": 6, "egilim": 6, "iliski": 6, "medyan": 5, "std_sapma": 5,
    "toplam": 6, "ortalama": 5, "sayim": 8, "takvim": 4, "icerir": 4,
}


KUME_PAYLI = ("ek_olculer", "pay", "dongusel", "gun_saat", "ret")


def destekler(t: Tablo, tur: str) -> bool:
    if tur == "gun_saat":
        return bool(t.tarih and t.saatli)
    if tur in ("dongusel", "egilim", "takvim"):
        return bool(t.tarih)
    if tur == "icerir":
        return bool(t.icerir)
    if tur == "iliski":
        return len(t.olcu) >= 2
    if tur == "ek_olculer":
        yogun = sum(v[2] for v in t.olcu.values())
        return yogun >= 2 or len(t.olcu) - yogun >= 2
    return True


def paylastir(tablolar: list[Tablo], alan_hedef: dict[str, int], n_uret: int, toplam: int) -> dict[str, dict]:
    """Tür hedeflerini bütün üretim üzerinden hesaplar ve yalnız o türü destekleyen tablolara, alan hedefiyle
    orantılı dağıtır (gün/saat yalnız saatli tablolara gider). Ret payı bütün eğitim kümesinin %5'idir. Tablonun
    kalan yeri toplam, ortalama ve sayımla dolar."""
    toplam_pay = sum(TURLER.values())
    kuresel = {tur: round(n_uret * p_ / toplam_pay) for tur, p_ in TURLER.items()}
    for tur in KUME_PAYLI:                       # onaylı paylar bütün eğitim kümesine göre
        kuresel[tur] = round(toplam * TURLER[tur] / 100)
    sonuc = {t.veri: Counter() for t in tablolar}
    for tur, n in kuresel.items():
        uygun = [t for t in tablolar if destekler(t, tur)]
        agirlik = sum(alan_hedef[t.veri] for t in uygun)
        for t in uygun:
            sonuc[t.veri][tur] += round(n * alan_hedef[t.veri] / agirlik)
    for t in tablolar:
        h, d = alan_hedef[t.veri], sonuc[t.veri]
        fazla = sum(d.values()) - h
        dolgu = ["toplam", "ortalama", "sayim"]
        i = 0
        while fazla > 0 and any(d[x] > 0 for x in dolgu):
            x = dolgu[i % 3]
            if d[x] > 0:
                d[x] -= 1
                fazla -= 1
            i += 1
        while fazla > 0:                          # dolgu tükendi: en büyük türden düş
            x = max(d, key=d.get)
            d[x] -= 1
            fazla -= 1
        while fazla < 0:
            d[dolgu[i % 3]] += 1
            fazla += 1
            i += 1
    return {k: dict(v) for k, v in sonuc.items()}


def uret_tur(u: Uretec, t: Tablo, tur: str) -> Ornek | None:
    if tur in ("min", "maks", "medyan", "std_sapma", "toplam", "ortalama"):
        return u.toplu(t, tur)
    return {"ek_olculer": u.ek_olcu, "pay": u.pay, "dongusel": u.dongusel, "gun_saat": u.gun_saat, "ret": u.ret,
            "liste": u.liste, "dagilim": u.dagilim, "egilim": u.egilim, "iliski": u.iliski, "sayim": u.sayim,
            "takvim": u.takvim, "icerir": u.icerir}[tur](t)


def satir(c: Calistirici, veri: str, komut: str, plan: AnalizPlani | None, ret: str, kaynak: str,
          dogrulama: bool, kume: str = "") -> dict:
    pl = c.planlayici(veri)
    mesajlar = kisa_girdi(pl, komut, Path(veri).name)
    d = {"veri": veri, "kaynak": kaynak}
    if dogrulama:
        d.update(kume=kume, komut=komut, messages=mesajlar, sira=anilma_sirasi(pl, komut),
                 tarih_sutunlari=list(pl.tarih_sutunlari))
        if plan is None:
            d["beklenen_ret"] = ret
            d["beklenen"] = None
        else:
            d["beklenen"] = plan.to_dict()
    else:
        mesajlar.append({"role": "assistant", "content": ret_metni(ret) if plan is None else hedef_metni(plan)})
        d["messages"] = mesajlar
    return d


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m eval.egitim.uretec")
    p.add_argument("--cikti", type=Path, required=True)
    p.add_argument("--toplam", type=int, default=2000)
    p.add_argument("--dogrulama-sayisi", type=int, default=100)
    p.add_argument("--bozuk-oran", type=float, default=.25)
    p.add_argument("--tohum", type=int, default=20261209)
    a = p.parse_args(argv)
    rng = random.Random(a.tohum)
    c = Calistirici(Ayarlar(), bugun=BUGUN)
    u = Uretec(c, rng)

    # 1) geliştirme komutları (elle + şablon; doğrulama tabloları hariç)
    egitim: list[dict] = []
    dagilim_alan, dagilim_tur = Counter(), Counter()
    for ad in GELISTIRME:
        for o in ornekleri_oku(KOK / "eval" / "commands" / ad):
            if o.anlamamali or o.beklenen is None or any(y in o.veri for y in YASAK_VERI):
                continue
            egitim.append(satir(c, o.veri, o.komut, o.beklenen, "", f"{ad}:{o.satir}", False))
            dagilim_alan[o.veri] += 1
            dagilim_tur[o.beklenen.islem.value] += 1
    n_gelistirme = len(egitim)

    # 2) üretilmiş örnekler: tür payına göre hedef sayılar, tablolar sırayla (yeni alanlar 200'er)
    egitim_tablolari = [t for t in TABLOLAR if t.veri not in DOGRULAMA_TABLOLARI]
    yeni = [t for t in egitim_tablolari if t.veri.startswith("egitim/")]
    eski = [t for t in egitim_tablolari if not t.veri.startswith("egitim/")]
    n_uret = a.toplam - n_gelistirme
    alan_hedef = {t.veri: 200 for t in yeni}
    kalan = n_uret - sum(alan_hedef.values())
    for i, t in enumerate(eski):
        alan_hedef[t.veri] = kalan // len(eski) + (1 if i < kalan % len(eski) else 0)
    atilan, gorulen = Counter(), set()
    uretilen: list[tuple[Ornek, AnalizPlani | None]] = []
    plan_hedef = paylastir(egitim_tablolari, alan_hedef, n_uret, a.toplam)
    for t in egitim_tablolari:
        hedef = alan_hedef[t.veri]
        tur_hedef = plan_hedef[t.veri]
        alinan = 0
        deneme = 0
        while alinan < hedef and deneme < hedef * 40:
            deneme += 1
            eksik = [tur for tur, n in tur_hedef.items() if n > 0] or list(TURLER)
            tur = rng.choice(eksik)
            o = uret_tur(u, t, tur)
            if o is None:                                  # tablo bu türü desteklemiyor: payı başka türe
                tur_hedef[tur] = 0
                continue
            if rng.random() < a.bozuk_oran:
                o.komut = bozuk_yaz(o.komut, rng)
                o.tur_bozuk = True
            anahtar = (o.veri, o.komut)
            if anahtar in gorulen:
                continue
            plan, neden = suz(c, o)
            if neden:
                atilan[neden.split(":")[0]] += 1
                continue
            gorulen.add(anahtar)
            uretilen.append((o, plan))
            tur_hedef[tur] = max(0, tur_hedef.get(tur, 0) - 1)
            alinan += 1
    for o, plan in uretilen:
        egitim.append(satir(c, o.veri, o.komut, plan, o.ret, f"uretec:{o.tur}", False))
        dagilim_alan[o.veri] += 1
        dagilim_tur[o.tur if o.tur in ("ret",) else (plan.islem.value if plan else o.tur)] += 1
    ozellik = Counter()
    for o, plan in uretilen:
        ozellik[o.tur] += 1
        if plan is not None:
            ozellik["filtreli"] += bool(plan.filtreler)
            ozellik["siralamali"] += plan.siralama is not None
        ozellik["bozuk_yazim"] += getattr(o, "tur_bozuk", False)
    rng.shuffle(egitim)

    # 3) sentetik doğrulama (yalnız doğrulama tabloları)
    dogrulama: list[dict] = []
    atilan_d = Counter()
    for t in [t for t in TABLOLAR if t.veri in DOGRULAMA_TABLOLARI]:
        deneme = 0
        while len(dogrulama) < a.dogrulama_sayisi and deneme < a.dogrulama_sayisi * 40:
            deneme += 1
            o = uret_tur(u, t, rng.choices(list(TURLER), weights=list(TURLER.values()))[0])
            if o is None:
                continue
            if rng.random() < a.bozuk_oran:
                o.komut = bozuk_yaz(o.komut, rng)
            plan, neden = suz(c, o)
            if neden:
                atilan_d[neden.split(":")[0]] += 1
                continue
            dogrulama.append(satir(c, o.veri, o.komut, plan, o.ret, f"uretec:{o.tur}", True, "sentetik"))

    a.cikti.mkdir(parents=True, exist_ok=True)
    for ad, satirlar in (("egitim.jsonl", egitim), ("dogrulama_sentetik.jsonl", dogrulama)):
        with (a.cikti / ad).open("w", encoding="utf-8") as f:
            for d in satirlar:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
    rapor = [f"eğitim örneği: {len(egitim)} (geliştirme komutu {n_gelistirme}, üretilmiş {len(uretilen)})",
             f"sentetik doğrulama: {len(dogrulama)}",
             f"atılan (eğitim): {sum(atilan.values())} -> " + ", ".join(f"{k} {v}" for k, v in atilan.most_common()),
             f"atılan (doğrulama): {sum(atilan_d.values())} -> " + ", ".join(f"{k} {v}" for k, v in
                                                                         atilan_d.most_common()),
             "alanlara göre: " + ", ".join(f"{k} {v}" for k, v in sorted(dagilim_alan.items())),
             "işlem türlerine göre (eğitim, ret dahil): " + ", ".join(f"{k} {v}" for k, v in dagilim_tur.most_common()),
             "üretilmiş örnek türleri: " + ", ".join(f"{k} {v}" for k, v in ozellik.most_common())]
    (a.cikti / "rapor.txt").write_text("\n".join(rapor) + "\n", encoding="utf-8")
    print("\n".join(rapor))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
