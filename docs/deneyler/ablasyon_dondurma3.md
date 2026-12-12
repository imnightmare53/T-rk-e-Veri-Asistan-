# Ablasyon, L250–Y bağımsızlığı, hız ve maliyet (taze_tur4, dondurma-3)

- **Ölçüm commit'i:** `ce9dc38` (dondurma-3). taze_tur4 bu kodla ölçüldü; betik aynı commit'in çalışma ağacında
  (git worktree) çalıştırıldı.
- **Doğrulama:** tam P5 satırı ölçümdeki sonucu verdi: **69/89** (≤2 soruyla doğru / cevaplanmalı).
- **Modeller yeniden çalıştırılmadı.** Bütün sayılar taze_tur4 ölçümünün kayıtlarından hesaplandı: kayıtlı ham model
  cevapları (L250, Y, sorulduysa T) ve komut süreleri; kural planı aynı kodla yeniden kuruldu.
- **Betik:** `eval/ablasyon.py` (`python -m eval.ablasyon`). Kombinasyonlarda yalnız aday havuzu değişir; seçim
  (P5: parça başına eşit çoğunluk, en çok 2 soru), sonuç kontrolü, sanal kullanıcı ve puanlama (geniş, sonuç
  eşdeğerliği) ölçümdekiyle aynıdır. Tek adaylı havuzda soru çıkmaz. "Yalnız T" satırının paydası T'nin sorulduğu
  komutlardır (T yalnız kural, L250 ve Y anlaşmadığında soruldu).
- Komut: 99 (89 cevaplanmalı, 10 anlamamalı). Tabloda yalnız toplu sayılar vardır; komut metni yoktur.

| bölüm | ölçüt | değer | ayrıntı |
|---|---|---|---|
| ablasyon | yalnız kural | **19/89** (%21,3) | sorusuz doğru 19/89; soru sorulan 0/99; açma isteği 0; uyarısız yanlış 55; anlamamalıda ret 6/10 |
| ablasyon | yalnız L250 | **46/89** (%51,7) | sorusuz doğru 46/89; soru sorulan 0/99; açma isteği 0; uyarısız yanlış 41; anlamamalıda ret 6/10 |
| ablasyon | yalnız Y | **59/89** (%66,3) | sorusuz doğru 59/89; soru sorulan 0/99; açma isteği 0; uyarısız yanlış 26; anlamamalıda ret 9/10 |
| ablasyon | yalnız T (yalnız T'nin sorulduğu komutlar) | **27/73** (%37,0) | sorusuz doğru 27/73; soru sorulan 0/80; açma isteği 0; uyarısız yanlış 36; anlamamalıda ret 0/7 |
| ablasyon | L250 + Y | **65/89** (%73,0) | sorusuz doğru 42/89; soru sorulan 45/99; açma isteği 6; uyarısız yanlış 6; anlamamalıda ret 10/10 |
| ablasyon | kural + L250 | **54/89** (%60,7) | sorusuz doğru 16/89; soru sorulan 74/99; açma isteği 10; uyarısız yanlış 5; anlamamalıda ret 9/10 |
| ablasyon | kural + Y | **64/89** (%71,9) | sorusuz doğru 17/89; soru sorulan 75/99; açma isteği 10; uyarısız yanlış 2; anlamamalıda ret 10/10 |
| ablasyon | kural + L250 + Y (T'siz) | **64/89** (%71,9) | sorusuz doğru 45/89; soru sorulan 32/99; açma isteği 5; uyarısız yanlış 13; anlamamalıda ret 9/10 |
| ablasyon | tam P5 (kural, L250, Y; anlaşmazlıkta T) | **69/89** (%77,5) | sorusuz doğru 41/89; soru sorulan 43/99; açma isteği 4; uyarısız yanlış 8; anlamamalıda ret 8/10 |
| bağımsızlık (L250, Y; cevaplanmalı 89) | bütün plan | ikisi de yanlış **26** | yalnız L250 yanlış 17; yalnız Y yanlış 4; ikisi de doğru 42; bağımsız olsalardı beklenen ikisi de yanlış 14,5 |
| bağımsızlık (L250, Y; cevaplanmalı 89) | parça: işlem | ikisi de yanlış **10** | yalnız L250 yanlış 13; yalnız Y yanlış 3; ikisi de doğru 63; bağımsız olsalardı beklenen ikisi de yanlış 3,4 |
| bağımsızlık (L250, Y; cevaplanmalı 89) | parça: ölçü | ikisi de yanlış **19** | yalnız L250 yanlış 7; yalnız Y yanlış 0; ikisi de doğru 63; bağımsız olsalardı beklenen ikisi de yanlış 5,6 |
| bağımsızlık (L250, Y; cevaplanmalı 89) | parça: grup | ikisi de yanlış **5** | yalnız L250 yanlış 11; yalnız Y yanlış 9; ikisi de doğru 64; bağımsız olsalardı beklenen ikisi de yanlış 2,5 |
| bağımsızlık (L250, Y; cevaplanmalı 89) | parça: filtre | ikisi de yanlış **8** | yalnız L250 yanlış 8; yalnız Y yanlış 3; ikisi de doğru 70; bağımsız olsalardı beklenen ikisi de yanlış 2,0 |
| hız ve maliyet | komut sayısı | 99 | |
| hız ve maliyet | komut başına ortalama süre (kural + modeller) | 11,25 sn | |
| hız ve maliyet | komut başına P95 süre | 17,86 sn | |
| hız ve maliyet | komut başına ortalama model çağrısı (plan; anlamlandırma hariç) | 2,81 | |
| hız ve maliyet | T'nin çağrıldığı komut oranı | 80/99 (%80,8) | |
| hız ve maliyet | geçersiz JSON ya da şemaya aykırı cevap (plan kurulamadı) | 11/278 çağrı (%4,0) | |
| hız ve maliyet | jeton sınırında kesilen cevap | 1/278 çağrı | |
| hız ve maliyet | model başına süre, kural süresi, jeton sayısı | kayıtta yok | |

Bağımsızlık satırlarında okunamayan cevap ve ret o ölçütte yanlış sayılır. Parça doğruluğu katı parça eşitliğidir
(parçanın değeri beklenen planlardan biriyle aynı); bütün plan sonuç eşdeğerliğiyle puanlanır.

## Bulgular

- **Birleşim tek adaydan iyi.** Tam P5 %77,5 (69/89). En iyi tek aday Y %66,3 (59/89). Uyarısız yanlış 26'dan 8'e
  iniyor.
- **Bunun bedeli soru.** Sorusuz doğru Y'de 59/89, P5'te 41/89. P5 komutların %43'ünde (43/99) soru soruyor.
- **Parçaların katkısı.**
  - Yalnız iki model (L250 + Y) %73,0 veriyor; uyarısız yanlış 6. Bu, iki modelli havuzlar içinde ve T'siz üçlüye
    (13) göre düşük. En az uyarısız yanlış kural + Y'de (2) ve kural + L250'de (5); ama bu iki havuz komutların
    %75'inde soru soruyor.
  - Kurallar soru sayısını azaltıyor: soru sorulan komut L250 + Y'de 45, kural + L250 + Y'de 32.
  - T doğruluğu artırıyor: T'siz üçlü %71,9, tam P5 %77,5.
- **L250 ve Y'nin hataları bağımsız değil.** İkisi birlikte yanlış 26 komut; hatalar bağımsız olsaydı beklenen 14,5.
  En büyük ortak hata ölçü parçasında: 19 komut, bağımsızlıkta beklenen 5,6. Oranca filtre parçası da benzer
  güçlü (8; beklenen 2,0). Y'nin ölçü hatalarının hepsinde L250 de yanlış (yalnız Y yanlış 0).
- **Hız ve maliyet.** Komut başına ortalama 11,25 sn, P95 17,86 sn. Ortalama 2,81 model çağrısı. T komutların
  %80,8'inde çağrılıyor. Geçersiz JSON ya da şemaya aykırı cevap çağrıların %4,0'ı.
