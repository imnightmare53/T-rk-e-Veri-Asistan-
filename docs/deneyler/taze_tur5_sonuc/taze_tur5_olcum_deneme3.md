# taze_tur5 ölçümü (deneme 3)

Tarih: 2026-12-14 12:05. Kod: commit `df37baf13aacf91f7b15679061f0fe6dfda89359`. Bugün (göreli tarihler): 2026-12-13.

Sistem (iki satırda aynı, yalnız sütun eşleştiricinin anlam modeli farklı): tek Gemma sunucusu, iki adaptör, istekler sırayla (L250, Y, gerekirse T); seçim P5 (T'li havuz), sonuç kontrolü açık, tutarlılık kontrolü yok; puanlama geniş. K: anlam modeli yok. K+Bilge: Bilge-embedding-1B, τ 0,75, kök biçim, `sts` istemi, CPU float32.

Sorulara cevap veren sanal kullanıcı: **kâhin kullanıcı (oracle, üst sınır)**. Kodda ve ön kayıtta 'bilge' (b) adıyla geçer; Bilge modeliyle ilgisi yoktur.

Komut: 60 (53 cevaplanmalı, 7 anlamamalı), tablo: 5; iki satır aynı komutlarda, dosyadaki sırayla.

## Ana ölçüt: en fazla 2 soruyla doğru (cevaplanmalı)

- K: **42/53 (%79.2; %95 Wilson %66.5–%88.0)**
- K+Bilge: **42/53 (%79.2; %95 Wilson %66.5–%88.0)**
- Yalnız K'nin doğru bildiği: 0; yalnız K+Bilge'nin: 0; McNemar kesin testi p = 1.0000

## Karar kuralı (DONDURMA.md, "Bilge'nin ürüne girme kuralı")

| şart | K | K+Bilge | sonuç |
|---|---|---|---|
| (a) birincil ölçüt (p 1.0000; sağlanmadı) | 42 | 42 | KALDI |
| (a) için: T'nin sorulduğu komut | 38/60 | 40/60 | — |
| (b) uyarısız yanlış (bütün komutlar) | 6 | 6 | GEÇTİ |
| (c) komut başına ortalama süre, fark ≤ 1,0 sn | 10.44 sn | 10.64 sn | GEÇTİ |

**Sonuç: K+Bilge ürüne GİRMEZ (ölçüldü, alınmadı).**

## Komut başına süre (kural + anlam modeli + dil modelleri)

| satır | ortalama | ortanca | T'nin sorulduğu komut |
|---|---|---|---|
| K | 10.44 sn | 9.89 sn | 38/60 (%63.3) |
| K+Bilge | 10.64 sn | 10.33 sn | 40/60 (%66.7) |

## P5 + sonuç kontrolü (taze_tur4'ün tablosu)

| satır / küme | sorusuz doğru | ≤1 soruyla doğru | ≤2 soruyla doğru | soru oranı (payda: bütün komutlar) | ort. soru (payda: bütün komutlar) | açma isteği | uyarısız yanlış | "Diğer" ile doğru | anlamamalı: doğru ret | sonuç kontrolünün doğruya gereksiz uyarısı |
|---|---|---|---|---|---|---|---|---|---|---|
| K, toplam (53 + 7) | 33 | 38 | 42 | 18/60 (%30.0) | 0.42 | 5 | 6 | 3 | 4/7 | 2 |
| K+Bilge, toplam (53 + 7) | 33 | 38 | 42 | 18/60 (%30.0) | 0.43 | 4 | 6 | 3 | 4/7 | 2 |
| K, tablo: data.csv (9 + 1) | 3 | 3 | 4 | 5/10 (%50.0) | 0.70 | 3 | 2 | 0 | 0/1 | 0 |
| K+Bilge, tablo: data.csv (9 + 1) | 3 | 3 | 4 | 5/10 (%50.0) | 0.70 | 3 | 2 | 0 | 0/1 | 0 |
| K, tablo: locations.csv (9 + 1) | 7 | 8 | 8 | 2/10 (%20.0) | 0.30 | 0 | 1 | 0 | 0/1 | 0 |
| K+Bilge, tablo: locations.csv (9 + 1) | 7 | 8 | 8 | 2/10 (%20.0) | 0.30 | 0 | 1 | 0 | 0/1 | 0 |
| K, tablo: tofas.csv (13 + 2) | 8 | 11 | 11 | 4/15 (%26.7) | 0.27 | 1 | 1 | 2 | 2/2 | 1 |
| K+Bilge, tablo: tofas.csv (13 + 2) | 8 | 11 | 11 | 4/15 (%26.7) | 0.27 | 1 | 1 | 2 | 2/2 | 1 |
| K, tablo: turkiye_2026_bankacilik_verisi-selected-columns.csv (13 + 2) | 11 | 12 | 12 | 4/15 (%26.7) | 0.33 | 1 | 0 | 0 | 1/2 | 1 |
| K+Bilge, tablo: turkiye_2026_bankacilik_verisi-selected-columns.csv (13 + 2) | 11 | 12 | 12 | 4/15 (%26.7) | 0.40 | 0 | 0 | 0 | 1/2 | 1 |
| K, tablo: turkiye_ilce_nufusu.csv (9 + 1) | 4 | 4 | 7 | 3/10 (%30.0) | 0.60 | 0 | 2 | 1 | 1/1 | 0 |
| K+Bilge, tablo: turkiye_ilce_nufusu.csv (9 + 1) | 4 | 4 | 7 | 3/10 (%30.0) | 0.60 | 0 | 2 | 1 | 1/1 | 0 |

Payda: ≤n soruyla doğru için cevaplanmalı komutlar; soru oranı ve ortalama soru için bütün komutlar (açma isteği 1 etkileşim).

## Ortam, kapılar ve eşiksiz kayıtlar

- Kapatılması gereken uygulamalardan açık olan yok.
- Bilgi: Edge WebView (msedgewebview2.exe ×6): kaçınılmaz sistem bileşeni (Windows SearchHost açar); çalışma kümesi toplam 433 MB
- Güç: şarja takılı (pil %100); güç planı Dengeli (381b4222-f694-41f0-9685-ff5bb260df2e); güç modu En iyi performans (ded574b5-45a0-4f42-8737-46345c09c238)
- E5 kaydı 2026-12-14 11:35:52 (1 dk önce, aynı açılış); o andaki ortam:
-   Kapatılması gereken uygulamalardan açık olan yok.
-   Bilgi: Edge WebView (msedgewebview2.exe ×13): kaçınılmaz sistem bileşeni (Windows SearchHost açar); çalışma kümesi toplam 1185 MB
-   sistem: {'fiziksel_toplam': 16085, 'fiziksel_bos': 8612, 'sanal_sinir': 30593, 'sanal_bos': 23158}
- E5 (sunucular başlamadan önce): boş sanal 23158 MB (22,6 GB) >= 17,5 GB: GEÇTİ
- Konsol Hızlı Düzenleme (bilgi, kapı değil): ölçüm boyunca kapalı (mod 0x01f7 -> 0x01b7, geri okundu); bitince eski hâline döner
- sütun anlamlandırma (komut süresine katılmaz): 5 tablo, 6.5 sn (önbellekte olmayan tablo Gemma ile bir kez)
- Gemma ısınması: 3 geliştirme komutu × 3 model, 38.2 sn (sayılmaz)
- Bilge sunucusu 47.3 sn'de hazır (SHA 2.9 sn, yükleme 42.9 sn); kimlik ön kayıtla aynı
- Bilge güç kısması (sunucu hazır, ilk komuttan önce): pid 15372, ControlMask 1, StateMask 0: kapalı (doğrulandı)
- E4 (ilk komuttan önce): Bilge çalışma kümesi 5665 MB >= 5500 MB: GEÇTİ
- E6 (iki sunucu yüklü, ilk komuttan önce): boş sanal 8570 MB (8,4 GB) >= 2,0 GB: GEÇTİ
- E3 (ilk komuttan önce; bilgi, kapı değil): 20 tek ifade (HTTP dahil) ortanca 266.4 ms, en çok 276.3 ms
- Soğuma beklemesi: 300 sn
- bellek penceresi açıldı: no 1, 2026-12-14T11:54:07
- sütun kodlama (komut süresine katılmaz): 5 tablo, toplam 5.16 sn; tablo başına locations.csv 1.20 sn, data.csv 1.03 sn, tofas.csv 1.05 sn, turkiye_ilce_nufusu.csv 0.74 sn, turkiye_2026_bankacilik_verisi-selected-columns.csv 1.15 sn
- E3-son (ölçüm sonunda; bilgi, kapı değil): 20 tek ifade (HTTP dahil) ortanca 231.6 ms, en çok 268.7 ms
- bitiş denetimi: istek 141, hata 0, gönderilemeyen 0, pid aynı, bellek penceresi aynı
- Bilge güç kısması (ölçüm sonunda): pid 15372, ControlMask 1, StateMask 0: kapalı (doğrulandı)
- E4-boyunca (K+Bilge satırı boyunca): en düşük Bilge çalışma kümesi 5686 MB (2026-12-14T11:54:59; pencere 1, 2026-12-14T11:54:07'dan beri 887 örnek, okunamayan 0, en uzun aralık 1.02 sn) >= 5500 MB: GEÇTİ
- E4 (ölçüm sonunda): Bilge çalışma kümesi 5687 MB >= 5500 MB: GEÇTİ
- /kodla gecikmeleri (bilgi):
-   tek ifade: 136 istek, 136 metin; istemci (HTTP dahil) ortanca 211.3 ms, p90 266.4, en çok 387.2; sunucu ortanca 204.8 ms
-   çok metinli: 5 istek, 41 metin; istemci (HTTP dahil) ortanca 1050.1 ms, p90 1200.3, en çok 1200.3; sunucu ortanca 1048.5 ms
- bağlam taşması (istem bağlamı aştı; o aday cevap veremedi sayıldı, ölçüm sürdü; dondurma-5b; bitirilen komutlarda): K: T 1; K+Bilge: T 1
- Isı/işlemci kaydı (5 sn'de bir; bilgi, kapı değil; ısıl bölge ACPI bölgesi; süre: evrenin duvar saati süresi):
- - sütun anlamlandırma (süre 6.5 sn): 1 örnek; işlemci performansı ortanca %135 (en düşük %135); frekans ortanca 1826 MHz; sıcaklık ortanca 85.9 °C, en çok 85.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - Gemma ısınması (süre 38.2 sn): 7 örnek; işlemci performansı ortanca %168 (en düşük %147); frekans ortanca 1826 MHz; sıcaklık ortanca 72.9 °C, en çok 82.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - K satırı (süre 10.6 dk): 127 örnek; işlemci performansı ortanca %175 (en düşük %128); frekans ortanca 1871 MHz; sıcaklık ortanca 94.9 °C, en çok 96.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - Bilge açılışı (süre 54.1 sn): 11 örnek; işlemci performansı ortanca %168 (en düşük %127); frekans ortanca 1915 MHz; sıcaklık ortanca 96.9 °C, en çok 96.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - soğuma (süre 5.0 dk): 60 örnek; işlemci performansı ortanca %42 (en düşük %36); frekans ortanca 1826 MHz; sıcaklık ortanca 59.9 °C, en çok 80.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - K+Bilge sütun kodlama (süre 12.5 sn): 2 örnek; işlemci performansı ortanca %192 (en düşük %178); frekans ortanca 1936 MHz; sıcaklık ortanca 76.4 °C, en çok 78.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - K+Bilge satırı (süre 10.6 dk): 128 örnek; işlemci performansı ortanca %180 (en düşük %126); frekans ortanca 1871 MHz; sıcaklık ortanca 93.9 °C, en çok 96.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - son kontroller (süre 4.7 sn): 1 örnek; işlemci performansı ortanca %143 (en düşük %143); frekans ortanca 1920 MHz; sıcaklık ortanca 96.9 °C, en çok 96.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - puanlama (süre 1.1 sn): örnek yok (5 sn'den kısa)
