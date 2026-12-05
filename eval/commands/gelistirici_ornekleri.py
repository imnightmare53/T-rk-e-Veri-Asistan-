"""Geliştiricinin yazdığı sütun eşleştirme örnekleri -> sutun_eslesme_gelistirici.jsonl

Kullanıcı örneklerini (sutun_eslesme_kullanici.jsonl) tamamlar: az örnekli veri setleri (müze, doğalgaz aylık),
çok anlamlılık tuzakları ve "tabloda yok" örnekleri. Sistemin çıktısına bakılmadan yazıldı. Yine de sistemi
geliştiren kişi yazdığı için raporda kullanıcı örneklerinden ayrı da gösterilir (`kaynak` alanı).

Türler için bkz. kullanici_donustur.py.

Kullanım:  python eval/commands/gelistirici_ornekleri.py
"""
from __future__ import annotations

import json
from pathlib import Path

KLASOR = Path(__file__).resolve().parent

VERI = {  # kısa ad -> (dosya, küme)
    "satis": ("satis.csv", "ayar"),
    "hastane": ("sentetik_hastane.csv", "ayar"),
    "dogalgaz_musteri": ("ibb_dogalgaz_musteri.csv", "ayar"),
    "okul": ("sentetik_okul.csv", "sinama"),
    "ik": ("sentetik_ik.xlsx", "sinama"),
    "muze": ("ibb_muze_ziyaretci.xlsx", "sinama"),
    "rayli": ("ibb_rayli_sistem_2023.csv", "sinama"),
    "dogalgaz_aylik": ("ibb_dogalgaz_aylik.xlsx", "sinama"),
}

YOK = ()
TL = "Tedavi Maliyeti (TL)"
SURE = "Yatış Süresi (gün)"
M3 = "Dogalgaz Tüketim Miktarı (m3)"
NOT = ("vize_notu", "final_notu")
KONUM = ("latitude", "longitude")

ORNEKLER = {
    "satis": [
        ("ciro", "Satış Tutarı", "esanlam"),
        ("hasılat", "Satış Tutarı", "esanlam"),
        ("gelir", "Satış Tutarı", "yakin_kavram"),
        ("adetleri", "Satış Adedi", "kontrol"),
        ("kategorilere", "Ürün Kategorisi", "kontrol"),
        ("ürün grubu", "Ürün Kategorisi", "esanlam"),
        ("kentlere", "Şehir", "esanlam"),
        ("illere", "Şehir", "esanlam"),
        ("yöre", "Bölge", "esanlam"),
        ("alıcı", "Müşteri No", "yakin_kavram"),
        ("müşteri kodu", "Müşteri No", "kisaltma"),
        ("satış günü", "Tarih", "yakin_kavram"),
        ("kâr", YOK, "negatif"),
        ("indirim oranı", YOK, "negatif"),
        ("teslimat süresi", YOK, "negatif"),
        ("satıcı adı", YOK, "tuzak"),                  # "satıcı" ~ satış
    ],
    "hastane": [
        ("servis", "Klinik", "esanlam"),
        ("poliklinik", "Klinik", "yakin_kavram"),
        ("hasta yaşı", "Yaş", "kontrol"),
        ("kadın erkek", "Cinsiyet", "aciklama"),
        ("semt", "İlçe", "yakin_kavram"),
        ("hastanın ilçesi", "İlçe", "kontrol"),
        ("sosyal güvence", ("SGK", "Sigorta Türü"), "belirsiz"),
        ("güvence türü", "Sigorta Türü", "esanlam"),
        ("kaç gün yattığı", SURE, "aciklama"),
        ("masraf", TL, "esanlam"),
        ("harcama", TL, "yakin_kavram"),
        ("fatura tutarı", TL, "yakin_kavram"),
        ("hasta numarası", "Protokol No", "kisaltma"),
        ("dosya no", "Protokol No", "kisaltma"),
        ("kabul tarihi", "Yatış Tarihi", "esanlam"),
        ("çıkış durumu", "Taburcu Şekli", "esanlam"),
        ("doktor", YOK, "negatif"),
        ("teşhis", YOK, "negatif"),
        ("kan grubu", YOK, "negatif"),
        ("oda numarası", YOK, "tuzak"),                 # "numara" ~ Protokol No
    ],
    "dogalgaz_musteri": [
        ("abone sayısı", "gaz_abone_sayisi", "kontrol"),
        ("aboneler", "gaz_abone_sayisi", "kontrol"),
        ("kullanıcılar", "gaz_kullanici_sayisi", "kontrol"),
        ("abone tipi", "musteri_tipi", "yakin_kavram"),
        ("müşteri türü", "musteri_tipi", "esanlam"),
        ("tüketilen gaz", "gaz_tuketimi", "kontrol"),
        ("doğalgaz kullanımı", "gaz_tuketimi", "yakin_kavram"),
        ("ilçe kodu", "ilce_kodu", "kontrol"),
        ("yıllar", "yil", "kontrol"),
        ("fatura", YOK, "negatif"),
        ("sayaç numarası", YOK, "negatif"),
        ("abone numarası", YOK, "tuzak"),               # "abone" ~ gaz_abone_sayisi (tabloda sayı var, numara yok)
    ],
    "okul": [
        ("öğrenci numarası", "ogr_no", "kisaltma"),
        ("okul numarası", "ogr_no", "esanlam"),
        ("sınıf seviyesi", "sinif", "kontrol"),
        ("şubeler", "sube", "kontrol"),
        ("kız erkek", "cinsiyet", "aciklama"),
        ("yarıyıl", "donem", "esanlam"),
        ("dönemlere", "donem", "kontrol"),
        ("dersler", "ders", "kontrol"),
        ("branş", "ders", "yakin_kavram"),
        ("ders yükü", "haftalik_saat", "yakin_kavram"),
        ("ara sınav", "vize_notu", "esanlam"),
        ("yıl sonu sınavı", "final_notu", "esanlam"),
        ("dönem sonu notu", "final_notu", "esanlam"),
        ("not", NOT, "belirsiz"),
        ("puan", NOT, "belirsiz"),
        ("devamsızlık", "devamsizlik_gun", "kontrol"),
        ("gelmediği gün sayısı", "devamsizlik_gun", "aciklama"),
        ("veli adı", YOK, "negatif"),
        ("ödev notu", YOK, "tuzak"),                    # "not" ~ vize/final
        ("sınıf öğretmeni", YOK, "tuzak"),              # "sınıf" ~ sinif
    ],
    "ik": [
        ("maaş", "BrutMaas", "kontrol"),
        ("ücret", "BrutMaas", "yakin_kavram"),
        ("aylık", "BrutMaas", "esanlam"),               # çok anlamlı: maaş / her ay
        ("kazanç", "BrutMaas", "yakin_kavram"),
        ("bölümler", "Departman", "esanlam"),
        ("birim", "Departman", "esanlam"),
        ("görev", "Unvan", "yakin_kavram"),
        ("kadro", "Unvan", "yakin_kavram"),
        ("doğum yılı", "DogumYili", "kontrol"),
        ("yaş", "DogumYili", "yakin_kavram"),
        ("işe giriş", "IseGirisTarihi", "kontrol"),
        ("kıdem", "IseGirisTarihi", "yakin_kavram"),
        ("çalıştığı şehir", "Sehir", "kontrol"),
        ("lokasyon", "Sehir", "yakin_kavram"),
        ("çalışma modeli", "CalismaSekli", "esanlam"),
        ("performans notu", "PerformansPuani", "esanlam"),
        ("değerlendirme puanı", "PerformansPuani", "yakin_kavram"),
        ("kullanılan izin", "KullanilanIzinGun", "kontrol"),
        ("tatil günleri", "KullanilanIzinGun", "yakin_kavram"),
        ("ayrılış", "AyrilisTarihi", "kontrol"),
        ("çıkış tarihi", "AyrilisTarihi", "esanlam"),
        ("sicil no", "PersonelNo", "kisaltma"),
        ("çalışan numarası", "PersonelNo", "esanlam"),
        ("prim", YOK, "negatif"),
        ("mesai", YOK, "negatif"),
        ("eğitim durumu", YOK, "negatif"),
    ],
    "muze": [
        ("ziyaretçi sayısı", "Değer", "tek_olcu"),
        ("kaç kişi", "Değer", "tek_olcu"),
        ("ziyaretçiler", "Değer", "tek_olcu"),
        ("müzeler", "Müze Adı", "kontrol"),
        ("müzelerin adı", "Müze Adı", "kontrol"),
        ("yıllara", "Yıl", "kontrol"),
        ("sene", "Yıl", "esanlam"),
        ("bilet fiyatı", YOK, "negatif"),
        ("gelir", YOK, "negatif"),
        ("açılış yılı", YOK, "tuzak"),                  # "yıl" ~ Yıl
    ],
    "rayli": [
        ("yolcular", "passanger_cnt", "ingilizce"),
        ("geçiş sayısı", "passage_cnt", "ingilizce"),
        ("turnike geçişi", "passage_cnt", "ingilizce"),
        ("biniş sayısı", "passage_cnt", "ingilizce"),
        ("istasyonlar", "station_name", "ingilizce"),
        ("durak", "station_name", "ingilizce"),
        ("metro hattı", "line", "ingilizce"),
        ("hatlar", "line", "ingilizce"),
        ("ilçe", "town", "ingilizce"),
        ("semt", "town", "ingilizce"),
        ("ay", "transaction_month", "ingilizce"),
        ("gün", "transaction_day", "ingilizce"),
        ("yıl", "transaction_year", "ingilizce"),
        ("koordinat", KONUM, "belirsiz"),
        ("konum", KONUM, "belirsiz"),
        ("sefer sayısı", YOK, "negatif"),
        ("bilet ücreti", YOK, "negatif"),
        ("doluluk oranı", YOK, "negatif"),
    ],
    "dogalgaz_aylik": [
        ("tüketim", M3, "kontrol"),
        ("gaz kullanımı", M3, "yakin_kavram"),
        ("metreküp", M3, "aciklama"),
        ("harcanan doğalgaz", M3, "esanlam"),
        ("ay numarası", "Ay No", "kontrol"),
        ("aylar", "Ay No", "kontrol"),
        ("ilçeler", "İlçe", "kontrol"),
        ("semt", "İlçe", "yakin_kavram"),
        ("sene", "Yıl", "esanlam"),
        ("abone sayısı", YOK, "negatif"),
        ("fatura tutarı", YOK, "negatif"),
    ],
}


def main() -> None:
    satirlar = []
    for kisa, ornekler in ORNEKLER.items():
        dosya, kume = VERI[kisa]
        for ifade, beklenen, tur in ornekler:
            beklenen = [beklenen] if isinstance(beklenen, str) else list(beklenen)
            satirlar.append({"veri": dosya, "ifade": ifade, "beklenen": beklenen, "tur": tur, "kume": kume,
                             "kaynak": "gelistirici"})
    yol = KLASOR / "sutun_eslesme_gelistirici.jsonl"
    yol.write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in satirlar), encoding="utf-8")
    print(f"{len(satirlar)} örnek -> {yol.name}")


if __name__ == "__main__":
    main()
