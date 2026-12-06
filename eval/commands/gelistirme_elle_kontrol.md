# Elle yazılan komutlar: kontrol tablosu

Her satırda komut ve benim yazdığım beklenen plan var. Yanlış bulduğun satırın numarasını ve doğrusunu
söylemen yeterli. Planlar sistem çalıştırılmadan yazıldı.


## satis.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 1 | Hangi bölge en çok ciro yapmış? | toplam · ölçü=Satış Tutarı · boyut=Bölge · sırala azalan ilk 1 |
| 2 | bolgelere gore toplam satis tutari | toplam · ölçü=Satış Tutarı · boyut=Bölge |
| 3 | Toplam satış tutarı bölgelere göre | toplam · ölçü=Satış Tutarı · boyut=Bölge |
| 4 | İstanbul ve Ankara'daki toplam satış tutarı | toplam · ölçü=Satış Tutarı · filtre Şehir in ['İstanbul', 'Ankara'] |
| 5 | 2024'te Marmara bölgesinde ürün kategorilerine göre ortalama satış adedi | ortalama · ölçü=Satış Adedi · boyut=Ürün Kategorisi · filtre Tarih yil== 2024 · filtre Bölge == Marmara |
| 6 | Son 3 ayın satış tutarı toplamı | toplam · ölçü=Satış Tutarı · filtre Tarih son_n_ay 3 |
| 7 | 2024'ün ilk yarısında aylık ciro | toplam · ölçü=Satış Tutarı · zaman=Tarih/ay · filtre Tarih arasi ['2024-01-01', '2024-06-30'] |
| 8 | Ocak-mart 2024 arası toplam satış adedi | toplam · ölçü=Satış Adedi · filtre Tarih arasi ['2024-01-01', '2024-03-31'] |
| 9 | Tutarı 50000 TL üzeri olan satışları listele | liste · filtre Satış Tutarı > 50000 |
| 10 | En az 15 adet satılan kaç satış var | sayim · filtre Satış Adedi >= 15 |
| 11 | Bölgelere göre satışlar | toplam · ölçü=Satış Tutarı · boyut=Bölge · *belirsiz; seçenekler:* toplam · ölçü=Satış Adedi · boyut=Bölge / sayim · boyut=Bölge |
| 12 | Elektronik hariç kategorilerin toplam cirosu | toplam · ölçü=Satış Tutarı · boyut=Ürün Kategorisi · filtre Ürün Kategorisi != Elektronik |
| 13 | Kaç farklı müşteri var | **anlamamalı** (sistem 'anlayamadım' demeli) |
| 14 | İzmir'in yıllık satış tutarı | toplam · ölçü=Satış Tutarı · zaman=Tarih/yil · filtre Şehir == İzmir |
| 15 | Satış adedi ile tutar arasında ilişki var mı | iliski · ölçü=Satış Tutarı (X=Satış Adedi) |
| 16 | Kategorilere göre satışları pasta grafiğiyle göster | toplam · ölçü=Satış Tutarı · boyut=Ürün Kategorisi · grafik=pasta · *belirsiz; seçenekler:* toplam · ölçü=Satış Adedi · boyut=Ürün Kategorisi · grafik=pasta / sayim · boyut=Ürün Kategorisi · grafik=pasta |
| 17 | En az satış yapılan 3 şehir | toplam · ölçü=Satış Tutarı · boyut=Şehir · sırala artan ilk 3 · *belirsiz; seçenekler:* toplam · ölçü=Satış Adedi · boyut=Şehir · sırala artan ilk 3 / sayim · boyut=Şehir · sırala artan ilk 3 |
| 18 | Satış tutarının zaman içindeki değişimi | egilim · ölçü=Satış Tutarı · zaman=Tarih/ay |
| 19 | Karadeniz'de en çok satılan ürün kategorisi | toplam · ölçü=Satış Adedi · boyut=Ürün Kategorisi · filtre Bölge == Karadeniz · sırala azalan ilk 1 · *belirsiz; seçenekler:* toplam · ölçü=Satış Tutarı · boyut=Ürün Kategorisi · filtre Bölge == Karadeniz · sırala azalan ilk 1 / sayim · boyut=Ürün Kategorisi · filtre Bölge == Karadeniz · sırala azalan ilk 1 |
| 20 | Ortalama sepet tutarı | ortalama · ölçü=Satış Tutarı |
| 21 | Satış tutarı en yüksek 10 satışı göster | liste · ölçü=Satış Tutarı · sırala azalan ilk 10 |
| 22 | her ilin satış adedi | toplam · ölçü=Satış Adedi · boyut=Şehir |
| 23 | satışları sil | **anlamamalı** (sistem 'anlayamadım' demeli) |
| 24 | Giyim ve gıda kategorilerinde bölgelere göre toplam satış adedi | toplam · ölçü=Satış Adedi · boyut=Bölge · filtre Ürün Kategorisi in ['Giyim', 'Gıda'] |

## sentetik_hastane.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 25 | Kliniklere göre ortalama kaç gün yatılmış | ortalama · ölçü=Yatış Süresi (gün) · boyut=Klinik |
| 26 | Hangi klinikte en çok hasta yatmış | sayim · boyut=Klinik · sırala azalan ilk 1 |
| 27 | Kadın hastaların ortalama yaşı | ortalama · ölçü=Yaş · filtre Cinsiyet == Kadın |
| 28 | Ortopedideki hastaların ortalama tedavi maliyeti | ortalama · ölçü=Tedavi Maliyeti (TL) · filtre Klinik == Ortopedi |
| 29 | Kardiyoloji ve nöroloji kliniklerinde toplam maliyet | toplam · ölçü=Tedavi Maliyeti (TL) · filtre Klinik in ['Kardiyoloji', 'Nöroloji'] |
| 30 | 65 yaş üstü hastaların sayısı | sayim · filtre Yaş > 65 |
| 31 | 18 yaşından küçük hastaların klinik dağılımı | dagilim · boyut=Klinik · filtre Yaş < 18 |
| 32 | Taburcu şekline göre hasta sayısı | sayim · boyut=Taburcu Şekli |
| 33 | Exitus olan hastaların kliniklere göre sayısı | sayim · boyut=Klinik · filtre Taburcu Şekli == Exitus |
| 34 | Aylık yatış sayısı | sayim · zaman=Yatış Tarihi/ay |
| 35 | Taburcu tarihine göre aylık hasta sayısı | sayim · zaman=Taburcu Tarihi/ay |
| 36 | Mart ayında taburcu edilen hasta sayısı | sayim · filtre Taburcu Tarihi ay== 3 |
| 37 | Yaş ile tedavi maliyeti arasındaki ilişki | iliski · ölçü=Tedavi Maliyeti (TL) (X=Yaş) |
| 38 | Yatış süresi uzadıkça maliyet artıyor mu | iliski · ölçü=Tedavi Maliyeti (TL) (X=Yatış Süresi (gün)) |
| 39 | Sigorta türlerine göre toplam tedavi masrafı | toplam · ölçü=Tedavi Maliyeti (TL) · boyut=Sigorta Türü |
| 40 | Özel sigortalı hastaların ortalama yatış süresi | ortalama · ölçü=Yatış Süresi (gün) · filtre Sigorta Türü == Özel Sigorta |
| 41 | En pahalı 5 tedavi | liste · ölçü=Tedavi Maliyeti (TL) · sırala azalan ilk 5 |
| 42 | Of ilçesinden gelen hastaların sayısı | sayim · filtre İlçe == Of |
| 43 | ilcelere gore hasta sayisi | sayim · boyut=İlçe |
| 44 | Yaş dağılımı | dagilim · ölçü=Yaş |
| 45 | SGK'lı hastaların oranı | **anlamamalı** (sistem 'anlayamadım' demeli) |
| 46 | Ortalama yatış süresi en uzun 3 klinik | ortalama · ölçü=Yatış Süresi (gün) · boyut=Klinik · sırala azalan ilk 3 |
| 47 | 2024 ikinci çeyrekte toplam maliyet | toplam · ölçü=Tedavi Maliyeti (TL) · filtre Yatış Tarihi arasi ['2024-04-01', '2024-06-30'] |

## sentetik_ik.xlsx

| # | Komut | Beklenen plan |
|---|---|---|
| 48 | Departmanlara göre ortalama maaş | ortalama · ölçü=BrutMaas · boyut=Departman |
| 49 | Kadın ve erkek çalışanların ortalama maaşı | ortalama · ölçü=BrutMaas · boyut=Cinsiyet |
| 50 | En yüksek maaşlı 5 personel | liste · ölçü=BrutMaas · sırala azalan ilk 5 |
| 51 | Her departmanda kaç kişi çalışıyor | sayim · boyut=Departman |
| 52 | Uzaktan çalışanların ortalama performans puanı | ortalama · ölçü=PerformansPuani · filtre CalismaSekli == Uzaktan |
| 53 | İstanbul'daki müdürlerin ortalama maaşı | ortalama · ölçü=BrutMaas · filtre Sehir == İstanbul · filtre Unvan == Müdür |
| 54 | Yıllara göre işe alınan personel sayısı | sayim · zaman=IseGirisTarihi/yil |
| 55 | 2020'den sonra işe girenlerin sayısı | sayim · filtre IseGirisTarihi >= 2021-01-01 |
| 56 | 2024 yılında ayrılan personel sayısı | sayim · filtre AyrilisTarihi yil== 2024 |
| 57 | Performans puanı 4 ve üzeri olanların departmanlara göre sayısı | sayim · boyut=Departman · filtre PerformansPuani >= 4 |
| 58 | Maaş ile performans arasında ilişki | iliski · ölçü=PerformansPuani (X=BrutMaas) |
| 59 | Çalışma şekillerine göre izin kullanımı | ortalama · ölçü=KullanilanIzinGun · boyut=CalismaSekli · *belirsiz; seçenekler:* toplam · ölçü=KullanilanIzinGun · boyut=CalismaSekli |
| 60 | Unvana göre maaş | ortalama · ölçü=BrutMaas · boyut=Unvan · *belirsiz; seçenekler:* toplam · ölçü=BrutMaas · boyut=Unvan |
| 61 | 1990 doğumlu personel sayısı | sayim · filtre DogumYili yil== 1990 |
| 62 | Doğum yılına göre çalışan sayısı | sayim · boyut=DogumYili |
| 63 | Ar-Ge departmanının toplam maaş gideri | toplam · ölçü=BrutMaas · filtre Departman == Ar-Ge |
| 64 | bilgi işlemde çalışanların ortalama izin günü | ortalama · ölçü=KullanilanIzinGun · filtre Departman == Bilgi İşlem |
| 65 | Maaşı 100 binden fazla olan çalışanlar | liste · filtre BrutMaas > 100000 |
| 66 | Brüt maaş dağılımını histogramla göster | dagilim · ölçü=BrutMaas · grafik=histogram |
| 67 | Ahmet Yılmaz'ın maaşı ne kadar | **anlamamalı** (sistem 'anlayamadım' demeli) |

## sentetik_okul.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 68 | Derslere göre final ortalaması | ortalama · ölçü=final_notu · boyut=ders |
| 69 | Matematik final notu 50'nin altında olan kayıtların sayısı | sayim · filtre ders == Matematik · filtre final_notu < 50 |
| 70 | 10. sınıfların ortalama vize notu | ortalama · ölçü=vize_notu · filtre sinif == 10 |
| 71 | Kız öğrencilerin ortalama final notu | ortalama · ölçü=final_notu · filtre cinsiyet == K |
| 72 | Şubelere göre ortalama devamsızlık | ortalama · ölçü=devamsizlik_gun · boyut=sube |
| 73 | Güz döneminde derslere göre ortalama vize notu | ortalama · ölçü=vize_notu · boyut=ders · filtre donem == 2024-2025 Güz |
| 74 | Vize ve final notları arasındaki ilişki | iliski · ölçü=final_notu (X=vize_notu) |
| 75 | En yüksek final ortalamasına sahip 3 ders | ortalama · ölçü=final_notu · boyut=ders · sırala azalan ilk 3 |
| 76 | Final notlarının dağılımı | dagilim · ölçü=final_notu |
| 77 | Hangi şubenin vize ortalaması daha yüksek | ortalama · ölçü=vize_notu · boyut=sube · sırala azalan ilk 1 |
| 78 | Devamsızlığı 5 günden fazla olan kayıtların sayısı | sayim · filtre devamsizlik_gun > 5 |
| 79 | sinif bazinda ortalama final notu | ortalama · ölçü=final_notu · boyut=sinif |
| 80 | İngilizce dersinin şubelere göre vize ortalaması | ortalama · ölçü=vize_notu · boyut=sube · filtre ders == İngilizce |
| 81 | Haftalık ders saati en fazla olan ders | maks · ölçü=haftalik_saat · boyut=ders · sırala azalan ilk 1 |
| 82 | Okulun en başarılı öğretmeni kim | **anlamamalı** (sistem 'anlayamadım' demeli) |

## ibb_muze_ziyaretci.xlsx

| # | Komut | Beklenen plan |
|---|---|---|
| 83 | 2024'te en çok ziyaret edilen 5 müze | toplam · ölçü=Değer · boyut=Müze Adı · filtre Yıl yil== 2024 · sırala azalan ilk 5 |
| 84 | Yerebatan Sarnıcı'nın yıllara göre ziyaretçi sayısı | toplam · ölçü=Değer · boyut=Yıl · filtre Müze Adı == Yerebatan Sarnıcı |
| 85 | Toplam ziyaretçi sayısı yıllara göre nasıl değişmiş | toplam · ölçü=Değer · boyut=Yıl |
| 86 | Müzelerin ortalama yıllık ziyaretçisi | ortalama · ölçü=Değer · boyut=Müze Adı |
| 87 | Gazhane binalarının toplam ziyaretçisi | toplam · ölçü=Değer · filtre Müze Adı in ['Müze Gazhane', 'Müze Gazhane C Binası', 'Müze Gazhane L Binası', 'Müze Gazhane P Binası'] |
| 88 | 2021 ile 2023 arasında toplam ziyaretçi | toplam · ölçü=Değer · filtre Yıl arasi [2021, 2023] |
| 89 | En az ziyaretçi alan müze | toplam · ölçü=Değer · boyut=Müze Adı · sırala artan ilk 1 |
| 90 | Ziyaretçi sayısı 1 milyonu geçen kayıtlar | liste · filtre Değer > 1000000 |
| 91 | 2025 yılında kaç müze var | sayim · filtre Yıl yil== 2025 |
| 92 | Kemal Sunal Müzesini kaç kişi ziyaret etmiş | toplam · ölçü=Değer · filtre Müze Adı == Kemal Sunal Müzesi |

## ibb_dogalgaz_aylik.xlsx

| # | Komut | Beklenen plan |
|---|---|---|
| 93 | Kadıköy'ün yıllara göre doğalgaz tüketimi | toplam · ölçü=Dogalgaz Tüketim Miktarı (m3) · boyut=Yıl · filtre İlçe == KADIKÖY |
| 94 | Kış aylarında toplam tüketim | toplam · ölçü=Dogalgaz Tüketim Miktarı (m3) · filtre Ay No in [1, 2, 12] |
| 95 | Aylara göre ortalama gaz tüketimi | ortalama · ölçü=Dogalgaz Tüketim Miktarı (m3) · boyut=Ay No |
| 96 | 2023'te en çok gaz tüketen 10 ilçe | toplam · ölçü=Dogalgaz Tüketim Miktarı (m3) · boyut=İlçe · filtre Yıl yil== 2023 · sırala azalan ilk 10 |
| 97 | Ocak ayında ilçelerin ortalama tüketimi | ortalama · ölçü=Dogalgaz Tüketim Miktarı (m3) · boyut=İlçe · filtre Ay No == 1 |
| 98 | 2015-2020 arası yıllık tüketim | toplam · ölçü=Dogalgaz Tüketim Miktarı (m3) · boyut=Yıl · filtre Yıl arasi [2015, 2020] |
| 99 | Beşiktaş ve Şişli'nin toplam doğalgaz kullanımı | toplam · ölçü=Dogalgaz Tüketim Miktarı (m3) · filtre İlçe in ['BEŞİKTAŞ', 'ŞİŞLİ'] |
| 100 | En az doğalgaz kullanan ilçe | toplam · ölçü=Dogalgaz Tüketim Miktarı (m3) · boyut=İlçe · sırala artan ilk 1 |
| 101 | Tüketim dağılımı | dagilim · ölçü=Dogalgaz Tüketim Miktarı (m3) |
| 102 | Adalar'da hangi ay en çok gaz tüketilmiş | toplam · ölçü=Dogalgaz Tüketim Miktarı (m3) · boyut=Ay No · filtre İlçe == ADALAR · sırala azalan ilk 1 |

## ibb_dogalgaz_musteri.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 103 | Müşteri tiplerine göre toplam abone sayısı | toplam · ölçü=gaz_abone_sayisi · boyut=musteri_tipi |
| 104 | 2020'de mesken abonelerinin toplamı | toplam · ölçü=gaz_abone_sayisi · filtre yil yil== 2020 · filtre musteri_tipi == Mesken |
| 105 | İlçelere göre gaz tüketimi pasta grafik | toplam · ölçü=gaz_tuketimi · boyut=ilce · grafik=pasta |
| 106 | Ticari müşterilerin yıllara göre tüketimi | toplam · ölçü=gaz_tuketimi · boyut=yil · filtre musteri_tipi == Ticari |
| 107 | Abone sayısı ile tüketim arasındaki ilişki | iliski · ölçü=gaz_tuketimi (X=gaz_abone_sayisi) |
| 108 | Kaç ibadethane abonesi var | toplam · ölçü=gaz_abone_sayisi · filtre musteri_tipi == İbadethane |
| 109 | En çok abonesi olan 5 ilçe | toplam · ölçü=gaz_abone_sayisi · boyut=ilce · sırala azalan ilk 5 |
| 110 | 2010 yılında üsküdardaki kullanıcı sayısı | toplam · ölçü=gaz_kullanici_sayisi · filtre yil yil== 2010 · filtre ilce == Üsküdar |
| 111 | Resmi kurumların ortalama gaz tüketimi | ortalama · ölçü=gaz_tuketimi · filtre musteri_tipi == Resmi Kurum |
| 112 | İlçe koduna göre abone sayısı | toplam · ölçü=gaz_abone_sayisi · boyut=ilce_kodu |

## ibb_rayli_sistem_2023.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 113 | Hatlara göre toplam yolcu sayısı | toplam · ölçü=passanger_cnt · boyut=line |
| 114 | M2 hattının aylık yolcu sayısı | toplam · ölçü=passanger_cnt · boyut=transaction_month · filtre line == M2-YENIKAPI-HACIOSMAN |
| 115 | Hangi istasyonda en çok yolcu var | toplam · ölçü=passanger_cnt · boyut=station_name · sırala azalan ilk 1 |
| 116 | Üsküdar'daki istasyonların toplam geçiş sayısı | toplam · ölçü=passage_cnt · boyut=station_name · filtre town == Üsküdar |
| 117 | Temmuz ayında ilçelere göre yolcu sayısı | toplam · ölçü=passanger_cnt · boyut=town · filtre transaction_month == 7 |
| 118 | Ayın günlerine göre ortalama geçiş sayısı | ortalama · ölçü=passage_cnt · boyut=transaction_day |
| 119 | Yolcu ve geçiş sayıları arasındaki ilişki | iliski · ölçü=passage_cnt (X=passanger_cnt) |
| 120 | En az yolcu taşıyan 5 hat | toplam · ölçü=passanger_cnt · boyut=line · sırala artan ilk 5 |
| 121 | Aylara göre yolcu sayısının değişimi | toplam · ölçü=passanger_cnt · boyut=transaction_month |

## gorulmemis_ayakkabi.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 122 | Numaralara göre kaç ayakkabı satılmış | toplam · ölçü=Adet · boyut=Ayakkabı Numarası · *belirsiz; seçenekler:* sayim · boyut=Ayakkabı Numarası |
| 123 | 42 numara ayakkabıların ortalama fiyatı | ortalama · ölçü=Fiyat · filtre Ayakkabı Numarası == 42 |
| 124 | Siyah ayakkabıların toplam satış adedi | toplam · ölçü=Adet · filtre Renk == Siyah |
| 125 | Markalara göre ortalama fiyat | ortalama · ölçü=Fiyat · boyut=Marka |
| 126 | Nike'ın aylık toplam satış adedi | toplam · ölçü=Adet · zaman=Satış Tarihi/ay · filtre Marka == Nike |
| 127 | Ayakkabı numarası dağılımı | dagilim · boyut=Ayakkabı Numarası |
| 128 | En çok satılan numara | toplam · ölçü=Adet · boyut=Ayakkabı Numarası · sırala azalan ilk 1 · *belirsiz; seçenekler:* sayim · boyut=Ayakkabı Numarası · sırala azalan ilk 1 |
| 129 | İade edilen ayakkabıların markalara göre sayısı | sayim · boyut=Marka · filtre İade == True |
| 130 | Kadıköy mağazasında 2025'te kaç çift satılmış | toplam · ölçü=Adet · filtre Mağaza == Kadıköy · filtre Satış Tarihi yil== 2025 |
| 131 | Bot modellerinin ortalama fiyatı | ortalama · ölçü=Fiyat · filtre Model Türü == Bot |
| 132 | Mağazalara göre satış adedini sütun grafikte göster | toplam · ölçü=Adet · boyut=Mağaza · grafik=sutun |
| 133 | Fiyatı 3000 TL üstü ayakkabılar | liste · filtre Fiyat > 3000 |
| 134 | En pahalı 5 satış | liste · ölçü=Fiyat · sırala azalan ilk 5 |
| 135 | Renklere göre ortalama ayakkabı numarası | ortalama · ölçü=Ayakkabı Numarası · boyut=Renk |
| 136 | Son 6 ayda markalara göre satış adedi | toplam · ölçü=Adet · boyut=Marka · filtre Satış Tarihi son_n_ay 6 |
| 137 | Fiyat ile ayakkabı numarası arasında ilişki var mı | iliski · ölçü=Ayakkabı Numarası (X=Fiyat) |
| 138 | Spor ayakkabılarda en çok tercih edilen renk | toplam · ölçü=Adet · boyut=Renk · filtre Model Türü == Spor · sırala azalan ilk 1 · *belirsiz; seçenekler:* sayim · boyut=Renk · filtre Model Türü == Spor · sırala azalan ilk 1 |
| 139 | Bu ayakkabılar rahat mı | **anlamamalı** (sistem 'anlayamadım' demeli) |

## gorulmemis_kafe.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 140 | Şubelere göre toplam ciro | toplam · ölçü=tutar (₺) · boyut=şube |
| 141 | En çok satılan 3 ürün | toplam · ölçü=adet · boyut=ürün · sırala azalan ilk 3 · *belirsiz; seçenekler:* toplam · ölçü=tutar (₺) · boyut=ürün · sırala azalan ilk 3 / sayim · boyut=ürün · sırala azalan ilk 3 |
| 142 | Moda şubesinde kategorilere göre satış adedi | toplam · ölçü=adet · boyut=kategori · filtre şube == Moda |
| 143 | Ödeme yöntemlerine göre sipariş sayısı | sayim · boyut=ödeme yöntemi |
| 144 | Ortalama bahşiş ne kadar | ortalama · ölçü=bahşiş |
| 145 | Kartla ödenen siparişlerin toplam tutarı | toplam · ölçü=tutar (₺) · filtre ödeme yöntemi == Kart |
| 146 | Haftalık toplam ciro | toplam · ölçü=tutar (₺) · zaman=sipariş zamanı/hafta |
| 147 | Nisan ayında en çok satan şube | toplam · ölçü=tutar (₺) · boyut=şube · filtre sipariş zamanı ay== 4 · sırala azalan ilk 1 · *belirsiz; seçenekler:* toplam · ölçü=adet · boyut=şube · filtre sipariş zamanı ay== 4 · sırala azalan ilk 1 / sayim · boyut=şube · filtre sipariş zamanı ay== 4 · sırala azalan ilk 1 |
| 148 | Tatlıların ortalama fiyatı | ortalama · ölçü=fiyat (₺) · filtre kategori == tatlı |
| 149 | Sıcak içeceklerin toplam satış adedi | toplam · ölçü=adet · filtre kategori == sıcak içecek |
| 150 | Latte ve Türk kahvesi siparişlerinin toplam tutarı | toplam · ölçü=tutar (₺) · filtre ürün in ['Latte', 'Türk Kahvesi'] |
| 151 | Bahşiş ile sipariş tutarı arasındaki ilişki | iliski · ölçü=tutar (₺) (X=bahşiş) |
| 152 | Ürünlere göre ortalama sipariş adedi | ortalama · ölçü=adet · boyut=ürün |
| 153 | Tutarı 300 TL'den fazla olan siparişleri listele | liste · filtre tutar (₺) > 300 |
| 154 | Günlük sipariş sayısı | sayim · zaman=sipariş zamanı/gun |
| 155 | Cihangir'de mayıs ayında kaç sipariş verilmiş | sayim · filtre şube == Cihangir · filtre sipariş zamanı ay== 5 |
| 156 | Kategorilere göre ciro pasta grafiği | toplam · ölçü=tutar (₺) · boyut=kategori · grafik=pasta |
| 157 | Yemek kartıyla ödenen sipariş sayısı | sayim · filtre ödeme yöntemi == Yemek Kartı |
| 158 | Yarın kaç müşteri gelir | **anlamamalı** (sistem 'anlayamadım' demeli) |

## satis.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 159 | merhaba | **anlamamalı** (sistem 'anlayamadım' demeli) |

## sentetik_hastane.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 160 | bana bir şiir yaz | **anlamamalı** (sistem 'anlayamadım' demeli) |

## sentetik_okul.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 161 | hava nasıl | **anlamamalı** (sistem 'anlayamadım' demeli) |

## ibb_dogalgaz_aylik.xlsx

| # | Komut | Beklenen plan |
|---|---|---|
| 162 | asdfgh | **anlamamalı** (sistem 'anlayamadım' demeli) |

## gorulmemis_kafe.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 163 | teşekkürler | **anlamamalı** (sistem 'anlayamadım' demeli) |
