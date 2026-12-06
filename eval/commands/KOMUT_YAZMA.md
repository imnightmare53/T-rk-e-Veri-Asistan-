# Komut yazma rehberi (görülmemiş veri kümeleri)

Aşağıda sistemin geliştirilirken hiç görmediği 5 tablo var. Amaç şu soruyu ölçmek: **sistem daha önce görmediği
bir tabloya sorulan doğal Türkçe komutları anlıyor mu?**

## Ne yazacaksın?

Her tablo için **4–6 komut**, toplam 20–30. Her satırın biçimi:

    veri | komut

- **veri**: başlıktaki kısa ad (`ayakkabi`, `kafe`, `kutuphane`, `emlak`, `kargo`)
- **komut**: bu tabloyu yüklemiş biri olarak sisteme ne yazardın? Nasıl aklına geliyorsa öyle yaz.

Beklenen planları ben yazacağım, sen kontrol edeceksin. Sen yalnızca komutu yaz.

## İpuçları

- **Sütun adlarını aynen kopyalama.** "GecikmeGun" yerine "kaç gün geç getirilmiş", "ucret_tl" yerine "kargo
  ücreti" gibi, gerçek bir kullanıcının yazacağı gibi yaz.
- **Farklı türde sorular karıştır:** toplam, ortalama, kaç tane, en çok/en az, ilk 5, belli bir değere göre
  filtre ("Of'taki"), tarih ("mart ayında", "son 3 ay"), iki şeyin ilişkisi, grafik isteği.
- **Kısa da olabilir, uzun da:** "ilçelere göre fiyat" da olur, "2025'te Ortahisar'da 3+1 dairelerin ortalama
  fiyatı ne kadar" da.
- **Her tabloda 1 tane cevaplanamayacak soru yaz:** tabloda olmayan bir şey ("kargoyu kim teslim aldı",
  "ev manzaralı mı"). Sistemin bunu uydurmadan "anlayamadım" demesi gerekir.
- Kilitli dosyadaki komutlarını kopyalama, onlar dönem sonu sınavı. Bu tablolar zaten farklı.
- Yazım hatası, Türkçe karakter eksikliği, devrik cümle serbest: gerçek kullanıcı da öyle yazar.

Yazdıklarını `eval/commands/kullanici_komutlari.txt` dosyasına koy ya da doğrudan sohbete yapıştır.

---

## `ayakkabi`: Bir ayakkabı mağazası zincirinin 2024-2025 satışları (her satır bir satış)

600 satır.

| Sütun | Tür | Değerler |
|---|---|---|
| `Satış Tarihi` | tarih | 01.01.2024 – 31.12.2025 |
| `Mağaza` | metin | Ataşehir, Bakırköy, Beşiktaş, Kadıköy |
| `Marka` | metin | Adidas, Kinetix, Lescon, Nike, Puma, Skechers |
| `Model Türü` | metin | Bot, Günlük, Sandalet, Spor |
| `Renk` | metin | Beyaz, Gri, Kırmızı, Lacivert, Siyah |
| `Ayakkabı Numarası` | sayı | 36 – 45 |
| `Fiyat` | sayı | 950 – 4780 |
| `Adet` | sayı | 1 – 3 |
| `İade` | evet/hayır | Evet, Hayır |

İlk 3 satır:

```
Satış Tarihi   Mağaza   Marka Model Türü  Renk  Ayakkabı Numarası  Fiyat  Adet  İade
  2025-09-03 Bakırköy Kinetix       Spor   Gri                 39   1860     1 False
  2024-06-17 Beşiktaş    Puma   Sandalet Siyah                 40   3080     1 False
  2024-01-03 Beşiktaş  Adidas     Günlük   Gri                 41   2680     1 False
```

## `kafe`: Üç şubeli bir kafenin Mart-Haziran 2025 siparişleri (her satır bir sipariş)

900 satır.

| Sütun | Tür | Değerler |
|---|---|---|
| `sipariş zamanı` | tarih | 01.03.2025 – 28.06.2025 |
| `şube` | metin | Cihangir, Moda, Nişantaşı |
| `ürün` | metin | Brownie, Cheesecake, Latte, Limonata, Sandviç, Soğuk Kahve, Tost, Türk Kahvesi, Çay |
| `kategori` | metin | soğuk içecek, sıcak içecek, tatlı, yiyecek |
| `adet` | sayı | 1 – 4 |
| `fiyat (₺)` | sayı | 25 – 150 |
| `tutar (₺)` | sayı | 25 – 600 |
| `ödeme yöntemi` | metin | Kart, Nakit, Yemek Kartı |
| `bahşiş` | sayı | 5 – 50 (boş: 643) |

İlk 3 satır:

```
     sipariş zamanı     şube     ürün     kategori  adet  fiyat (₺)  tutar (₺) ödeme yöntemi  bahşiş
2025-05-17 08:49:00 Cihangir Limonata soğuk içecek     2         80        160          Kart      28
2025-05-03 15:16:00     Moda  Sandviç      yiyecek     1        150        150   Yemek Kartı    <NA>
2025-06-02 21:33:00 Cihangir     Tost      yiyecek     3        120        360          Kart    <NA>
```

## `kutuphane`: Bir üniversite kütüphanesinin 2025 ödünç kayıtları (her satır bir ödünç)

800 satır.

| Sütun | Tür | Değerler |
|---|---|---|
| `OduncTarihi` | tarih | 01.01.2025 – 31.12.2025 |
| `IadeTarihi` | tarih | 10.01.2025 – 09.02.2026 |
| `KitapTuru` | metin | Bilim, Felsefe, Roman, Tarih, Çocuk, Şiir |
| `SayfaSayisi` | sayı | 55 – 640 |
| `UyeTipi` | metin | Akademisyen, Misafir, Personel, Öğrenci |
| `Sube` | metin | Kanuni, Merkez, Tıp Fakültesi |
| `GecikmeGun` | sayı | 0 – 29 |
| `GecikmeCezasi` | sayı | 0 – 72.5 |

İlk 3 satır:

```
OduncTarihi IadeTarihi KitapTuru  SayfaSayisi     UyeTipi          Sube  GecikmeGun  GecikmeCezasi
 2025-02-23 2025-03-15     Çocuk          106 Akademisyen        Merkez           0            0.0
 2025-12-24 2026-01-06     Roman          346     Öğrenci Tıp Fakültesi           0            0.0
 2025-02-10 2025-02-22     Tarih          464     Öğrenci        Merkez           0            0.0
```

## `emlak`: Trabzon'da satılık daire ilanları (her satır bir ilan)

500 satır.

| Sütun | Tür | Değerler |
|---|---|---|
| `İlan Tarihi` | tarih | 01.06.2025 – 26.01.2026 |
| `İlçe` | metin | Akçaabat, Araklı, Of, Ortahisar, Yomra |
| `Oda Sayısı` | metin | 1+1, 2+1, 3+1, 4+1, 5+1 |
| `Brüt m²` | sayı | 40 – 221 |
| `Bina Yaşı` | sayı | 0 – 39 |
| `Kat` | sayı | -1 – 11 |
| `Isınma` | metin | Doğalgaz (Kombi), Klima, Merkezi, Soba |
| `Eşyalı` | evet/hayır | Evet, Hayır |
| `Fiyat (TL)` | sayı | 612.000 – 5.507.000 |

İlk 3 satır:

```
İlan Tarihi      İlçe Oda Sayısı  Brüt m²  Bina Yaşı  Kat           Isınma  Eşyalı  Fiyat (TL)
 2025-10-27 Ortahisar        1+1       70          8    6          Merkezi   False     2234000
 2026-01-04 Ortahisar        2+1      106         25    5 Doğalgaz (Kombi)    True     2515000
 2025-07-29        Of        4+1      150         24    2 Doğalgaz (Kombi)   False     1957000
```

## `kargo`: Bir kargo platformunun 2025 gönderileri (her satır bir gönderi)

1200 satır.

| Sütun | Tür | Değerler |
|---|---|---|
| `gonderi_no` | metin | örn. KG100000, KG100001, KG100002 |
| `cikis_zamani` | tarih | 01.01.2025 – 27.10.2025 |
| `firma` | metin | Anadolu Lojistik, Hızlı Kargo, Kuzey Ekspres, Yurtiçi Dağıtım |
| `cikis_sehri` | metin | Ankara, Bursa, Trabzon, İstanbul, İzmir |
| `varis_sehri` | metin | Ankara, Antalya, Erzurum, Trabzon, Van, İstanbul, İzmir |
| `agirlik_kg` | sayı | 0.2 – 32.6 |
| `teslim_suresi_saat` | sayı | 2 – 177 (boş: 181) |
| `ucret_tl` | sayı | 67.35 – 651.87 |
| `durum` | metin | Kayıp, Teslim Edildi, Yolda, İade |

İlk 3 satır:

```
gonderi_no        cikis_zamani           firma cikis_sehri varis_sehri  agirlik_kg  teslim_suresi_saat  ucret_tl         durum
  KG100000 2025-10-07 22:00:00     Hızlı Kargo    İstanbul     Antalya         3.9                  64    150.00 Teslim Edildi
  KG100001 2025-08-31 19:00:00 Yurtiçi Dağıtım      Ankara     Erzurum         2.4                  25    109.11 Teslim Edildi
  KG100002 2025-10-05 19:00:00   Kuzey Ekspres      Ankara     Erzurum         7.8                  37    206.20 Teslim Edildi
```

