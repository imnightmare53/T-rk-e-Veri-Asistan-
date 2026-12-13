# Embedding deneyi (2026-12-13 17:19)
Kod: commit `d1baec8dc260`
Ayar: 80 örnek · Sınama: 116 örnek (ÖLÇÜLDÜ). Kararlar: eval/EMBEDDING_DENEYI_KARARLAR.md. Birincil ölçüt: sınamada ilk-1 doğruluk.
Modeller: Bilge-embedding-1B (TÜBİTAK BİLGEM; 1.268.058.112 parametre, ağırlık dosyasının başlığından sayıldı; lisans bilge-community-1.0, licenses/bilge/) · BGE-m3 (BAAI, MIT) · K+R küçük (KeNet ile uyarlanmış Türkçe kelime vektörleri).

## Ayarda seçilenler

| Sistem | τ | giriş biçimi | MB |
|---|---|---|---|
| K+R küçük | 0.65 | kök | 38 |
| K+BGE-m3 | 0.80 | kök | 2187 |
| K+Bilge | 0.75 | kök | 2429 |

K+BGE-m3: dtype float32, sürümler {'torch': '2.11.0+cu128', 'transformers': '5.27.0', 'sentence_transformers': '6.3.0'}

K+Bilge: dtype bfloat16, sürümler {'torch': '2.11.0+cu128', 'transformers': '5.27.0', 'sentence_transformers': '6.3.0'}

## Ayar kümesi (seçimler burada yapıldı)

| Sistem | MB | τ | Doğruluk | MRR | Yanlış alarm | esanlam | kontrol | yakin_kavram | negatif | ingilizce | kisaltma | belirsiz | tuzak | aciklama | tek_olcu |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| K |  |  |  68.8 |  70.3 |  13.3 |  64.3 |  92.9 |  33.3 |  90.9 |   -   |  66.7 |  66.7 |  75.0 |  50.0 |   -   |
| K+R küçük | 38 | 0.65 |  73.8 |  74.6 |  13.3 |  71.4 | 100.0 |  41.7 |  90.9 |   -   |  66.7 |  66.7 |  75.0 |  50.0 |   -   |
| K+BGE-m3 | 2187 | 0.80 |  73.8 |  74.6 |  13.3 |  71.4 | 100.0 |  41.7 |  90.9 |   -   |  66.7 |  66.7 |  75.0 |  50.0 |   -   |
| K+Bilge | 2429 | 0.75 |  77.5 |  79.2 |  13.3 |  75.0 | 100.0 |  58.3 |  90.9 |   -   |  66.7 |  66.7 |  75.0 |  50.0 |   -   |

## Sayılarla

| Sistem | Doğru / örnek | Yanlış alarm / karşılığı olmayan |
|---|---|---|
| K | 55 / 80 | 2 / 15 |
| K+R küçük | 59 / 80 | 2 / 15 |
| K+BGE-m3 | 59 / 80 | 2 / 15 |
| K+Bilge | 62 / 80 | 2 / 15 |

## Tanı: ayar kümesi

| Sistem | τ | Modele soruldu (kurallar zayıf) | Eşiği geçen sütun çıktı | İlk tahmin K'den farklı | Sıfır vektör (bilinmeyen kelime) | Sorulanlarda en yüksek benzerlik, ortanca |
|---|---|---|---|---|---|---|
| K+R küçük | 0.65 | 45 / 80 | 9 | 4 | 0 | 0.321 |
| K+BGE-m3 | 0.80 | 45 / 80 | 10 | 4 | 0 | 0.614 |
| K+Bilge | 0.75 | 45 / 80 | 18 | 8 | 0 | 0.722 |

## Ayar doğruluğu, τ'ya göre (seçilen giriş biçimiyle; seçilen τ kalın)

| τ | K+R küçük (kök) | K+BGE-m3 (kök) | K+Bilge (kök) |
|---|---|---|---|
| 0.20 | 63.7 | 63.7 | 67.5 |
| 0.25 | 67.5 | 63.7 | 67.5 |
| 0.30 | 72.5 | 63.7 | 67.5 |
| 0.35 | 73.8 | 63.7 | 67.5 |
| 0.40 | 71.2 | 63.7 | 67.5 |
| 0.45 | 71.2 | 63.7 | 67.5 |
| 0.50 | 73.8 | 66.2 | 67.5 |
| 0.55 | 73.8 | 71.2 | 67.5 |
| 0.60 | 73.8 | 71.2 | 68.8 |
| 0.65 | **73.8** | 72.5 | 73.8 |
| 0.70 | 72.5 | 72.5 | 72.5 |
| 0.75 | 70.0 | 73.8 | **77.5** |
| 0.80 | 70.0 | **73.8** | 76.2 |

## SINAMA kümesi (son ölçüm; 5 Aralık'ta bir kez görüldü)

| Sistem | MB | τ | Doğruluk | MRR | Yanlış alarm | esanlam | kontrol | yakin_kavram | negatif | ingilizce | kisaltma | belirsiz | tuzak | aciklama | tek_olcu |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| K |  |  |  60.3 |  61.2 |  27.8 |  44.0 | 100.0 |  20.0 |  86.7 |  76.0 |  50.0 |  25.0 |   0.0 |  75.0 |   0.0 |
| K+R küçük | 38 | 0.65 |  60.3 |  61.2 |  27.8 |  44.0 | 100.0 |  20.0 |  86.7 |  76.0 |  50.0 |  25.0 |   0.0 |  75.0 |   0.0 |
| K+BGE-m3 | 2187 | 0.80 |  60.3 |  61.2 |  27.8 |  44.0 | 100.0 |  20.0 |  86.7 |  76.0 |  50.0 |  25.0 |   0.0 |  75.0 |   0.0 |
| K+Bilge | 2429 | 0.75 |  71.6 |  76.0 |  33.3 |  68.0 | 100.0 |  46.7 |  80.0 |  80.0 | 100.0 |  75.0 |   0.0 |  75.0 |   0.0 |

## SINAMA kümesi, yalnız kullanici örnekleri

| Sistem | MB | τ | Doğruluk | MRR | Yanlış alarm | esanlam | kontrol | yakin_kavram | negatif | ingilizce | kisaltma | belirsiz | tuzak | aciklama | tek_olcu |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| K |  |  |  61.3 |  68.5 |  25.0 |  50.0 | 100.0 |  50.0 |  75.0 |  66.7 |   -   |   -   |   -   | 100.0 |   0.0 |
| K+R küçük | 38 | 0.65 |  61.3 |  68.5 |  25.0 |  50.0 | 100.0 |  50.0 |  75.0 |  66.7 |   -   |   -   |   -   | 100.0 |   0.0 |
| K+BGE-m3 | 2187 | 0.80 |  61.3 |  68.5 |  25.0 |  50.0 | 100.0 |  50.0 |  75.0 |  66.7 |   -   |   -   |   -   | 100.0 |   0.0 |
| K+Bilge | 2429 | 0.75 |  71.0 |  79.6 |  25.0 |  70.0 | 100.0 |  50.0 |  75.0 |  75.0 |   -   |   -   |   -   | 100.0 |   0.0 |

## SINAMA kümesi, yalnız gelistirici örnekleri

| Sistem | MB | τ | Doğruluk | MRR | Yanlış alarm | esanlam | kontrol | yakin_kavram | negatif | ingilizce | kisaltma | belirsiz | tuzak | aciklama | tek_olcu |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| K |  |  |  60.0 |  58.5 |  28.6 |  40.0 | 100.0 |  15.4 |  90.9 |  84.6 |  50.0 |  25.0 |   0.0 |  66.7 |   0.0 |
| K+R küçük | 38 | 0.65 |  60.0 |  58.5 |  28.6 |  40.0 | 100.0 |  15.4 |  90.9 |  84.6 |  50.0 |  25.0 |   0.0 |  66.7 |   0.0 |
| K+BGE-m3 | 2187 | 0.80 |  60.0 |  58.5 |  28.6 |  40.0 | 100.0 |  15.4 |  90.9 |  84.6 |  50.0 |  25.0 |   0.0 |  66.7 |   0.0 |
| K+Bilge | 2429 | 0.75 |  71.8 |  74.6 |  35.7 |  66.7 | 100.0 |  46.2 |  81.8 |  84.6 | 100.0 |  75.0 |   0.0 |  66.7 |   0.0 |

## Sayılarla

| Sistem | Doğru / örnek | Yanlış alarm / karşılığı olmayan |
|---|---|---|
| K | 70 / 116 | 5 / 18 |
| K+R küçük | 70 / 116 | 5 / 18 |
| K+BGE-m3 | 70 / 116 | 5 / 18 |
| K+Bilge | 83 / 116 | 6 / 18 |

## Tanı: sınama kümesi (ayarda seçilen τ ile; yeniden seçim yok)

| Sistem | τ | Modele soruldu (kurallar zayıf) | Eşiği geçen sütun çıktı | İlk tahmin K'den farklı | Sıfır vektör (bilinmeyen kelime) | Sorulanlarda en yüksek benzerlik, ortanca |
|---|---|---|---|---|---|---|
| K+R küçük | 0.65 | 66 / 116 | 10 | 0 | 0 | 0.273 |
| K+BGE-m3 | 0.80 | 66 / 116 | 6 | 0 | 0 | 0.600 |
| K+Bilge | 0.75 | 66 / 116 | 31 | 17 | 0 | 0.741 |

## Kapılar

| Aday | Lisans | Tek ifade, CPU, Gemma açık (ms) | Geçti |
|---|---|---|---|
| K+R küçük | proje içi (KeNet + potion, önceki deney) | 0.0146 | evet |
| K+BGE-m3 | MIT: izinli | 61.7 | evet |
| K+Bilge | bilge-community-1.0: izinli, "Bilge ile geliştirilmiştir" atfı şart (Madde 2, 6) | 244 | evet |

## Karar (önceden yazılmış kural)

| Karşılaştırma | yalnız 1. doğru | yalnız 2. doğru | p (McNemar) |
|---|---|---|---|
| K ↔ K+R küçük | 0 | 0 | 1.000 |
| K ↔ K+BGE-m3 | 0 | 0 | 1.000 |
| K ↔ K+Bilge | 1 | 14 | 0.001 |
| K+Bilge ↔ K+R küçük | 14 | 1 | 0.001 |
| K+Bilge ↔ K+BGE-m3 | 14 | 1 | 0.001 |

En yüksek doğruluk (kapıyı geçenler): **K+Bilge** (%71.6). Ondan anlamlı biçimde kötü olmayanlar: K+Bilge. Seçilen (en küçük): **K+Bilge** (2429 MB, %71.6).

Bu seçim **geçicidir**: 116'lık sınama kümesi 5 Aralık 2026'da önceki deneyde bir kez görüldü. Kesin hüküm taze_tur5 ablasyonunda verilir.

Bilge 17 örnekte kuralların cevabını değiştirdi: 14'ünde yanlışı düzeltti, 1'inde doğruyu bozdu, 2'sinde yanlış kaldı.

BGE-m3'ün eşiği: ayarda τ = 0,75 ve 0,80 aynı doğruluğu verdi (%73,8). Eşitlikte yüksek τ'nun seçilmesi kuralı ölçümden önce yazılmıştı (kararlar belgesi, commit 9dbc1f6: "eşitlikte yüksek τ"); 0,80 bu kuralla seçildi. 0,75 sınamada denenmedi.

Not: bu raporun ilk üretimi (kod commit 1307c42) gecikme kapısındaki model adı eşleme hatası yüzünden BGE-m3 ve Bilge'yi "ölçülmedi" sayıp eledi ve K+R küçük'ü seçti; hata 641dd10'da düzeltildi, doğruluk sayıları değişmedi.

## Bilge: CPU float32 ile bfloat16 tahminleri (sınama; seçime girmez)

τ = 0.75, biçim kök (ayarda bfloat16 ile seçilenler). İlk tahmini aynı: **115 / 116**; ilk 3 sıralaması aynı: 115 / 116.
- ibb_rayli_sistem_2023.csv: "koordinat": bfloat16 longitude, float32 latitude

## Yakın adaylar: kullanıcıya sorma gerekçesi

"koordinat" (raylı sistem tablosu; beklenen latitude ya da longitude, tür: belirsiz) örneğinde Bilge'nin iki adayı neredeyse eşit: bfloat16: longitude 0.7669, latitude 0.7663 (fark 0.0006); float32: latitude 0.7666, longitude 0.7652 (fark 0.0014). Veri türü değişince ilk aday yer değiştirdi (CPU float32 karşılaştırmasındaki tek fark). Bu kadar küçük bir farkla verilen ilk tahmin rastlantıdır; iki aday çok yakınken sistemin seçmek yerine kullanıcıya sorması gerekir (sütun eşleştiricinin belirsizlik farkı 0,15; buradaki fark bunun yüzde birinden de küçük). İlk-1 ölçütü bu örnekte iki cevabı da doğru sayar.

## Gecikme (ayar kümesinin ifadeleri; ilk 5 ısınma)

| Model | Aygıt | dtype | Gemma | Yükleme (sn) | Tek ifade ortanca (ms) | p90 (ms) | Bir tablonun sütunları, ortanca (ms) |
|---|---|---|---|---|---|---|---|
| bge-m3 | cpu | float32 | açık | 7.6 | 61.7 | 63.9 | 106.4 |
| bge-m3 | cpu | float32 | kapalı | 7.7 | 61.1 | 63.8 | 103.3 |
| bge-m3 | cuda | float32 | kapalı | 8.9 | 13.7 | 17.5 | 22.7 |
| bilge | cpu | bfloat16 | açık | 15.0 | 994.9 | 1040.9 | 6606.5 |
| bilge | cpu | float32 | açık | 15.1 | 244.5 | 271.9 | 1429.8 |
| bilge | cpu | bfloat16 | kapalı | 15.4 | 992.8 | 1035.0 | 6813.3 |
| bilge | cpu | float32 | kapalı | 14.5 | 236.9 | 275.9 | 1378.5 |
| bilge | cuda | bfloat16 | açık | 10.2 | 17.8 | 23.0 | 27.9 |
| bilge | cuda | bfloat16 | kapalı | 12.8 | 17.9 | 23.4 | 26.6 |
| K+R küçük | cpu | float32 | kapalı | – | 0.0146 | – | – |

Ölçüm sırasında Ollama'da yüklü model yoktu (sunucu günlüğünde 10:25'ten sonra model yükleme ya da üretim isteği yok; görev listesinde model çalıştıran süreç yok). Gemma açık koşulunda sunucu boştaydı (istek gönderilmedi).