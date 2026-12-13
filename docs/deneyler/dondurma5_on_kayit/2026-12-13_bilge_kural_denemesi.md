# Bilge kural denemesi (K2; 2026-12-13 22:45)

Kod: commit `d80830708ecd565494236d6a66927dad4fcd51e4`.

## 1. K (model yok) değişmedi mi
- kural sonuçları referansla (kod 9d2dc892b582) 116/116 aynı, 0 farklı

Güç: şarja takılı (pil %90); güç planı Dengeli (381b4222-f694-41f0-9685-ff5bb260df2e); güç modu Dengeli (00000000-0000-0000-0000-000000000000)
UYARI (kapı değil): prosedür "şarja takılı, En iyi performans" ister: güç modu En iyi performans değil
Bilge sunucusu 120.6 sn'de hazır (yükleme 117.2 sn); kimlik ön kayıtla aynı
E4 (ilk komuttan önce): Bilge çalışma kümesi 5664 MB >= 5500 MB: GEÇTİ

## 2. K+Bilge (yalnız kural planları)
- tur1: 47 komut; kural planı K'ninkinden farklı 12, yalnız ikinci seçenek/soru/uyarı farklı 1; anlam kanıtı kullanılan 19; Bilge'ye istek giden 37
- taze_tur3: 69 komut; kural planı K'ninkinden farklı 12, yalnız ikinci seçenek/soru/uyarı farklı 0; anlam kanıtı kullanılan 20; Bilge'ye istek giden 45
- **toplam**: 116 komut; plan farklı 24, yalnız diğerleri farklı 1; anlam kanıtı 39; istek giden 82
- ifade istekleri: toplam 188, komut başına ortalama 1.62, en çok 19 (aynı ifade ikinci kez sorulmaz)
- sütun kodlama: 6 tablo, toplam 25.96 sn, en uzun 6.16 sn

## 3. Son kontroller ve kayıtlar (bilgi)
bitiş denetimi: istek 194, hata 0, gönderilemeyen 0
E4-boyunca (deneme boyunca): en düşük Bilge çalışma kümesi 5588 MB (2026-12-13T22:50:56; pencere 1, 2026-12-13T22:48:05'dan beri 590 örnek, okunamayan 0, en uzun aralık 1.17 sn) >= 5500 MB: GEÇTİ
/kodla gecikmeleri:
- tek ifade: 188 istek, 188 metin; istemci (HTTP dahil) ortanca 580.1 ms, p90 637.1, en çok 833.3; sunucu ortanca 577.9 ms
- çok metinli: 6 istek, 64 metin; istemci (HTTP dahil) ortanca 3882.7 ms, p90 6160.1, en çok 6160.1; sunucu ortanca 3879.5 ms
Isı/işlemci kaydı (5 sn'de bir; bilgi, kapı değil; ısıl bölge ACPI bölgesi):
- başlangıç: 24 örnek; işlemci performansı ortanca %125 (en düşük %76); frekans ortanca 1911 MHz; sıcaklık ortanca 72.9 °C, en çok 80.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0
- K+Bilge kural planları: 40 örnek; işlemci performansı ortanca %129 (en düşük %93); frekans ortanca 2000 MHz; sıcaklık ortanca 71.9 °C, en çok 83.9 °C; pasif sınır en düşük %100; kısma nedeni olan örnek 0

Bilge sunucusu günlüğü: 2026-12-13_bilge_kural_denemesi.bilge_sunucu.log
