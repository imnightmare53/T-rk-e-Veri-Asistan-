# taze_tur5 bileşen ablasyonu (K satırı, kayıtlı cevaplardan)

**Ölçümden sonra kayıttan hesaplandı (2026-12-14); ön kayıtta yoktu.** Yeni model çalıştırılmadı. Betik: `ablasyon_taze5.py` (bu klasör); kombinasyonlar ve puanlama `eval/ablasyon.py` ile aynı. Kâhin kullanıcı (üst sınır). 53 komutta satırlar arası 1–2 komutluk farklar gürültü içindedir.

komut 60; cevaplanmalı 53; T sorulan 38; (b) aday kurulumu uyumsuz 0

| kombinasyon | (a) kayıt: ≤2 soruyla doğru | (b) yeniden kurulum | sorusuz doğru | soru sorulan | açma isteği | uyarısız yanlış | anlamamalıda ret |
|---|---|---|---|---|---|---|---|
| yalnız kural | **28/53** (%52,8) | 28/53 | 28/53 | 0/60 | 0 | 26 | 2/7 |
| yalnız L250 | **34/53** (%64,2) | 34/53 | 34/53 | 0/60 | 0 | 20 | 3/7 |
| yalnız Y | **38/53** (%71,7) | 38/53 | 38/53 | 0/60 | 0 | 14 | 6/7 |
| yalnız T (yalnız T'nin sorulduğu komutlar) | **9/32** (%28,1) | 9/32 | 9/32 | 0/38 | 0 | 11 | 0/6 |
| L250 + Y | **42/53** (%79,2) | 42/53 | 31/53 | 21/60 | 4 | 5 | 6/7 |
| kural + L250 | **37/53** (%69,8) | 37/53 | 24/53 | 31/60 | 7 | 4 | 5/7 |
| kural + Y | **41/53** (%77,4) | 41/53 | 26/53 | 30/60 | 9 | 2 | 7/7 |
| kural + L250 + Y (T'siz) | **40/53** (%75,5) | 40/53 | 34/53 | 13/60 | 2 | 9 | 4/7 |
| tam P5 (kural, L250, Y; anlaşmazlıkta T) | **42/53** (%79,2) | 42/53 | 33/53 | 18/60 | 5 | 6 | 4/7 |

Denetim: tam P5 42/53 (ölçümle aynı); (a) ile (b) her satırda aynı (FARKLI işareti yok).

Bağımsızlık (L250, Y; cevaplanmalı komutlar):

- bütün plan: ikisi de yanlış 12, yalnız L250 yanlış 7, yalnız Y yanlış 3, ikisi de doğru 31, bağımsız olsalardı beklenen ikisi de yanlış 5,4 (n 53)
- parça: işlem: ikisi de yanlış 6, yalnız L250 yanlış 5, yalnız Y yanlış 1, ikisi de doğru 41, bağımsız olsalardı beklenen ikisi de yanlış 1,5 (n 53)
- parça: ölçü: ikisi de yanlış 2, yalnız L250 yanlış 4, yalnız Y yanlış 1, ikisi de doğru 46, bağımsız olsalardı beklenen ikisi de yanlış 0,3 (n 53)
- parça: grup: ikisi de yanlış 5, yalnız L250 yanlış 12, yalnız Y yanlış 2, ikisi de doğru 34, bağımsız olsalardı beklenen ikisi de yanlış 2,2 (n 53)
- parça: filtre: ikisi de yanlış 7, yalnız L250 yanlış 3, yalnız Y yanlış 3, ikisi de doğru 40, bağımsız olsalardı beklenen ikisi de yanlış 1,9 (n 53)
