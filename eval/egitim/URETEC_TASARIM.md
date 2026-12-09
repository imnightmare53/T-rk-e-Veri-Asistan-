# Eğitim verisi üreteci: tasarım (taslak, 2026-12-09)

Durum: yalnız tasarım. **Üretime başlanmaz.** Başlamadan önce iki şey gerekli:

- Kullanıcının kilitli kümenin kullandığı tablolar listesi. O tablolar eğitime girmez.
- Yeni sentetik alanların sütun listesine kullanıcının onayı (aşağıda).

## Kurallar

- **Alan dışlama** (karar 2026-12-09). Projenin ana iddiası, görülmemiş bir veri setini Türkçe komutla birlikte
  anlamaktır. Bu yüzden şu alanlar eğitim verisinde hiç kullanılmaz:
  - Taze alanlar: elektrikli araç şarjı, kültür-sanat etkinlikleri, hava kalitesi, hal fiyatları.
  - Doğrulama alanları: ayakkabı satışı (`gorulmemis_ayakkabi`), müze ziyaretçi (`ibb_muze_ziyaretci`).
  - Ara kontrol: tur 1'in üç tablosu (uyku, sosyal medya, öğrenci).
  - Bu alanlara benzeyen yeni alanlar da seçilmez. "Araç kiralama" bu yüzden çıkarıldı (şarj verisine
    yakın).
  - Kilitli kümenin tabloları kullanıcıdan gelecek listeyle çıkarılacak.
- **Şema ve gelenekler:** `SEMA.md`.
  - Döngüsel zaman yalnız açık işaretle gelir.
  - Filtreler kısa biçimde yazılır (`==`, `ay==`).
  - Uzun istemdeki 18 kural.
- **Yürütme süzgeci:** her örneğin planı yürütücüde çalıştırılır. Şu örnekler atılır:
  - `PlanHatasi` veren;
  - filtreden sonra 0 satır kalan;
  - boş sonuç veren.
- **Kapsam:** anlamamalı örnek yoktur (E2: reddetme kurallarda kalır).
- **Boyut ve ayrım:** 2000 örnek, 1 tur (Karar 3a). Sentetik tabloların bir kısmı yalnız doğrulamada kalır
  (sentetik doğrulama).
- **Kapsam dengesi:** her işlem, filtre op'u, periyot (takvim ve döngüsel), `ek_olculer`, `pay`, `icerir`
  ve `siralama` için en az belirli sayıda örnek. Sayılar tablo listesi kesinleşince belirlenir.
- **Dil çeşitliliği:** aynı plan için farklı söyleyişler, ekler ve kelime sırası; yazım hatası ve Türkçe
  karaktersiz yazım küçük bir oranda.
- **Sütun adı biçimleri karışık olmalı:** Türkçe boşluklu, ascii snake_case, CamelCase, birimli
  ("Fiyat (TL)").

## Kullanılabilecek proje tabloları

Kilitli liste gelince bazıları çıkabilir.

- satis
- sentetik_hastane
- sentetik_ik
- sentetik_okul
- gorulmemis_emlak
- gorulmemis_kafe
- gorulmemis_kargo
- gorulmemis_kutuphane
- ibb_dogalgaz_aylik
- ibb_dogalgaz_musteri
- ibb_rayli_sistem_2023

## Yeni sentetik alanlar (onaylı 2026-12-09; üreten: eval/datasets/uret_egitim.py)

1. **otel_konaklama** (Türkçe boşluklu adlar)
   - Rezervasyon No (kimlik)
   - Giriş Tarihi, Çıkış Tarihi (tarih)
   - Otel, Şehir, Oda Tipi, Rezervasyon Kanalı (kategori)
   - Kişi Sayısı, Gece Sayısı (sayı)
   - Gecelik Fiyat (TL), Toplam Tutar (TL) (sayı, birimli)
   - İptal (evet / hayır)

2. **online_kurs_kayitlari** (ascii snake_case)
   - kayit_id (kimlik)
   - kayit_tarihi (tarih, saatli)
   - kurs_adi, kategori, egitmen, seviye, cihaz, sehir (kategori; kurs adlarında "içerir" için ortak kelimeler
     var)
   - ucret_tl, ilerleme_yuzde, puan (sayı)
   - tamamlandi (evet / hayır)

3. **spor_salonu_uyelik** (CamelCase)
   - UyeNo (kimlik)
   - UyelikBaslangic (tarih)
   - UyelikTipi, Sube, Cinsiyet (kategori)
   - Yas, AylikUcret, HaftalikZiyaret (sayı)
   - SonGiris (tarih, saatli: saat ve haftanın günü için)
   - KisiselAntrenor (evet / hayır)

4. **cagri_merkezi** (Türkçe boşluklu, birimli)
   - Çağrı No (kimlik)
   - Çağrı Zamanı (tarih, saatli)
   - Konu, Kanal, Temsilci, Şehir (kategori)
   - Bekleme Süresi (sn), Görüşme Süresi (dk), Memnuniyet Puanı (sayı)
   - Çözüldü (evet / hayır)

5. **sigorta_hasar_dosyalari** (karışık: ascii ve Türkçe)
   - dosya_no (kimlik)
   - hasar_tarihi, bildirim_tarihi (tarih)
   - police_turu (konut / işyeri / sağlık), hasar_turu (su baskını / yangın / hırsızlık …), il, durum
     (kategori)
   - talep_tutari_tl, odenen_tutar_tl, eksper_gun (sayı)
   - Taşıt ve enerji alanından uzak tutuldu.

Her tablo 500–3000 satır. Her tabloda en az bir tarih sütunu ve boş değerler var; bazılarında hiç kaydı
olmayan dönem ya da grup bulunur.

## Örnek sayısı dağılımı (ilk öneri; onaylı değişiklikler aşağıda)

Toplam 2000 eğitim örneği (Karar 3a). Kaynaklar:

- Yaklaşık 350 geliştirme komutu (elle + şablon). Doğrulama tabloları ve kullanıcı komutları hariç.
- Yaklaşık 1650 üretilmiş örnek:
  - Yeni dört eğitim alanı (otel, online kurs, spor salonu, çağrı merkezi): her biri 200, toplam 800.
  - Proje tabloları: yaklaşık 850, tablo başına eşit (11 tabloyla yaklaşık 77). Kilitli tablolar çıkınca
    kalan tablolara bölünür.
  - Sigorta hasar yalnız sentetik doğrulamada kullanılır (yaklaşık 100 örnek, 2000'in dışında).

İşlem türleri (2000 içinde, yaklaşık):

- toplam %20, ortalama %18, sayim %18
- liste %10 (filtreli ve sıralı)
- min/maks %6, dagilim %6, egilim %6, iliski %6
- medyan %5, std_sapma %5

Kesişen özellikler (işlemlerin üzerine; en az):

- filtre %45. Op'lar karışık: ==, in, not in, karşılaştırma, arasi, yil/ay, son_n, dolu.
- siralama veya ilk N %25
- takvim zamanı %12
- döngüsel zaman %5, yalnız açık işaretle
- ek_olculer %5, pay %5, icerir/icermez %4, gun_in/saat_arasi %3

Atılan örnekler (yürütücü hatası, filtre sonrası 0 satır, boş sonuç) sayılır ve raporlanır. Dağılım
atılanlardan sonra korunacak şekilde yeniden doldurulur.

## Onaylı değişiklikler (kullanıcı, 2026-12-09)

- Kilitli kümeden çıkarılacak tablo listesi yine boş ("[ ]") geldi: hiçbiri çıkarılmadı.
- Modele giden işlerin payı bütün eğitim kümesine göre: ek_olculer %10, pay %8, döngüsel zaman %8, gün/saat filtresi
  %6. Pay toplam ve ortalamadan alındı.
- Yaklaşık %5 kapsam dışı ya da cevaplanamaz örnek. Hedefi ret biçimidir: {"ret": neden} (SEMA.md).
- Komutların yaklaşık %25'i gerçek kullanıcı gibi yazılır: yazım hatası, Türkçe karaktersiz ("orani"), küçük harf,
  günlük dil ("bi", "hocam", "lütfen").
- İngilizce sütun adlı alan: spor_salonu_uyelik (eğitim), sigorta_hasar (yalnız doğrulama).

## Uygulama (eval/egitim/uretec.py)

- Tür hedefleri bütün üretim üzerinden hesaplanır ve yalnız o türü destekleyen tablolara dağıtılır. Örneğin gün/saat
  yalnız saatli tarih sütunu olan tablolara gider. Tablonun kalan yeri toplam, ortalama ve sayımla dolar.
- Her plan geçerlilik denetiminden geçer; denetim planı değiştirirse örnek atılır. Sonra yürütücüde çalışır:
  hata, filtre sonrası 0 satır ya da boş sonuç da atılır. Aynı (tablo, komut) ikinci kez alınmaz.
- Geliştirme komutları (elle + şablon) aynı yoldan eklenir. Doğrulama tabloları, kullanıcı komutları, tur 1, kapsam
  ve çoklu dosyası girmez.
- Çıktı proje dışına yazılır: egitim.jsonl, dogrulama_sentetik.jsonl, rapor.txt.

## Kilitli kümeyle olası çakışma (kullanıcı, 2026-12-09)
İhtiyaten sentetik_okul, sentetik_ik, ibb_rayli_sistem_2023 ve ibb_dogalgaz_aylik eğitimden ve doğrulamadan
çıktı; ibb_muze_ziyaretci doğrulamadan çıktı (DONDURMA.md). Alan ağırlığı yeni alan 200, proje tablosu 82
oranında korunarak 2000'e tamamlandı. Geliştirme komutu 157 (önce 299), üretilmiş 1843. Doğrulama 117 örnek:
17 gerçek ayakkabı komutu ve 100 sentetik sigorta hasar örneği.
