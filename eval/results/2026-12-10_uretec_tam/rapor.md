# Kavram üreteci pilotu: 200 tablo, 3400 örnek (eğitim 3060, doğrulama 340)

## Tür dağılımı
| tür | sayı | % |
|---|---|---|
| grup_ortalama | 245 | 7.2 |
| grup_karsilastir | 224 | 6.6 |
| tek_satir | 221 | 6.5 |
| sayim | 209 | 6.1 |
| ortalama | 180 | 5.3 |
| liste_filtre | 170 | 5.0 |
| toplam | 165 | 4.9 |
| esik_toplu | 156 | 4.6 |
| iliski | 152 | 4.5 |
| ilk_n_grup | 146 | 4.3 |
| ek_olculer | 144 | 4.2 |
| ret_tabloda_yok | 136 | 4.0 |
| pay | 134 | 3.9 |
| zaman_gruplu | 128 | 3.8 |
| dagilim | 120 | 3.5 |
| egilim | 115 | 3.4 |
| min | 111 | 3.3 |
| kat_iliski | 98 | 2.9 |
| maks | 94 | 2.8 |
| ret_veri_degistirme | 90 | 2.6 |
| ret_tahmin | 88 | 2.6 |
| medyan | 85 | 2.5 |
| ret_anlamsiz | 77 | 2.3 |
| std_sapma | 57 | 1.7 |
| ilk_n_satir | 55 | 1.6 |

## Stil dağılımı
| sütun adı stili | sayı | % |
|---|---|---|
| tr | 1360 | 40.0 |
| en | 1020 | 30.0 |
| kisa | 510 | 15.0 |
| ascii | 340 | 10.0 |
| ascii_buyuk | 170 | 5.0 |

| değer dili | sayı | % |
|---|---|---|
| tr | 1734 | 51.0 |
| en | 1666 | 49.0 |

| komut stili | sayı | % |
|---|---|---|
| duz | 2567 | 75.5 |
| bozuk | 833 | 24.5 |

| tablo başına sütun adı stili | sayı | % |
|---|---|---|
| tr | 80 | 40.0 |
| en | 60 | 30.0 |
| kisa | 30 | 15.0 |
| ascii | 20 | 10.0 |
| ascii_buyuk | 10 | 5.0 |

## Ayrık kalıplar (yalnız doğrulama tablolarında)

Görülen kalıp kimliği 204, ayrık 33 (%16.2). Doğrulama örneklerinde ayrık kalıplı: 89/340. Eğitimde: 0.

## Sütun karşılıkları (anlamlandırma, tablo başına)
| durum | sayı | % |
|---|---|---|
| önbellek | 200 | 100.0 |

## Alan dağılımı
| alan | sayı | % |
|---|---|---|
| balikcilik | 255 | 7.5 |
| banka_kredi | 255 | 7.5 |
| tarim | 255 | 7.5 |
| kargo | 255 | 7.5 |
| fabrika | 238 | 7.0 |
| depo_stok | 238 | 7.0 |
| aricilik | 238 | 7.0 |
| emlak | 238 | 7.0 |
| kutuphane | 238 | 7.0 |
| otopark | 238 | 7.0 |
| otel_kat_hizmetleri | 238 | 7.0 |
| restoran | 238 | 7.0 |
| yazilim_gorev | 238 | 7.0 |
| insaat_projesi | 238 | 7.0 |

## Doğrulamada atılan
| tür: neden | sayı | % |
|---|---|---|
| pay: denetim_degistirdi | 2 | 100.0 |

## Sözlük rolü ile sistemin rolü farklı (bilgi)

- egitim2/tam/insaat_projesi_125.csv: prj_cd: kimlik bekleniyordu, olcu

## Rastgele 30 komut

| # | tablo (stil) | tür | komut | hedef |
|---|---|---|---|---|
| 1 | fabrika_116.csv (ascii_buyuk) | sayim | b hattındaki partilerin sayısı acaba | `{"islem": "sayim", "filtreler": [{"sutun": "URETIM_HATTI", "op": "==", "deger": "Hat B"}]}` |
| 2 | emlak_035.csv (en) | min | ısıtma türüne göre en az görüntülenme sayısı | `{"islem": "min", "olcu": "Page Views", "boyut": "Heating Type"}` |
| 3 | otel_kat_hizmetleri_024.csv (ascii) | pay | otellerin oda sayısındaki payı | `{"islem": "sayim", "boyut": "otel", "pay": {"kosul": []}}` |
| 4 | insaat_projesi_069.csv (ascii_buyuk) | iliski | gerçekleşen maliyet ve iş kazası saysıı ilişkili mi | `{"islem": "iliski", "olcu": "IS_KAZASI_SAYISI", "olcu2": "GERCEKLESEN_MALIYET"}` |
| 5 | balikcilik_070.csv (tr) | grup_karsilastir | uzatma ağlı ve trol ağlı seferlerin toplam yakıt tüketimini kıyasla | `{"islem": "toplam", "olcu": "Yakıt (L)", "boyut": "Ağ Tipi", "filtreler": [{"sutun": "Ağ Tipi", "op": "in", "deger": ["Uzatma", "Trol"]}]}` |
| 6 | emlak_175.csv (en) | liste_filtre | oda sayısı en az 5 olan ilanlar | `{"islem": "liste", "filtreler": [{"sutun": "Room Count", "op": ">=", "deger": 5}]}` |
| 7 | yazilim_gorev_096.csv (tr) | pay | ekiplerin toplam yorum sayısı içindeki payı | `{"islem": "toplam", "olcu": "Yorum Sayısı", "boyut": "Ekip", "pay": {"kosul": []}}` |
| 8 | otel_kat_hizmetleri_150.csv (en) | ret_tahmin | gelecek ay memnuniyet puanı ne olur | `{"ret": "tahmin"}` |
| 9 | banka_kredi_099.csv (tr) | std_sapma | vadesinin std sapması | `{"islem": "std_sapma", "olcu": "Vade (Ay)"}` |
| 10 | tarim_030.csv (tr) | kat_iliski | ürün ile toprak kalitesi arasında ilişki var mı | `{"islem": "ortalama", "olcu": "Toprak Kalitesi", "boyut": "Ürün"}` |
| 11 | banka_kredi_197.csv (ascii_buyuk) | tek_satir | en yüksek risk seviyesi hangi başvuruya ait | `{"islem": "liste", "olcu": "RISK_SEVIYESI", "siralama": {"yon": "azalan", "n": 1}, "guven": 1.0}` |
| 12 | balikcilik_154.csv (en) | kat_iliski | av miktarı ağ tipine göre değişiyor mu | `{"islem": "ortalama", "olcu": "Catch (kg)", "boyut": "Fishing Gear"}` |
| 13 | otopark_051.csv (en) | ret_veri_degistirme | ilk 10 giriş kaydını sil | `{"ret": "veri_degistirme"}` |
| 14 | depo_stok_103.csv (kisa) | dagilim | ağırlığının dağılımı | `{"islem": "dagilim", "olcu": "net_kg"}` |
| 15 | depo_stok_145.csv (tr) | grup_ortalama | depolara göre ortalama birim fiyat | `{"islem": "ortalama", "olcu": "Birim Fiyat", "boyut": "Depo"}` |
| 16 | insaat_projesi_195.csv (tr) | pay | yükleniciye göre gecikme payı | `{"islem": "toplam", "olcu": "Gecikme (Gün)", "boyut": "Yüklenici", "guven": 1.0, "pay": {"kosul": []}}` |
| 17 | emlak_049.csv (en) | tek_satir | en az aidat değerine sahip ilan | `{"islem": "liste", "olcu": "Monthly Dues", "siralama": {"yon": "artan", "n": 1}}` |
| 18 | fabrika_116.csv (ascii_buyuk) | std_sapma | lütfen üretim süresniin std sapması | `{"islem": "std_sapma", "olcu": "URETIM_SURESI_DK"}` |
| 19 | otopark_051.csv (en) | iliski | park ücreti ve park katı ilişkili mi | `{"islem": "iliski", "olcu": "Deck", "olcu2": "Fee (TRY)"}` |
| 20 | otopark_177.csv (ascii) | ret_anlamsiz | bugun ne yesem lütfen | `{"ret": "anlamsiz"}` |
| 21 | fabrika_172.csv (ascii_buyuk) | ortalama | kalite puanının ortalaması | `{"islem": "ortalama", "olcu": "KALITE_PUANI"}` |
| 22 | restoran_081.csv (tr) | toplam | şubelere göre toplam hesap tutarı | `{"islem": "toplam", "olcu": "Sipariş Tutarı", "boyut": "Şube"}` |
| 23 | kutuphane_176.csv (en) | maks | her dil için maksimum ödünç alınma sayısı acaba | `{"islem": "maks", "olcu": "Checkouts", "boyut": "Lang"}` |
| 24 | aricilik_034.csv (ascii_buyuk) | tek_satir | en düşük koloni gücü hangi kovana ait | `{"islem": "liste", "olcu": "KOLONI_GUCU", "siralama": {"yon": "artan", "n": 1}}` |
| 25 | emlak_119.csv (tr) | grup_karsilastir | vilal ve rezidans ilanlarının ortalama oda sayısını karşılaştır | `{"islem": "ortalama", "olcu": "Oda Sayısı", "boyut": "Konut Tipi", "filtreler": [{"sutun": "Konut Tipi", "op": "in", "deger": ["Villa", "Residence"]}]}` |
| 26 | banka_kredi_085.csv (en) | iliski | vade ile aylık gelir arasındaki korelasyonu hesapla | `{"islem": "iliski", "olcu": "Net Income", "olcu2": "Term (Months)"}` |
| 27 | aricilik_034.csv (ascii_buyuk) | toplam | toplam bal üretimi ne kadar | `{"islem": "toplam", "olcu": "BAL_URETIMI_KG"}` |
| 28 | kargo_157.csv (tr) | ek_olculer | ortalama teslimat süresi ve mesafe değerleri | `{"islem": "ortalama", "olcu": "Teslim Süresi (Gün)", "ek_olculer": ["Mesafe (km)"]}` |
| 29 | aricilik_160.csv (en) | pay | bölgelerin toplam çerçeve sayısı içindeki payı | `{"islem": "toplam", "olcu": "Frames", "boyut": "Area", "pay": {"kosul": []}}` |
| 30 | insaat_projesi_181.csv (en) | iliski | gerçekleşen maliyet ile bütçe arasındaki ilişki | `{"islem": "iliski", "olcu": "Budget", "olcu2": "Actual Cost (M TRY)", "guven": 1.0}` |
