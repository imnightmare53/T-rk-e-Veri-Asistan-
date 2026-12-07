# Taze tur ölçümü · 381 komut (cevaplanmalı 364, anlamamalı 17) · 13 veri dosyası
Model kaydı: 383 istem; kayıtta olmayan istem: **0** (0 olmalı); yalnız modelde cevapsız/hatalı: 0.
Ana satır: kademeli, önce kural, denetimler açık, eşik ≤3, anlam kapalı. "İlk 2'de doğru" kullanıcının doğru seçeneği seçtiğini varsayar.

## Ana satırlar
| satır | ilk planda doğru | ilk 2'de doğru | soru | gereksiz soru | kapsama | cevaplananda doğruluk | anlamamalı red | maliyet |
|---|---|---|---|---|---|---|---|---|
| yalnız kural | 349/364 (%95.9) | 350/364 (%96.2) | 13 | 7 | 363/364 (%99.7) | 349/363 (%96.1) | 15/17 (%88.2) | 33 |
| yalnız model (zengin girdi) | 296/364 (%81.3) | 296/364 (%81.3) | 0 | 0 | 364/364 (%100.0) | 296/364 (%81.3) | 0/17 (%0.0) | 170 |
| **kademeli (ana)** | 349/364 (%95.9) | 357/364 (%98.1) | 23 | 9 | 363/364 (%99.7) | 349/363 (%96.1) | 15/17 (%88.2) | 33 |
| kademeli, önce model | 353/364 (%97.0) | 357/364 (%98.1) | 23 | 14 | 363/364 (%99.7) | 353/363 (%97.2) | 15/17 (%88.2) | 25 |

## Kademeli: denetimler (birikimli)
| satır | ilk planda doğru | ilk 2'de doğru | soru | gereksiz soru | kapsama | cevaplananda doğruluk | anlamamalı red | maliyet |
|---|---|---|---|---|---|---|---|---|
| denetimler kapalı | 349/364 (%95.9) | 357/364 (%98.1) | 36 | 21 | 363/364 (%99.7) | 349/363 (%96.1) | 15/17 (%88.2) | 33 |
| + aynı tablo, geçerlilik | 349/364 (%95.9) | 357/364 (%98.1) | 32 | 17 | 363/364 (%99.7) | 349/363 (%96.1) | 15/17 (%88.2) | 33 |
| + toplanabilirlik | 349/364 (%95.9) | 357/364 (%98.1) | 26 | 12 | 363/364 (%99.7) | 349/363 (%96.1) | 15/17 (%88.2) | 33 |
| + hâl eki (= ana) | 349/364 (%95.9) | 357/364 (%98.1) | 23 | 9 | 363/364 (%99.7) | 349/363 (%96.1) | 15/17 (%88.2) | 33 |

## Anlam modeli açık (önceden ilan edilmiş ablasyon)
| satır | ilk planda doğru | ilk 2'de doğru | soru | gereksiz soru | kapsama | cevaplananda doğruluk | anlamamalı red | maliyet |
|---|---|---|---|---|---|---|---|---|
| anlam açık: yalnız kural | 349/364 (%95.9) | 350/364 (%96.2) | 13 | 7 | 363/364 (%99.7) | 349/363 (%96.1) | 15/17 (%88.2) | 33 |
| anlam açık: kademeli | 349/364 (%95.9) | 355/364 (%97.5) | 22 | 9 | 363/364 (%99.7) | 349/363 (%96.1) | 15/17 (%88.2) | 33 |

## Reddetme eşiği eğrisi (kademeli; ana sayı ≤3; geliştirme kümesinde neredeyse etkisizdi)
| satır | ilk planda doğru | ilk 2'de doğru | soru | gereksiz soru | kapsama | cevaplananda doğruluk | anlamamalı red | maliyet |
|---|---|---|---|---|---|---|---|---|
| yok | 349/364 (%95.9) | 357/364 (%98.1) | 23 | 9 | 364/364 (%100.0) | 349/364 (%95.9) | 15/17 (%88.2) | 34 |
| ≤0 | 297/364 (%81.6) | 298/364 (%81.9) | 9 | 6 | 303/364 (%83.2) | 297/303 (%98.0) | 17/17 (%100.0) | 73 |
| ≤1 | 341/364 (%93.7) | 348/364 (%95.6) | 18 | 8 | 354/364 (%97.3) | 341/354 (%96.3) | 17/17 (%100.0) | 36 |
| ≤2 | 348/364 (%95.6) | 356/364 (%97.8) | 22 | 8 | 362/364 (%99.5) | 348/362 (%96.1) | 15/17 (%88.2) | 34 |
| ≤3 (ana) | 349/364 (%95.9) | 357/364 (%98.1) | 23 | 9 | 363/364 (%99.7) | 349/363 (%96.1) | 15/17 (%88.2) | 33 |
| ≤4 | 349/364 (%95.9) | 357/364 (%98.1) | 23 | 9 | 364/364 (%100.0) | 349/364 (%95.9) | 15/17 (%88.2) | 34 |
| ≤5 | 349/364 (%95.9) | 357/364 (%98.1) | 23 | 9 | 364/364 (%100.0) | 349/364 (%95.9) | 15/17 (%88.2) | 34 |

## Sanal kullanıcı (eval/sanal_kullanici.py)
| politika | doğru (0 tık) | doğru (1 tık) | doğru toplam | yanlış cevap | cevapsız | anlamamalı doğru red | toplam tık | hafızanın kaldırdığı tarih sorusu |
|---|---|---|---|---|---|---|---|---|
| a (gerçekçi, ana) | 349 | 8 | 357/364 (%98.1) | 6 | 1 | 15/17 | 8 | 0 |
| b (bilge, üst sınır) | 349 | 8 | 357/364 (%98.1) | 6 | 1 | 15/17 | 8 | 0 |
| a, soru engelleyici olsaydı | 338 | 19 | 357/364 (%98.1) | 6 | 1 | 15/17 | 19 | 0 |

## McNemar (tam, iki yönlü; yalnız cevaplanmalı komutlar)
Denetim satırı Katkı 1'in kanıtıdır: gereksiz soruyu azaltmalı (gereksiz_soru_yok), ilk 2'de doğruyu kaybetmeden (ilk2).

| karşılaştırma | ölçüt | yalnız A iyi | yalnız B iyi | p |
|---|---|---|---|---|
| A kademeli / B yalnız kural | ilk2 | 7 | 0 | 0.016 |
| A önce kural / B önce model | ilk | 3 | 7 | 0.344 |
| A denetimler açık / B kapalı | gereksiz_soru_yok | 12 | 0 | 0.000 |
| A denetimler açık / B kapalı | ilk2 | 0 | 0 | 1.000 |
