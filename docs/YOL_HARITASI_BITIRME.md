# Bitirme dönemi yol haritası

## Araştırma sorusu

Kural tabanlı Türkçe çözümleme, yerel dil modelleri ve değer tabanlı sütun anlama birlikte kullanıldığında,
görülmemiş tablolarda analiz komutlarını anlama ne kadar iyileşir ve her parçanın katkısı nedir?

## Takvim

| hafta | iş |
|---|---|
| 1–2 | **Veri havuzu:** 25–30 açık tablo (İBB, TÜİK, Kaggle; Türkçe, İngilizce ve kısaltmalı sütun adları). 5–6 tablo baştan taze_tur5 için kilitlenir, geliştirmede açılmaz. |
| 3–4 | **Veri katmanı:** değerlerden sütun türü (para, yüzde, il, ay, kimlik); değer dizini (Türkçe karakter, büyük-küçük harf ve ek normalizasyonu); çok başlıklı Excel. |
| 5–6 | **Anlam benzerliğiyle sütun eşleştirme:** yerel çok dilli embedding ile (hedef: L250 ve Y'nin ortak ölçü hataları). |
| 6–7 | **SEMA genişletme:** farklı değerler (liste/sayım), boş filtresi, dönem karşılaştırma/yüzde değişim; "ilk N" rakam düzeltmesi; ret kuralları. |
| 8–9 (isteğe bağlı) | Çeşitli tablolardan yeni eğitim verisi, yeniden eğitim; Y'den farklı hata yapan aday; T çağrılma oranını düşürme. |
| 10 | dondurma-5 + ön kayıt. |
| 11 | taze_tur5 ölçümü (bir kez); ablasyonlar (bileşenler, ekler açık/kapalı, eş çiftler, **embedding: K / K+Bilge**); üç katmanlı puan (anlama / hesaplama / sunum). |
| 12–14 | Rapor, Türkçe tablo soru kümesinin paketlenmesi, bildiri taslağı, sunum. |

## Başarı hedefleri (taze_tur5)

| ölçüt | hedef |
|---|---|
| ≤2 soruyla doğru | ≥ %80 |
| uyarısız yanlış | ≤ %5 |
| soru sorulan oran | < %35 |
| ortalama süre | < 8 sn |
| anlamamalıda ret | ≥ 9/10 |

## Kurallar

- Test tabloları ve komutları geliştirmede açılmaz ve Claude'a verilmez.
- Ölçüm bir kez yapılır.
- Her değişiklikte geliştirme eşdeğerliği ve test paketi geçmeli.

## Bekleyen altyapı

Hazırlık notu; kod henüz yazılmadı.

- **(C) `ekler_kapali` ablasyon anahtarı (düşük öncelik, karar 2026-12-17).** Önce ek kullanan kural noktalarının listesi çıkarılacak.
- **(D) Üç katmanlı puanlama (düşük öncelik, karar 2026-12-17).** Grafik türü kuralı; grafik verisi = tablo; bağımsız pandas başvuru hesabı.
- **(E) Sayfa dili.** `st.App` ara katmanıyla sunulan sayfaya `lang="tr"` ve `notranslate` (Chrome çeviri önerisi; JS ile sonradan eklemek yetmiyor); teslimden sonra.
- **(F) Embedding ablasyonu (K / K+Bilge).** Bilge sütun eşleştiriciye isteğe bağlı anlam modeli olarak girer (τ 0,75, kök, `sts`, CPU float32); ölçüm betiğine iki satırı aynı komutlarda koşturan anahtar. Ölçütler (uçtan uca ≤2 soruyla doğru, T çağrılma oranı, komut başına süre) ölçümden önce yazıldı: `eval/EMBEDDING_DENEYI_KARARLAR.md`, "taze_tur5 embedding ablasyonu". Karar kuralı yazıldı: DONDURMA.md, "Dondurma-5 ön kaydı: anlam modeli" (ana sistem K; K+Bilge üç şartla). **Yapıldı (taze_tur5 deneme 3, 2026-12-14):** K 42/53, K+Bilge 42/53, (a) kaldı; Bilge ürüne girmedi (DONDURMA.md, "taze_tur5 sonucu").
- **(G) `eval/taze5_olcum.py` adaptör denetimi.** `taze4_olcum.py`'deki `adaptor_denetimi` gibi, ölçüm başlamadan önce `/lora-adapters` listesinin adları ve sırası tam olarak `[adaptor_500_en_iyi.gguf, adaptor_Y_son.gguf]` (id 0 L250, id 1 Y) olmalı; değilse ölçüm başlamaz ("ÖLÇÜM BAŞLAMADI"). Gerekçe: DONDURMA.md, "Sonradan eklenen not: llama.cpp sürümü ve `--lora` uyarısı" (2026-12-13).
- ~~**(H) Bilge ürüne girerse: güç kısması (EcoQoS) kapalı.**~~ **KAPANDI (2026-12-14): Bilge ürüne girmedi** (taze_tur5, DONDURMA.md "taze_tur5 sonucu"); ürün Bilge'yi başlatmaz, ürün tarafında iş yok. Ölçüm tarafı (`eval/guc_kismasi.py`) yerinde kalır. Eski metin: Ölçümde Bilge sunucusunun güç kısması açıkça kapatılır (`eval/guc_kismasi.py`; DONDURMA.md, "Bilge sürecinin güç kısması kapalı"): penceresiz alt süreçte Windows'un kısması tek ifade gecikmesini 188 ms'den 585 ms'ye çıkarıyordu. Ürün Bilge'yi başlatırsa aynı ayar ürün tarafında da uygulanmalı ve doğrulanmalı.
- ~~**(I) Arayüz bağlantısından ÖNCE: isteğe bağlı modda Bilge düşünce komut plansız kalıyor.**~~ **KAPANDI (2026-12-14): Bilge ürüne girmedi, arayüze bağlanmayacak**; ürün kodu Bilge'siz kalır. Hata düzeltilmez; `xfail(strict=True)` test bilinen sınırın kaydı olarak kalır (yalnız `istege_bagli` modu etkiler, ürün ve ölçüm bu modu kullanmıyor). Eski metin: `istege_bagli` modda sunucu düşünce `GrupluBilgeModeli` None vektörü önbelleğe alıyor; anlam katmanı TypeError veriyor, `Planlayici.planla` bunu yakalıyor ve komut K'nin planına dönmek yerine plansız kalıyor (arayüz çökmüyor). Bilge arayüze bağlanmadan önce düzeltilmeli; düzeltilince `tests/test_bilge_anlam.py::test_istege_bagli_modda_bilge_dusunce_k_ile_ayni_plan` (şimdi `xfail(strict=True)`) geçmeli ve işareti kaldırılmalı. Ölçümü etkilemez (ölçüm `zorunlu` modda).

## Rapor yazım kuralları

- **Sanal kullanıcının "b" politikası:** raporda, sunumda ve posterde adı "kâhin kullanıcı (oracle, üst sınır)".
  İlk geçtiği yere not: "Kodda ve ön kayıtta 'bilge' (b) adıyla geçer; Bilge modeliyle ilgisi yoktur." Kod,
  DONDURMA.md ve ölçüm çıktıları eski adla kalır (DONDURMA.md, sonradan eklenen not, 2026-12-13).

## Teslim öncesi kontroller

- [ ] **bilge.gov.tr/license sayfasını yeniden kontrol et.** Bilge lisansı ve ad/marka politikası güncellenebilir;
  sonraki her dağıtım (teslim, poster, sunum) güncel sürüme uymalı. Değişiklik varsa `licenses/bilge/` ve
  `eval/EMBEDDING_DENEYI_KARARLAR.md` ("Bilge: ad, marka ve atıf") güncellenir.
