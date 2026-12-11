# Sütun rolü kuralı: kontrollü deneme (2026-12-11)

Üretim kodu değişmedi. Yeni kural `eval/rol_deneme/yeni_roller.py` (eski `nlu.roles.sutun_rolu`'yu sarar, yalnız
istisna ekler); yalnız `--yeni` verilen süreçte etkin. Tablolar `eval/rol_deneme/veri/` (tohum 20261211), komutlar
`eval/rol_deneme/komutlar.jsonl` (doğrulayıcı: hata 0, uyarı 0), anlamlandırma `eval/rol_deneme/anlamlandirma/`
(temel modelle üretildi; eval/anlamlandirma'ya yazılmadı). Sonuçlar `eval/rol_deneme/sonuc/*.json`.
taze_tur4, kilitli küme ve dondurma-3 etiketine dokunulmadı.

## 1. Mevcut durum

- **Rol ataması:** `nlu/roles.py: sutun_rolu` (sütun başına), `rolleri_belirle` (tablo). Çağıranlar:
  `Planlayici.__init__` (`nlu/planner.py:162`), `nlu/anlamlandirma.deger_sutunlari`, `nlu/__main__.py`.
  `resources/sutun_rolleri.json` `ad_ipuclari()` ile bir kez okunur: kimlik, zaman (birimli), boyut (grup), yoğun
  kelime listeleri. Sıra: tarih → sayısal zaman → kimlik → 0/1 → metin → grup kelimeli ölçek → ölçek → ölçü.
- **Kimlik eşleşmesi kelime bazında**, alt dize değil. Ad kelimelere bölünür (boşluk, `_`, camelCase), parantez
  atılır, Türkçe karaktersize çevrilir, son kelimeden bir iyelik eki atılır. "Müşteri Numarası" → numara, "Ürün
  Kodu" → kod, "Sipariş Nosu" → no: Türkçe ekli biçimler **zaten yakalanıyor**. "number_of_trips" → number,
  "No_of_Reviews" → no: kimlik. "numOfTrips" → num: kimlik değil. Ayrıca sabit uzunlukta, rakamlı metin değerleri
  ("Hat A1") ad ne olursa olsun kimlik yapar.
- **İstem:** `sema_ozeti` her sütunu "- ad (tür, etiket): örnek" diye yazar; kimlik sütunları istemde **görünür**,
  etiketi "kimlik". **Asıl etki şemada:** `plan_semasi`'nda `olcu` enum'u yalnız ana rolü ölçü olan sütunlardır.
  Kimlik sayılan sütunu model **ölçü olarak seçemez** (boyut olarak seçebilir: kimlik + yan boyut).
- **Anlamlandırma dosyaları rol saklamaz** (yalnız sütun ve değer karşılıkları; anahtar tablonun profilinden).
  Ama hangi metin sütununun değerlerinin çevrileceği role bağlı (`deger_sutunlari` kimliği atlar). Kural bir metin
  sütununu kimlikten kategoriye çevirirse eski dosyada o sütunun değer karşılıkları olmaz; dosya `yeniden=True`
  ile yeniden üretilmeli. Geliştirme tablolarında rol değişmediği için (aşağıda) yenilenecek dosya yok.
- **Eğitim verisi:** beklenen planlar kavram sözlüğünün rolleriyle (`kavramlar.yaml`), istemdeki rol etiketleri
  aynı `roles.py` ile (`kisa_girdi` → `sema_ozeti`). Sözlükte number_of_/no_of_ biçimli ad yok.
- **Hipotez doğrulandı:** number_of_X ve No_of_X "number"/"no" kelimesiyle kimlik oluyor ve şema yüzünden ölçü
  seçilemiyor. trip_hour 24 farklı değerle ölçek değil; adındaki "hour" yoğun listesinde olduğu için yoğun ölçü.
  Deneme tablosunda yolcu sorusunda modeller trip_hour'u değil average_speed'i topladı (tabloda başka ölçü vardı);
  T ek ölçü olarak trip_hour ekledi. Tek ölçü saat kalsaydı saat toplanırdı.

## 2. Yeni kural (deneme)

Senin listen (a, c, d, e), (b) gerekmedi (zaten var), (f) denemede ortaya çıktı:
- a) Sayım/miktar kalıbı kimlik kelimesinden önce (number_of_, no_of_, num_ öneki; count, ct, cnt, sayı(sı), adet,
  adedi, miktar, total, toplam, amount, tutar kelimesi): kimlik kelimeleri yok sayılır.
- c) Tam sayı, hepsi farklı, ardışık, 1..N ya da 0..N-1, en az 10 değer: kimlik.
- d) Adında hour/saat/hr, 0-23 tam sayı, en az 16 farklı değer, en büyüğü en az 20: zaman (birim saat, yan grup).
  Planlayıcı: tarihte saat bilgisi yoksa "saatlere göre" bu sütunla gruplanır. Süre sütunlarını ("Çalışma Saati"
  0-12) dışarıda bırakmak için değer koşulu.
- e) Ad–veri çelişkisi "belirsiz" işaretlenir, rol yine atanır.
- f) Adı ad/isim diyen (name, ad, adı, isim, title) metin sütun, değerleri kod biçimli olsa da kategori (belirsiz).
  route_name ("Hat A1"...) eski ve (f)'siz yeni kuralla kimlikti.

## 3. 20 sütun

| tablo | sütun | beklenen | eski | yeni |
|---|---|---|---|---|
| ulasim | trip_date | zaman | zaman ✓ | zaman ✓ |
| ulasim | trip_hour | ölçü değil, grup | ölçü (yoğun) ✗ | zaman + grup [saat] ✓ |
| ulasim | vehicle_type_id | ölçü değil, grup | kimlik + grup ✓ | kimlik + grup ✓ |
| ulasim | route_name | kategori | kimlik + grup ✗ | kategori ✓ (belirsiz, f) |
| ulasim | number_of_trips | ölçü | kimlik + grup ✗ | ölçü ✓ |
| ulasim | number_of_riders | ölçü | kimlik + grup ✗ | ölçü ✓ |
| ulasim | average_speed | ölçü (yoğun) | ölçü (yoğun) ✓ | ölçü (yoğun) ✓ |
| siparis | Sipariş No | kimlik | kimlik ✓ | kimlik ✓ |
| siparis | Sipariş Tarihi | zaman | zaman ✓ | zaman ✓ |
| siparis | Müşteri Numarası | kimlik | kimlik + grup ✓ | kimlik + grup ✓ |
| siparis | Ürün Kodu | kimlik | kimlik + grup ✓ | kimlik + grup ✓ |
| siparis | Şehir | kategori | kategori ✓ | kategori ✓ |
| siparis | Ürün Sayısı | ölçü | ölçü ✓ | ölçü ✓ |
| siparis | Tutar | ölçü | ölçü ✓ | ölçü ✓ |
| musteri | Index | kimlik | ölçü (yoğun) ✗ | kimlik ✓ |
| musteri | customer_number | kimlik | kimlik ✓ | kimlik ✓ |
| musteri | No_of_Reviews | ölçü | kimlik + grup ✗ | ölçü ✓ |
| musteri | rating | ölçü (yoğun) | ölçü (yoğun) ✓ | ölçü (yoğun) ✓ |
| musteri | annual_revenue | ölçü | ölçü ✓ | ölçü ✓ |
| musteri | segment | kategori | kategori ✓ | kategori ✓ |

Eski 14/20, yeni **20/20**.

## 4. 12 komut (eski → yeni; D doğru, Y yanlış)

Kural sistemi anlamlandırmalı; modeller dondurulan ayarla (tek sunucu, iki adaptör, önbellek kapalı); P5 + sonuç
kontrolü, sanal kullanıcı ve puanlama taze_tur4 ölçümündekiyle aynı (geniş puanlama).

| kod | kural | L250 | Y | P5 |
|---|---|---|---|---|
| A1 toplam kaç kişi yolculuk yapmış | Y → Y (sayım) | Y → **D** | Y → **D** | D (1 soru, "Diğer") → D (1 soru) |
| A2 saatlere göre sefer sayısı | Y → Y | Y → Y | Y → Y | Y (1 soru) → Y (**0 soru**) |
| A3 araç türlerine göre yolcu sayıları | Y → **D** | Y → **D** | Y → **D** | Y (1 soru) → **D** (1 soru) |
| A4 ortalama hız | D → D | D → D | D → D | D → D |
| B1 şehirlere göre toplam tutar | D → D | D → D | D → D | D → D |
| B2 toplam kaç ürün satılmış | Y → Y (sayım) | D → D | D → D | D → D |
| B3 müşteri bazında toplam tutar | D → D | D → D | D → D | D → D |
| B4 müşteri numaralarının ortalaması (ret) | Y → Y | Y → Y | Y → Y | D (açma) → D (açma) |
| C1 en çok yorum alan 3 müşteri | Y → **D** | Y → **D** | Y → **D** | Y (2 soru) → **D** (1 soru) |
| C2 ortalama yıllık gelir | D → D | D → D | D → D | D → D |
| C3 segmentlere göre ortalama puan | D → D | D → D | D → D | D → D |
| C4 index değerlerinin toplamı (ret) | Y → Y | Y → Y | Y → Y | Y → Y |

| | eski | yeni |
|---|---|---|
| P5 sorusuz / ≤1 / ≤2 soruyla doğru (payda 10) | 6 / 7 / 7 | 6 / 9 / **9** |
| P5 soru oranı (payda 12) | 5/12 | 4/12 |
| P5 uyarısız yanlış | 1 (C4) | **2 (A2, C4)** |
| P5 anlamamalı ret | 1/2 | 1/2 |
| kural / L250 / Y tek başına doğru (payda 10) | 5 / 6 / 6 | 7 / 9 / 9 |

- **Doğruluk:** bozulan 0. Düzelen: P5 2 (A3, C1), kural 2 (A3, C1), L250 3 ve Y 3 (A1, A3, C1).
- **Uyarısız yanlış 1 → 2 (A2).** Rol düzeldi: bütün adaylar artık saate göre grupluyor (eskiden araç türü, hat).
  Ama hepsi sayım yapıyor (satır sayısı), beklenen ise number_of_trips toplamı. Adaylar anlaştığı için soru
  sorulmuyor; eskiden grup sorusu soruluyordu (yine yanlıştı). Kalan hata rolden değil, "X sayısı" okumasından
  (aşağıda, 6).
- **C4:** eskiden herkes Index'i topluyordu. Yeni kuralda Index kimlik olduğu için ölçü seçilemiyor; modeller
  No_of_Reviews'ü topluyor. İkisi de yanlış (ret bekleniyor), ikisi de uyarısız.
- Yalnız kural, anlamlandırmasız (ilk çalıştırma): eski 2/12, yeni 2/12 (İngilizce sütunlar Türkçe kelimelerle
  eşleşmiyor, çoğu komut sayıma düşüyor).

## 5. Yan etkiler

- **eval/datasets (21 tablo, 207 sütun): rolü değişen 0.**
- **Eğitim tabloları (200 tablo, 1873 sütun): rolü değişen 1**: `insaat_projesi_125.csv` `prj_cd` ölçü → kimlik
  (sözlükte kimlik; 2026-12-10'da bilinen sorun olarak not edilmişti; doğru yönde). İstem dağılımı neredeyse aynı.
- **Geliştirme kümeleri, yalnız kural, ilk planda doğru:** şablon 191 → 191, elle 154 → 154, kullanıcı 20 → 20,
  tur1 11 → 11, taze_tur3 23 → 23 (komutlar açılmadı). Bozulan 0, düzelen 0.
- **Testler:** 1196/1196 yeni kural etkinken de geçti (`pytest -p eval.rol_deneme.pytest_eklenti`).
- **Belirsiz işaretleri:** deneme tablolarında yalnız route_name (beklenen). Geliştirme tablolarında bir **yanlış
  alarm**: `haftalik_saat` (haftalık çalışma saati, süre) "saat adı, 0-23 ama yayılmıyor" diye işaretlendi; rolü
  doğru (yoğun ölçü) kalıyor ama arayüzde gereksiz soru doğururdu. Öneri: bu belirsiz durumunu kaldırmak.

## 6. Senin beklentilerinde SEMA ile gerilim (değiştirilmedi)

- **A2 "saatlere göre sefer sayısı"**: SEMA'nın sayım örneği "Ankara'daki satış sayısı" → sayım. Satırlar sefer
  değil (saat-hat özeti) ve number_of_trips sütunu var; beklentin (toplam number_of_trips) bu yüzden mantıklı, ama
  SEMA'da "X sayısı" için "X'i sayan bir sütun varsa onu topla" kuralı **yok**. Bütün adaylar sayım yaptı.
  SEMA'ya böyle bir kural yazılacaksa ayrı karar gerekir.
- **A1 "toplam kaç kişi"** ve **B2 "toplam kaç ürün"**: aynı türden; burada modeller doğru (toplam), kural sayım.

## 7. Rolle ilgisiz, yolda görülenler

- B4 ve C4 (anlamamalı): kural sistemi ret vermiyor (B4: Müşteri Numarası'na göre sayım, C4: sayım).
- Anlamlandırmasız ilk çalıştırmada B3 "müşteri bazında" → boyut Sipariş No (anlamlandırmayla doğru).

## 8. Başarı ölçütü

- 20 sütunun 20'si beklenen davranışta: **tuttu** (f ile; f olmadan 19).
- 12 komutta bozulan 0: **tuttu** (doğruluk); ama P5'te bir komut (A2) sorulu yanlıştan uyarısız yanlışa geçti.
- Geliştirme setinde rolü bozulan sütun 0: **tuttu**.

## 9. SEMA.md "Sütun rolleri" için taslak satırlar

- **Kimlik:** ... (mevcut). Ek: Adında sayım ya da miktar kalıbı olan sütun kimlik sayılmaz: `number_of_`,
  `no_of_`, `num_` ile başlayan ya da count, cnt, ct, sayısı, adet, miktar, total, toplam, amount, tutar geçen ad
  (ör. number_of_trips, No_of_Reviews ölçüdür).
- **Sıra numarası:** değerleri tam olarak 1..N ya da 0..N-1 olan tam sayı sütun (en az 10 değer) adından bağımsız
  kimliktir (ör. Index). Her satırda farklı olmak tek başına kimlik demek değildir (nüfus, gelir).
- **Saat:** adında hour / saat / hr geçen, 0-23 arası tam sayı, en az 16 farklı değerli ve en büyüğü en az 20 olan
  sütun günün saatidir: zaman rolü (birim saat), gruplanabilir, ölçü olmaz. Tarih sütununda saat bilgisi yoksa
  "saatlere göre" bu sütunla gruplanır (yıl kuralının karşılığı). Süre sütunları ("Çalışma Saati" 0-12) bu
  koşula girmez, yoğun ölçü kalır.
- **Ad sütunu:** adı ad / isim diyen (name, ad, adı, isim, title) metin sütun, değerleri kod biçimli olsa da
  kategoridir.
- **Belirsiz:** ad ile veri çeliştiğinde sütun yine bir role atanır ve "belirsiz" işaretlenir; arayüz tablo
  yüklenirken bir kez sorar. Model istemine yeni etiket eklenmez (yalnız ölçü, kategori, zaman, kimlik).

---

# Sürüm 2 (kullanıcının tanımı, 2026-12-11)

Kod `eval/rol_deneme/yeni_roller_s2.py`; `calistir.py ... --yeni` artık sürüm 2 (`--s1` sürüm 1). Sürüm 1 sonuçları
`sonuc/s1/`. Eklenenler: C5, C6 (`komutlar.jsonl`, 14 komut), D tablosu `veri/rol_kenar_durumlari.csv` (ayrı tohum;
A-C tabloları bayt bayt aynı kaldı, SHA256 denetlendi), saat ifadeleri için 7 yoklama komutu (`yoklama.jsonl`;
komutları ve beklentileri Claude yazdı, başarı ölçütüne girmez). Doğrulayıcı: ikisi de hata 0, uyarı 0.

**Tanımda açık olmayan yerlerde verdiğim kararlar:** (1) 1. kural yalnız sayısal sütunda uygulanır. (2) 1. kuralın
verdiği ölçünün ayrıntısı (yoğun, ölçek) bugünkü kuralın, adın kimlik kelimeleri atılmış hâline göre verdiğidir.
(3) Ad, harf ve rakam dışındaki her işaretten bölünür (tanımdaki işaretler dahil). (4) Saat filtresi: modelin
`saat_arasi` filtresi, tarihte saat yoksa günün saati sütununda `>=` ve `<=` olur (denetleyiciden önce).

## Roller: 30 sütun

- A-C (20): 19/20. **route_name kimlik** (beklenen kategori): 3. kural "kod biçimli değer → kimlik" bugünkü
  hâliyle kaldığı için. Sürüm 1'deki (f) kuralı sürüm 2'de yok. **Karar gerekiyor.**
- D (10): 10/10. total_customer_id kimlik + belirsiz, hour_id kimlik + belirsiz, Count of Order ID ölçü,
  row_index kimlik (0.0, 1.0, ... tam sayı sayıldı), Kod kimlik + belirsiz, Ders Saati ölçü (ölçek) + belirsiz,
  flight_hours ölçü, Saat kategori (%5 boş), key kimlik değil (ölçü + grup), Ürün Kodu kimlik.
- **Baştaki sıfırlar:** yükleyici "001" değerlerini metin olarak tutuyor (silmiyor). Profil: metin, kod biçimli.

## 14 komut (eski → sürüm 2), modeller ve P5 birer kez

| | eski | sürüm 2 |
|---|---|---|
| P5 ≤2 soruyla doğru (payda 12) | 8 | **10** |
| P5 sorusuz doğru | 7 | 6 |
| P5 soru oranı (payda 14) | 6 | 6 |
| P5 uyarısız yanlış | C4 | **A2, C4** |
| kural / L250 / Y tek başına (payda 12) | 6 / 7 / 7 | 7 / 9 / 10 |

- P5'te bozulan 0, düzelen 2 (A3, C1). A2 ve C4 sürüm 1'deki gibi (bkz. yukarıda 4. bölüm).
- **C5 "index'i 5'ten küçük kayıtları getir":** P5 doğru kaldı ama sorusuzdan 1 soruya geçti. Kural sistemi
  sürüm 2'de filtreyi düşürüyor: "'5'ten küçük' hangi sütun için anlaşılamadı". Nedeni rol değil, planlayıcı:
  sayı karşılaştırması yalnız ölçü ve ölçek sütunlarına bağlanıyor (`nlu/case_roles.py: _karsilastirma_sutunu`).
  Index kimlik olunca bağlanacak sütun kalmıyor. L250 sürüm 2'de reddetti (veri_degistirme), T bozuk çıktı, Y doğru.
  **"Kimlik filtrede kullanılabilir" bugün yalnız eşitlik filtreleri için doğru; sayı karşılaştırmasında değil.**
- **C6 "index'e göre ilk 10 kaydı listele":** iki kuralla da hiçbir aday doğru değil. Sürüm 2'de beklenen plan
  modele kapalı: model şemasında `olcu` yalnız ölçü sütunlarını alıyor, kimlik giremez. SEMA'da listenin `olcu`'su
  "sıralanan sütun", ama alan tanımı "hesaplanan sayısal sütun". **Kimlikle sıralama bugün desteklenmiyor;
  SEMA ve şema kararı gerekiyor.** Kural sistemi "index'e göre" ifadesini gruplama okuyor (boyut Index).

## 7 saat yoklaması (eski → sürüm 2)

| | eski | sürüm 2 |
|---|---|---|
| P5 ≤2 / sorusuz (payda 7) | 4 / 0 | **7 / 5** |
| P5 soru oranı | 6/7 | 2/7 |
| P5 uyarısız yanlış | Y2 | 0 |
| kural / L250 / Y | 1 / 0 / 1 | 5 / 5 / 7 |

- "saatlere göre", "günün saatlerine göre", "hangi saatte", "saat dilimlerine göre", "saatlik": sürüm 2'de
  kural da modeller de trip_hour ile grupluyor (5/5).
- "sabah 7-9 arası", "akşam 18'den sonra": modeller ve P5 doğru (trip_hour >= 7, <= 9; >= 18). **Kural sistemi
  filtreyi kuramıyor:** C5 ile aynı neden (trip_hour artık kategori, karşılaştırma yalnız ölçü/ölçeğe bağlanıyor).
  L250 "7-9 arası"nı `in [7, 8]` yazdı. Saat filtresi dönüştürmesi (karar 4) hiç tetiklenmedi: modeller
  `saat_arasi` yazmadı, doğrudan trip_hour'u kullandı. Bu yol denenmemiş sayılır.

## Yan etkiler

- **Katı sürüm 2 (tanımdaki sıra):** eval/datasets'te 207 sütundan 1'inin rolü değişti: `ibb_dogalgaz_aylik.xlsx`
  **"Ay No" (1-12) zaman → kimlik**. Bugünkü kuralda sayısal zaman adımı kimlikten önce geliyor; tanımda 3. kural
  5. kuraldan önce olduğu için "no" kelimesi kazandı. Geliştirme kümelerinde yalnız kural sistemiyle 4 komut
  bozuldu (şablon 1, elle 3; hepsi bu tablo: "Haziran ayında toplam doğalgaz tüketimi", "Kış aylarında toplam
  tüketim", "Ocak ayında ilçelerin ortalama tüketimi", "Adalar'da hangi ay en çok gaz tüketilmiş").
- **Değişken s2z (önerim):** bugünkü kuralın tarih ve sayısal zaman adımı 3. kuraldan önce (1. ve 2. kural yine en
  önde). eval/datasets'te rolü değişen **0**, geliştirme kümelerinde bozulan **0** (şablon 191, elle 154, kullanıcı
  20, tur1 11, taze_tur3 23; hepsi eskisiyle aynı). Deneme tablolarındaki 30 rol katı sürüm 2 ile aynı, bu yüzden
  model sonuçları s2z için de geçerli (modeller yeniden çalıştırılmadı).
- **Eğitim tabloları (200 tablo, 1873 sütun):** 1 değişiklik, `prj_cd` ölçü → kimlik (sürüm 1'deki gibi).
- **Testler:** 1196/1196 geçti (s2z etkin; eklentinin pytest içinde etkin olduğu ayrıca denetlendi).
- **Belirsiz işareti, geliştirme tablolarında:** yalnız `haftalik_saat` (haftalık çalışma saati, süre): baş kelime
  saat, adda süre kelimesi yok. Yanlış alarm sürüyor. Öneri: süre listesine "haftalik", "gunluk", "aylik" eklemek
  ya da üçüncü belirsiz koşulunu en çok 23 değerli sütunlarla sınırlamak.

## Karar bekleyenler

1. route_name: kod biçimli değerli, adı "ad/isim" diyen sütun kimlik mi kategori mi (beklenti ile 3. kural çelişiyor).
2. Sıra: tarih ve sayısal zaman 3. kuraldan önce mi (s2z)? Önerim evet.
3. Sayı karşılaştırması kimlik ve günün saati sütunlarına bağlanabilsin mi (C5, "sabah 7-9 arası")? Bu rol değil,
   planlayıcı değişikliği; ayrı bir deneme gerekir.
4. Kimlikle sıralama (C6): SEMA'da liste `olcu` alanına kimlik girebilsin mi? Model şeması değişir.
5. A2 ("X sayısı" ve sayan sütun) ve `haftalik_saat` belirsiz alarmı, sürüm 1'den açık.
6. Ön kayda yazılacak: ölçümde belirsiz işareti yok sayılır.

---

# Son kural seti (kullanıcının kararı, 2026-12-11) ve uygulama

Deneme kodu `eval/rol_deneme/yeni_roller_son.py` (`calistir.py ... --son`), beklenen roller
`eval/rol_deneme/beklenen_roller.json` (33 sütun; makinece denetlenir). Üretim kodu dal `sutun-rolu-son`:
`nlu/roles.py`, `nlu/planner.py` (`_periyot_gruplamasi`), `resources/sutun_rolleri.json`, `tests/test_roles_son.py`.
Not: dalda `yeni_roller*.py` deneme modülleri artık yeni üretim kuralını sarar; onları yalnız main üzerinde
çalıştırmak anlamlıdır (tarihçe olarak duruyorlar).

## Kurallar

1. Ön işlem sürüm 2'deki gibi (kelime bazında eşleşme, baş kelime, 1.0 tam sayı).
2. Sıra s2z: bugünkü tarih ve sayısal zaman kuralları kimlikten önce (sürüm 2'nin sırası "Ay No"yu kimlik yapıp
   4 geliştirme komutunu bozuyordu).
3. Sayı kalıbı → ölçü (sürüm 2'nin 1. kuralı).
4. Günün saati → kategori (sürüm 2'nin 2. kuralı). Süre kelimelerine haftalik, gunluk, aylik, yillik, weekly, daily,
   monthly eklendi. 23'ü aşan ya da ondalıklı değerli sütun günün saati olamaz ve belirsiz işaretlenmez.
5. Kimlik: bugünkü kural ve bugünkü liste. İstisna (f): baş kelimesi name / ad / isim / title (ekli biçimleri:
   names, adı, adları, ismi, isimleri, titles) ve adında kimlik kelimesi olmayan sütunu kod biçimli değerler kimlik
   yapmaz: kategori + belirsiz. (f) ilk denemede, route_name ("Hat A1") yüzünden deneme sırasında eklenmişti;
   burada baş kelimeye bağlandı.
6. Bugünkü diğer kurallar.
7. Belirsiz işareti sürüm 2'deki gibi, 4. maddedeki ek ve (f) ile. Ölçümde yok sayılır.

**Çıkarılanlar:** 1..N kuralı (Index, row_index; gözlenmiş bir hatayı çözmüyordu ama bu sütunlarla sıralamayı ve kural
sisteminin karşılaştırma filtresini kapatıyordu: C5, C6; Index ve row_index bugünkü gibi ölçü, beklenen rolleri buna
göre güncellendi), kimlik listesine sürüm 2'de eklenen kelimeler (uuid, guid, serial, ref, reference, identifier ve
Türkçe çekimler; gözlenmiş bir hatayla ilgili değiller, Türkçe ekler zaten atılıyor), saat filtresi dönüştürme yolu
(hiç tetiklenmedi).

**Benim yorumum (tanımda açık değildi):** üçüncü belirsiz koşulu ("baş kelime saat, 2. kural tutmadı") yalnız sayısal,
0-23 arası tam sayılı sütunlara uygulanır; metin sütunlarına uygulanmaz.

## Sonuçlar

- **Roller: 33/33** beklenen rolde ve beklenen belirsiz işaretiyle (belirsiz: route_name, Ürün Adı,
  total_customer_id, hour_id, Kod, Ders Saati; fazlası yok).
- **14 komut, P5:** ≤2 soruyla doğru 8 → **10** /12, sorusuz 7 → 7, soru oranı 6 → 5 /14. Eski kurala göre bozulan
  **0**; A3 ve C1 düzeldi; **C5 sorusuz doğru**. Uyarısız yanlış: eski C4; son A2, C4 (bilinen sınırlar).
  Tek başına doğru (payda 12): kural 6 → 8, L250 7 → 10, Y 7 → 11.
- **Saat yoklaması (dal kodu, yalnız kural):** Y1-Y5 doğru, Y6-Y7 ("sabah 7-9 arası", "akşam 18'den sonra")
  yanlış: kural sistemi saat sütununda sayı karşılaştırması kurmuyor (bilinen sınır).
- **Yan etki:** eval/datasets 207 sütunda rolü değişen 0; geliştirme kümelerinde yalnız kural sistemiyle bozulan 0
  (şablon 191, elle 154, kullanıcı 20, tur1 11, taze_tur3 23; hepsi eskisiyle aynı); eğitim tabloları 1873 sütunda
  rolü değişen 0, belirsiz 0 (sürüm 1-2'deki prj_cd değişikliği 1..N kuralındandı); `haftalik_saat` artık işaretsiz.
- **Testler:** eski 1196 testin hepsi son kural setiyle geçti; dalda yeni 35 testle 1231/1231.
- **Dal = deneme:** dalın üretim kodu deneme koduyla birebir aynı çıktıyı verdi: 33 deneme sütunu ve 207
  geliştirme sütununun rolleri, belirsiz işaretleri, 14 komutun kural planları, modele giden sütun listeleri ve
  geliştirme kümelerindeki doğru/yanlış dizileri.

## "zaman, birimi saat" etiketi

Yeni bir istem etiketi değil. İstem `sema_ozeti` ile yalnız ana rolü yazar ("(sayı, zaman)"), birimi hiç yazmaz.
Sürüm 1'de trip_hour istemde "(sayı, zaman)" görünüyordu; bu, yıl sütunlarının biçimiyle aynı ("Yıl (sayı, zaman)",
ibb_dogalgaz_aylik.xlsx). Yeni olan, iç `birim` alanında "saat" değeriydi (mevcut değerler yil, ay, ceyrek, hafta,
gun); istemde görünmüyordu. Son kural setinde trip_hour kategoridir; istemde "(sayı, kategori)" yazar.

## Bilinen sınırlar (bu düzeltmenin dışında)

1. Planlayıcı kimlik ve saat sütunlarında sayı karşılaştırması kurmaz (`nlu/case_roles.py: _karsilastirma_sutunu`
   yalnız ölçü ve ölçek). Kural sistemi bu filtreleri kuramıyor, modeller kurabiliyor.
2. Kimlikle sıralama yapılamaz; SEMA ve model şeması değişmedi (C6).
3. A2: "X sayısı" komutlarında X'i sayan sütunu toplama kuralı yok; beklenti değişmedi.
4. C4: kimliğin toplamı istenince modeller başka bir sütunu topluyor.
