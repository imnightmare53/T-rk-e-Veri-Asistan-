# Sütun eşleştirme deneyi: önceden dondurulan kararlar

Bu belge sınama kümesi **açılmadan önce** yazıldı ve commit'lendi. Amaç: sınama sonucunu gördükten sonra
eşik, sistem ya da karar kuralı değiştirilmesin; raporlanan sayılar "hiç görülmemiş veri" sonucu olsun.

## Kümeler

| Küme | Veri setleri | Örnek |
|---|---|---|
| Ayar | satış, hastane, doğalgaz müşteri | 80 |
| Sınama | okul, insan kaynakları, müze, raylı sistem, doğalgaz aylık | 116 |

Ayrım veri setine göredir: sınama kümesindeki kurumların verisi geliştirme sırasında sistemlere hiç
gösterilmedi. Örnekler: kullanıcı 63 (`kaynak: kullanici`), geliştirici 133 (`kaynak: gelistirici`); sonuçlar
iki kaynak için ayrıca da raporlanır.

## Dondurulan yapılandırma

- Benzerlik eşikleri (τ) ayar kümesinde seçildi (doğruluğu en yüksek eşik; eşitlikte yüksek olan):
  K+M 0,55 · K+R 0,65 · K+R küçük 0,65 (diğer ablasyonlar `eval/results/sutun_deneyi_ayar.md`)
- Kural katmanının zayıf sayıldığı sınır: en iyi kural puanı ≤ 0,5
- Anlam kanıtı puanı: 0,7 × benzerlik
- Temel model: `minishlab/potion-multilingual-128M`; sözlük: KeNet (`harici/kenet/kenet.xml`, SHA-256
  `4023b4f8…`); retrofitting: α = 1, 10 yineleme, β = 1 / komşu sayısı
- Kod: bu belgeyi içeren commit'teki `eval/sutun_deneyi.py`, `eval/anlam/`

## Birincil karşılaştırma ve karar kuralı

Adaylar: **K+M** (hazır model, ~506 MB), **K+R** (uyarlanmış + hazır model yedeği, ~612 MB),
**K+R küçük** (yalnız uyarlanmış Türkçe tablo, float16, ~38 MB).

1. Her aday yalnız kurallarla (K) karşılaştırılır: McNemar kesin testi (aynı örneklerde, yalnız birinin
   doğru bildiği örnek sayıları), anlamlılık düzeyi 0,05.
2. Sınama doğruluğu en yüksek aday bulunur. Ondan McNemar testine göre anlamlı biçimde kötü **olmayan**
   adaylar arasından **en küçüğü** seçilir.
3. Seçilen sistem ürüne girer (`nlu/` altına taşınır). Sonuç beklenenden kötü çıksa da olduğu gibi raporlanır.

Diğer sistemler (K+S, M, +değer, yüzey, güvenli, kardeş, belirsizde) ablasyon olarak raporlanır; karara girmez.

## Sınamadan sonra

- Sınama kümesi bir kez çalıştırılır (`python eval/sutun_deneyi.py --sinama`), çıktı
  `eval/results/sutun_deneyi_sinama.md` olarak saklanır.
- Sonradan yapılan iyileştirmeler (ör. deneyde bulunan kural hataları) bu sınama kümesiyle **değil**, Faz 2'nin
  yeni komut kümesiyle ölçülür.

## Bilinen sınırlılıklar (sonuç görülmeden yazıldı)

- Ayar kümesinde İngilizce sütun adı yok; hepsi sınamada (raylı sistem). Küçük modelin İngilizce kelimeleri
  bilmemesi orada görünecek.
- Örnek sayısı küçük (116): birkaç örneklik farklar anlamlı çıkmayabilir.
- Geliştirici örneklerini sistemi bilen kişi yazdı; bu yüzden kullanıcı örnekleri ayrıca raporlanır.
