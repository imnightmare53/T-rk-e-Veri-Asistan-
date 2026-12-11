# Analiz planı şeması (2026-12-09)

Kaynak: `nlu/schema.py`. Kurallar, uzun istem (`nlu/yerel_model.py`), eğitim verisi üreteci ve ölçüm aynı
şemayı ve aynı gelenekleri izler. Örnek tablo: `satis.csv` (Tarih, Bölge, Şehir, Ürün Kategorisi, Satış Adedi,
Satış Tutarı, Müşteri No). Boş alanlar `null`, filtreler boş liste. `ek_olculer` ve `pay` boşken yazılmaz.

## Alanlar

- **islem**: toplam, ortalama, sayim, min, maks, medyan, std_sapma, dagilim, egilim, liste, iliski.
- **olcu**: hesaplanan sayısal sütun. sayim'da ve sıralamasız listede null.
- **olcu2**: yalnız iliski'de, ikinci sayısal sütun (grafikte X ekseni).
- **ek_olculer**: aynı işlemin uygulandığı diğer ölçüler. Sıralama ilk ölçüye (olcu) göre yapılır.
- **boyut**: gruplanan kategorik sütun.
- **zaman**: {sutun, periyot}. Tarih sütununa göre gruplama.
- **filtreler**: [{sutun, op, deger}]. Değerler tablodaki yazılışıyla.
- **siralama**: {yon: azalan | artan, n: sayı | null}. Sıralama bir işlem değildir.
- **pay**: {kosul: [...]}. Sonucu yüzde verir; yalnız sayim ve toplam ile kullanılır.
- **grafik**: sutun, cizgi, pasta, dagilim, histogram, tablo, sayi. Söylenmezse sistem seçer.

## İşlemler, birer örnek

- **toplam**: "bölgelere göre toplam satış tutarı" → {islem: toplam, olcu: Satış Tutarı, boyut: Bölge}
- **ortalama**: "ortalama satış adedi" → {islem: ortalama, olcu: Satış Adedi}
- **sayim**: "Ankara'daki satış sayısı" → {islem: sayim, filtreler: [Şehir == Ankara]}
- **min**: "en düşük satış tutarı nedir" → {islem: min, olcu: Satış Tutarı}
- **maks**: "en yüksek satış tutarı nedir" → {islem: maks, olcu: Satış Tutarı}
- **medyan**: "satış tutarının medyanı" → {islem: medyan, olcu: Satış Tutarı}
- **std_sapma**: "satış adedinin standart sapması" → {islem: std_sapma, olcu: Satış Adedi}. Örneklem formülü (n-1).
- **dagilim**: "kategorilerin dağılımı" → {islem: dagilim, boyut: Ürün Kategorisi}
  - Sayısal sütunda: {islem: dagilim, olcu: Satış Tutarı}.
- **egilim**: "satış tutarı zaman içinde nasıl değişti" → {islem: egilim, olcu: Satış Tutarı, zaman: {Tarih, ay}}
- **liste**: "en pahalı 5 satış" → {islem: liste, olcu: Satış Tutarı, siralama: {azalan, 5}}
  - Listede `olcu` yalnız sıralanan sütundur.
  - Sıralamasız listede `olcu` null'dur; kullanıcı gösterilecek bir sütunun adını verse de böyledir.
  - Örnek: "Obese olan kişilerin uyku kalitesini listele" → {islem: liste, olcu: null, filtreler:
    [BMI Category == Obese]}. Liste bütün sütunları gösterir. Karar 2026-12-09; geliştirme etiketlerinde 4'e 1.
- **iliski**: "satış adedi ile satış tutarı arasındaki ilişki" → {islem: iliski, olcu2: Satış Adedi, olcu: Satış Tutarı}

## Diğer alanlar, birer örnek

- **ek_olculer**: "bölgelere göre toplam satış adedi ve satış tutarı" → {islem: toplam, olcu: Satış Adedi,
  ek_olculer: [Satış Tutarı], boyut: Bölge}
- **siralama**: "en çok satış yapılan 5 şehir" → {islem: toplam, olcu: Satış Tutarı, boyut: Şehir,
  siralama: {azalan, 5}}
- **pay, koşulsuz**: "bölgelerin satıştaki payı" → {islem: toplam, olcu: Satış Tutarı, boyut: Bölge,
  pay: {kosul: []}}. Her grubun toplamdaki payını verir.
- **pay, koşullu**: "Ankara'daki satışların oranı" → {islem: sayim, pay: {kosul: [Şehir == Ankara]}}. Pay koşulu
  sağlayan satırlar, payda bütün satırlardır; filtreler ikisine de uygulanır.

## Filtre op'ları, birer örnek

- `==` "Ankara'daki" → Şehir == Ankara
- `!=` "Ankara dışındaki" → Şehir != Ankara
- `>` `>=` `<` `<=` "tutarı 500'den fazla" → Satış Tutarı > 500
  - "ve üzeri", "en az" → `>=`; "altında" → `<`.
- `in` "Ankara ve İzmir'deki" → Şehir in [Ankara, İzmir]
- `not in` "Ankara ve İzmir dışındaki" → Şehir not in [Ankara, İzmir]
- `arasi` "ocak-mart 2024" → Tarih arasi ["2024-01-01", "2024-03-31"]. İki uç dahil.
- `yil==` "2024'te" → Tarih yil== 2024
- `ay==` "mart ayında" → Tarih ay== 3
- `ay_in` "kış aylarında" → Tarih ay_in [12, 1, 2]
- `yil_in` "2022 ve 2024'te" → Tarih yil_in [2022, 2024]
- `son_n_gun` / `son_n_ay` "son 3 ay" → Tarih son_n_ay 3. Verideki son tarihe göre sayılır.
- `dolu` "işten ayrılan çalışanlar" → AyrilisTarihi dolu
- `gun_in` "hafta sonu" → Tarih gun_in [6, 7] (1 = Pazartesi … 7 = Pazar)
- `saat_arasi` "akşam 18'den sonra" → Tarih saat_arasi [18, 23]. Yalnız gerçek saat bilgisi olan tarih
  sütununda.
- `icerir` / `icermez` "adında 'Pro' geçen" → Ürün icerir "Pro"
  - Büyük-küçük harf Türkçe kuralına göre yok sayılır; Türkçe karakterler de fark etmez.

## Periyotlar ve gelenekler

- **Takvim serisi** (varsayılan): gun, hafta, ay, ceyrek, yil. Sonuç 2024-01, 2024-02 … gibi bir zaman
  çizelgesidir.
  - Örnek: "aylara göre toplam satış" → zaman: {Tarih, ay}.
  - "aylık", "aylara göre", "günlük", "günlere göre", "haftalık" hep takvim serisidir.
- **Döngüsel** (yıllar birleşik, sıralı kategori): ay_adi, haftanin_gunu, saat. Yalnız açık işaretle gelir
  (`nlu/dongusel.py`):
  - haftanin_gunu: "haftanın günlerine göre", "hangi gün", "gün adlarına göre"
  - saat: "saatlere göre", "günün saatleri", "hangi saatte", "saat dilimleri", "saatlik"
  - ay_adi: "hangi ayda", "ay adlarına göre"
  - Örnek: "haftanın günlerine göre toplam tutar" → zaman: {sipariş zamanı, haftanin_gunu}
- İşaretler yalnız gerçek tarih sütunu varken geçerlidir. "Ay No" gibi sayısal ay sütununda "hangi ay" o
  sütunla gruplamadır (boyut).
- Tarih sütunu yoksa ve sayısal yıl sütunu varsa: "yıllara göre" boyut o sütundur.
- İşlem söylenmemişse: fiyat, yaş, puan, maaş, süre gibi yoğun ölçülerde ortalama, diğerlerinde toplam.
  İstisna, grup karşılaştırma ("A ile B'yi karşılaştır / kıyasla"): işlem söylenmemişse ölçü yoğun olmasa da
  **ortalama** (gruplar farklı büyüklükte olabilir; karar 2026-12-10, kural ve eğitim verisi aynı).
  "deluxe ve aile odalarının minibar harcamasını karşılaştır" → {islem: ortalama, olcu: Minibar Harcaması,
  boyut: Oda Tipi, filtreler: [{Oda Tipi in [Deluxe, Aile]}]}. İşlem söylenirse o kullanılır ("toplam minibar
  harcamasını karşılaştır" → toplam).
- "En … olan Y" ve "hangi Y en …": Y bir grupsa toplam / ortalama + boyut Y + siralama n = 1. Y satırın
  kendisiyse liste.
- "satan / satılan" (fiil) adet sütunudur; "satış", "ciro" tutar sütunudur.

## Sütun rolleri (karar 2026-12-10)

Her sütunun bir ana rolü vardır: ölçü, kategori (grup), zaman, kimlik. Model istemi bunu "(sayı, ölçü)" gibi yazar.

- **Ölçek:** sayısal sütun, değerleri tam sayı ve **en çok 10 farklı değer**; ya da adında bir grup kelimesi
  geçen ve en çok 20 farklı değerli tam sayı sütun. Ölçek sayısal kalır: ölçü olur ("ortalama stres düzeyi",
  "stres düzeyi 6'dan büyük", ilişki) ve grup da olur ("stres düzeyine göre", "10. sınıflar"). Ek ipucu yoksa
  adında grup kelimesi olan ölçek grup ("sınıfların ortalama notu"), olmayan ölçüdür. Ölçek kural tarafındadır;
  model istemi ana rolü yazar ("ölçü" ya da "kategori"): "(sayı, ölçek)" denendi, temel modeli bozdu (ROADMAP).
- **Grup kelimeleri** (`resources/sutun_rolleri.json`, "boyut"; Türkçe karaktersiz, sütun adının kelimeleriyle
  karşılaştırılır): sınıf, kat, seviye, kademe, grup, bölüm, derece, şube, dönem, blok, level, grade.
  Değerleri tam sayı değilse ve en çok 20 farklı değerliyse sütun kategoridir (ölçü de olabilir).
- **Kimlik:** adında no, numara, id, kod, tc, kimlik, sicil, protokol, number, code geçen ya da kod biçimli
  değerli sütun. Açık gruplama ("-e göre", "bazında", "her X", "X başına") olmadan grup olmaz; her satırda farklı
  kimlik hiç olmaz (karar 2026-12-10, A). Ölçü olmaz, sıralamada kullanılmaz. Filtrede eşitlikle kullanılır;
  kural sistemi kimlikte sayı karşılaştırması kurmaz (bilinen sınır, 2026-12-11).
- **Sütun adı ön işlemi (karar 2026-12-11):** ad Türkçe kuralıyla küçültülür, Türkçe karaktersiz yazılır,
  harf ve rakam dışındaki her işaretten ve bitişik adlarda büyük harften (OrderID → order, id) bölünür. Eşleşme
  kelime bazındadır ("Holiday" içindeki "id" eşleşmez). **Baş kelime**, parantez içi ve sayılar atıldıktan sonra
  kalan son kelimedir ("Saat (0-23)" → saat); "X of Y" kalıbında X'tir (hour_of_day → hour). Ondalık kısmı sıfır
  olan sayılar (1.0) tam sayı sayılır.
- **Sıra (karar 2026-12-11):** sayı kalıbı → günün saati → tarih ve sayısal zaman (yıl, ay...) → kimlik → diğer
  kurallar. Rolü ilk tutan kural verir.
- **Sayı kalıbı (karar 2026-12-11):** sayısal sütunun baş kelimesi bir sayı/miktar kelimesiyse (count, cnt, qty,
  total, sum, amount, sayısı, adet, miktar, toplam, tutar...; liste `resources/sutun_rolleri.json`, "sayi"), ya da
  adı "number of X", "no of X" ya da "num X" biçimindeyse sütun ölçüdür, adında kimlik kelimesi olsa da:
  number_of_trips, No_of_Reviews, "Count of Order ID", "Kod Sayısı" ölçü; customer_number kimlik.
- **Günün saati (karar 2026-12-11):** baş kelimesi saat, saati ya da hour olan, dolu değerlerinin hepsi 0-23 arası
  tam sayı, en az 12 farklı değerli ve adında süre kelimesi (süre, duration, çalışma, mesai, hours, haftalık,
  günlük, aylık, yıllık, weekly, daily, monthly) olmayan sütun kategoridir; ölçü olmaz. Tarih sütununda saat bilgisi
  yoksa "saatlere göre", "günün saatleri", "hangi saatte", "saat dilimleri", "saatlik" bu sütunla gruplanır (yıl
  kuralının saat karşılığı). Model isteminde "(sayı, kategori)" yazar; yeni etiket yoktur.
- **Ad sütunu (karar 2026-12-11):** baş kelimesi name, ad, isim ya da title (ekli biçimleri dahil: adı, ismi...)
  olan ve adında kimlik kelimesi olmayan sütunu kod biçimli değerler kimlik yapmaz: route_name ("Hat A1") kategori.
- **Belirsiz işareti (karar 2026-12-11):** rolü değiştirmez; arayüz tablo yüklenirken bir kez sorar. Konduğu
  durumlar: adda kimlik kelimesiyle birlikte sayı ya da saat kelimesi var ve rol sayı kalıbından gelmedi
  (total_customer_id, hour_id); rol kimlik ama ondalık değer var; baş kelime saat ama değerler günün saati koşulunu
  tutmuyor (0-23 arası tam sayılar, adında süre kelimesi yok: "Ders Saati" 2-6); ad sütunu istisnası uygulandı.
  Ölçümde yok sayılır. Arayüzde kullanıcının cevabı dosya içeriğinin SHA256 özeti ve sütun adıyla saklanır.
- **Bilinen sınırlar (2026-12-11):** kural sistemi kimlik ve günün saati sütunlarında sayı karşılaştırması kurmaz
  (modeller kurar); kimlikle sıralama yapılmaz; "X sayısı" komutunda X'i sayan bir sütun varsa bile kayıt sayılır
  (sayim); kimliğin toplamı istenince modeller başka bir sütunu toplayabilir. Benzersiz sayım işlemi yoktur ("kaç
  farklı müşteri").

## Eşdeğer yazımlar

Ölçüm, aynı anlamı farklı yazan planları eşit sayar (ön kayıt, DONDURMA.md):

- Tek elemanlı `in` ile `==`, tek elemanlı `not in` ile `!=`.
- Tek aylı `ay_in` ile `ay==`, tek yıllı `yil_in` ile `yil==`.
- Listelerde sıra ve tekrar fark etmez.

Üreteç ve kurallar kısa biçimi (`==`, `ay==`) yazar.

## Model çıktısı ve ret biçimi (karar 2026-12-09)

Modelin çıktısı (`nlu/yerel_model.py: cevap_semasi`) iki biçimden biridir.

- **Plan:** bütün alanlar sabit sırayla yazılır: islem, olcu, olcu2, boyut, zaman, filtreler, siralama,
  ek_olculer, pay. Boş `ek_olculer` için [], boş `pay` için null. Grafik, güven ve uyarıları sistem belirler.
- **Ret:** {"ret": neden}. Nedenler:
  - `veri_degistirme`: "fiyatları %10 artır"
  - `tahmin`: "gelecek ay satış ne olur"
  - `tabloda_yok`: tabloda karşılığı olmayan bilgi, ör. "müşterilerin telefon numaraları"
  - `anlamsiz`: veriyle ilgisiz ya da anlamsız, ör. "bugün hava nasıl"
  - Anlamı sistemin kendi reddiyle aynıdır: plan çalıştırılmaz.
  - Kademeli yolda model ret verirse kuralların planı uyarılarıyla kalır (`model_ret`). Model yalnız
    kuralların açıklayamadığı parça varken çağrıldığı için ret, kuralların reddini geçersiz kılmaz.
