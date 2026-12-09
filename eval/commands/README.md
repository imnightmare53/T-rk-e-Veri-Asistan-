# Etiketli komut kümesi

Her satır bir JSON nesnesi (JSONL):

| Alan | Açıklama |
|---|---|
| `veri` | `eval/datasets/` altındaki dosya adı |
| `komut` | Türkçe komut, kullanıcının yazacağı gibi |
| `beklenen_plan` | `nlu/schema.py` biçiminde beklenen plan; belirtilmeyen alanlar varsayılandır |
| `belirsiz` | Birden fazla makul yorum varsa `true` (ayrı alt küme olarak raporlanır) |
| `alternatif_planlar` | Yalnızca belirsiz komutlarda: diğer makul yorumların planları (isteğe bağlı) |
| `anlamamali` | Sistemin "anlayamadım" demesi gereken komutlarda `true` (`beklenen_plan` yazılmaz) |
| `olgular` | İsteğe bağlı olgu etiketleri: `cekimli_sutun`, `esanlam`, `deger_filtresi`, `gore_kalibi`... |

Ölçüm: `python -m eval.run_experiments eval/commands/<dosya>.jsonl --hatalar` (ölçütler: `eval/metrics.py`).
`//` ile başlayan satırlar yorumdur.

## Etiketleme kuralları

**Sıralama ve ilk N:** ayrı bir işlem değildir; `siralama` alanıyla yazılır.
- "En çok satış yapılan 5 şehir" → `islem: toplam`, `siralama: {yon: azalan, n: 5}`
- "Ortalaması en yüksek 3 bölge" → `islem: ortalama`, `siralama: {yon: azalan, n: 3}`
- "En pahalı 10 satış" (ham satırlar) → `islem: liste`, `siralama: {yon: azalan, n: 10}`

**Belirsiz ölçü ("satış"):** komutta ipucu yoksa
- varsayılan (`beklenen_plan`): parasal ölçü (ör. Satış Tutarı) toplamı
- `alternatif_planlar`: adet toplamı ve kayıt sayımı
- ipucu varsa belirsiz değildir: "ciro/gelir/tutar/TL" → tutar, "adet/tane/miktar" → adet,
  "kaç satış/işlem sayısı/sipariş sayısı" → sayım

**Göreli tarihler:** "son 3 ay" verideki son tarihe göre hesaplanır (`son_n_ay`), bugüne göre değil.

**İlişki komutları (`islem: "iliski"`, `grafik: "dagilim"`):**
- "A ile B arasındaki ilişki" → `olcu2` = A (X ekseni), `olcu` = B (Y ekseni)
- "B'yi A'ya göre çiz" → "göre" alan sütun X eksenidir: `olcu2` = A, `olcu` = B

**Ek kurallar (geliştirme kümesi, 2026-12-06; sistem çalıştırılmadan önce yazıldı):**
- "satış" (isim) → parasal ölçü; "satılan / satılmış / kaç çift / kaç ayakkabı" (fiil, ürün miktarı) → adet toplamı,
  ikisinde de ipucu yoksa belirsiz
- "satan / satılan" (fiil) her zaman adet, belirsiz değil: "en çok satan şube" → adet toplamı (karar 3b, 2026-12-07)
- "Hangi X en çok / en yüksek …", "en çok … olan X" (tek) → `siralama: {azalan, n: 1}`
- "üzeri / üstü / fazla / geçen" → `>`; "ve üzeri / en az" → `>=`; "altında / küçük / az" → `<`
- "2020'den sonra" (tarih sütunu) → `>= 2021-01-01`
- Sıralamasız listede `olcu` yazılmaz; sıralamalı listede (`en pahalı 5`) sıralama ölçüsü `olcu`dur
- Kategorik sütunun dağılımı ("klinik dağılımı", "numara dağılımı") → `islem: dagilim, boyut: X`;
  sayısal sütunun dağılımı → `islem: dagilim, olcu: X`
- Eğilim ("zaman içinde değişim") tarih sütununda → `islem: egilim`, dönem yazılmamışsa `ay`; sayısal yıl/ay
  sütununda → `islem: toplam, boyut: Yıl` (Karar 4a)
- Sayısal yıl sütununda yıl filtresi `yil==`, aralık `arasi`; sayısal ay sütununda ay filtresi `==`
- İşlem yazılmamış ve doğal yorum ortalama olan ölçüler (maaş, izin günü) → beklenen ortalama, seçenek toplam (belirsiz)
- **Üstünlük soruları (karar 3a, 2026-12-07)**, "X'i en … olan Y", "hangi Y en … X":
  - Y bir grup sütunuysa (şube, firma, ilçe): yoğun ölçüde (fiyat, süre, yaş, puan, saat) `ortalama`,
    sayılabilir ölçüde (adet, tutar, bahşiş) `toplam`; `boyut: Y`, `siralama: {yön, n: 1}` (sayı varsa n)
  - Y satırın kendisiyse (bir ev, bir gönderi; "tek seferde"): `islem: liste`, satırlar sıralanır, ilk 1
  - Y yoksa ve değerin kendisi soruluyorsa ("en yüksek fiyat nedir"): `maks` / `min`
  - İlk 1'de eşitlik varsa sistem eşit olanların hepsini gösterir (etiket değişmez)
- Şemanın ifade edemediği istekler (farklı değer sayısı, iki sütunun oranı, tahmin) ve veride olmayan şeyler
  (saat bilgisi olmayan tarihte saate göre analiz dahil) → `anlamamali`

**Kapsam genişletmesi (karar 2026-12-08, K1-K5; `gelistirme_kapsam.jsonl`):**
- Çoklu ölçü: "ortalama vize ve final notu" → `olcu: vize_notu, ek_olculer: [final_notu]` (anılma sırasıyla);
  "Kadın ve erkek çalışanların ortalama maaşı" değer listesidir (`in`), çoklu ölçü değil
- Döngüsel zaman: "hangi ayda / haftanın günlerine / saatlere göre" → `zaman.periyot` `ay_adi` / `haftanin_gunu` /
  `saat` (yıllar birleşik); "aylara göre" zaman çizelgesi (`ay`) kalır. "hafta sonu" `gun_in [6, 7]`, "hafta içi"
  `gun_in [1..5]`; "18'den sonra" `saat_arasi [18, 23]`, "12'den önce" `saat_arasi [0, 11]`; mevsim `ay_in`
- "medyan / ortanca" → `medyan`; "standart sapma" → `std_sapma`
- Pay: "X'lerin toplam … payı / yüzdesi" → `pay: {kosul: []}` + gruplama; "… olanların oranı" →
  `islem: sayim, pay: {kosul: [koşul]}` (diğer koşullar `filtreler`de: payda). Yalnız sayım ve toplanabilir ölçünün
  toplamı; iki sütunun oranı ("ödevlerin yüzde kaçı") `anlamamali` kalır
- "adında / içinde X geçen", "X içeren / içermeyen" → `icerir` / `icermez`, değer komuttaki yazılışıyla
  (karşılaştırma Türkçe karaktersiz); değerin kısmının dolaylı anılması ("M2 hattı") eskisi gibi `==` / `in`

**Bölümler:** `gelistirme_sablon.jsonl` (`sablon_uret.py`, kolay), `gelistirme_elle.jsonl` (`elle_yazilan.py`,
zor; kontrol tablosu `gelistirme_elle_kontrol.md`), forumdan gelenler (`gelistirme_forum.jsonl`, sonra). Olgu
`gorulmemis`: geliştirme sırasında görülmemiş veri kümeleri (`eval/datasets/uret_yeni.py`); bunlardaki İLK ölçüm
"görülmemiş veri" sonucu olarak kaydedilir.

Hedef: ≥ 8 veri kümesi, ≥ 400 komut. Test veri kümeleri eğitimde kullanılmaz.
