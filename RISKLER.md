# Olası sorunlar ve önlemler

Yazıldığı an: 2026-12-05, sütun eşleştirme deneyi bitip anlam modeli ürüne alındıktan sonra.
Raporun "sınırlılıklar" bölümü için de kaynaktır. Son kontrol: 2026-12-17. Çözülen madde silinmez, `[x]` ile işaretlenir.

## A. Yüksek önem: projenin yetişmesini ya da sonucunu etkileyebilir

- [x] **1. Ana katkı (1c) başlamadı; uçtan uca sistem yok.** Plan oluşturucu (1f) ve grafik (Faz 3) yazılmadı;
      komuttan grafik çıkmıyor. Sütun eşleştirmeyi iyileştirmekle vakit geçerse sona yetişilmeyebilir.
      → Sütun eşleştirme "yeterince iyi" sayılır; önce basit uçtan uca akış (komut → plan → grafik), sonra iyileştirme.
      Çözüldü (2026-12-17 kontrolü): uygulama uçtan uca çalışıyor (komut → plan → grafik → Türkçe cümle; README
      "Uygulama", DEMO.md). Ana katkı da değişti: artık P5 (ROADMAP "1. Özgün katkı", karar 2026-12-17).
- [ ] **2. Değerlendirme verisi tükeniyor.** Sınama kümesi açıldı, ayar için kullanılamaz. Sonraki her
      iyileştirme için Faz 2'de hiç görülmemiş yeni komut kümesi gerekir; 116 örnek de küçük.
      → Faz 2 kümesi erken ve büyük (≥300) planlanır; bir kısmını projeyi bilmeyen 2–3 kişi yazar.
      Açık (2026-12-17): taze_tur4, taze_tur5 ve kilitli küme harcandı; bitirmede yeni görülmemiş küme gerekecek.
- [ ] **3. Danışman yeni yönü bilmiyor** (karma sistem, kendi modelimiz). Beklentisi farklıysa geç fark edilir.
      → Kısa özet (deney, sonuç, karar) bir sonraki görüşmede gösterilir.
      Açık (2026-12-17): danışman yeni yönü henüz bilmiyor. Yeni ana katkı cümlesi (P5) ve ölçüm sonuçları bir sonraki
      görüşmede danışmana gösterilecek.
- [ ] **4. Push'lanmamış commit'ler; proje OneDrive içinde.** OneDrive `.venv` ve ~500 MB `models/hf` klasörünü
      eşitlemeye çalışabilir: yavaşlık, çakışma, bozulma.
      → Push; projeyi OneDrive dışına taşımak ya da `models/` ve `.venv`'i eşitlemeden çıkarmak.
      Kısmen (2026-12-17): push yapıldı (main = origin/main); proje hâlâ OneDrive içinde, `.venv` ve `models/` da.
      Baslat.bat proje OneDrive altındaysa uyarır ve `TVA_VENV` ile sanal ortamı dışarı almayı önerir.

## B. Orta önem: kalite ve doğruluk

- [x] **5. Eşik dengesi.** Eşik düşünce doğruluk artar (%46 → %57) ama yanlış alarm da (%22 → %39).
      → Belirsizlikte "şunu mu kastettin?" diye soran arayüz (Faz 3'te öncelikli).
      Çözüldü (2026-12-17 kontrolü): P5 emin olunmayan parçayı sorar (en çok 2 soru), arayüzde soru kartı. Yukarıdaki
      yüzdeler eski eşikli sistemindir.
- [ ] **6. İngilizce ve kısaltmalı sütun adları** (`station_number`, `latitude`, `ogr_no`, `adt`). Küçük model
      İngilizce bilmiyor (%0), kısaltmalar çözülmüyor.
      → Küçük İngilizce–Türkçe sütun sözlüğü (~300 sık kelime) ve kısaltma listesi.
      Kısmen (2026-12-17): sözlük ve yerel model ile Türkçe karşılık bulunuyor (`nlu/anlamlandirma.py`); İngilizce adlı
      görülmemiş tabloda ayrıca ölçülmedi.
- [x] **7. Çözümleyici bilinmeyen kelimeyi yanlış bölüyor** ("fatura" → fatur + a, "harcama" → harcam + a).
      Anlam katmanında yazılışa dönülerek yamalandı; kural tarafında duruyor.
      → Düzeltildi: genel Türkçe kelime listesi (KeNet) kökbulucuda (ROADMAP 1b+).
- [ ] **8. Çok anlamlı kelimeler** (kâr/kar, yaş/yas, gün: zaman kelimesi mi sütun mu). "Güvenli" varyantı
      iyileştirmedi. → Sınırlılık olarak raporlanır; çözüm belirsizlikte kullanıcıya sormak.
- [ ] **9. Geniş → uzun dönüşümü yanlış tetiklenebilir** ("2020 Hedef", "2020 Gerçekleşen" ya da yıla benzeyen
      kodlar); toplam satırı temizliği "Toplam" adlı gerçek bir kategoriyi silebilir.
      → Dönüşüm `[Dönüşüm]` satırında gösteriliyor, `--genis-kalsin` ile kapatılabiliyor; arayüzde "geri al".
- [ ] **10. Uzun biçimde tek `Değer` sütunu.** "Ziyaretçi sayısı" → `Değer` %0. Farklı birimler (kişi, TL, %)
      aynı sütuna düşerse toplanıp anlamsız grafik çıkabilir.
      → 1c tek ölçü kuralı; toplamadan önce birim/ölçü uyumu denetimi.
- [ ] **11. Yanlış hesaplama türü:** ortalama, yüzde, oran toplanır; grafik doğru görünür, sayı yanlıştır
      (kullanıcının fark edemeyeceği en tehlikeli hata).
      → Profilleyici sütunu oran/yüzde olarak işaretler; plan oluşturucu toplamaz ya da uyarır.
- [ ] **12. Kapsam dışı ama doğal komutlar:** "İstanbul hariç", "geçen yıl", "son 3 ay", "2020'nin sonu",
      "bunu pasta yap" (önceki komuta gönderme), iki ölçüyü karşılaştırma.
      → Kapsam raporda yazılır; anlaşılmayan komutta sessiz yanlış grafik değil "anlamadım".

## C. Düşük önem ama sunumda can sıkabilir

- [x] **13. Model dosyası yoksa sistem sessizce zayıflar** (sunum bilgisayarı). Uyarı yalnız `--cozumle`
      modunda; model de şimdilik yalnız orada bağlı.
      → Uyarı her modda; plan oluşturucuya bağlanır; temiz bilgisayarda kurulum provası.
      Çözüldü (2026-12-17): uygulama sunucu kapalıyken sayfanın üstünde sürekli kırmızı uyarı gösterir ve komutu
      cevaplamaz (tests/test_baslatici.py); Baslat.bat eksik model dosyalarını indirir ya da adını ve klasörünü yazıp
      durur. Başka bir bilgisayarda kurulum provası henüz yapılmadı.
- [ ] **14. Dış kaynak bağımlılığı.** Model yeniden üretilirken 507 MB temel model Hugging Face'ten iner;
      kaldırılır ya da değişirse aynı model üretilemez. → `anlam_tr.npz` yedeği ve SHA özeti saklanır.
- [ ] **15. Lisans.** KeNet README'si CC BY-SA 4.0, XML başlığı GPL-3; ikisi de türetilen eserin aynı lisansla
      paylaşılmasını ister, modelimiz KeNet'ten türetildi. → Raporda belirtilir; model dağıtılırsa aynı lisansla.
      Hazır modelin lisansı da denetlenir.
- [ ] **16. İyimser değerlendirme.** Sentetik veriyi ve geliştirici örneklerini sistemi bilen kişi üretti.
      → Kullanıcı örnekleri ayrı raporlanıyor; Faz 2'de dışarıdan yazılmış örnekler.
- [x] **17. Büyük veride hız.** Bulanık arama ve anlam katmanı her komutta tüm sütun ve değerleri tarıyor.
      → Sütun vektörleri veri yüklenirken bir kez hesaplanır; büyük dosyayla hız ölçümü.
      Gözlem (2026-12-05): 11 MB'lık raylı sistem CSV'si ~26–32 sn'de yükleniyor; süre `data/loader.py`
      `_sayilari_donustur` içinde (hücre hücre Python döngüsü). Sunumdan önce hızlandırılmalı.
      Çözüldü (2026-12-17 kontrolü): aynı dosya (`eval/datasets/ibb_rayli_sistem_2023.csv`, 11 MB, 107.963 satır)
      `data.loader.yukle` ile 26–32 sn yerine 5,9 sn'de yükleniyor (iki deneme). Arayüzdeki toplam süre (profil,
      sütun onayı) ayrıca ölçülmedi.
- [ ] **18. Windows ve Türkçe karakter.** Konsol kodlaması (cp1254) ve yoldaki Türkçe karakterler araçları
      bozabiliyor. → Açılışta çıktı UTF-8'e ayarlanır; sunum bilgisayarında önceden denenir.

## En önemli üçü

1. Uçtan uca akışı bir an önce çalıştırmak (1)
2. Danışmanı bilgilendirmek (3)
3. Push'lamak ve OneDrive riskini gidermek (4)
