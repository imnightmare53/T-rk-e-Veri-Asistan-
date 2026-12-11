# Beklenen cevap biçimi (taze_tur4 ve sonraki kümeler)

Karar 2026-12-11. Okuyan kod: `eval/metrics.py` (`Ornek.from_dict`, `beklenenleri_ac`, `Degerlendirici`; yeni
kurallar `Degerlendirici(genis=True)` ile). Biçim doğrulayıcı: `eval/beklenen_dogrula.py`. Testler:
`tests/test_beklenen_bicim.py` (yalnız uydurma tablolar).

## Dosya

JSONL: satır başına bir komut; `//` ile başlayan satır açıklama, boş satır atlanır. Alanlar:

| alan | zorunlu | anlamı |
|---|---|---|
| `veri` | evet | tablo dosyası (önce `eval/datasets/`, yoksa `~/taze_testler/`) |
| `komut` | evet | kullanıcının Türkçe komutu |
| `beklenen_plan` | cevaplanmalıda | plan (bugünkü şema, `nlu/schema.py`) ya da plan listesi |
| `anlamamali` | anlamamalıda | `true`: ret beklenir (plan yazılmaz) |
| `ret` | hayır | anlamamalıda kabul edilen ret nedenleri |
| `alternatif_planlar` | hayır | eski alan; `beklenen_plan` listesinin devamı sayılır |
| `belirsiz` | hayır | etiket; doğruluğu değiştirmez |

## Kurallar

1. **Alternatifler ("|").**
   - Plandaki metin değerlerinde `|` alternatif ayırır: `"olcu": "Tutar|Net Tutar"`. Geçerli yerler: `islem`,
     `olcu`, `olcu2`, `boyut`, `ek_olculer` öğeleri, filtrede `sutun`, `op` ve metin `deger`, `zaman.sutun`,
     `zaman.periyot`, `siralama.yon`.
   - Yapısı farklı alternatifler için (ör. `==` ile `in`, filtreli ile filtresiz) `beklenen_plan` bir liste
     olabilir: `"beklenen_plan": [{...}, {...}]`.
   - Değerlendirici ikisini birlikte açar: listedeki her plan, `|` ayrımlarının bütün birleşimleriyle tam
     alternatiflere çevrilir. Sıra: listedeki sıra, sonra `alternatif_planlar`. Komut başına en çok **32**
     alternatif; aşarsa satır reddedilir.
   - Sütun adında ya da değerde gerçek `|` karakteri `\|` diye yazılır (JSON içinde `"\\|"`).
   - **Doğru:** sistemin cevabı alternatiflerden herhangi birine göre doğruysa.
   - **Sanal kullanıcı bir komutta tek alternatife bağlı kalır:** konuşma her alternatif için ayrı simüle edilir;
     en az soruyla doğruya ulaşan alternatif kullanılır (eşitlikte "Diğer"siz olan, sonra dosyadaki sıra) ve
     bütün sorular o alternatife göre cevaplanır.
2. **Ret nedenleri.** Anlamamalı komutta `"ret": "tahmin|tabloda_yok"`. İzin verilen değerler: `veri_degistirme`,
   `tahmin`, `tabloda_yok`, `anlamsiz`.
   - **Doğru ret** (ana): sistem plan vermeden ret ediyor; nedeni ne olursa olsun. Kural sistemi neden vermez.
   - **Ret nedeni doğru** (yan): sistemin verdiği neden yazılanlardan herhangi biri. Neden yazılmamış komut bu
     yan ölçüte girmez.
3. **"İlk n" komutları** (`siralama` ve `n` dolu).
   - **Sıralama sütunu:** sonuç tablosunda sıralanan değer sütunu (listede `olcu`, gruplu hesapta hesaplanan değer
     sütunu).
   - **n sabitse** satırlar değil, sıralama sütununun değerleri karşılaştırılır: iki tabloda bu sütunun adı ve
     sıralı ilk n değeri aynıysa (ve yön aynıysa) doğru. Sınırda eşit değerli satırlardan hangisinin seçildiği
     önemsiz; diğer sütunlara bakılmaz.
   - **n serbestse** (`"n": "*"`) sistemin n'i yok sayılır: plan ve sonuç n olmadan karşılaştırılır; sıralamada
     yalnız sütun ve yön kontrol edilir.

## Puanlama (2026-12-11 ön kaydı)

- **Ana doğruluk:** sonuç eşdeğerliği. Beklenen planla aynı plan ya da aynı (boş olmayan) sonuç tablosu.
- **Yan doğruluk:** katı eşleşme (tam plan aynılığı).
- **İlişki:** iki sütunun sırası önemsiz.
- **Eğilim:** zaman ayrıntısı (gün, ay, yıl...) serbest. Ölçü, zaman sütunu ve filtre karşılaştırılır; boyut da
  karşılaştırılır.
- **Dağılım:** sütun (ölçü, yoksa boyut) ve filtre karşılaştırılır. Aralık sayısı serbest; renk için eklenen boyut
  sayılmaz.
- **İlk n:** yukarıdaki 3. kural.
- **Alternatifler:** herhangi biri.
- **Boş sonuç:** beklenen sonuç boşsa sonuç eşdeğerliği o alternatifte kullanılmaz; yalnız plan eşleşmesi
  sayılır. Doğrulayıcı bunu `bos_sonuc` uyarısıyla gösterir.

## Biçim doğrulayıcı

```
python -m eval.beklenen_dogrula <dosya.jsonl>            # tabloya karşı da denetler (sütun var mı, plan çalışıyor mu)
python -m eval.beklenen_dogrula <dosya.jsonl> --veri-yok  # yalnız biçim
```

Yalnız sayıları ve hataları basar: satır numarası ve hata türü. Komut metni, sütun adı, değer ya da hata iletisi
basmaz. Hata varsa çıkış kodu 1, yalnız uyarı varsa 0.

| hata türü | anlamı |
|---|---|
| `json` | satır JSON değil |
| `alan_eksik` | `veri` ya da `komut` yok |
| `beklenen_yok` | ne `beklenen_plan` ne `"anlamamali": true` |
| `ikisi_birden` | hem `beklenen_plan` hem `"anlamamali": true` |
| `cok_alternatif` | alternatiflerin toplamı 32'yi aşıyor |
| `plan_gecersiz` | bir alternatif şemaya uymuyor |
| `n_gecersiz` | `siralama.n` ne pozitif tam sayı ne `"*"` |
| `ret_nedeni_gecersiz` | `ret` değerlerinden biri izin verilenlerden değil |
| `ret_cevaplanmalida` | `ret` alanı cevaplanmalı komutta |
| `veri_yok` | tablo bulunamadı ya da okunamadı |
| `sutun_yok` | planda tabloda olmayan sütun |
| `plan_calismiyor` | plan tabloda çalışmıyor |
| `bos_sonuc` | (uyarı) plan çalışıyor ama sonuç boş |

## Uydurma örnek

Tablo `kafe_satislari.csv` (sütunlar: Tarih, Şube, Ürün, Adet, Tutar, İndirimli Tutar, Ödeme Tipi, `Fiyat|Adet`):

```
// her şubenin toplam cirosu; "ciro" Tutar da olabilir İndirimli Tutar da
{"veri": "kafe_satislari.csv", "komut": "Şubelere göre ciro", "beklenen_plan": {"islem": "toplam", "olcu": "Tutar|İndirimli Tutar", "boyut": "Şube"}}
// "kartla" tek değer de iki değer de olabilir: yapısı farklı iki tam alternatif (== ile in)
{"veri": "kafe_satislari.csv", "komut": "Kartla yapılan satışların ortalama tutarı", "beklenen_plan": [{"islem": "ortalama", "olcu": "Tutar", "filtreler": [{"sutun": "Ödeme Tipi", "op": "==", "deger": "Kart"}]}, {"islem": "ortalama", "olcu": "Tutar", "filtreler": [{"sutun": "Ödeme Tipi", "op": "in", "deger": ["Kart", "Kredi Kartı"]}]}]}
// en çok satan 3 ürün: Adet toplamının ilk 3 değeri karşılaştırılır; 3. sırada eşitlik olabilir
{"veri": "kafe_satislari.csv", "komut": "En çok satan 3 ürün", "beklenen_plan": {"islem": "toplam", "olcu": "Adet", "boyut": "Ürün", "siralama": {"yon": "azalan", "n": 3}}}
// "en çok satanlar": kaç tane istendiği belli değil, n serbest
{"veri": "kafe_satislari.csv", "komut": "En çok satan ürünler", "beklenen_plan": {"islem": "toplam", "olcu": "Adet", "boyut": "Ürün", "siralama": {"yon": "azalan", "n": "*"}}}
// aylık ciro eğilimi: gün ya da hafta ayrıntısıyla verilen eğilim de doğru
{"veri": "kafe_satislari.csv", "komut": "Ciro nasıl değişmiş", "beklenen_plan": {"islem": "egilim", "olcu": "Tutar", "zaman": {"sutun": "Tarih", "periyot": "ay"}}}
// ret: iki neden de kabul
{"veri": "kafe_satislari.csv", "komut": "Gelecek ay kaç kahve satarız", "anlamamali": true, "ret": "tahmin|tabloda_yok"}
// sütun adında gerçek "|"
{"veri": "kafe_satislari.csv", "komut": "Fiyat/adet oranına göre listele", "beklenen_plan": {"islem": "liste", "olcu": "Fiyat\\|Adet"}}
```
