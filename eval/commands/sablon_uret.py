"""Geliştirme kümesinin şablon bölümünü üretir (Faz 2, adım 2).

    python -m eval.commands.sablon_uret            # eval/commands/gelistirme_sablon.jsonl

Her veri kümesi için sütunların çekimli biçimleri ELLE yazılmıştır (otomatik ek üretimi yanlış çekim üretirse
şablonu ölçmüş oluruz). Beklenen plan komutla birlikte, sistem çalıştırılmadan üretilir. Üretim belirlidir
(sabit tohum). Bu bölüm sistemin bildiği kalıplardan oluşur: sonucu "kolay alt küme" olarak okunmalıdır;
asıl gösterge elle yazılan ve dışarıdan toplanan komutlardır.

Etiket kuralları (README'dekilere ek): sıralamasız listede `olcu` yazılmaz; sayısal yıl sütununda yıl filtresi
`yil==`, ay sütununda `==`; "aylara/yıllara göre" sayısal zaman sütununda `boyut` olur (Karar 4a).
"""
from __future__ import annotations

import json
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent.parent
CIKTI = KOK / "eval" / "commands" / "gelistirme_sablon.jsonl"
TOHUM = 20261206


@dataclass
class Olcu:
    sutun: str
    yalin: str          # "satış tutarı"
    ilgi: str           # "satış tutarının"


@dataclass
class Boyut:
    sutun: str
    yonelme: str        # "bölgelere" (göre)
    ilgi: str | None    # "bölgelerin"
    tekil: str | None   # "şehir" (en yüksek 5 şehir)
    her: str | None     # "her bölgede"


@dataclass
class Deger:
    sutun: str
    deger: object
    bulunma: str        # "İstanbul'daki"


@dataclass
class Esik:
    sutun: str
    yalin: str          # ölçünün yalın adı
    sayi: int
    cikma: str          # "10000'den"


@dataclass
class Veri:
    dosya: str
    olculer: list[Olcu]
    boyutlar: list[Boyut]
    degerler: list[Deger] = field(default_factory=list)
    tarih: str | None = None            # tarih türünde sütun (yil==, ay==, periyot)
    yil_sutunu: str | None = None       # sayısal yıl sütunu
    ay_sutunu: str | None = None        # sayısal ay sütunu
    yillar: list[int] = field(default_factory=list)
    sayim_adi: str | None = None        # "satış" -> "kaç satış var"
    esikler: list[Esik] = field(default_factory=list)


VERILER = [
    Veri("satis.csv",
         [Olcu("Satış Tutarı", "satış tutarı", "satış tutarının"), Olcu("Satış Adedi", "satış adedi", "satış adedinin")],
         [Boyut("Bölge", "bölgelere", "bölgelerin", "bölge", "her bölgede"),
          Boyut("Şehir", "şehirlere", "şehirlerin", "şehir", "her şehirde"),
          Boyut("Ürün Kategorisi", "ürün kategorilerine", "ürün kategorilerinin", "ürün kategorisi",
                "her ürün kategorisinde")],
         [Deger("Şehir", "Ankara", "Ankara'daki"), Deger("Bölge", "Ege", "Ege bölgesindeki"),
          Deger("Ürün Kategorisi", "Elektronik", "elektronik kategorisindeki")],
         tarih="Tarih", yillar=[2023, 2024], sayim_adi="satış",
         esikler=[Esik("Satış Tutarı", "satış tutarı", 10000, "10000'den")]),
    Veri("sentetik_hastane.csv",
         [Olcu("Tedavi Maliyeti (TL)", "tedavi maliyeti", "tedavi maliyetinin"),
          Olcu("Yatış Süresi (gün)", "yatış süresi", "yatış süresinin"), Olcu("Yaş", "yaş", "yaşın")],
         [Boyut("Klinik", "kliniklere", "kliniklerin", "klinik", "her klinikte"),
          Boyut("İlçe", "ilçelere", "ilçelerin", "ilçe", "her ilçede"),
          Boyut("Sigorta Türü", "sigorta türlerine", "sigorta türlerinin", "sigorta türü", "her sigorta türünde"),
          Boyut("Cinsiyet", "cinsiyete", None, None, None)],
         [Deger("Klinik", "Kardiyoloji", "kardiyoloji kliniğindeki"), Deger("İlçe", "Akçaabat", "Akçaabat'taki")],
         tarih="Yatış Tarihi", yillar=[2024], sayim_adi="hasta",
         esikler=[Esik("Tedavi Maliyeti (TL)", "tedavi maliyeti", 20000, "20000'den"),
                  Esik("Yatış Süresi (gün)", "yatış süresi", 7, "7'den")]),
    Veri("sentetik_ik.xlsx",
         [Olcu("BrutMaas", "brüt maaş", "brüt maaşın"), Olcu("PerformansPuani", "performans puanı", "performans puanının"),
          Olcu("KullanilanIzinGun", "kullanılan izin günü", "kullanılan izin gününün")],
         [Boyut("Departman", "departmanlara", "departmanların", "departman", "her departmanda"),
          Boyut("Sehir", "şehirlere", "şehirlerin", "şehir", "her şehirde"),
          Boyut("Unvan", "unvanlara", "unvanların", "unvan", None),
          Boyut("CalismaSekli", "çalışma şekline", None, None, None)],
         [Deger("Departman", "Muhasebe", "muhasebe departmanındaki"), Deger("Sehir", "Ankara", "Ankara'daki")],
         sayim_adi="personel",
         esikler=[Esik("BrutMaas", "brüt maaş", 60000, "60000'den")]),
    Veri("sentetik_okul.csv",
         [Olcu("vize_notu", "vize notu", "vize notunun"), Olcu("final_notu", "final notu", "final notunun"),
          Olcu("devamsizlik_gun", "devamsızlık günü", "devamsızlık gününün")],
         [Boyut("ders", "derslere", "derslerin", "ders", "her derste"),
          Boyut("sinif", "sınıflara", "sınıfların", "sınıf", "her sınıfta"),
          Boyut("sube", "şubelere", "şubelerin", "şube", "her şubede"),
          Boyut("cinsiyet", "cinsiyete", None, None, None)],
         [Deger("ders", "Matematik", "matematik dersindeki"), Deger("sube", "A", "A şubesindeki")],
         sayim_adi="kayıt",
         esikler=[Esik("final_notu", "final notu", 50, "50'den")]),
    Veri("ibb_muze_ziyaretci.xlsx",
         [Olcu("Değer", "ziyaretçi sayısı", "ziyaretçi sayısının")],
         [Boyut("Müze Adı", "müzelere", "müzelerin", "müze", "her müzede")],
         [Deger("Müze Adı", "Atatürk Müzesi", "Atatürk Müzesi'ndeki")],
         yil_sutunu="Yıl", yillar=[2023, 2024],
         esikler=[Esik("Değer", "ziyaretçi sayısı", 50000, "50000'den")]),
    Veri("ibb_dogalgaz_aylik.xlsx",
         [Olcu("Dogalgaz Tüketim Miktarı (m3)", "doğalgaz tüketimi", "doğalgaz tüketiminin")],
         [Boyut("İlçe", "ilçelere", "ilçelerin", "ilçe", "her ilçede")],
         [Deger("İlçe", "KADIKÖY", "Kadıköy'deki"), Deger("İlçe", "ÜSKÜDAR", "Üsküdar'daki")],
         yil_sutunu="Yıl", ay_sutunu="Ay No", yillar=[2018, 2020]),
    Veri("ibb_dogalgaz_musteri.csv",
         [Olcu("gaz_abone_sayisi", "abone sayısı", "abone sayısının"),
          Olcu("gaz_kullanici_sayisi", "kullanıcı sayısı", "kullanıcı sayısının"),
          Olcu("gaz_tuketimi", "gaz tüketimi", "gaz tüketiminin")],
         [Boyut("ilce", "ilçelere", "ilçelerin", "ilçe", "her ilçede"),
          Boyut("musteri_tipi", "müşteri tiplerine", "müşteri tiplerinin", "müşteri tipi", "her müşteri tipinde")],
         [Deger("ilce", "Adalar", "Adalar'daki"), Deger("ilce", "Beşiktaş", "Beşiktaş'taki")],
         yil_sutunu="yil", yillar=[2015, 2019]),
    Veri("ibb_rayli_sistem_2023.csv",
         [Olcu("passanger_cnt", "yolcu sayısı", "yolcu sayısının"), Olcu("passage_cnt", "geçiş sayısı", "geçiş sayısının")],
         [Boyut("line", "hatlara", "hatların", "hat", "her hatta"),
          Boyut("town", "ilçelere", "ilçelerin", "ilçe", "her ilçede"),
          Boyut("station_name", "istasyonlara", "istasyonların", "istasyon", "her istasyonda")],
         [Deger("town", "Kadıköy", "Kadıköy'deki"), Deger("town", "Şişli", "Şişli'deki")],
         ay_sutunu="transaction_month"),
]

AYLAR = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"]


def plan(islem, olcu=None, olcu2=None, boyut=None, zaman=None, filtreler=None, siralama=None, grafik=None) -> dict:
    p = {"islem": islem}
    for ad, deger in (("olcu", olcu), ("olcu2", olcu2), ("boyut", boyut), ("zaman", zaman),
                      ("filtreler", filtreler), ("siralama", siralama), ("grafik", grafik)):
        if deger:
            p[ad] = deger
    return p


def _ilk_buyuk(s: str) -> str:
    """Türkçe büyük harf: i -> İ, ı -> I (Python'un upper()'ı 'i'yi 'I' yapar)."""
    ilk = {"i": "İ", "ı": "I"}.get(s[:1], s[:1].upper())
    return ilk + s[1:]


def komutlar(v: Veri, r: random.Random) -> list[tuple[str, str, dict]]:
    """(şablon kimliği, komut, beklenen plan) listesi."""
    sonuc: list[tuple[str, str, dict]] = []
    ekle = lambda sid, k, p: sonuc.append((sid, _ilk_buyuk(k), p))
    secin = lambda xs: r.choice(xs)
    islemler = [("toplam", "toplam"), ("ortalama", "ortalama")]

    # T1 "bölgelere göre toplam satış tutarı"
    for b in r.sample(v.boyutlar, min(2, len(v.boyutlar))):
        isl, kel = secin(islemler)
        o = secin(v.olculer)
        ekle("T1_gore", f"{b.yonelme} göre {kel} {o.yalin}", plan(isl, o.sutun, boyut=b.sutun))
    # T2 "şehirlerin ortalama satış tutarı"
    ilgili = [b for b in v.boyutlar if b.ilgi]
    for b in r.sample(ilgili, min(2, len(ilgili))):
        isl, kel = secin(islemler)
        o = secin(v.olculer)
        ekle("T2_ilgi", f"{b.ilgi} {kel} {o.yalin}", plan(isl, o.sutun, boyut=b.sutun))
    # T3 "satış tutarının bölgelere göre ortalaması"
    b, o = secin(v.boyutlar), secin(v.olculer)
    isl, ad = secin([("toplam", "toplamı"), ("ortalama", "ortalaması")])
    ekle("T3_olcu_ilgi", f"{o.ilgi} {b.yonelme} göre {ad}", plan(isl, o.sutun, boyut=b.sutun))
    # T4 "Ankara'daki toplam satış tutarı"
    for d in v.degerler:
        isl, kel = secin(islemler)
        o = secin(v.olculer)
        ekle("T4_deger", f"{d.bulunma} {kel} {o.yalin}",
             plan(isl, o.sutun, filtreler=[{"sutun": d.sutun, "op": "==", "deger": d.deger}]))
    # T5 "Ankara'daki satış tutarının ürün kategorilerine göre toplamı"
    for d in v.degerler[:2]:
        digerleri = [b for b in v.boyutlar if b.sutun != d.sutun]
        if not digerleri:
            continue
        b, o = secin(digerleri), secin(v.olculer)
        ekle("T5_deger_gore", f"{d.bulunma} {o.ilgi} {b.yonelme} göre toplamı",
             plan("toplam", o.sutun, boyut=b.sutun, filtreler=[{"sutun": d.sutun, "op": "==", "deger": d.deger}]))
    # T6 sayım: "her bölgede kaç satış var", "bölgelere göre hasta sayısı"
    if v.sayim_adi:
        for b in [b for b in v.boyutlar if b.her][:2]:
            ekle("T6_sayim_kac", f"{b.her} kaç {v.sayim_adi} var", plan("sayim", boyut=b.sutun))
        b = secin(v.boyutlar)
        ekle("T6_sayim_sayisi", f"{b.yonelme} göre {v.sayim_adi} sayısı", plan("sayim", boyut=b.sutun))
        ekle("T6_sayim_toplam", f"toplam kaç {v.sayim_adi} var", plan("sayim"))
    # T7 ilk N: "toplam satış tutarı en yüksek 5 şehir", "ortalama yaşı en düşük 3 klinik"
    tekiller = [b for b in v.boyutlar if b.tekil]
    for (isl, kel), (yon, sifat), n in ((("toplam", "toplam"), ("azalan", "en yüksek"), 5),
                                         (("ortalama", "ortalama"), ("artan", "en düşük"), 3)):
        b, o = secin(tekiller), secin(v.olculer)
        ekle("T7_ilk_n", f"{kel} {o.yalin} {sifat} {n} {b.tekil}",
             plan(isl, o.sutun, boyut=b.sutun, siralama={"yon": yon, "n": n}))
    # T8 yıl filtresi: "2024 yılında bölgelere göre toplam satış tutarı"
    yil_sutun = v.tarih or v.yil_sutunu
    if yil_sutun and v.yillar:
        for yil in v.yillar[:2]:
            b, o = secin(v.boyutlar), secin(v.olculer)
            ekle("T8_yil", f"{yil} yılında {b.yonelme} göre toplam {o.yalin}",
                 plan("toplam", o.sutun, boyut=b.sutun, filtreler=[{"sutun": yil_sutun, "op": "yil==", "deger": yil}]))
    # T9 dönem: tarih -> "aylık toplam satış tutarı"; sayısal yıl/ay -> boyut
    o = secin(v.olculer)
    if v.tarih:
        ekle("T9_periyot", f"aylık toplam {o.yalin}", plan("toplam", o.sutun, zaman={"sutun": v.tarih, "periyot": "ay"}))
        ekle("T9_periyot", f"{o.ilgi} haftalık ortalaması",
             plan("ortalama", o.sutun, zaman={"sutun": v.tarih, "periyot": "hafta"}))
    if v.yil_sutunu:
        ekle("T9_yil_boyut", f"yıllara göre toplam {o.yalin}", plan("toplam", o.sutun, boyut=v.yil_sutunu))
    if v.ay_sutunu:
        ekle("T9_ay_boyut", f"aylara göre toplam {o.yalin}", plan("toplam", o.sutun, boyut=v.ay_sutunu))
    # T10 ay filtresi: "mart ayında toplam satış tutarı"
    ay_sutun = v.tarih or v.ay_sutunu
    if ay_sutun:
        ay = r.randint(1, 12)
        op = "ay==" if v.tarih else "=="
        ekle("T10_ay", f"{AYLAR[ay - 1]} ayında toplam {o.yalin}",
             plan("toplam", o.sutun, filtreler=[{"sutun": ay_sutun, "op": op, "deger": ay}]))
    # T11 ilişki: "satış adedi ile satış tutarı arasındaki ilişki"
    if len(v.olculer) >= 2:
        a, b2 = r.sample(v.olculer, 2)
        ekle("T11_iliski", f"{a.yalin} ile {b2.yalin} arasındaki ilişki", plan("iliski", b2.sutun, a.sutun))
    # T12 eşik: liste ve sayım
    for e in v.esikler:
        ekle("T12_esik_liste", f"{e.yalin} {e.cikma} fazla olan kayıtları listele",
             plan("liste", filtreler=[{"sutun": e.sutun, "op": ">", "deger": e.sayi}]))
        if v.sayim_adi:
            ekle("T12_esik_sayim", f"{e.yalin} {e.cikma} az olan kaç {v.sayim_adi} var",
                 plan("sayim", filtreler=[{"sutun": e.sutun, "op": "<", "deger": e.sayi}]))
    # T13 tek değer: toplam / ortalama / en yüksek / en düşük
    o = secin(v.olculer)
    ekle("T13_tek", f"toplam {o.yalin} ne kadar", plan("toplam", o.sutun))
    o = secin(v.olculer)
    ekle("T13_tek", f"ortalama {o.yalin} nedir", plan("ortalama", o.sutun))
    o = secin(v.olculer)
    ekle("T13_tek", f"en yüksek {o.yalin} nedir", plan("maks", o.sutun))
    o = secin(v.olculer)
    ekle("T13_tek", f"en düşük {o.yalin}", plan("min", o.sutun))
    # T14 dağılım
    o = secin(v.olculer)
    ekle("T14_dagilim", f"{o.ilgi} dağılımı", plan("dagilim", o.sutun))
    # T15 grafik isteği
    b, o = secin(v.boyutlar), secin(v.olculer)
    for grafik, ifade in (("pasta", "pasta grafiğinde göster"), ("sutun", "sütun grafiği çiz")):
        ekle("T15_grafik", f"{b.yonelme} göre toplam {o.yalin} {ifade}",
             plan("toplam", o.sutun, boyut=b.sutun, grafik=grafik))
    return sonuc


def denetle(v: Veri) -> None:
    """Sütun adları ve değerler veride var mı (yazım hatasını ölçümden önce yakala)."""
    from data.loader import yukle
    from data.reshape import duzenle
    df = duzenle(yukle(KOK / "eval" / "datasets" / v.dosya).df).df
    sutunlar = [o.sutun for o in v.olculer] + [b.sutun for b in v.boyutlar] + [e.sutun for e in v.esikler]
    sutunlar += [s for s in (v.tarih, v.yil_sutunu, v.ay_sutunu) if s]
    for s in sutunlar:
        assert s in df.columns, f"{v.dosya}: sütun yok: {s}"
    for d in v.degerler:
        assert d.deger in set(df[d.sutun].dropna()), f"{v.dosya}: {d.sutun} içinde {d.deger!r} yok"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    r = random.Random(TOHUM)
    satirlar = []
    for v in VERILER:
        denetle(v)
        for sid, komut, p in komutlar(v, r):
            satirlar.append(json.dumps({"veri": v.dosya, "komut": komut, "beklenen_plan": p, "olgular": [sid],
                                        "kaynak": "sablon"}, ensure_ascii=False))
    CIKTI.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    print(f"{len(satirlar)} komut -> {CIKTI.relative_to(KOK)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
