# Embedding deneyi: önceden yazılan kararlar

Bu belge hiçbir embedding modeli çalıştırılmadan ve hiçbir sonuç görülmeden **önce** yazıldı ve commit'lendi.
Soru: sütun eşleştirmede kuralların zayıf kaldığı yerde hangi anlam modeli kullanılmalı?
Önceki deney (eval/SUTUN_DENEYI_KARARLAR.md) "K+R küçük"ü seçti; bu deney ona iki cümle düzeyi embedding
modelini ekler. Bilge doğrudan seçilmez; ölçülür.

## Satırlar

| Satır | Anlam modeli | Disk |
|---|---|---|
| K | yok (yalnız kurallar) | – |
| K+R küçük | KeNet ile uyarlanmış Türkçe kelime vektörleri (bugünkü ürün) | 38 MB |
| K+BGE-m3 | `BAAI/bge-m3`, yoğun (dense) vektör, MIT lisansı | ~2170 MB |
| K+Bilge | Bilge-embedding-1B (`BILGEM-AI/Bilge-embedding-1B`, 1,27 milyar parametre), bilge-community-1.0 lisansı | ~2420 MB |

Model katmana aynı yoldan girer: kurallar zayıfsa (en iyi kural puanı ≤ 0,5) ifade ile her sütun adının
benzerliği hesaplanır; benzerlik ≥ τ ise anlam kanıtı = 0,7 × benzerlik. Kodun geri kalanı değişmez.

## Kümeler

- **Ayar:** 80 örnek (satış, hastane, doğalgaz müşteri). Bütün seçimler burada yapılır.
- **Sınama:** 116 örnek (okul, insan kaynakları, müze, raylı sistem, doğalgaz aylık).
  **Not: bu küme 5 Aralık 2026'da önceki deneyde bir kez ölçüldü.** Eşikler orada da yalnız ayar kümesinde
  seçilmişti, ama sonuçlar görüldü; artık "hiç görülmemiş veri" değildir. Bu yüzden buradaki seçim
  **geçicidir**; kesin hüküm taze_tur5 ablasyonunda verilir.

## Birincil ölçüt

**Sınama kümesinde ilk-1 doğruluk:** ilk aday beklenen sütunlardan biri mi (beklenen boşsa: hiçbir sütun
önerilmemesi doğrudur). Önceki deneyle aynı ölçüttür; karar kuralı da buna göre işler.

İkincil (karara girmez): MRR, yanlış alarm oranı, tür kırılımları, kullanıcı/geliştirici kırılımı.
İlk-2 ve uçtan uca (komutun tamamı) bu deneyde ölçülmez; uçtan uca etki taze_tur5'te ölçülür.

## Ayar kümesinde seçilenler

Her model için yalnız ayar kümesinde, birlikte:

- τ: 0,20 – 0,80, 0,05 adım.
- Giriş biçimi: ifadenin kökleri ("ürün cins") ya da yüzey biçimi ("ürün cinsi"). Cümle modelleri
  yüzey biçimle eğitildiği için bu seçim açık bırakıldı.

Seçim: doğruluğu en yüksek (τ, biçim); eşitlikte yüksek τ, sonra kök (bugünkü sistem). Sütun tarafı
herkes için aynıdır: `sutun_temsili` (Türkçeleştirilmiş sütun adı).

## Model ayarları (sabit, ayarlanmaz)

- Bilge: model kartındaki `sts` istemi iki tarafa da ("Yönerge: Anlamsal olarak benzer metni getirin\nSorgu: "),
  bfloat16, ortalama havuzlama + L2 normalleştirme (modelin kendi yapılandırması).
- BGE-m3: istem yok, yalnız yoğun vektör (sentence-transformers yapılandırması: CLS + L2), float32.
- Vektörler bir kez hesaplanıp önbelleğe yazılır; puanlama önbellekten yapılır.
- Sürümler: BGE-m3 commit `5617a9f61b028005a4858fdac845db406aefb181`; Bilge arşivi sha256 sonuç dosyasına
  yazılır; torch 2.11.0+cu128, transformers 5.27.0, sentence-transformers sürümü sonuç dosyasına yazılır.

## Mantık kontrolü (ölçümden önce)

Bilge'nin özel kodu transformers 4.57.1 için yazıldı, burada 5.27.0 kullanılıyor. Ölçümden önce:

1. `sim("ürün cinsi", "ürün kategorisi") > sim("ürün cinsi", "bölge")` (sts istemiyle).
2. Model kartındaki örnek yeniden üretilir: "Yarınki toplantı iptal edildi." ile
   "Yarın planlanan görüşme yapılmayacak." 0,8548; "Borsa endeksi yüzde iki yükseldi." ile 0,2082.
   Fark her biri için ≤ 0,02 olmalı.

Biri tutmazsa ölçüm yapılmaz; transformers 4.57.1 ile ayrı ortamda yeniden denenir. O da tutmazsa Bilge
satırı "çalıştırılamadı" diye raporlanır ve seçilemez. Aynı kontrol (1) BGE-m3 için de yapılır.

## Gecikme

Ölçülenler: model yükleme süresi; bir tablonun sütun adlarının kodlanması (tablo yüklenince bir kez);
**tek ifadenin kodlanması** (ayar kümesinin ifadeleri, tek tek, ortanca ve 90. yüzdelik; ilk 5 ısınma sayılmaz).

Koşullar: (a) GPU, Gemma kapalı; (b) CPU, Gemma kapalı; (c) CPU, Gemma sunucusu açık (gerçek kullanım).

## Karar kuralı

Adaylar: K+R küçük, K+BGE-m3, K+Bilge. Önce iki kapı:

1. **Lisans:** ürün içinde kullanıma izin vermeyen model seçilemez. BGE-m3: MIT, izinli. Bilge: arşivde lisans
   dosyası yok; lisans Hugging Face deposundan indirildi (bilge-community-1.0, sürüm 1.0, 10 Aralık 2026,
   sha256 `0911928b…2531`). Madde 6 kullanım ve dağıtıma izin verir; Madde 2 "Built with Bilge" /
   "Bilge ile geliştirilmiştir" atfını ve https://bilge.gov.tr/license bağlantısını şart koşar. İzinli.
2. **Gecikme:** koşul (c)'de tek ifadenin ortanca süresi > 300 ms olan model seçilemez.

Kapıyı geçenler arasında önceki deneyin kuralı: sınama doğruluğu en yüksek aday bulunur; ondan McNemar kesin
testine göre (α = 0,05) anlamlı biçimde kötü **olmayan** adaylar arasından diskte **en küçüğü** seçilir.
Her aday ayrıca K ile karşılaştırılır ve raporlanır.

Bu kuralın bilinen sonucu: 116 örnekle anlamlı fark zor çıkar; büyük model birkaç örnek önde bitse de küçük
model seçilebilir. Sonuç beklenenden farklı çıksa da olduğu gibi raporlanır.

## Ölçümden sonra eklendi (13 Aralık 2026)

Bu bölüm sınama sonuçları görüldükten **sonra** yazıldı; yukarıdaki kararları değiştirmez, belgede açık
kalan bir ayrıntıyı ve sonradan yapılan kontrolleri kayda geçirir.

- **Gecikme kapısında veri türü.** Belge, Bilge'nin vektörlerinin bfloat16 ile hesaplanacağını yazıyordu;
  gecikme kapısında hangi veri türünün kullanılacağını yazmıyordu. Kod (ölçümden önce yazıldı, commit
  `1307c42`) her model için ölçülen veri türleri arasında **en hızlısını** kullanır. Bilge CPU'da (Gemma
  açık) bfloat16 ile 995 ms (kapıdan kalır), float32 ile 244 ms (geçer). Yani Bilge kapıyı float32 ile
  geçti; doğruluğu ise GPU'da bfloat16 vektörlerle ölçüldü.
- **float32 kontrolü.** Bilge CPU float32 ile de mantık kontrolünden geçti (kart örneği 0,8556 ve 0,2099).
  Sınamada CPU float32 vektörleriyle (τ ve biçim ayarda bfloat16 ile seçilenler) ilk tahminlerin 115/116'sı
  bfloat16 ile aynı; farklı olan tek örnek "koordinat" (bfloat16 longitude, float32 latitude). Bu
  karşılaştırma hiçbir seçime girmez.
- **Kapı hatası.** İlk sınama çalıştırması (kod `1307c42`) gecikme kapısında model adlarını eşleyemedi,
  BGE-m3 ve Bilge'yi "ölçülmedi" sayıp eledi ve K+R küçük'ü seçti. Hata `641dd10`'da düzeltildi; doğruluk
  sayıları değişmedi.

## taze_tur5 embedding ablasyonu (13 Aralık 2026; taze_tur5 açılmadan ve ölçülmeden ÖNCE)

Yukarıdaki seçim geçicidir; kesin hüküm burada verilir. taze_tur5'in tabloları ve komutları bu yazı
yazılırken henüz hazırlanmadı; hiçbiri görülmedi.

**Satırlar** (sistemin geri kalanı dondurma-5'te ne ise ikisinde de aynıdır: kurallar, dil modelleri, seçim
politikası, sunucu ayarları):

| Satır | Sütun eşleştiricide anlam modeli |
|---|---|
| K | yok |
| K+Bilge | Bilge-embedding-1B; τ = 0,75, kök biçim, `sts` istemi (bu deneyde ayarda seçilenler, değişmez); CPU, float32 |

Bilge ölçümde CPU'da float32 ile çalışır (gecikme kapısını geçtiği ayar; Gemma ekran kartında). Sütun
vektörleri tablo yüklenince bir kez hesaplanır.

**Ölçütler** (cevaplanmalı ve anlamamalı ayrı sayılarla; taze_tur4'ün puanlamasıyla, `Degerlendirici(genis=True)`):

1. **Uçtan uca doğruluk (birincil):** en fazla 2 soruyla doğru (cevaplanmalı komutlar; taze turların ana
   başarı ölçütü). Aynı tabloda sorusuz doğru ve ≤1 soruyla doğru.
2. **T'nin çağrılma oranı:** T'nin (temel model, uzun istem) sorulduğu komut / bütün komutlar. Kural, L250
   ve Y her parçada anlaşınca T sorulmaz; anlam katmanı kuralların cevabını değiştirdiği için bu oranı
   değiştirebilir.
3. **Komut başına süre:** ortalama ve ortanca, saniye; kural + anlam modeli + dil modelleri toplamı (istekler
   sıralı). Bilge'nin yüklenme süresi ve tablo başına sütun kodlama süresi komut süresine katılmaz, ayrıca
   raporlanır.
4. Yan ölçütler (taze_tur4'teki gibi): uyarısız yanlış, soru oranı, ortalama soru sayısı, anlamamalıda doğru
   ret.

**Karşılaştırma:** iki satır aynı komutlarda, komut komut eşlenir. Birincil ölçütte McNemar kesin testi
(α = 0,05); yalnız birinin doğru bildiği komut sayıları ve %95 Wilson aralıkları verilir. Her satır bir kez
ölçülür.

**Karar kuralı:** DONDURMA.md, "Dondurma-5 ön kaydı: anlam modeli" (2026-12-13, taze_tur5 açılmadan önce).
Ana sistem K; K+Bilge üç şart birlikte sağlanırsa ürüne girer, sağlanmazsa "ölçüldü, alınmadı".

## Bilge: ad, marka ve atıf (13 Aralık 2026)

**Model adı ve boyutu.** Raporlarda NOTICE'taki ad kullanılır: **Bilge-embedding-1B**. Parametre sayısı ağırlık
dosyasının başlığından sayıldı: **1.268.058.112** (1,27 milyar; 146 tensör, hepsi bfloat16; sözcük gömme
tablosu 144.000 × 2048, çıkış katmanıyla paylaşımlı). Dosya boyutu (2.536.132.168 bayt) bununla tutarlı.
Model kartındaki "1.3B" bu sayının yuvarlanmışıdır.

**Lisans dosyaları:** `licenses/bilge/` (LICENSE ve NOTICE, SHA-256 değerleri oradaki README'de).

**Ad kullanımı kısıtları** (LICENSE, Part I):

- **Madde 1, adlandırma:** "Tübitak Bilge" adı, "Tübitak Bilge-" ön eki ve resmî sürüm adlandırması ("-Base",
  "-Instruct", "-Chat", "-Coder", "-VL", "-Embedding" gibi ekler dahil) lisans verene ayrılmıştır. Modelden
  türetilen bir model dağıtılırsa adı kendi adımızla başlamalı; "Tübitak Bilge" ancak ikinci sırada geçebilir ve
  ad resmî bir Bilge sürümü sanılacak biçimde kurulamaz. Bu projede model değiştirilmez ve dağıtılmaz; yalnız
  kullanılır.
- **Madde 3, onay ima etmeme:** Yalnız modelin kaynağını doğru belirten kullanım serbesttir. TÜBİTAK ya da TÜBİTAK
  BİLGEM'in projeyi onayladığı, desteklediği, sınadığı, sertifikalandırdığı ya da proje ile ortak olduğu ima
  edilemez. Raporda, sunumda ve posterde "Bilge ile geliştirilmiştir" dışında bir ilişki ifadesi kullanılmaz.
- **Madde 4, marka:** "Tübitak Bilge" TÜBİTAK BİLGEM'in markasıdır. Lisans, Madde 1–2'deki zorunlu atıf ve
  kaynağı belirten kullanım dışında marka kullanma hakkı vermez. Logo kullanılmaz.

**TRADEMARK.md** ("Tübitak Bilge Trademark and Naming Policy", sürüm 1.0, yürürlük ve son değişiklik 1 Aralık 2026;
kullanıcı Hugging Face'ten indirdi, 13 Aralık'ta okundu; `licenses/bilge/TRADEMARK.md`). Lisansın parçasıdır;
çelişkide lisans metni geçerlidir. LICENSE'tan daha geniş olan kısıtlar:

- **Ayrılmış adlar (Madde 1):** yalnız "Tübitak Bilge" değil, tek başına **"Bilge"** adı, model adının başındaki
  **"Bilge-"** ön eki ve resmî sürüm adlandırması (-Base, -Instruct, -Chat, -Coder, -VL, -Embedding ekleri ve
  -1B, -9B, -27B gibi boyut ekleri) TÜBİTAK BİLGEM'e ayrılmıştır; bir modeli resmî Bilge sürümü ya da TÜBİTAK
  BİLGEM onaylı gibi gösterecek biçimde kullanılamaz.
- **Türetilmiş model adı (Madde 2):** ad kendi adımızla başlar, "Bilge" yalnız ikinci sırada ve kaynağı belirtmek
  için geçer ("XYZ-Bilge-9B-Vision" olur; "Bilge-Vision", "Bilge-2" olmaz). Bu projede model türetilmez ve
  dağıtılmaz; madde uygulanmaz, ileride ince ayar yapılırsa uygulanır.
- **Atıf (Madde 3):** "Built with Bilge" ya da "Bilge ile geliştirilmiştir", https://bilge.gov.tr/license
  bağlantısıyla, **ortalama bir kullanıcının makul biçimde göreceği** şekilde öne çıkarılarak model kartında,
  belgelerde ya da ürünün "hakkında" sayfasında verilir. Uygulamada "hakkında" bölümü kullanıcının kolayca
  bulacağı yerde olmalıdır (gizli bir alt menü yetmez).
- **Yalnız kaynağı belirten kullanım (Madde 4):** onay, destek, sertifika, ortaklık ima edilemez. **"Bilge" adı ya
  da Bilge logosu kendi ürünümüzün, hizmetimizin ya da kurumumuzun birincil ya da ikincil markası olarak
  kullanılamaz.** Uygulamanın adı Türkçe Veri Asistanı kalır; arayüzde, posterde ve sunumda Bilge yalnız atıf
  metninde ve modeli tanıtan cümlelerde geçer, logo kullanılmaz.
- **Güncelleme:** TÜBİTAK politikayı https://bilge.gov.tr/license adresinde güncelleyebilir; güncelleme geriye
  işlemez ama sonraki her dağıtım (ör. teslim, poster) güncel politikaya uymalıdır. Teslimden ve posterden önce
  sayfa yeniden kontrol edilir.
- **İzin:** politikanın kapsamadığı bir kullanım için TÜBİTAK BİLGEM'den yazılı izin gerekir.

Rapordaki "K+Bilge" gibi satır adları modeli doğru biçimde tanıtan kullanımdır (Madde 4), ürün adı değildir.

**Atıf metni (kullanıcı kararı 2026-12-13):** **"Bilge ile geliştirilmiştir (Built with Bilge – bilge.gov.tr/license)"**.
Bilge ürüne girerse (DONDURMA.md, dondurma-5 ön kaydındaki üç şart) uygulamanın "hakkında" bölümüne ve postere
eklenir. Lisans Madde 2 bağlantıyı şart koşar: uygulamada metin https://bilge.gov.tr/license adresine bağlantı
olur. Bilge ürüne girmezse atıf gerekmez; raporda model kaynağıyla birlikte anılır.

## Kod

`eval/embedding_deneyi.py` (puanlama, `eval/sutun_deneyi.py` işlevlerini kullanır) ve
`eval/embedding_kodla.py` (vektörler ve gecikme; torch'lu ortamda çalışır). Sonuçlar:
`eval/results/embedding_deneyi_{ayar,sinama}.md`, `eval/results/embedding_gecikme.md`.
