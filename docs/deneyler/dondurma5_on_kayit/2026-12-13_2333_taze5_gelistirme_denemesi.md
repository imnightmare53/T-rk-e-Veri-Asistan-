# taze5_olcum geliştirme denemesi (tur1; taze_tur5 ölçümü DEĞİL)

Uçtan uca kod yolu denemesi (kullanıcı kararı E3, 2026-12-13): tur1'in 47 komutu; deneme defteri, deneme hakkı ve deneme commit'i yok. Gemma ısınması tur1'in ilk 3 komutunu kullanır (ölçülen komutlarla aynı). Bu denemeden sonra yalnız teknik hatalar düzeltilir; aşağıdaki sayılara göre hiçbir eşik ya da ayar değişmez (DONDURMA.md, ön kayıt eki).

Tarih: 2026-12-14 00:42. Kod: commit `2f45a47915da2dbff42236b49e8d029057d1338e`. Bugün (göreli tarihler): 2026-12-06.

Sistem (iki satırda aynı, yalnız sütun eşleştiricinin anlam modeli farklı): tek Gemma sunucusu, iki adaptör, istekler sırayla (L250, Y, gerekirse T); seçim P5 (T'li havuz), sonuç kontrolü açık, tutarlılık kontrolü yok; puanlama geniş. K: anlam modeli yok. K+Bilge: Bilge-embedding-1B, τ 0,75, kök biçim, `sts` istemi, CPU float32.

Sorulara cevap veren sanal kullanıcı: **kâhin kullanıcı (oracle, üst sınır)**. Kodda ve ön kayıtta 'bilge' (b) adıyla geçer; Bilge modeliyle ilgisi yoktur.

Komut: 47 (39 cevaplanmalı, 8 anlamamalı), tablo: 3; iki satır aynı komutlarda, dosyadaki sırayla.

## Ana ölçüt: en fazla 2 soruyla doğru (cevaplanmalı)

- K: **35/39 (%89.7; %95 Wilson %76.4–%95.9)**
- K+Bilge: **34/39 (%87.2; %95 Wilson %73.3–%94.4)**
- Yalnız K'nin doğru bildiği: 1; yalnız K+Bilge'nin: 0; McNemar kesin testi p = 1.0000

## Karar kuralı (DONDURMA.md, "Bilge'nin ürüne girme kuralı")

| şart | K | K+Bilge | sonuç |
|---|---|---|---|
| (a) birincil ölçüt (p 1.0000; sağlanmadı) | 35 | 34 | KALDI |
| (a) için: T'nin sorulduğu komut | 34/47 | 34/47 | — |
| (b) uyarısız yanlış (bütün komutlar) | 3 | 4 | KALDI |
| (c) komut başına ortalama süre, fark ≤ 1,0 sn | 10.51 sn | 10.97 sn | GEÇTİ |

**Sonuç: K+Bilge ürüne GİRMEZ (ölçüldü, alınmadı).**

## Komut başına süre (kural + anlam modeli + dil modelleri)

| satır | ortalama | ortanca | T'nin sorulduğu komut |
|---|---|---|---|
| K | 10.51 sn | 10.89 sn | 34/47 (%72.3) |
| K+Bilge | 10.97 sn | 11.35 sn | 34/47 (%72.3) |

## P5 + sonuç kontrolü (taze_tur4'ün tablosu)

| satır / küme | sorusuz doğru | ≤1 soruyla doğru | ≤2 soruyla doğru | soru oranı (payda: bütün komutlar) | ort. soru (payda: bütün komutlar) | açma isteği | uyarısız yanlış | "Diğer" ile doğru | anlamamalı: doğru ret | sonuç kontrolünün doğruya gereksiz uyarısı |
|---|---|---|---|---|---|---|---|---|---|---|
| K, toplam (39 + 8) | 25 | 32 | 35 | 19/47 (%40.4) | 0.51 | 2 | 3 | 2 | 0/8 | 3 |
| K+Bilge, toplam (39 + 8) | 25 | 31 | 34 | 18/47 (%38.3) | 0.49 | 2 | 4 | 2 | 0/8 | 3 |
| K, tablo: Sleep_health_and_lifestyle_dataset.csv (13 + 2) | 7 | 11 | 12 | 7/15 (%46.7) | 0.53 | 0 | 1 | 0 | 0/2 | 1 |
| K+Bilge, tablo: Sleep_health_and_lifestyle_dataset.csv (13 + 2) | 7 | 11 | 12 | 7/15 (%46.7) | 0.53 | 0 | 1 | 0 | 0/2 | 1 |
| K, tablo: Social_media_impact_on_life.csv (13 + 3) | 10 | 11 | 11 | 6/16 (%37.5) | 0.44 | 2 | 0 | 0 | 0/3 | 0 |
| K+Bilge, tablo: Social_media_impact_on_life.csv (13 + 3) | 10 | 10 | 10 | 5/16 (%31.2) | 0.38 | 2 | 1 | 0 | 0/3 | 0 |
| K, tablo: student_data.csv (13 + 3) | 8 | 10 | 12 | 6/16 (%37.5) | 0.56 | 0 | 2 | 2 | 0/3 | 2 |
| K+Bilge, tablo: student_data.csv (13 + 3) | 8 | 10 | 12 | 6/16 (%37.5) | 0.56 | 0 | 2 | 2 | 0/3 | 2 |

Payda: ≤n soruyla doğru için cevaplanmalı komutlar; soru oranı ve ortalama soru için bütün komutlar (açma isteği 1 etkileşim).

## Ortam, kapılar ve eşiksiz kayıtlar

- Kapatılması gereken uygulamalardan açık olan yok.
- Bilgi: Edge WebView (msedgewebview2.exe ×12): kaçınılmaz sistem bileşeni (Windows SearchHost açar); çalışma kümesi toplam 592 MB
- Güç: şarja takılı (pil %90); güç planı Dengeli (381b4222-f694-41f0-9685-ff5bb260df2e); güç modu En iyi performans (ded574b5-45a0-4f42-8737-46345c09c238)
- E5 kaydı 2026-12-13 23:32:42 (1 dk önce, aynı açılış); o andaki ortam:
-   Kapatılması gereken uygulamalardan açık olan yok.
-   Bilgi: Edge WebView (msedgewebview2.exe ×12): kaçınılmaz sistem bileşeni (Windows SearchHost açar); çalışma kümesi toplam 604 MB
-   sistem: {'fiziksel_toplam': 16085, 'fiziksel_bos': 8356, 'sanal_sinir': 30020, 'sanal_bos': 21813}
- E5 (sunucular başlamadan önce): boş sanal 21813 MB (21,3 GB) >= 17,5 GB: GEÇTİ
- Gemma ısınması: 3 geliştirme komutu × 3 model, 38.9 sn (sayılmaz)
- Bilge sunucusu 44.9 sn'de hazır (SHA 2.5 sn, yükleme 41.5 sn); kimlik ön kayıtla aynı
- Bilge güç kısması (sunucu hazır, ilk komuttan önce): pid 6528, ControlMask 1, StateMask 0: kapalı (doğrulandı)
- E4 (ilk komuttan önce): Bilge çalışma kümesi 5662 MB >= 5500 MB: GEÇTİ
- E6 (iki sunucu yüklü, ilk komuttan önce): boş sanal 7198 MB (7,0 GB) >= 2,0 GB: GEÇTİ
- E3 (ilk komuttan önce; bilgi, kapı değil): 20 tek ifade (HTTP dahil) ortanca 186.5 ms, en çok 206.4 ms
- Soğuma beklemesi: 300 sn
- bellek penceresi açıldı: no 1, 2026-12-14T00:33:56
- sütun kodlama (komut süresine katılmaz): 3 tablo, toplam 5.01 sn; tablo başına Sleep_health_and_lifestyle_dataset.csv 1.13 sn, student_data.csv 1.96 sn, Social_media_impact_on_life.csv 1.92 sn
- E3-son (ölçüm sonunda; bilgi, kapı değil): 20 tek ifade (HTTP dahil) ortanca 214.6 ms, en çok 244.5 ms
- bitiş denetimi: istek 118, hata 0, gönderilemeyen 0, pid aynı, bellek penceresi aynı
- Bilge güç kısması (ölçüm sonunda): pid 6528, ControlMask 1, StateMask 0: kapalı (doğrulandı)
- E4-boyunca (K+Bilge satırı boyunca): en düşük Bilge çalışma kümesi 5695 MB (2026-12-14T00:33:56; pencere 1, 2026-12-14T00:33:56'dan beri 712 örnek, okunamayan 0, en uzun aralık 1.01 sn) >= 5500 MB: GEÇTİ
- E4 (ölçüm sonunda): Bilge çalışma kümesi 5703 MB >= 5500 MB: GEÇTİ
- /kodla gecikmeleri (bilgi):
-   tek ifade: 115 istek, 115 metin; istemci (HTTP dahil) ortanca 199.1 ms, p90 224.7, en çok 308.2; sunucu ortanca 192.8 ms
-   çok metinli: 3 istek, 43 metin; istemci (HTTP dahil) ortanca 1916.7 ms, p90 1961.0, en çok 1961.0; sunucu ortanca 1914.8 ms
- Isı/işlemci kaydı (5 sn'de bir; bilgi, kapı değil; ısıl bölge ACPI bölgesi):
- - Gemma ısınması: 553 örnek; işlemci performansı ortanca %60 (en düşük %33); frekans ortanca 1782 MHz; sıcaklık ortanca 50.9 °C, en çok 83.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - K satırı: 99 örnek; işlemci performansı ortanca %182 (en düşük %146); frekans ortanca 1871 MHz; sıcaklık ortanca 90.9 °C, en çok 96.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - Bilge açılışı: 10 örnek; işlemci performansı ortanca %155 (en düşük %94); frekans ortanca 1811 MHz; sıcaklık ortanca 92.9 °C, en çok 96.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - soğuma: 59 örnek; işlemci performansı ortanca %41 (en düşük %34); frekans ortanca 1822 MHz; sıcaklık ortanca 58.9 °C, en çok 80.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - K+Bilge sütun kodlama: 2 örnek; işlemci performansı ortanca %142 (en düşük %76); frekans ortanca 1873 MHz; sıcaklık ortanca 66.4 °C, en çok 78.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - K+Bilge satırı: 103 örnek; işlemci performansı ortanca %177 (en düşük %134); frekans ortanca 1871 MHz; sıcaklık ortanca 92.9 °C, en çok 96.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- - son kontroller: 1 örnek; işlemci performansı ortanca %155 (en düşük %155); frekans ortanca 1960 MHz; sıcaklık ortanca 96.9 °C, en çok 96.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
