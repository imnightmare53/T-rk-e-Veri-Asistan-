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

## Yeni sentetik alanlar (sütun listeleri; onay bekliyor)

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
