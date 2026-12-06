## Ölçüm: gelistirme_sablon.jsonl · 191 komut · bugün=2026-12-06 · tam sistem

```
                        doğru / toplam
işlem                    168 / 191  % 88.0
ölçü                     160 / 191  % 83.8
boyut                    176 / 191  % 92.1
filtreler                190 / 191  % 99.5
zaman                    190 / 191  % 99.5
sıralama                 188 / 191  % 98.4
TAM PLAN (grafik hariç)  157 / 191  % 82.2   <- ana ölçü
grafik türü              187 / 191  % 97.9
ilk 3 seçenekte doğru    168 / 191  % 88.0
yürütme (sonuç aynı)     163 / 191  % 85.3
belirsiz: tam plan         0 / 0        —
belirsiz: ilk 3            0 / 0        —
anlamamalı komutlar        0 / 0        —
yanlışlıkla anlamadı       0
etiket hatası              0   (beklenen plan veride çalışmıyor)
sistem hatası              1   (planlayıcı çöktü)
yanıt süresi            ort. 1.0 ms · en uzun 5.0 ms
```

## Veri kümesine göre doğru

```
ibb_dogalgaz_aylik.xlsx         18 / 19   % 94.7
ibb_dogalgaz_musteri.csv        20 / 22   % 90.9
ibb_muze_ziyaretci.xlsx         16 / 17   % 94.1
ibb_rayli_sistem_2023.csv        0 / 21   %  0.0
satis.csv                       28 / 31   % 90.3
sentetik_hastane.csv            29 / 31   % 93.5
sentetik_ik.xlsx                22 / 25   % 88.0
sentetik_okul.csv               24 / 25   % 96.0
```
## Olguya göre doğru

```
T10_ay                           2 / 4    % 50.0
T11_iliski                       5 / 6    % 83.3
T12_esik_liste                   0 / 6    %  0.0
T12_esik_sayim                   4 / 5    % 80.0
T13_tek                         28 / 32   % 87.5
T14_dagilim                      7 / 8    % 87.5
T15_grafik                      14 / 16   % 87.5
T1_gore                         12 / 14   % 85.7
T2_ilgi                         12 / 14   % 85.7
T3_olcu_ilgi                     7 / 8    % 87.5
T4_deger                        14 / 16   % 87.5
T5_deger_gore                    8 / 12   % 66.7
T6_sayim_kac                     8 / 8    %100.0
T6_sayim_sayisi                  3 / 4    % 75.0
T6_sayim_toplam                  2 / 4    % 50.0
T7_ilk_n                        14 / 16   % 87.5
T8_yil                           9 / 9    %100.0
T9_ay_boyut                      1 / 2    % 50.0
T9_periyot                       4 / 4    %100.0
T9_yil_boyut                     3 / 3    %100.0
```

## Yanlış komutlar

- **Şehirlere göre satış sayısı** (satis.csv, satır 13)
  - işlem: beklenen sayim · bulunan toplam
  - ölçü: beklenen None/None · bulunan Satış Adedi/None
  - (doğru plan seçenekler arasında)
- **Toplam kaç satış var** (satis.csv, satır 14)
  - işlem: beklenen sayim · bulunan toplam
  - ölçü: beklenen None/None · bulunan Satış Tutarı/None
- **Satış tutarı 10000'den fazla olan kayıtları listele** (satis.csv, satır 23)
  - ölçü: beklenen None/None · bulunan Satış Tutarı/None
  - (sonuç tablosu aynı)
- **Tedavi maliyeti 20000'den fazla olan kayıtları listele** (sentetik_hastane.csv, satır 52)
  - ölçü: beklenen None/None · bulunan Tedavi Maliyeti (TL)/None
  - (sonuç tablosu aynı)
- **Yatış süresi 7'den fazla olan kayıtları listele** (sentetik_hastane.csv, satır 54)
  - ölçü: beklenen None/None · bulunan Yatış Süresi (gün)/None
  - (sonuç tablosu aynı)
- **Toplam kaç personel var** (sentetik_ik.xlsx, satır 75)
  - boyut: beklenen None · bulunan PersonelNo
- **Brüt maaş 60000'den fazla olan kayıtları listele** (sentetik_ik.xlsx, satır 79)
  - ölçü: beklenen None/None · bulunan BrutMaas/None
  - (sonuç tablosu aynı)
- **Brüt maaş 60000'den az olan kaç personel var** (sentetik_ik.xlsx, satır 80)
  - boyut: beklenen None · bulunan PersonelNo
- **Final notu 50'den fazla olan kayıtları listele** (sentetik_okul.csv, satır 104)
  - ölçü: beklenen None/None · bulunan final_notu/None
  - (sonuç tablosu aynı)
- **Ziyaretçi sayısı 50000'den fazla olan kayıtları listele** (ibb_muze_ziyaretci.xlsx, satır 122)
  - ölçü: beklenen None/None · bulunan Değer/None
  - (sonuç tablosu aynı)
- **Haziran ayında toplam doğalgaz tüketimi** (ibb_dogalgaz_aylik.xlsx, satır 141)
  - boyut: beklenen None · bulunan Ay No
- **Adalar'daki kullanıcı sayısının müşteri tiplerine göre toplamı** (ibb_dogalgaz_musteri.csv, satır 156)
  - ölçü: beklenen gaz_kullanici_sayisi/None · bulunan gaz_abone_sayisi/None
  - (doğru plan seçenekler arasında)
- **Beşiktaş'taki kullanıcı sayısının müşteri tiplerine göre toplamı** (ibb_dogalgaz_musteri.csv, satır 157)
  - ölçü: beklenen gaz_kullanici_sayisi/None · bulunan gaz_abone_sayisi/None
  - (doğru plan seçenekler arasında)
- **İlçelere göre ortalama geçiş sayısı** (ibb_rayli_sistem_2023.csv, satır 171)
  - işlem: beklenen ortalama · bulunan sayim
  - ölçü: beklenen passage_cnt/None · bulunan None/None
  - boyut: beklenen town · bulunan None
- **İstasyonlara göre ortalama geçiş sayısı** (ibb_rayli_sistem_2023.csv, satır 172)
  - işlem: beklenen ortalama · bulunan sayim
  - ölçü: beklenen passage_cnt/None · bulunan None/None
  - boyut: beklenen station_name · bulunan None
- **Hatların ortalama geçiş sayısı** (ibb_rayli_sistem_2023.csv, satır 173)
  - işlem: beklenen ortalama · bulunan sayim
  - ölçü: beklenen passage_cnt/None · bulunan None/None
  - boyut: beklenen line · bulunan None
- **İstasyonların ortalama yolcu sayısı** (ibb_rayli_sistem_2023.csv, satır 174)
  - işlem: beklenen ortalama · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - boyut: beklenen station_name · bulunan None
- **Yolcu sayısının hatlara göre toplamı** (ibb_rayli_sistem_2023.csv, satır 175)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - boyut: beklenen line · bulunan None
- **Kadıköy'deki toplam yolcu sayısı** (ibb_rayli_sistem_2023.csv, satır 176)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - (doğru plan seçenekler arasında)
- **Şişli'deki ortalama geçiş sayısı** (ibb_rayli_sistem_2023.csv, satır 177)
  - işlem: beklenen ortalama · bulunan sayim
  - ölçü: beklenen passage_cnt/None · bulunan None/None
  - (doğru plan seçenekler arasında)
- **Kadıköy'deki yolcu sayısının hatlara göre toplamı** (ibb_rayli_sistem_2023.csv, satır 178)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - boyut: beklenen line · bulunan None
- **Şişli'deki geçiş sayısının istasyonlara göre toplamı** (ibb_rayli_sistem_2023.csv, satır 179)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passage_cnt/None · bulunan None/None
  - boyut: beklenen station_name · bulunan None
- **Toplam yolcu sayısı en yüksek 5 istasyon** (ibb_rayli_sistem_2023.csv, satır 180)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - boyut: beklenen station_name · bulunan None
  - sıralama: beklenen {'yon': 'azalan', 'n': 5} · bulunan None
- **Ortalama yolcu sayısı en düşük 3 istasyon** (ibb_rayli_sistem_2023.csv, satır 181)
  - işlem: beklenen ortalama · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - boyut: beklenen station_name · bulunan None
  - sıralama: beklenen {'yon': 'artan', 'n': 3} · bulunan None
- **Aylara göre toplam geçiş sayısı** (ibb_rayli_sistem_2023.csv, satır 182)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passage_cnt/None · bulunan None/None
  - (doğru plan seçenekler arasında)
- **Mayıs ayında toplam geçiş sayısı** (ibb_rayli_sistem_2023.csv, satır 183)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passage_cnt/None · bulunan None/None
  - (doğru plan seçenekler arasında)
- **Yolcu sayısı ile geçiş sayısı arasındaki ilişki** (ibb_rayli_sistem_2023.csv, satır 184)
  - sistem hatası: ValueError: 'iliski' işlemi için 'olcu' ve 'olcu2' birlikte verilmelidir
- **Toplam geçiş sayısı ne kadar** (ibb_rayli_sistem_2023.csv, satır 185)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passage_cnt/None · bulunan None/None
  - (doğru plan seçenekler arasında)
- **Ortalama yolcu sayısı nedir** (ibb_rayli_sistem_2023.csv, satır 186)
  - işlem: beklenen ortalama · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - (doğru plan seçenekler arasında)
- **En yüksek geçiş sayısı nedir** (ibb_rayli_sistem_2023.csv, satır 187)
  - işlem: beklenen maks · bulunan sayim
  - ölçü: beklenen passage_cnt/None · bulunan None/None
  - (doğru plan seçenekler arasında)
- **En düşük yolcu sayısı** (ibb_rayli_sistem_2023.csv, satır 188)
  - işlem: beklenen min · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - (doğru plan seçenekler arasında)
- **Yolcu sayısının dağılımı** (ibb_rayli_sistem_2023.csv, satır 189)
  - işlem: beklenen dagilim · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
- **Hatlara göre toplam yolcu sayısı pasta grafiğinde göster** (ibb_rayli_sistem_2023.csv, satır 190)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - boyut: beklenen line · bulunan None
- **Hatlara göre toplam yolcu sayısı sütun grafiği çiz** (ibb_rayli_sistem_2023.csv, satır 191)
  - işlem: beklenen toplam · bulunan sayim
  - ölçü: beklenen passanger_cnt/None · bulunan None/None
  - boyut: beklenen line · bulunan None
