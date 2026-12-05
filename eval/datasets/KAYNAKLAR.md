# Veri setleri: kaynaklar ve lisanslar

## İlke

Gerçek veri setleri kaynaktan indirildiği gibi, **hiç değiştirilmeden** saklanır. Sistem kamu verisindeki
dağınıklıkla (bozuk değerler, karışık sayı biçimleri, geniş tablolar) baş edebilmelidir; temizlenmiş veriyle
ölçüm yapmak sonuçları olduğundan iyi gösterir. Dosyaların bozulmadığı aşağıdaki SHA-256 özetleriyle
doğrulanabilir (`sha256sum eval/datasets/ibb_*`).

## Lisans ve atıf (İBB veri setleri)

İBB veri setleri **İstanbul Büyükşehir Belediyesi Açık Veri Lisansı** ile yayımlanmıştır: kopyalama,
dağıtma, uyarlama ve ticari kullanım serbesttir; kaynağa atıf zorunludur. Lisans:
<https://data.ibb.gov.tr/license>

> Atıf 4.0 Uluslararası (CC BY 4.0) kapsamında lisanslanan kamu sektörü bilgilerini içerir.
> Kaynak: İBB Açık Veri Portalı, <https://data.ibb.gov.tr>

Bu çalışma İBB tarafından onaylanmış ya da desteklenmiş değildir.

## Veri setleri

| Dosya | Alan | Kaynak | İndirme | Satır |
|---|---|---|---|---|
| `satis.csv` | satış | Sentetik (proje için üretildi) | — | 300 |
| `ibb_dogalgaz_aylik.xlsx` | enerji | [İlçe Bazında Aylık Doğalgaz Tüketim Miktarı](https://data.ibb.gov.tr/dataset/ilce-bazinda-aylik-dogalgaz-tuketim-miktari) | 2026-12-05 | 3.900 |
| `ibb_dogalgaz_musteri.csv` | enerji | [İlçelere ve Müşteri Tipine Göre Doğalgaz Verisi](https://data.ibb.gov.tr/dataset/istanbul-icin-ilcelere-ve-musteri-tipine-gore-dogalgaz-abone-ve-kullanici-sayilari) | 2026-12-05 | 2.750 |
| `ibb_muze_ziyaretci.xlsx` | kültür | [Müzelerimiz ve Ziyaretçi Sayıları](https://data.ibb.gov.tr/dataset/muzelerimiz-ve-ziyaretci-sayilari) | 2026-12-05 | 39 |
| `ibb_rayli_sistem_2023.csv` | ulaşım | [Raylı Sistemler İstasyon Bazlı Yolcu ve Yolculuk Sayıları](https://data.ibb.gov.tr/dataset/rayli-sistemler-istasyon-bazli-yolcu-ve-yolculuk-sayilari) (2023 dosyası) | 2026-12-05 | 107.963 |

## Bilinen özellikler (sistemin baş etmesi gerekenler)

- **ibb_dogalgaz_aylik**: tarih sütunu yok, `Yıl` ve `Ay No` ayrı sütunlar; birim sütun adında parantez
  içinde (`Dogalgaz Tüketim Miktarı (m3)`); Türkçe karakterli ve karaktersiz yazım bir arada.
- **ibb_dogalgaz_musteri**: ASCII alt çizgili sütun adları (`gaz_abone_sayisi`); İngilizce binlik biçimi
  (`1,053,017`); abone ve kullanıcı sütunlarında kaynakta bozuk değerler (`31,62`: büyük olasılıkla
  `31,620`); `yil` sütununda açıklamalı değer (`2020 (Ocak-Nisan)`: eksik dönem); `gaz_tuketimi` ilçe
  toplamı olup her müşteri tipi satırında tekrar eder (toplanırsa çift sayılır).
- **ibb_muze_ziyaretci**: geniş biçim, yıllar sütun adı (`2021 … 2025`); eski yıllarda boş hücreler
  (müze henüz açık değil). `data/reshape.py` bunu `Müze Adı │ Yıl │ Değer` biçimine çevirir (106 satır).
- **ibb_rayli_sistem_2023**: İngilizce sütun adları (`passage_cnt`, `town`, kaynakta yazım hatalı
  `passanger_cnt`); tarih üç ayrı sütunda (yıl/ay/gün); koordinatlar kaynakta bozuk (binlik noktalarıyla
  `289.343.888.888.889`, Excel'in tarihe çevirdiği `29.Eyl`); ~108 bin satır (hız ölçümü).

## SHA-256

```
e189d504e04f553f663e0d2e13781481f5e33d42297606a221ca67b061b2ed43  ibb_dogalgaz_aylik.xlsx
9ecd4f4403ea4f910cdae686772311147e65d3e0d0b52c3bd585739827ce036a  ibb_dogalgaz_musteri.csv
f120d4cd520aaed770e86513fe355a5249771a6f05adecdf0b3f396dbd457150  ibb_muze_ziyaretci.xlsx
6b2b309fe9bc06e92a56331faa3330bdecaafe9d249027f67b75c9e7a33fa6ba  ibb_rayli_sistem_2023.csv
```
