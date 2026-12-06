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
| `sentetik_hastane.csv` | sağlık | Sentetik, `uret.py` | — | 2.000 |
| `sentetik_okul.csv` | eğitim | Sentetik, `uret.py` | — | 2.560 |
| `sentetik_ik.xlsx` | insan kaynakları | Sentetik, `uret.py` | — | 450 |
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

## Sentetik veri setleri

Hasta, öğrenci ve personel düzeyindeki veri KVKK nedeniyle açık değildir; bu alanlar için gerçekçi ama tamamen
üretilmiş veri kullanılır. `python eval/datasets/uret.py` sabit tohumla (2026) her seferinde aynı dosyaları üretir;
`tests/test_sentetik.py` bunu denetler. Raporda bu veri setleri açıkça "sentetik" olarak belirtilir.

Sütun adı ve dosya biçimleri bilerek farklıdır:

| Veri seti | Sütun adları | Dosya biçimi |
|---|---|---|
| hastane | Türkçe karakterli, birimli: `Yatış Süresi (gün)`, `SGK` | Türkçe Excel CSV'si: `;` ayraç, `,` ondalık, cp1254, `gg.aa.yyyy` |
| okul | ASCII, alt çizgili: `ogr_no`, `vize_notu`, `devamsizlik_gun` | UTF-8 CSV |
| ik | bitişik büyük harfli: `IseGirisTarihi`, `BrutMaas` | XLSX, tarih hücreleri |

Gerçekçilik için ilişkiler kurulmuştur: kışın göğüs hastalıkları yatışları artar, kadın doğum hastaları kadın,
çocuk hastaları 18 yaş altıdır; final notu vize notuyla ilişkilidir, A şubesi biraz öndedir; maaş unvan, kıdem ve
departmana bağlıdır. Bilinçli boşluklar: yıl sonunda hâlâ yatan hastaların taburcu bilgisi, sınava girmeyen
öğrencinin final notu, çalışmaya devam edenin ayrılış tarihi.

### Görülmemiş veri setleri (genelleme ölçümü)

`python eval/datasets/uret_yeni.py` (tohum 20261207). Sistem geliştirilirken hiç görülmedi; üzerlerindeki ilk ölçüm
"görülmemiş veri" sonucu olarak kaydedilir, sonra geliştirme verisine dönüşür.

| Veri seti | Sütun adları | Dosya biçimi | Tuzak |
|---|---|---|---|
| gorulmemis_ayakkabi | Türkçe, boşluklu: `Ayakkabı Numarası`, `Model Türü`, `İade` | `;` ayraçlı UTF-8 CSV, `gg.aa.yyyy` | adında "numara" geçen ama kimlik olmayan beden sütunu |
| gorulmemis_kafe | küçük harfli, simgeli: `fiyat (₺)`, `sipariş zamanı` | UTF-8 CSV, saatli tarih | `bahşiş` çoğunlukla boş; küçük harfli değerler (`tatlı`) |

## Dış kaynak: KeNet (Türkçe WordNet)

Sütun eşleştirme modelinin eş anlam sözlüğüyle uyarlanmasında kullanılır. 54 MB olduğu için repoya konmaz;
`harici/kenet/kenet.xml` altına indirilir (git dışı):

    curl -L -o harici/kenet/kenet.xml https://raw.githubusercontent.com/StarlangSoftware/TurkishWordNet/master/kenet.xml

- Kaynak: <https://github.com/StarlangSoftware/TurkishWordNet> (indirme: 2026-12-05)
- Lisans: README'ye göre veri dosyaları CC BY-SA 4.0, kod GPL-3.0; XML dosyasının başlığında `license="GPL-3"`
  yazar. İkisi de akademik kullanıma ve uyarlamaya izin verir; uyarlanmış model paylaşılırsa aynı lisansla
  paylaşılmalıdır.
- Atıf: Bakay, Ö., Ergelen, Ö., Sarmış, E., Yıldırım, S., Arıcan, B. N., Kocabalcıoğlu, A., Özçelik, M., Sanıyar, E.,
  Kuyrukçu, O., Avar, B., Yıldız, O. T. (2021). *Turkish WordNet KeNet*. Proceedings of the 11th Global Wordnet
  Conference, 166–174. <https://doi.org/10.18653/v1/2021.gwc-1.19>
- SHA-256: `4023b4f815dcae78171c69d26e6f31aae3ba70c98fb2e44919a09e87d673d66c  kenet.xml`
- Türetilen, git'teki dosya: `resources/genel_kelimeler.txt` (KeNet'in tek kelimelik girdileri, ~48 bin; kökbulucu
  gerçek kelimeleri bölmesin diye). Üretim: `python -m eval.anlam.kur kelimeler`. Lisans: CC BY-SA 4.0, atıf yukarıda

## SHA-256 (gerçek veri setleri)

```
e189d504e04f553f663e0d2e13781481f5e33d42297606a221ca67b061b2ed43  ibb_dogalgaz_aylik.xlsx
9ecd4f4403ea4f910cdae686772311147e65d3e0d0b52c3bd585739827ce036a  ibb_dogalgaz_musteri.csv
f120d4cd520aaed770e86513fe355a5249771a6f05adecdf0b3f396dbd457150  ibb_muze_ziyaretci.xlsx
6b2b309fe9bc06e92a56331faa3330bdecaafe9d249027f67b75c9e7a33fa6ba  ibb_rayli_sistem_2023.csv
```
