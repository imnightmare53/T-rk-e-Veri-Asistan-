## Ölçüm: gelistirme_kullanici.jsonl · 27 komut · bugün=2026-12-06 · tam sistem

```
                        doğru / toplam
işlem                     11 / 22   % 50.0
ölçü                      15 / 22   % 68.2
boyut                     12 / 22   % 54.5
filtreler                 16 / 22   % 72.7
zaman                     21 / 22   % 95.5
sıralama                   9 / 22   % 40.9
TAM PLAN (grafik hariç)    1 / 22   %  4.5   <- ana ölçü
grafik türü               22 / 22   %100.0
ilk 3 seçenekte doğru      1 / 22   %  4.5
yürütme (sonuç aynı)       1 / 22   %  4.5
belirsiz: tam plan         0 / 8    %  0.0
belirsiz: ilk 3            0 / 8    %  0.0
anlamamalı komutlar        0 / 5    %  0.0
yanlışlıkla anlamadı       0
etiket hatası              0   (beklenen plan veride çalışmıyor)
sistem hatası              0   (planlayıcı çöktü)
yanıt süresi            ort. 1.3 ms · en uzun 2.4 ms
```

## Veri kümesine göre doğru

```
gorulmemis_ayakkabi.csv          0 / 5    %  0.0
gorulmemis_emlak.csv             1 / 5    % 20.0
gorulmemis_kafe.csv              0 / 6    %  0.0
gorulmemis_kargo.csv             0 / 5    %  0.0
gorulmemis_kutuphane.xlsx        0 / 6    %  0.0
```
## Olguya göre doğru

```
ayri_ek                          0 / 1    %  0.0
belirsiz                         0 / 8    %  0.0
coklu_filtre                     0 / 2    %  0.0
desteklenmeyen_bos               0 / 1    %  0.0
egilim_tuzagi                    0 / 1    %  0.0
esanlam                          0 / 5    %  0.0
gorulmemis                       1 / 27   %  3.7
grup_sonrasi_filtre              0 / 1    %  0.0
guzergah                         0 / 1    %  0.0
iki_boyut                        0 / 1    %  0.0
kesme_yok                        0 / 1    %  0.0
kismi_deger                      0 / 1    %  0.0
kismi_sutun                      1 / 1    %100.0
kullanici                        1 / 27   %  3.7
liste_siralama                   0 / 2    %  0.0
listele_tuzagi                   0 / 1    %  0.0
maks                             0 / 1    %  0.0
olumsuz                          0 / 1    %  0.0
satilan                          0 / 1    %  0.0
sayi_yaziyla                     1 / 2    % 50.0
sayisi_sutun                     0 / 2    %  0.0
siralama                         0 / 3    %  0.0
soru                             0 / 3    %  0.0
trend_tuzagi                     0 / 1    %  0.0
turetilmis_sutun                 0 / 2    %  0.0
uzeri                            0 / 1    %  0.0
yazim_hatasi                     0 / 1    %  0.0
zaman                            0 / 1    %  0.0
```

## Yanlış komutlar

- **Bakırköyde bulunan mağazalarda ortalama ayakkabı satışını hesapla.** (gorulmemis_ayakkabi.csv, satır 1)
  - işlem: beklenen ortalama · bulunan sayim
  - ölçü: beklenen Fiyat/None · bulunan None/None
  - boyut: beklenen None · bulunan Mağaza
- **Adidas marka ayakkabıların en çok hangi ayakkabı numarasında satılmış.** (gorulmemis_ayakkabi.csv, satır 2)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen Adet/None · bulunan None/None
  - sıralama: beklenen {'yon': 'azalan', 'n': 1} · bulunan {'yon': 'azalan', 'n': None}
- **2025 yılında satılan ayakkabıların ortalama fiyatı nedir** (gorulmemis_ayakkabi.csv, satır 3)
  - boyut: beklenen None · bulunan Ayakkabı Numarası
- **2024 yılının trend renk nedir** (gorulmemis_ayakkabi.csv, satır 4)
  - işlem: beklenen toplam · bulunan egilim
  - ölçü: beklenen Adet/None · bulunan None/None
  - zaman: beklenen None · bulunan {'sutun': 'Satış Tarihi', 'periyot': 'ay'}
  - sıralama: beklenen {'yon': 'azalan', 'n': 1} · bulunan None
- **2024 yılında satılan en pahalı ayakkabı fiyatı nedir** (gorulmemis_ayakkabi.csv, satır 5)
  - işlem: beklenen maks · bulunan toplam
  - boyut: beklenen None · bulunan Ayakkabı Numarası
- **en çok bahşiş bırakılan kafe şubesini listele** (gorulmemis_kafe.csv, satır 6)
  - işlem: beklenen toplam · bulunan liste
  - sıralama: beklenen {'yon': 'azalan', 'n': 1} · bulunan {'yon': 'azalan', 'n': None}
- **100 tl altında tatlı bulunmayan kafeleri listele** (gorulmemis_kafe.csv, satır 7)
  - anlamamalıydı ama plan üretti: {"islem": "liste", "olcu": null, "olcu2": null, "boyut": null, "zaman": null, "filtreler": [{"sutun": "kategori", "op": "==", "deger": "tatlı"}], "siralama": null, "grafik": "tablo", "guven": 0.75, "uyarilar": []}
- **Çay fiyatı en ucuz olan kafeyi listele** (gorulmemis_kafe.csv, satır 8)
  - işlem: beklenen min · bulunan liste
  - boyut: beklenen şube · bulunan None
  - sıralama: beklenen {'yon': 'artan', 'n': 1} · bulunan None
- **müşteriler hangi ödeme yönteminde dah çok bahşiş bırakma eğilimindedir.** (gorulmemis_kafe.csv, satır 9)
  - işlem: beklenen ortalama · bulunan toplam
  - sıralama: beklenen {'yon': 'azalan', 'n': 1} · bulunan None
- **tek seferde maksimum satılan çay sayısı ve hangi şubede satıldığını bul.** (gorulmemis_kafe.csv, satır 10)
  - işlem: beklenen liste · bulunan sayim
  - ölçü: beklenen adet/None · bulunan None/None
  - boyut: beklenen None · bulunan şube
  - sıralama: beklenen {'yon': 'azalan', 'n': 1} · bulunan None
- **cihangir şubede en çok tercih edilen ürünü görüntüle.** (gorulmemis_kafe.csv, satır 11)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen adet/None · bulunan None/None
  - sıralama: beklenen {'yon': 'azalan', 'n': 1} · bulunan {'yon': 'azalan', 'n': None}
- **ortalama en kısa sürede iade edilen kitap türünü bul.** (gorulmemis_kutuphane.xlsx, satır 12)
  - anlamamalıydı ama plan üretti: {"islem": "sayim", "olcu": null, "olcu2": null, "boyut": null, "zaman": {"sutun": "IadeTarihi", "periyot": "ay"}, "filtreler": [], "siralama": null, "grafik": "cizgi", "guven": 0.3, "uyarilar": ["Hangi sayısal sütunun ortalama alınacağı anlaşılamadı; kayıtlar sayıldı."]}
- **en erken sürede teslim edilen kitap hangi şubeden ödünç alındıyı görüntüle** (gorulmemis_kutuphane.xlsx, satır 13)
  - anlamamalıydı ama plan üretti: {"islem": "sayim", "olcu": null, "olcu2": null, "boyut": "KitapTuru", "zaman": null, "filtreler": [], "siralama": null, "grafik": "sutun", "guven": 0.3, "uyarilar": []}
- **Öğrenciler daha çok hangi kitap türüne yönelmektedir.** (gorulmemis_kutuphane.xlsx, satır 14)
  - sıralama: beklenen {'yon': 'azalan', 'n': 1} · bulunan None
- **üye tipine göre en çok geç teslim yapan üye tipini görüntüle.** (gorulmemis_kutuphane.xlsx, satır 15)
  - filtreler: beklenen [{'sutun': 'GecikmeGun', 'op': '>', 'deger': 0}] · bulunan []
  - sıralama: beklenen {'yon': 'azalan', 'n': 1} · bulunan {'yon': 'azalan', 'n': None}
- **roman türündeki kitapların ortalama sayfa sayısını bul.** (gorulmemis_kutuphane.xlsx, satır 16)
  - boyut: beklenen None · bulunan KitapTuru
- **tıp fakültesi şubesindeki şiir kitaplarının maksimum sayfa sayısını görüntüle.** (gorulmemis_kutuphane.xlsx, satır 17)
  - boyut: beklenen None · bulunan UyeTipi
  - filtreler: beklenen [{'sutun': 'Sube', 'op': '==', 'deger': 'Tıp Fakültesi'}, {'sutun': 'KitapTuru', 'op': '==', 'deger': 'Şiir'}] · bulunan [{'sutun': 'KitapTuru', 'op': '==', 'deger': 'Şiir'}]
- ** en pahalı beş evin ilçe ve ısınma türünü listele.** (gorulmemis_emlak.csv, satır 18)
  - ölçü: beklenen Fiyat (TL)/None · bulunan None/None
  - boyut: beklenen None · bulunan İlçe
  - sıralama: beklenen {'yon': 'azalan', 'n': 5} · bulunan None
- ** Of da bulunan 2+1 dairelerin ortalama fiyatını bul.** (gorulmemis_emlak.csv, satır 19)
  - filtreler: beklenen [{'sutun': 'İlçe', 'op': '==', 'deger': 'Of'}, {'sutun': 'Oda Sayısı', 'op': '==', 'deger': '2+1'}] · bulunan [{'sutun': 'İlçe', 'op': '==', 'deger': 'Of'}]
- ** her ilçedeki aynı yaştaki 3+1 evlerin kaydını listele.** (gorulmemis_emlak.csv, satır 20)
  - anlamamalıydı ama plan üretti: {"islem": "liste", "olcu": "Bina Yaşı", "olcu2": null, "boyut": "İlçe", "zaman": null, "filtreler": [], "siralama": null, "grafik": "tablo", "guven": 0.3, "uyarilar": []}
- ** ısınma türü doğalgaz olup 25 yaş üzerindeki ev kayıtlarını görüntüle.** (gorulmemis_emlak.csv, satır 22)
  - işlem: beklenen liste · bulunan toplam
  - ölçü: beklenen None/None · bulunan Bina Yaşı/None
  - boyut: beklenen None · bulunan Isınma
  - filtreler: beklenen [{'sutun': 'Isınma', 'op': '==', 'deger': 'Doğalgaz (Kombi)'}, {'sutun': 'Bina Yaşı', 'op': '>', 'deger': 25}] · bulunan []
- **teslim süresi ortalama olarak en az olan firmayı bul.** (gorulmemis_kargo.csv, satır 23)
  - sıralama: beklenen {'yon': 'artan', 'n': 1} · bulunan {'yon': 'artan', 'n': None}
- **kargosu ulaştırılamamış gönderi kayıtlarını listele.** (gorulmemis_kargo.csv, satır 24)
  - boyut: beklenen None · bulunan gonderi_no
  - filtreler: beklenen [{'sutun': 'durum', 'op': '!=', 'deger': 'Teslim Edildi'}] · bulunan []
- **kayıp kargolar daha çok hangi firmada kaybolmuş bul.** (gorulmemis_kargo.csv, satır 25)
  - sıralama: beklenen {'yon': 'azalan', 'n': 1} · bulunan None
- **istanbul-trabzon arası en az ücret alan firma bul.** (gorulmemis_kargo.csv, satır 26)
  - işlem: beklenen ortalama · bulunan toplam
  - filtreler: beklenen [{'sutun': 'cikis_sehri', 'op': '==', 'deger': 'İstanbul'}, {'sutun': 'varis_sehri', 'op': '==', 'deger': 'Trabzon'}] · bulunan [{'sutun': 'cikis_sehri', 'op': 'in', 'deger': ['İstanbul', 'Trabzon']}]
  - sıralama: beklenen {'yon': 'artan', 'n': 1} · bulunan {'yon': 'artan', 'n': None}
- **teslim süresi belli olmayan kaargo kayıtlarını listele.** (gorulmemis_kargo.csv, satır 27)
  - anlamamalıydı ama plan üretti: {"islem": "liste", "olcu": "teslim_suresi_saat", "olcu2": null, "boyut": null, "zaman": null, "filtreler": [], "siralama": null, "grafik": "tablo", "guven": 0.4, "uyarilar": []}
