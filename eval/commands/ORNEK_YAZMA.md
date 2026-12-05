# Deney örneklerini yazma rehberi

Bu sayfa sütun eşleştirme deneyi için. Amaç şu soruyu ölçmek: **bir kullanıcı bir sütunu kendi kelimeleriyle
andığında sistem doğru sütunu buluyor mu?**

Örneklerin bir kısmını sistemi hiç bilmeyen biri gibi senin yazman önemli. Hepsini sistemi geliştiren yazarsa,
farkında olmadan sistemin zaten bildiği kalıplara kayar ve sonuç olduğundan iyi görünür. Raporda iki kaynak
ayrı ayrı da gösterilecek.

## Ne yazacaksın?

Aşağıdaki 8 veri setinin her biri için **4–5 satır**, toplam 30–40 satır. Her satırın biçimi:

    veri | ifade | sütun

- **veri**: başlıktaki kısa ad (`okul`, `ik` …)
- **ifade**: bir komutta o sütunu nasıl anardın? Bir ya da birkaç kelime. Ek alabilir (`maaşların`, `bölümlere`).
- **sütun**: hangi sütunu kastediyorsun? Tablodaki adı aynen yaz. Hiçbir sütun karşılamıyorsa `-` yaz.

## İpuçları

- **Sütun adını tekrar etme.** Sütunun adı zaten "Satış Tutarı" ise "satış tutarı" yazmak kolay örnek olur.
  Gerçek bir kullanıcının kullanacağı başka kelimeleri düşün: halk dili, eş anlam, kısaltma, kurum jargonu.
- **Sütun adı İngilizce ya da ASCII ise** Türkçe nasıl sorardın? Bunları da yaz.
- **Her veri setinde 1 tane "yok" örneği yaz**: kullanıcının sorabileceği ama tabloda olmayan bir şey. Sistemin
  bunu uydurmadan "bulamadım" demesi gerekir.
- **Değer yazma.** Örneğin "Kardiyoloji" ya da "Kadıköy" yazma; burada yalnızca sütunlar ölçülüyor.
- Doğru ya da yanlış cevap yok. Aklına gelen ilk ifade genelde en değerlisi.

## Örnek (tabloda olmayan uydurma bir kütüphane verisi için)

Sütunlar: `kitap_adi`, `OduncTarihi`, `Gecikme Süresi (gün)`, `uye_tipi`

    kutuphane | eserlerin            | kitap_adi
    kutuphane | ne zaman alındığı    | OduncTarihi
    kutuphane | geç getirme          | Gecikme Süresi (gün)
    kutuphane | öğrenci mi hoca mı   | uye_tipi
    kutuphane | yazarın adı          | -

Yazdıklarını `eval/commands/kullanici_ornekleri.txt` dosyasına koy ya da doğrudan sohbete yapıştır.

---

**Ayar** veri setleri (satış, hastane, doğalgaz müşteri) eşikleri ayarlamak için, **sınama** veri setleri
(okul, İK, müze, raylı sistem, doğalgaz aylık) sona kadar kilitli tutulup son ölçüm için kullanılacak. Senin
için fark yok, hepsine aynı şekilde yaz.

## `satis`: Satış (bir şirketin satışları)

| Sütun | Tür | Örnek değerler |
|---|---|---|
| `Tarih` | tarih | 02.01.2023 … 30.12.2024 |
| `Bölge` | metin | İç Anadolu, Karadeniz, Akdeniz, Marmara |
| `Şehir` | metin | Mersin, Ankara, Rize, Bursa |
| `Ürün Kategorisi` | metin | Kırtasiye, Gıda, Giyim, Mobilya |
| `Satış Adedi` | sayı | 1 … 20 |
| `Satış Tutarı` | sayı | 45,5 … 176663,1 |
| `Müşteri No` | metin | M1075, M1199, M1129, M1061 |

## `hastane`: Hastane yatışları (2024)

| Sütun | Tür | Örnek değerler |
|---|---|---|
| `Protokol No` | sayı | 202.400.001 … 202.402.000 |
| `Yatış Tarihi` | tarih | 01.01.2024 … 31.12.2024 |
| `Taburcu Tarihi` | tarih | 02.01.2024 … 31.12.2024 |
| `Klinik` | metin | Dahiliye, Çocuk Sağlığı ve Hastalıkları, Genel Cerrahi, Göğüs Hastalıkları |
| `Yaş` | sayı | 0 … 90 |
| `Cinsiyet` | metin | Kadın, Erkek |
| `İlçe` | metin | Ortahisar, Akçaabat, Yomra, Of |
| `SGK` | evet/hayır | True, False |
| `Sigorta Türü` | metin | SGK, Özel Sigorta, Ücretli |
| `Yatış Süresi (gün)` | sayı | 1 … 37 |
| `Tedavi Maliyeti (TL)` | sayı | 1955,1 … 155628,1 |
| `Taburcu Şekli` | metin | İyileşme, Kendi İsteğiyle, Sevk, Exitus |

## `dogalgaz_musteri`: İlçelere göre doğalgaz abone ve kullanıcı sayıları

| Sütun | Tür | Örnek değerler |
|---|---|---|
| `yil` | sayı | 2010 … 2020 |
| `ilce` | metin | Beyoğlu, Bakırköy, Başakşehir, Bayrampaşa |
| `ilce_kodu` | sayı | 1103 … 2055 |
| `musteri_tipi` | metin | Ticari, Resmi Kurum, Mesken, İbadethane |
| `gaz_abone_sayisi` | sayı | 1 … 349.472 |
| `gaz_kullanici_sayisi` | sayı | 1 … 335.846 |
| `gaz_tuketimi` | sayı | 12.388 … 402.317.076 |

## `okul`: Bir lisenin not çizelgesi

| Sütun | Tür | Örnek değerler |
|---|---|---|
| `ogr_no` | sayı | 1000 … 1159 |
| `sinif` | sayı | 9 … 12 |
| `sube` | metin | A, B, C, D |
| `cinsiyet` | metin | K, E |
| `donem` | metin | 2024-2025 Güz, 2024-2025 Bahar |
| `ders` | metin | Matematik, Fizik, Kimya, Biyoloji |
| `haftalik_saat` | sayı | 2 … 6 |
| `vize_notu` | sayı | 14 … 100 |
| `final_notu` | sayı | 13 … 100 |
| `devamsizlik_gun` | sayı | 0 … 8 |

## `ik`: Bir şirketin personel listesi

| Sütun | Tür | Örnek değerler |
|---|---|---|
| `PersonelNo` | metin | P0001, P0002, P0003, P0004 |
| `Departman` | metin | Üretim, Satış, Lojistik, Pazarlama |
| `Unvan` | metin | Uzman, Uzman Yardımcısı, Kıdemli Uzman, Müdür |
| `Cinsiyet` | metin | Erkek, Kadın |
| `DogumYili` | sayı | 1974 … 2003 |
| `IseGirisTarihi` | tarih | 23.02.2004 … 13.12.2025 |
| `Sehir` | metin | İstanbul, Kocaeli, Ankara, İzmir |
| `CalismaSekli` | metin | Tam Zamanlı, Hibrit, Uzaktan |
| `BrutMaas` | sayı | 35.100 … 219.700 |
| `PerformansPuani` | sayı | 1,3 … 5 |
| `KullanilanIzinGun` | sayı | 3 … 27 |
| `AyrilisTarihi` | tarih | 28.10.2011 … 24.12.2025 |

## `muze`: İBB müzeleri yıllık ziyaretçi sayıları

| Sütun | Tür | Örnek değerler |
|---|---|---|
| `Müze Adı` | metin | Atatürk Müzesi, Aşiyan Müzesi, İtfaiye Müzesi, Tekfur Sarayı Müzesi |
| `Yıl` | sayı | 2021 … 2025 |
| `Değer` | sayı | 1320 … 4.170.559 |

## `rayli`: Metro/tramvay istasyonlarında yolcu sayıları (2023)

| Sütun | Tür | Örnek değerler |
|---|---|---|
| `passage_cnt` | sayı | 1 … 90.378 |
| `passanger_cnt` | sayı | 1 … 74.837 |
| `transaction_year` | sayı | 2023 … 2023 |
| `transaction_month` | sayı | 1 … 12 |
| `transaction_day` | sayı | 1 … 31 |
| `line` | metin | TCDD TASIMACILIK A.S., M7-KABATAS-MAHMUTBEY, T1-KABATAS-BAGCILAR, M4-KADIKOY-TAVSANTEPE |
| `station_name` | metin | MAHMUTBEY M7 HOL 1, Maltepe, Yenimahalle, Sögütlüçeşme |
| `station_number` | metin | MHY-MH1, ZEY-KBT, KGH-KG1, MHY-MH2 |
| `town` | metin | Fatih, Kadıköy, Bakırköy, Üsküdar |
| `longitude` | metin | 288.305.555.555.556, 288.425.555.555.556, 289.516.111.111.111, 29.015 |
| `latitude` | sayı | 41.013 … 411.399.722.222.222 |

## `dogalgaz_aylik`: İlçelere göre aylık doğalgaz tüketimi

| Sütun | Tür | Örnek değerler |
|---|---|---|
| `Yıl` | sayı | 2015 … 2023 |
| `Ay No` | sayı | 1 … 12 |
| `İlçe` | metin | ADALAR, ARNAVUTKÖY, ATAŞEHİR, AVCILAR |
| `Dogalgaz Tüketim Miktarı (m3)` | sayı | 28831,6 … 79742862,7 |
