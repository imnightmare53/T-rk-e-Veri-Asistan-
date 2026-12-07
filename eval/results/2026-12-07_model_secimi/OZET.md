# Model seçimi (geliştirme: gelistirme_elle.jsonl, 151 komut, anlamamalılar hariç) · 2026-12-07

Yalnız seçim için; kurallar bu kümeye göre düzeltildi (önde başlar). Asıl karşılaştırma taze turda.
Eğitimsiz, 4 örnekli istem (satis.csv, elle yazıldı), şema kısıtlı çözümleme (llama.cpp b13043, 4 bit).

| | Qwen3.5-4B (2.7 GB) | Gemma-4-E4B (5.0 GB) |
|---|---|---|
| kurallar | 139 (%92.1) | 139 (%92.1) |
| model, ham girdi | 81 (%53.6) | 87 (%57.6) |
| model, zengin girdi | 87 (%57.6) | 93 (%61.6) |
| ort. süre (zengin) | 1.8 sn | 2.8 sn |
| zengin vs ham (McNemar kesin) | 17 / 11, p = 0.35 | 12 / 6, p = 0.24 |

Qwen ↔ Gemma (zengin): yalnız Qwen doğru 9, yalnız Gemma doğru 15, p = 0.31.
Zengin girdi boyut hatalarını azaltıyor (Qwen 23 -> 9, Gemma 14 -> 12). Hataların çoğu plan biçimi
(aynı sütuna iki ==, ay listesi yerine arasi, son_n_ay yerine sabit tarih, listede gereksiz ölçü).

## 2. ölçüm: tüm etiket kuralları istemde (18 kural, 9 örnek) + biçim düzeltici

| | Qwen3.5-4B | Gemma-4-E4B |
|---|---|---|
| model, ham girdi | 86 (%57.0) | 93 (%61.6) |
| model, zengin girdi | 95 (%62.9) | 106 (%70.2) |
| ort. süre (zengin) | 2.0 sn | 3.1 sn |
| boş/bozuk çıktı (zengin / ham) | 0 / 0 | 5 / 16 |
| modele giden 45 komutta model doğru (kurallar 37) | 26 | 31 |
| kademeli: ilk plan / ilk 2 / soru sorulan | 139 / 142 / 19 | 139 / 144 / 19 |

McNemar (zengin): tüm küme yalnız Qwen 7, yalnız Gemma 18, p = 0.043; modele giden 45 komut 1 / 6, p = 0.125.
Uyarı: istem bu kümedeki hatalara bakılarak yazıldı (her iki modelin hataları); sayılar iyimser.

## 3. ölçüm: Gemma düşünme kapalı (--reasoning off). SEÇİLEN MODEL: Gemma-4-E4B

Gemma enable_thinking=false'a uymuyordu; düşünce 400 jetonu bitirip 21 boş çıktı bırakıyordu.

| | Qwen3.5-4B (v2) | Gemma-4-E4B (v3) |
|---|---|---|
| model, ham / zengin girdi | 86 / 95 | 100 / 109 (%72.2) |
| ort. süre (zengin) | 2.0 sn | 2.6 sn |
| modele giden 45 komutta model doğru (kurallar 37) | 26 | 31 |
| kademeli ilk 2'de doğru | 142 | 144 |
| soru (filtresiz → tablo aynıysa sorma + denetim) | 19 → 16 | 19 → 16 |
| soru dökümü (kural✗model✓ / kural✓model✗ / ikisi✗) | 3 / 11 / 2 | 5 / 8 / 3 |

Seçim gerekçesi tüm küme McNemar'ı (4 / 18, p = 0.004) değil, kademeli sayılar: modele giden komutlarda
Gemma 1 / 6 (p = 0.125; 7 ayrışmada test ancak 7-0 ile anlamlı olur), işe yarayan soru 5'e 3,
gereksiz soru 8'e 11. "İlk 2'de doğru" kullanıcının her soruda doğru seçeneği seçtiğini varsayar.
