# Kullanıcının yazdığı komutlar: kontrol tablosu

Her satırda komut ve benim yazdığım beklenen plan var. Yanlış bulduğun satırın numarasını ve doğrusunu
söylemen yeterli. Planlar sistem çalıştırılmadan yazıldı.


## gorulmemis_ayakkabi.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 1 | Bakırköyde bulunan mağazalarda ortalama ayakkabı satışını hesapla. | ortalama · ölçü=Fiyat · filtre Mağaza == Bakırköy · *belirsiz; seçenekler:* ortalama · ölçü=Adet · filtre Mağaza == Bakırköy |
| 2 | Adidas marka ayakkabıların en çok hangi ayakkabı numarasında satılmış. | toplam · ölçü=Adet · boyut=Ayakkabı Numarası · filtre Marka == Adidas · sırala azalan ilk 1 · *belirsiz; seçenekler:* sayim · boyut=Ayakkabı Numarası · filtre Marka == Adidas · sırala azalan ilk 1 |
| 3 | 2025 yılında satılan ayakkabıların ortalama fiyatı nedir | ortalama · ölçü=Fiyat · filtre Satış Tarihi yil== 2025 |
| 4 | 2024 yılının trend renk nedir | toplam · ölçü=Adet · boyut=Renk · filtre Satış Tarihi yil== 2024 · sırala azalan ilk 1 · *belirsiz; seçenekler:* sayim · boyut=Renk · filtre Satış Tarihi yil== 2024 · sırala azalan ilk 1 |
| 5 | 2024 yılında satılan en pahalı ayakkabı fiyatı nedir | maks · ölçü=Fiyat · filtre Satış Tarihi yil== 2024 |

## gorulmemis_kafe.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 6 | en çok bahşiş bırakılan kafe şubesini listele | toplam · ölçü=bahşiş · boyut=şube · sırala azalan ilk 1 |
| 7 | 100 tl altında tatlı bulunmayan kafeleri listele | **anlamamalı** (sistem 'anlayamadım' demeli) |
| 8 | Çay fiyatı en ucuz olan kafeyi listele | ortalama · ölçü=fiyat (₺) · boyut=şube · filtre ürün == Çay · sırala artan ilk 1 |
| 9 | müşteriler hangi ödeme yönteminde dah çok bahşiş bırakma eğilimindedir. | ortalama · ölçü=bahşiş · boyut=ödeme yöntemi · sırala azalan ilk 1 · *belirsiz; seçenekler:* toplam · ölçü=bahşiş · boyut=ödeme yöntemi · sırala azalan ilk 1 |
| 10 | tek seferde maksimum satılan çay sayısı ve hangi şubede satıldığını bul. | liste · ölçü=adet · filtre ürün == Çay · sırala azalan ilk 1 · *belirsiz; seçenekler:* maks · ölçü=adet · boyut=şube · filtre ürün == Çay · sırala azalan ilk 1 |
| 11 | cihangir şubede en çok tercih edilen ürünü görüntüle. | toplam · ölçü=adet · boyut=ürün · filtre şube == Cihangir · sırala azalan ilk 1 · *belirsiz; seçenekler:* sayim · boyut=ürün · filtre şube == Cihangir · sırala azalan ilk 1 |

## gorulmemis_kutuphane.xlsx

| # | Komut | Beklenen plan |
|---|---|---|
| 12 | ortalama en kısa sürede iade edilen kitap türünü bul. | **anlamamalı** (sistem 'anlayamadım' demeli) |
| 13 | en erken sürede teslim edilen kitap hangi şubeden ödünç alındıyı görüntüle | **anlamamalı** (sistem 'anlayamadım' demeli) |
| 14 | Öğrenciler daha çok hangi kitap türüne yönelmektedir. | sayim · boyut=KitapTuru · filtre UyeTipi == Öğrenci · sırala azalan ilk 1 |
| 15 | üye tipine göre en çok geç teslim yapan üye tipini görüntüle. | sayim · boyut=UyeTipi · filtre GecikmeGun > 0 · sırala azalan ilk 1 · *belirsiz; seçenekler:* toplam · ölçü=GecikmeGun · boyut=UyeTipi · sırala azalan ilk 1 |
| 16 | roman türündeki kitapların ortalama sayfa sayısını bul. | ortalama · ölçü=SayfaSayisi · filtre KitapTuru == Roman |
| 17 | tıp fakültesi şubesindeki şiir kitaplarının maksimum sayfa sayısını görüntüle. | maks · ölçü=SayfaSayisi · filtre Sube == Tıp Fakültesi · filtre KitapTuru == Şiir |

## gorulmemis_emlak.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 18 |  en pahalı beş evin ilçe ve ısınma türünü listele. | liste · ölçü=Fiyat (TL) · sırala azalan ilk 5 |
| 19 |  Of da bulunan 2+1 dairelerin ortalama fiyatını bul. | ortalama · ölçü=Fiyat (TL) · filtre İlçe == Of · filtre Oda Sayısı == 2+1 |
| 20 |  her ilçedeki aynı yaştaki 3+1 evlerin kaydını listele. | **anlamamalı** (sistem 'anlayamadım' demeli) |
| 21 |  yaş ortalaması en yüksek beş ilçeyi listele. | ortalama · ölçü=Bina Yaşı · boyut=İlçe · sırala azalan ilk 5 |
| 22 |  ısınma türü doğalgaz olup 25 yaş üzerindeki ev kayıtlarını görüntüle. | liste · filtre Isınma == Doğalgaz (Kombi) · filtre Bina Yaşı > 25 |

## gorulmemis_kargo.csv

| # | Komut | Beklenen plan |
|---|---|---|
| 23 | teslim süresi ortalama olarak en az olan firmayı bul. | ortalama · ölçü=teslim_suresi_saat · boyut=firma · sırala artan ilk 1 |
| 24 | kargosu ulaştırılamamış gönderi kayıtlarını listele. | liste · filtre durum != Teslim Edildi |
| 25 | kayıp kargolar daha çok hangi firmada kaybolmuş bul. | sayim · boyut=firma · filtre durum == Kayıp · sırala azalan ilk 1 |
| 26 | istanbul-trabzon arası en az ücret alan firma bul. | ortalama · ölçü=ucret_tl · boyut=firma · filtre cikis_sehri == İstanbul · filtre varis_sehri == Trabzon · sırala artan ilk 1 · *belirsiz; seçenekler:* min · ölçü=ucret_tl · boyut=firma · filtre cikis_sehri == İstanbul · filtre varis_sehri == Trabzon · sırala artan ilk 1 |
| 27 | teslim süresi belli olmayan kaargo kayıtlarını listele. | **anlamamalı** (sistem 'anlayamadım' demeli) |
