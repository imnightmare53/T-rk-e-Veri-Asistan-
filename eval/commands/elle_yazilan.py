"""Geliştirme kümesinin elle yazılan bölümü (Faz 2, adım 2): zor, belirsiz, tuzaklı ve anlamamalı komutlar.

    python -m eval.commands.elle_yazilan        # eval/commands/gelistirme_elle.jsonl

Kural (Karar 2a): beklenen planlar komut anlama sistemi ÇALIŞTIRILMADAN yazıldı (2026-12-06); kullanıcı
kontrol tablosundan (gelistirme_elle_kontrol.md) gözden geçirir. Sistemin çıktısına bakarak etiket değiştirilmez;
etiket gerçekten yanlışsa düzeltme gerekçesiyle burada not edilir.

Üretici yalnızca etiketin kendisini denetler: sütun ve değer veride var mı, beklenen plan yürütücüde çalışıyor mu.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent.parent
CIKTI = KOK / "eval" / "commands" / "gelistirme_elle.jsonl"
KONTROL = KOK / "eval" / "commands" / "gelistirme_elle_kontrol.md"


def P(islem, olcu=None, olcu2=None, boyut=None, zaman=None, f=None, sir=None, grafik=None) -> dict:
    p = {"islem": islem}
    for ad, deger in (("olcu", olcu), ("olcu2", olcu2), ("boyut", boyut), ("zaman", zaman),
                      ("filtreler", f), ("siralama", sir), ("grafik", grafik)):
        if deger:
            p[ad] = deger
    return p


def F(sutun, op, deger) -> dict:
    return {"sutun": sutun, "op": op, "deger": deger}


def Z(sutun, periyot="ay") -> dict:
    return {"sutun": sutun, "periyot": periyot}


def S(yon="azalan", n=None) -> dict:
    return {"yon": yon, "n": n}


KOMUTLAR: list[dict] = []


def K(veri, komut, plan, olgular, belirsiz=False, alt=()):
    d = {"veri": veri, "komut": komut, "beklenen_plan": plan, "olgular": olgular, "kaynak": "elle"}
    if belirsiz:
        d["belirsiz"] = True
        d["alternatif_planlar"] = list(alt)
    KOMUTLAR.append(d)


def AN(veri, komut, olgular):
    KOMUTLAR.append({"veri": veri, "komut": komut, "anlamamali": True, "olgular": olgular, "kaynak": "elle"})


# ---------------------------------------------------------------------------
# satis.csv
# ---------------------------------------------------------------------------
D, T, A, B, SH, UK, TR = "satis.csv", "Satış Tutarı", "Satış Adedi", "Bölge", "Şehir", "Ürün Kategorisi", "Tarih"
K(D, "Hangi bölge en çok ciro yapmış?", P("toplam", T, boyut=B, sir=S("azalan", 1)), ["soru", "esanlam"])
K(D, "bolgelere gore toplam satis tutari", P("toplam", T, boyut=B), ["ascii"])
K(D, "Toplam satış tutarı bölgelere göre", P("toplam", T, boyut=B), ["devrik"])
K(D, "İstanbul ve Ankara'daki toplam satış tutarı", P("toplam", T, f=[F(SH, "in", ["İstanbul", "Ankara"])]),
  ["coklu_deger"])
K(D, "2024'te Marmara bölgesinde ürün kategorilerine göre ortalama satış adedi",
  P("ortalama", A, boyut=UK, f=[F(TR, "yil==", 2024), F(B, "==", "Marmara")]), ["coklu_filtre"])
K(D, "Son 3 ayın satış tutarı toplamı", P("toplam", T, f=[F(TR, "son_n_ay", 3)]), ["goreli_zaman"])
K(D, "2024'ün ilk yarısında aylık ciro",
  P("toplam", T, zaman=Z(TR, "ay"), f=[F(TR, "arasi", ["2024-01-01", "2024-06-30"])]), ["zaman_araligi", "esanlam"])
K(D, "Ocak-mart 2024 arası toplam satış adedi", P("toplam", A, f=[F(TR, "arasi", ["2024-01-01", "2024-03-31"])]),
  ["ay_araligi"])
K(D, "Tutarı 50000 TL üzeri olan satışları listele", P("liste", f=[F(T, ">", 50000)]), ["uzeri"])
K(D, "En az 15 adet satılan kaç satış var", P("sayim", f=[F(A, ">=", 15)]), ["en_az"])
K(D, "Bölgelere göre satışlar", P("toplam", T, boyut=B), ["belirsiz"], True,
  [P("toplam", A, boyut=B), P("sayim", boyut=B)])
K(D, "Elektronik hariç kategorilerin toplam cirosu", P("toplam", T, boyut=UK, f=[F(UK, "!=", "Elektronik")]),
  ["olumsuz", "kismi_sutun"])
AN(D, "Kaç farklı müşteri var", ["desteklenmeyen"])
K(D, "İzmir'in yıllık satış tutarı", P("toplam", T, zaman=Z(TR, "yil"), f=[F(SH, "==", "İzmir")]), ["periyot"])
K(D, "Satış adedi ile tutar arasında ilişki var mı", P("iliski", T, A), ["iliski", "kisaltma"])
K(D, "Kategorilere göre satışları pasta grafiğiyle göster", P("toplam", T, boyut=UK, grafik="pasta"),
  ["belirsiz", "kismi_sutun"], True, [P("toplam", A, boyut=UK, grafik="pasta"), P("sayim", boyut=UK, grafik="pasta")])
K(D, "En az satış yapılan 3 şehir", P("toplam", T, boyut=SH, sir=S("artan", 3)), ["belirsiz", "siralama"], True,
  [P("toplam", A, boyut=SH, sir=S("artan", 3)), P("sayim", boyut=SH, sir=S("artan", 3))])
K(D, "Satış tutarının zaman içindeki değişimi", P("egilim", T, zaman=Z(TR, "ay")), ["egilim"])
K(D, "Karadeniz'de en çok satılan ürün kategorisi",
  P("toplam", A, boyut=UK, f=[F(B, "==", "Karadeniz")], sir=S("azalan", 1)), ["belirsiz", "satilan"], True,
  [P("toplam", T, boyut=UK, f=[F(B, "==", "Karadeniz")], sir=S("azalan", 1)),
   P("sayim", boyut=UK, f=[F(B, "==", "Karadeniz")], sir=S("azalan", 1))])
K(D, "Ortalama sepet tutarı", P("ortalama", T), ["esanlam"])
K(D, "Satış tutarı en yüksek 10 satışı göster", P("liste", T, sir=S("azalan", 10)), ["liste_siralama"])
K(D, "her ilin satış adedi", P("toplam", A, boyut=SH), ["esanlam"])
AN(D, "satışları sil", ["islem_disi"])
K(D, "Giyim ve gıda kategorilerinde bölgelere göre toplam satış adedi",
  P("toplam", A, boyut=B, f=[F(UK, "in", ["Giyim", "Gıda"])]), ["coklu_deger"])

# ---------------------------------------------------------------------------
# sentetik_hastane.csv
# ---------------------------------------------------------------------------
D = "sentetik_hastane.csv"
TM, YS, Y, KL, IL, ST, TS, C = ("Tedavi Maliyeti (TL)", "Yatış Süresi (gün)", "Yaş", "Klinik", "İlçe", "Sigorta Türü",
                                 "Taburcu Şekli", "Cinsiyet")
YT, TT = "Yatış Tarihi", "Taburcu Tarihi"
K(D, "Kliniklere göre ortalama kaç gün yatılmış", P("ortalama", YS, boyut=KL), ["esanlam", "soru"])
K(D, "Hangi klinikte en çok hasta yatmış", P("sayim", boyut=KL, sir=S("azalan", 1)), ["soru", "sayim"])
K(D, "Kadın hastaların ortalama yaşı", P("ortalama", Y, f=[F(C, "==", "Kadın")]), ["deger_filtresi"])
K(D, "Ortopedideki hastaların ortalama tedavi maliyeti", P("ortalama", TM, f=[F(KL, "==", "Ortopedi")]), ["cekim"])
K(D, "Kardiyoloji ve nöroloji kliniklerinde toplam maliyet",
  P("toplam", TM, f=[F(KL, "in", ["Kardiyoloji", "Nöroloji"])]), ["coklu_deger", "kismi_sutun"])
K(D, "65 yaş üstü hastaların sayısı", P("sayim", f=[F(Y, ">", 65)]), ["uzeri"])
K(D, "18 yaşından küçük hastaların klinik dağılımı", P("dagilim", boyut=KL, f=[F(Y, "<", 18)]),
  ["karsilastirma", "dagilim_kategorik"])
K(D, "Taburcu şekline göre hasta sayısı", P("sayim", boyut=TS), ["sayim"])
K(D, "Exitus olan hastaların kliniklere göre sayısı", P("sayim", boyut=KL, f=[F(TS, "==", "Exitus")]),
  ["deger_filtresi", "sayim"])
K(D, "Aylık yatış sayısı", P("sayim", zaman=Z(YT, "ay")), ["periyot", "sayim"])
K(D, "Taburcu tarihine göre aylık hasta sayısı", P("sayim", zaman=Z(TT, "ay")), ["ikinci_tarih"])
K(D, "Mart ayında taburcu edilen hasta sayısı", P("sayim", f=[F(TT, "ay==", 3)]), ["ikinci_tarih"])
K(D, "Yaş ile tedavi maliyeti arasındaki ilişki", P("iliski", TM, Y), ["iliski"])
K(D, "Yatış süresi uzadıkça maliyet artıyor mu", P("iliski", TM, YS), ["iliski_dolayli"])
K(D, "Sigorta türlerine göre toplam tedavi masrafı", P("toplam", TM, boyut=ST), ["esanlam"])
K(D, "Özel sigortalı hastaların ortalama yatış süresi", P("ortalama", YS, f=[F(ST, "==", "Özel Sigorta")]),
  ["turetme"])
K(D, "En pahalı 5 tedavi", P("liste", TM, sir=S("azalan", 5)), ["liste_siralama", "esanlam"])
K(D, "Of ilçesinden gelen hastaların sayısı", P("sayim", f=[F(IL, "==", "Of")]), ["kisa_deger"])
K(D, "ilcelere gore hasta sayisi", P("sayim", boyut=IL), ["ascii"])
K(D, "Yaş dağılımı", P("dagilim", Y), ["dagilim"])
AN(D, "SGK'lı hastaların oranı", ["desteklenmeyen"])
K(D, "Ortalama yatış süresi en uzun 3 klinik", P("ortalama", YS, boyut=KL, sir=S("azalan", 3)),
  ["siralama", "esanlam"])
K(D, "2024 ikinci çeyrekte toplam maliyet", P("toplam", TM, f=[F(YT, "arasi", ["2024-04-01", "2024-06-30"])]),
  ["ceyrek"])

# ---------------------------------------------------------------------------
# sentetik_ik.xlsx
# ---------------------------------------------------------------------------
D = "sentetik_ik.xlsx"
M, PP, IZ, DP, U, SE, CS, CN = ("BrutMaas", "PerformansPuani", "KullanilanIzinGun", "Departman", "Unvan", "Sehir",
                                 "CalismaSekli", "Cinsiyet")
IG, AY, DY = "IseGirisTarihi", "AyrilisTarihi", "DogumYili"
K(D, "Departmanlara göre ortalama maaş", P("ortalama", M, boyut=DP), ["kismi_sutun"])
K(D, "Kadın ve erkek çalışanların ortalama maaşı", P("ortalama", M, boyut=CN), ["degerlerden_boyut"])
K(D, "En yüksek maaşlı 5 personel", P("liste", M, sir=S("azalan", 5)), ["liste_siralama"])
K(D, "Her departmanda kaç kişi çalışıyor", P("sayim", boyut=DP), ["sayim", "esanlam"])
K(D, "Uzaktan çalışanların ortalama performans puanı", P("ortalama", PP, f=[F(CS, "==", "Uzaktan")]),
  ["deger_filtresi"])
K(D, "İstanbul'daki müdürlerin ortalama maaşı", P("ortalama", M, f=[F(SE, "==", "İstanbul"), F(U, "==", "Müdür")]),
  ["coklu_filtre"])
K(D, "Yıllara göre işe alınan personel sayısı", P("sayim", zaman=Z(IG, "yil")), ["ikinci_tarih", "esanlam"])
K(D, "2020'den sonra işe girenlerin sayısı", P("sayim", f=[F(IG, ">=", "2021-01-01")]), ["sonra"])
K(D, "2024 yılında ayrılan personel sayısı", P("sayim", f=[F(AY, "yil==", 2024)]), ["ikinci_tarih"])
K(D, "Performans puanı 4 ve üzeri olanların departmanlara göre sayısı",
  P("sayim", boyut=DP, f=[F(PP, ">=", 4)]), ["ve_uzeri"])
K(D, "Maaş ile performans arasında ilişki", P("iliski", PP, M), ["iliski", "kismi_sutun"])
K(D, "Çalışma şekillerine göre izin kullanımı", P("ortalama", IZ, boyut=CS), ["belirsiz", "esanlam"], True,
  [P("toplam", IZ, boyut=CS)])
K(D, "Unvana göre maaş", P("ortalama", M, boyut=U), ["belirsiz"], True, [P("toplam", M, boyut=U)])
K(D, "1990 doğumlu personel sayısı", P("sayim", f=[F(DY, "yil==", 1990)]), ["sayisal_yil"])
K(D, "Doğum yılına göre çalışan sayısı", P("sayim", boyut=DY), ["sayisal_yil_boyut"])
K(D, "Ar-Ge departmanının toplam maaş gideri", P("toplam", M, f=[F(DP, "==", "Ar-Ge")]), ["tireli_deger", "esanlam"])
K(D, "bilgi işlemde çalışanların ortalama izin günü", P("ortalama", IZ, f=[F(DP, "==", "Bilgi İşlem")]),
  ["cok_kelimeli_deger"])
K(D, "Maaşı 100 binden fazla olan çalışanlar", P("liste", f=[F(M, ">", 100000)]), ["sayi_yaziyla"])
K(D, "Brüt maaş dağılımını histogramla göster", P("dagilim", M, grafik="histogram"), ["dagilim", "grafik"])
AN(D, "Ahmet Yılmaz'ın maaşı ne kadar", ["olmayan_deger"])

# ---------------------------------------------------------------------------
# sentetik_okul.csv
# ---------------------------------------------------------------------------
D = "sentetik_okul.csv"
V, FN, DV, HS, DR, SN, SB, CO, DN = ("vize_notu", "final_notu", "devamsizlik_gun", "haftalik_saat", "ders", "sinif",
                                     "sube", "cinsiyet", "donem")
K(D, "Derslere göre final ortalaması", P("ortalama", FN, boyut=DR), ["kisaltma"])
K(D, "Matematik final notu 50'nin altında olan kayıtların sayısı",
  P("sayim", f=[F(DR, "==", "Matematik"), F(FN, "<", 50)]), ["altinda", "coklu_filtre"])
K(D, "10. sınıfların ortalama vize notu", P("ortalama", V, f=[F(SN, "==", 10)]), ["sayisal_deger"])
K(D, "Kız öğrencilerin ortalama final notu", P("ortalama", FN, f=[F(CO, "==", "K")]), ["kod_deger"])
K(D, "Şubelere göre ortalama devamsızlık", P("ortalama", DV, boyut=SB), ["kismi_sutun"])
K(D, "Güz döneminde derslere göre ortalama vize notu",
  P("ortalama", V, boyut=DR, f=[F(DN, "==", "2024-2025 Güz")]), ["kismi_deger"])
K(D, "Vize ve final notları arasındaki ilişki", P("iliski", FN, V), ["iliski", "cogul_ve"])
K(D, "En yüksek final ortalamasına sahip 3 ders", P("ortalama", FN, boyut=DR, sir=S("azalan", 3)), ["siralama"])
K(D, "Final notlarının dağılımı", P("dagilim", FN), ["dagilim"])
K(D, "Hangi şubenin vize ortalaması daha yüksek", P("ortalama", V, boyut=SB, sir=S("azalan", 1)), ["soru"])
K(D, "Devamsızlığı 5 günden fazla olan kayıtların sayısı", P("sayim", f=[F(DV, ">", 5)]), ["cekim"])
K(D, "sinif bazinda ortalama final notu", P("ortalama", FN, boyut=SN), ["ascii"])
K(D, "İngilizce dersinin şubelere göre vize ortalaması", P("ortalama", V, boyut=SB, f=[F(DR, "==", "İngilizce")]),
  ["deger_filtresi"])
# 2026-12-07 etiket kuralı 3a: Y grupsa yoğun ölçü ortalaması + ilk 1 (eski etiket: maks)
K(D, "Haftalık ders saati en fazla olan ders", P("ortalama", HS, boyut=DR, sir=S("azalan", 1)), ["periyot_tuzagi"])
AN(D, "Okulun en başarılı öğretmeni kim", ["olmayan_sutun"])

# ---------------------------------------------------------------------------
# ibb_muze_ziyaretci.xlsx (uzun biçim: Müze Adı, Yıl, Değer)
# ---------------------------------------------------------------------------
D, DG, MA, YL = "ibb_muze_ziyaretci.xlsx", "Değer", "Müze Adı", "Yıl"
K(D, "2024'te en çok ziyaret edilen 5 müze", P("toplam", DG, boyut=MA, f=[F(YL, "yil==", 2024)], sir=S("azalan", 5)),
  ["tek_olcu", "siralama"])
K(D, "Yerebatan Sarnıcı'nın yıllara göre ziyaretçi sayısı", P("toplam", DG, boyut=YL,
                                                              f=[F(MA, "==", "Yerebatan Sarnıcı")]), ["tek_olcu"])
K(D, "Toplam ziyaretçi sayısı yıllara göre nasıl değişmiş", P("toplam", DG, boyut=YL), ["egilim_sayisal_yil"])
K(D, "Müzelerin ortalama yıllık ziyaretçisi", P("ortalama", DG, boyut=MA), ["periyot_tuzagi"])
K(D, "Gazhane binalarının toplam ziyaretçisi", P("toplam", DG, f=[F(MA, "in", [
    "Müze Gazhane", "Müze Gazhane C Binası", "Müze Gazhane L Binası", "Müze Gazhane P Binası"])]), ["kismi_deger_coklu"])
K(D, "2021 ile 2023 arasında toplam ziyaretçi", P("toplam", DG, f=[F(YL, "arasi", [2021, 2023])]), ["yil_araligi"])
K(D, "En az ziyaretçi alan müze", P("toplam", DG, boyut=MA, sir=S("artan", 1)), ["siralama"])
K(D, "Ziyaretçi sayısı 1 milyonu geçen kayıtlar", P("liste", f=[F(DG, ">", 1000000)]), ["sayi_yaziyla"])
K(D, "2025 yılında kaç müze var", P("sayim", f=[F(YL, "yil==", 2025)]), ["sayim"])
K(D, "Kemal Sunal Müzesini kaç kişi ziyaret etmiş", P("toplam", DG, f=[F(MA, "==", "Kemal Sunal Müzesi")]),
  ["esanlam", "kac_olcu"])

# ---------------------------------------------------------------------------
# ibb_dogalgaz_aylik.xlsx
# ---------------------------------------------------------------------------
D, TK, YL, AYN, IL = "ibb_dogalgaz_aylik.xlsx", "Dogalgaz Tüketim Miktarı (m3)", "Yıl", "Ay No", "İlçe"
K(D, "Kadıköy'ün yıllara göre doğalgaz tüketimi", P("toplam", TK, boyut=YL, f=[F(IL, "==", "KADIKÖY")]),
  ["buyuk_harf_deger"])
K(D, "Kış aylarında toplam tüketim", P("toplam", TK, f=[F(AYN, "in", [1, 2, 12])]), ["mevsim"])
K(D, "Aylara göre ortalama gaz tüketimi", P("ortalama", TK, boyut=AYN), ["sayisal_ay_boyut"])
K(D, "2023'te en çok gaz tüketen 10 ilçe", P("toplam", TK, boyut=IL, f=[F(YL, "yil==", 2023)], sir=S("azalan", 10)),
  ["siralama"])
K(D, "Ocak ayında ilçelerin ortalama tüketimi", P("ortalama", TK, boyut=IL, f=[F(AYN, "==", 1)]), ["ay_filtresi"])
K(D, "2015-2020 arası yıllık tüketim", P("toplam", TK, boyut=YL, f=[F(YL, "arasi", [2015, 2020])]),
  ["yil_araligi", "periyot"])
K(D, "Beşiktaş ve Şişli'nin toplam doğalgaz kullanımı", P("toplam", TK, f=[F(IL, "in", ["BEŞİKTAŞ", "ŞİŞLİ"])]),
  ["coklu_deger", "esanlam"])
K(D, "En az doğalgaz kullanan ilçe", P("toplam", TK, boyut=IL, sir=S("artan", 1)), ["siralama"])
K(D, "Tüketim dağılımı", P("dagilim", TK), ["dagilim", "kismi_sutun"])
K(D, "Adalar'da hangi ay en çok gaz tüketilmiş", P("toplam", TK, boyut=AYN, f=[F(IL, "==", "ADALAR")],
                                                     sir=S("azalan", 1)), ["soru"])

# ---------------------------------------------------------------------------
# ibb_dogalgaz_musteri.csv
# ---------------------------------------------------------------------------
D = "ibb_dogalgaz_musteri.csv"
AB, KU, TU, IC, MT, YL = "gaz_abone_sayisi", "gaz_kullanici_sayisi", "gaz_tuketimi", "ilce", "musteri_tipi", "yil"
K(D, "Müşteri tiplerine göre toplam abone sayısı", P("toplam", AB, boyut=MT), ["sayisi_sutun"])
K(D, "2020'de mesken abonelerinin toplamı", P("toplam", AB, f=[F(YL, "yil==", 2020), F(MT, "==", "Mesken")]),
  ["coklu_filtre"])
K(D, "İlçelere göre gaz tüketimi pasta grafik", P("toplam", TU, boyut=IC, grafik="pasta"), ["grafik"])
K(D, "Ticari müşterilerin yıllara göre tüketimi", P("toplam", TU, boyut=YL, f=[F(MT, "==", "Ticari")]),
  ["deger_filtresi"])
K(D, "Abone sayısı ile tüketim arasındaki ilişki", P("iliski", TU, AB), ["iliski"])
K(D, "Kaç ibadethane abonesi var", P("toplam", AB, f=[F(MT, "==", "İbadethane")]), ["kac_olcu"])
K(D, "En çok abonesi olan 5 ilçe", P("toplam", AB, boyut=IC, sir=S("azalan", 5)), ["siralama"])
K(D, "2010 yılında üsküdardaki kullanıcı sayısı", P("toplam", KU, f=[F(YL, "yil==", 2010), F(IC, "==", "Üsküdar")]),
  ["kesme_yok"])
K(D, "Resmi kurumların ortalama gaz tüketimi", P("ortalama", TU, f=[F(MT, "==", "Resmi Kurum")]), ["deger_filtresi"])
K(D, "İlçe koduna göre abone sayısı", P("toplam", AB, boyut="ilce_kodu"), ["kimlik_boyut"])

# ---------------------------------------------------------------------------
# ibb_rayli_sistem_2023.csv (İngilizce sütun adları)
# ---------------------------------------------------------------------------
D = "ibb_rayli_sistem_2023.csv"
PS, PN, MO, DA, LN, TW, SN2 = ("passage_cnt", "passanger_cnt", "transaction_month", "transaction_day", "line", "town",
                               "station_name")
K(D, "Hatlara göre toplam yolcu sayısı", P("toplam", PN, boyut=LN), ["ingilizce"])
K(D, "M2 hattının aylık yolcu sayısı", P("toplam", PN, boyut=MO, f=[F(LN, "==", "M2-YENIKAPI-HACIOSMAN")]),
  ["ingilizce", "kismi_deger"])
K(D, "Hangi istasyonda en çok yolcu var", P("toplam", PN, boyut=SN2, sir=S("azalan", 1)), ["ingilizce", "soru"])
K(D, "Üsküdar'daki istasyonların toplam geçiş sayısı", P("toplam", PS, boyut=SN2, f=[F(TW, "==", "Üsküdar")]),
  ["ingilizce"])
K(D, "Temmuz ayında ilçelere göre yolcu sayısı", P("toplam", PN, boyut=TW, f=[F(MO, "==", 7)]), ["ingilizce"])
K(D, "Ayın günlerine göre ortalama geçiş sayısı", P("ortalama", PS, boyut=DA), ["ingilizce"])
K(D, "Yolcu ve geçiş sayıları arasındaki ilişki", P("iliski", PS, PN), ["ingilizce", "iliski"])
K(D, "En az yolcu taşıyan 5 hat", P("toplam", PN, boyut=LN, sir=S("artan", 5)), ["ingilizce", "siralama"])
K(D, "Aylara göre yolcu sayısının değişimi", P("toplam", PN, boyut=MO), ["ingilizce", "egilim_sayisal"])

# ---------------------------------------------------------------------------
# gorulmemis_ayakkabi.csv (görülmemiş veri)
# ---------------------------------------------------------------------------
D = "gorulmemis_ayakkabi.csv"
TRH, MG, MK, MD, RN, NO, FY, AD, IA = ("Satış Tarihi", "Mağaza", "Marka", "Model Türü", "Renk", "Ayakkabı Numarası",
                                       "Fiyat", "Adet", "İade")
K(D, "Numaralara göre kaç ayakkabı satılmış", P("toplam", AD, boyut=NO), ["gorulmemis", "belirsiz", "satilan"], True,
  [P("sayim", boyut=NO)])
K(D, "42 numara ayakkabıların ortalama fiyatı", P("ortalama", FY, f=[F(NO, "==", 42)]), ["gorulmemis", "sayisal_deger"])
K(D, "Siyah ayakkabıların toplam satış adedi", P("toplam", AD, f=[F(RN, "==", "Siyah")]), ["gorulmemis"])
K(D, "Markalara göre ortalama fiyat", P("ortalama", FY, boyut=MK), ["gorulmemis"])
K(D, "Nike'ın aylık toplam satış adedi", P("toplam", AD, zaman=Z(TRH, "ay"), f=[F(MK, "==", "Nike")]), ["gorulmemis"])
K(D, "Ayakkabı numarası dağılımı", P("dagilim", boyut=NO), ["gorulmemis", "dagilim_kategorik"])
K(D, "En çok satılan numara", P("toplam", AD, boyut=NO, sir=S("azalan", 1)), ["gorulmemis", "belirsiz", "satilan"],
  True, [P("sayim", boyut=NO, sir=S("azalan", 1))])
K(D, "İade edilen ayakkabıların markalara göre sayısı", P("sayim", boyut=MK, f=[F(IA, "==", True)]),
  ["gorulmemis", "mantiksal"])
K(D, "Kadıköy mağazasında 2025'te kaç çift satılmış",
  P("toplam", AD, f=[F(MG, "==", "Kadıköy"), F(TRH, "yil==", 2025)]), ["gorulmemis", "esanlam", "kac_olcu"])
K(D, "Bot modellerinin ortalama fiyatı", P("ortalama", FY, f=[F(MD, "==", "Bot")]), ["gorulmemis"])
K(D, "Mağazalara göre satış adedini sütun grafikte göster", P("toplam", AD, boyut=MG, grafik="sutun"),
  ["gorulmemis", "grafik"])
K(D, "Fiyatı 3000 TL üstü ayakkabılar", P("liste", f=[F(FY, ">", 3000)]), ["gorulmemis", "uzeri"])
K(D, "En pahalı 5 satış", P("liste", FY, sir=S("azalan", 5)), ["gorulmemis", "liste_siralama"])
K(D, "Renklere göre ortalama ayakkabı numarası", P("ortalama", NO, boyut=RN), ["gorulmemis"])
K(D, "Son 6 ayda markalara göre satış adedi", P("toplam", AD, boyut=MK, f=[F(TRH, "son_n_ay", 6)]),
  ["gorulmemis", "goreli_zaman"])
K(D, "Fiyat ile ayakkabı numarası arasında ilişki var mı", P("iliski", NO, FY), ["gorulmemis", "iliski"])
K(D, "Spor ayakkabılarda en çok tercih edilen renk",
  P("toplam", AD, boyut=RN, f=[F(MD, "==", "Spor")], sir=S("azalan", 1)), ["gorulmemis", "belirsiz"], True,
  [P("sayim", boyut=RN, f=[F(MD, "==", "Spor")], sir=S("azalan", 1))])
AN(D, "Bu ayakkabılar rahat mı", ["gorulmemis", "olmayan_sutun"])

# ---------------------------------------------------------------------------
# gorulmemis_kafe.csv (görülmemiş veri)
# ---------------------------------------------------------------------------
D = "gorulmemis_kafe.csv"
SZ, SU, UR, KT, AD, FY, TT, OY, BH = ("sipariş zamanı", "şube", "ürün", "kategori", "adet", "fiyat (₺)", "tutar (₺)",
                                      "ödeme yöntemi", "bahşiş")
K(D, "Şubelere göre toplam ciro", P("toplam", TT, boyut=SU), ["gorulmemis", "esanlam"])
K(D, "En çok satılan 3 ürün", P("toplam", AD, boyut=UR, sir=S("azalan", 3)), ["gorulmemis", "belirsiz", "satilan"],
  True, [P("toplam", TT, boyut=UR, sir=S("azalan", 3)), P("sayim", boyut=UR, sir=S("azalan", 3))])
K(D, "Moda şubesinde kategorilere göre satış adedi", P("toplam", AD, boyut=KT, f=[F(SU, "==", "Moda")]),
  ["gorulmemis"])
K(D, "Ödeme yöntemlerine göre sipariş sayısı", P("sayim", boyut=OY), ["gorulmemis", "sayim"])
K(D, "Ortalama bahşiş ne kadar", P("ortalama", BH), ["gorulmemis", "bos_hucre"])
K(D, "Kartla ödenen siparişlerin toplam tutarı", P("toplam", TT, f=[F(OY, "==", "Kart")]), ["gorulmemis", "cekim"])
K(D, "Haftalık toplam ciro", P("toplam", TT, zaman=Z(SZ, "hafta")), ["gorulmemis", "periyot", "esanlam"])
# 2026-12-07 karar 3b: "satan / satılan" her zaman adet (eski etiket: belirsiz, beklenen tutar, seçenek adet)
K(D, "Nisan ayında en çok satan şube", P("toplam", AD, boyut=SU, f=[F(SZ, "ay==", 4)], sir=S("azalan", 1)),
  ["gorulmemis"])
K(D, "Tatlıların ortalama fiyatı", P("ortalama", FY, f=[F(KT, "==", "tatlı")]), ["gorulmemis", "kucuk_harf_deger"])
K(D, "Sıcak içeceklerin toplam satış adedi", P("toplam", AD, f=[F(KT, "==", "sıcak içecek")]),
  ["gorulmemis", "cok_kelimeli_deger"])
K(D, "Latte ve Türk kahvesi siparişlerinin toplam tutarı",
  P("toplam", TT, f=[F(UR, "in", ["Latte", "Türk Kahvesi"])]), ["gorulmemis", "coklu_deger"])
K(D, "Bahşiş ile sipariş tutarı arasındaki ilişki", P("iliski", TT, BH), ["gorulmemis", "iliski"])
K(D, "Ürünlere göre ortalama sipariş adedi", P("ortalama", AD, boyut=UR), ["gorulmemis"])
K(D, "Tutarı 300 TL'den fazla olan siparişleri listele", P("liste", f=[F(TT, ">", 300)]), ["gorulmemis", "uzeri"])
K(D, "Günlük sipariş sayısı", P("sayim", zaman=Z(SZ, "gun")), ["gorulmemis", "periyot", "sayim"])
K(D, "Cihangir'de mayıs ayında kaç sipariş verilmiş", P("sayim", f=[F(SU, "==", "Cihangir"), F(SZ, "ay==", 5)]),
  ["gorulmemis", "coklu_filtre"])
K(D, "Kategorilere göre ciro pasta grafiği", P("toplam", TT, boyut=KT, grafik="pasta"), ["gorulmemis", "grafik"])
K(D, "Yemek kartıyla ödenen sipariş sayısı", P("sayim", f=[F(OY, "==", "Yemek Kartı")]),
  ["gorulmemis", "cok_kelimeli_deger"])
AN(D, "Yarın kaç müşteri gelir", ["gorulmemis", "desteklenmeyen"])

# ---------------------------------------------------------------------------
# Veriden bağımsız anlamamalı komutlar
# ---------------------------------------------------------------------------
AN("satis.csv", "merhaba", ["sohbet"])
AN("sentetik_hastane.csv", "bana bir şiir yaz", ["sohbet"])
AN("sentetik_okul.csv", "hava nasıl", ["sohbet"])
AN("ibb_dogalgaz_aylik.xlsx", "asdfgh", ["anlamsiz"])
AN("gorulmemis_kafe.csv", "teşekkürler", ["sohbet"])


# ---------------------------------------------------------------------------
def denetle(komutlar: list[dict] | None = None) -> list[str]:
    """Etiketin kendisini denetler: sütun/değer veride var mı, beklenen plan yürütücüde çalışıyor mu.
    Komut anlama sistemi burada ÇALIŞTIRILMAZ."""
    from data.executor import PlanHatasi, calistir
    from data.loader import yukle
    from data.profiler import profille
    from data.reshape import duzenle
    from nlu.schema import AnalizPlani

    hatalar, tablolar = [], {}
    for k in (KOMUTLAR if komutlar is None else komutlar):
        if k["veri"] not in tablolar:
            tablolar[k["veri"]] = profille(duzenle(yukle(KOK / "eval" / "datasets" / k["veri"]).df).df).df
        df = tablolar[k["veri"]]
        for p in [k.get("beklenen_plan")] + k.get("alternatif_planlar", []):
            if not p:
                continue
            for f in p.get("filtreler", []):
                if f["op"] in ("==", "in") and df[f["sutun"]].dtype == object:
                    degerler = f["deger"] if f["op"] == "in" else [f["deger"]]
                    eksik = [d for d in degerler if d not in set(df[f["sutun"]].dropna())]
                    if eksik:
                        hatalar.append(f"{k['komut']}: {f['sutun']} içinde {eksik} yok")
            try:
                calistir(df, AnalizPlani.from_dict(p))
            except (PlanHatasi, KeyError, ValueError, TypeError) as e:
                hatalar.append(f"{k['komut']}: plan çalışmıyor: {e}")
    return hatalar


def _plan_metni(p: dict) -> str:
    parcalar = [p["islem"]]
    if p.get("olcu"):
        parcalar.append(f"ölçü={p['olcu']}" + (f" (X={p['olcu2']})" if p.get("olcu2") else ""))
    if p.get("boyut"):
        parcalar.append(f"boyut={p['boyut']}")
    if p.get("zaman"):
        parcalar.append(f"zaman={p['zaman']['sutun']}/{p['zaman']['periyot']}")
    for f in p.get("filtreler", []):
        parcalar.append(f"filtre {f['sutun']} {f['op']} {f['deger']}")
    if p.get("siralama"):
        s = p["siralama"]
        parcalar.append(f"sırala {s['yon']}" + (f" ilk {s['n']}" if s.get("n") else ""))
    if p.get("grafik"):
        parcalar.append(f"grafik={p['grafik']}")
    return " · ".join(parcalar)


def kontrol_tablosu(komutlar: list[dict] | None = None, baslik: str = "Elle yazılan komutlar") -> str:
    satirlar = [f"# {baslik}: kontrol tablosu", "",
                "Her satırda komut ve benim yazdığım beklenen plan var. Yanlış bulduğun satırın numarasını ve doğrusunu",
                "söylemen yeterli. Planlar sistem çalıştırılmadan yazıldı.", ""]
    veri = None
    for i, k in enumerate(KOMUTLAR if komutlar is None else komutlar, 1):
        if k["veri"] != veri:
            veri = k["veri"]
            satirlar += ["", f"## {veri}", "", "| # | Komut | Beklenen plan |", "|---|---|---|"]
        if k.get("anlamamali"):
            plan = "**anlamamalı** (sistem 'anlayamadım' demeli)"
        else:
            plan = _plan_metni(k["beklenen_plan"])
            if k.get("belirsiz"):
                plan += " · *belirsiz; seçenekler:* " + " / ".join(_plan_metni(a) for a in k["alternatif_planlar"])
        satirlar.append(f"| {i} | {k['komut']} | {plan} |")
    return "\n".join(satirlar) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    hatalar = denetle()
    for h in hatalar:
        print("ETİKET HATASI:", h)
    CIKTI.write_text("\n".join(json.dumps(k, ensure_ascii=False) for k in KOMUTLAR) + "\n", encoding="utf-8")
    KONTROL.write_text(kontrol_tablosu(), encoding="utf-8")
    anlamamali = sum(1 for k in KOMUTLAR if k.get("anlamamali"))
    belirsiz = sum(1 for k in KOMUTLAR if k.get("belirsiz"))
    gorulmemis = sum(1 for k in KOMUTLAR if "gorulmemis" in k["olgular"])
    print(f"{len(KOMUTLAR)} komut ({belirsiz} belirsiz, {anlamamali} anlamamalı, {gorulmemis} görülmemiş veri) -> "
          f"{CIKTI.relative_to(KOK)}, {KONTROL.relative_to(KOK)}")
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main())
