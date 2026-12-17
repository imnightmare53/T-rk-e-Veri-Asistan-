# Türkçe Veri Asistanı

Türkçe doğal dil komutlarıyla veri analizi ve görselleştirme platformu.
KTÜ Bilgisayar Mühendisliği · Mühendislik Tasarımı · 2026-2027 Güz

**Sorun.** Tablo verisiyle çalışan birçok kişi analiz için kod yazamıyor; bulut yapay zekâ araçları ise veriyi
bilgisayarın dışına gönderiyor.

**Ana katkı.** Türkçe komutu, iki yerel LoRA modelinin ve kuralların plan parçaları üzerinde oylanmasıyla
denetlenebilir bir analiz planına çeviren ve anlaşmazlık olan parçayı kullanıcıya soran sistem (P5).

Görülmemiş tablolarda tek modele (Y) göre en fazla 2 soruyla doğru %66,3 → %77,5; uyarısız yanlış 26 → 8
(taze_tur4, dondurma-3). Son sistem taze_tur5'te %79,2 (dondurma-5c). Soruları kâhin kullanıcı (her zaman doğru
cevaplayan sanal kullanıcı) cevapladığı için bu sayılar bir üst sınırdır. Ayrıntı: [Sonuçlar](#sonuçlar-ayrıntı-dondurmamd).

Kullanıcı bir CSV/XLSX tablo yükler ve Türkçe bir komut yazar ("bölgelere göre toplam satış"). Sistem komutu bir
**analiz planına** çevirir, planı çalıştırır, uygun grafiği çizer ve ne yaptığını Türkçe bir cümleyle anlatır. Her
şey bilgisayarda çalışır; yerel modele tablonun satırları değil, sütun tanımı gider (aşağıda).

Yol haritası: [ROADMAP.md](ROADMAP.md) · Donan sistem ve ölçümler: [DONDURMA.md](DONDURMA.md) · Plan şeması: [SEMA.md](SEMA.md) · Örnek senaryo: [DEMO.md](DEMO.md)

## Uygulama

Görüntüler gerçek model sunucusuyla çalışan uygulamadan alındı; komutlar [DEMO.md](DEMO.md) senaryosundandır.

![Uygulamanın genel görünümü: solda tablo ve sütunlar, ortada sohbet ve sonuç kartı](docs/gorseller/genel.png)

Solda yüklenen tablonun özeti, ortada sohbet durur. Her cevap bir **sonuç kartıdır**: başlık, sistemin komutu nasıl
anladığını anlatan cümle, grafik ve tablo. Cümledeki her parça (işlem, ölçü, grup, filtre) tıklanıp değiştirilebilir;
değişiklik modele yeniden sorulmadan uygulanır ve kartta "1 parçayı siz değiştirdiniz" notu çıkar. Sonuç CSV olarak
Türkçe biçimde (`;` ayraç, `,` ondalık) indirilebilir.

**Dosya yükleme ve sütun onayı.** Sistem her sütunun rolünü (ölçü, boyut, zaman, kimlik) bulur, emin olmadığı
sütunları sorar. Kararlar dosyanın özetiyle saklanır; aynı dosya yeniden yüklenince sorulmaz.

![Dosya yükleme ekranı](docs/gorseller/yukleme.png)

<img src="docs/gorseller/sutun_onayi.png" alt="Sütun onayı ekranı: her sütunun rolü, örnek değerleri ve özeti" width="640">

**Uyarılı cevap.** Sonuç boşsa ya da filtre hiçbir satırı elemiyorsa cevap uyarıyla verilir. Burada bütün yatışlar
2024'te olduğu için "2024 yılı" filtresi etkisizdir; düğme filtreyi kaldırıp sonucu yeniden hesaplar.

<img src="docs/gorseller/uyari.png" alt="Filtre etkisiz uyarısı olan sonuç kartı" width="640">

**Zaman serisi.** Zaman sütunuyla gruplanan sonuç çizgi grafikle gösterilir; eksen etiketleri Türkçedir
("Oca 2023", "2023 Ç1", "2023").

<img src="docs/gorseller/cizgi.png" alt="Yıllara göre toplam doğalgaz tüketimi çizgi grafiği" width="640">

**Açma isteği ve ret.** Komut çok genelse ("hastaneyi değerlendir") sistem tahmin etmez; komutu açmasını ister ve
tablodan kurulmuş, tıklanabilir örnek komutlar önerir. Yapamayacağı istekleri (tahmin, veriyi değiştirme, tabloda
olmayan bilgi) nedeniyle reddeder.

<img src="docs/gorseller/acma.png" alt="Komutu açma isteği ve örnek komut düğmeleri" width="640">

<img src="docs/gorseller/ret.png" alt="Tahmin isteğinin reddi" width="640">

Belirsiz kalan parça için çıkan **soru kartı** (en çok 2 soru) [DEMO.md](DEMO.md)'deki ikinci komutta anlatılıyor.

## Nasıl çalışır

Sistem beş parçadan oluşur: **Türkçe kural sistemi**, yerel **Gemma-4-E4B** modeli (iki LoRA adaptörü L250 ve Y,
gerekirse adaptörsüz temel model T), **P5 seçimi**, **sonuç kontrolü** ve **Streamlit arayüzü**. Kural planı, L250 ve
Y aday olur; üçü her parçada anlaşmazsa T de sorulur. Sonuç parça parça oylanır, çoğunluğu olmayan parça kullanıcıya
sorulur. Plan çalıştırıldıktan sonra sonuç kontrolü boş sonucu ve hiçbir satırı elemeyen filtreyi uyarıyla bildirir.
Uygulamanın kullandığı son sistem **dondurma-5c** git etiketiyle donduruldu (ilk dondurulmuş sistem dondurma-3; aradaki
farklar DONDURMA.md, "dondurma-3 ile dondurma-5c arasındaki karar mantığı farkları"). `nlu/bilge_*.py` dosyaları ürüne
girmez; yalnız taze_tur5'teki anlam modeli deneyi (K+Bilge satırı) için vardır.

```mermaid
flowchart LR
    A["Tablo<br/>CSV / XLSX"] --> B["Veri katmanı<br/>okuma, profil, sütun rolleri"]
    K["Türkçe komut"] --> C["Kural sistemi<br/>hâl eki → plan rolü"]
    K --> M["Yerel model: Gemma-4-E4B<br/>L250, Y (LoRA); T anlaşmazlıkta"]
    B --> C
    B --> M
    C --> S["P5 seçimi<br/>parça başına çoğunluk"]
    M --> S
    S -->|"belirsiz"| Q["Soru<br/>en çok 2"]
    Q --> S
    S -->|"anlaşılamadı"| R["Ret / açma isteği"]
    S -->|"plan"| X["Çalıştırma<br/>pandas"]
    X --> SK["Sonuç kontrolü<br/>boş sonuç, etkisiz filtre"]
    SK --> U["Streamlit arayüzü<br/>sonuç kartı, grafik, Türkçe açıklama"]
```

| Katman | Dosyalar | Ne yapar |
|---|---|---|
| Veri | `data/loader.py`, `reshape.py`, `profiler.py` | Kodlamayı, ayracı, ondalık işaretini bulur; toplam satırlarını atar, geniş tabloyu uzuna çevirir; sütun tipi ve istatistik çıkarır |
| Sütunları anlama | `nlu/roles.py`, `nlu/anlamlandirma.py` | Her sütuna rol verir (ölçü, boyut, zaman, kimlik); İngilizce ya da kısaltmalı adlara Türkçe karşılık bulur |
| Kural sistemi | `nlu/planner.py` ve yardımcıları | Komutu köke ve eklere ayırır, ifadeleri sütun ve değerlere eşler, zaman ifadelerini ve filtreleri çıkarır, işlemi bulur, mantıksız planı düzeltip uyarır |
| Hâl eki → rol | `nlu/case_roles.py` | Kural adayının parçası: "İstanbul'**da**" filtre, "bölgeler**e göre**" gruplama, "satış**ın** ortalaması" ölçüdür. Kural adayı tek başına zayıftır (%21,3), oylamada soru sayısını azaltır (45 → 32) |
| Yerel model | `nlu/yerel_model.py`, `nlu/model_sunucu.py` | Gemma-4-E4B (Q4_K_M) llama.cpp'de; iki LoRA adaptörü (L250, Y) aynı sunucuda. Cevap JSON şemasına bağlı, sıcaklık 0 |
| Seçim (P5), ana katkı | `nlu/secim.py` | Adaylar: kural, L250, Y; anlaşmazlıkta temel model (T) de sorulur. Plan beş parçada oylanır (ret/plan, işlem, ölçü, grup, filtre). Çoğunluğu olmayan parça sorulur; ikiden çok soru gerekirse komutu açması istenir |
| Çalıştırma | `data/executor.py` | Planı pandas'ta SQL sırasıyla çalıştırır (WHERE → GROUP BY → ORDER BY → LIMIT) |
| Sonuç kontrolü | `nlu/secim.py` (`Yurutucu.supheli`) | Sonuç boşsa ya da filtre hiçbir satırı elemediyse cevap uyarıyla verilir |
| Sunum | `viz/`, `nlu/explain.py`, `app/`, `ui/` | Grafik türünü kurallı seçer ve Plotly ile çizer; planı Türkçe cümleye çevirir; Streamlit arayüzü |

**Modele ne gider.** Model aynı bilgisayardaki llama.cpp sunucusudur; hiçbir şey internete çıkmaz. Plan isteğinde
modele komut, kural sisteminin komut çözümlemesi ve her sütun için ad, tür (sayı, tarih, metin, evet/hayır), rol ve
kısa bir özet gider: sayı sütununda en küçük ve en büyük değer, tarih sütununda ilk ve son tarih, metin sütununda
farklı değer sayısı ve en çok 6 örnek değer. Sütun anlamlandırmasında (tablo ilk yüklendiğinde bir kez; sonra
önbellekten) her sütunun adı, türü, 3 örnek değeri ve 2–30 farklı değerli metin sütunlarının değerleri gider. Tablonun satırları
hiçbir istekte gitmez: örnek değerler sütun sütun, birbirinden ayrı gider. Diske yazılanlar "Arayüzün bilgisayarda
tuttuğu dosyalar" bölümündedir.

### Sonuçlar (ayrıntı [DONDURMA.md](DONDURMA.md))

Ana ölçüt: cevaplanması gereken komutlarda en fazla 2 soruyla doğru plan. **Doğru, sonuç eşdeğerliğiyle ölçülür:**
sistemin planı ve beklenen plan tabloda çalıştırılır, iki sonuç tablosu karşılaştırılır; aynıysa plan farklı yazılmış
olsa da doğrudur (beklenen sonuç boşsa yalnız plan eşleşmesi sayılır; `eval/metrics.py`, `Degerlendirici`; kurallar
[eval/BEKLENEN_BICIM.md](eval/BEKLENEN_BICIM.md)). Planın birebir aynı olması (katı eşleşme) yalnız yan ölçüttür.
Güven aralıkları Wilson %95.

İlk dondurulmuş sistem (dondurma-3) görülmemiş tablolarda %77,5 aldı ve ablasyon bu ölçümde yapıldı. Ardından sütun
türü bulma, saat gruplaması gibi iyileştirmeler eklendi; uygulamanın kullandığı son sistem (dondurma-5c) başka
görülmemiş tablolarda %79,2 aldı. İki ölçüm farklı sistemlerle yapıldığı için birleştirilmez.

| küme | ≤2 soruyla doğru |
|---|---|
| **taze_tur4: görülmemiş tablolar (ana sonuç ve ablasyon; dondurma-3, bir kez ölçüldü)** | **69/89 (%77,5; %67,8–85,0)** |
| taze_tur5: başka görülmemiş tablolar (son sistem; dondurma-5c, bir kez ölçüldü) | 42/53 (%79,2; %66,5–88,0) |
| kilitli küme: görülmüş tablolar, görülmemiş komutlar (dondurma-4, bir kez ölçüldü) | 34/35 (%97,1; %85,5–99,5) |

Soruları kâhin kullanıcı cevapladı: sorulan her soruya doğru seçeneği seçen sanal kullanıcı. Bu yüzden ≤2 soruyla
doğru bir üst sınırdır; gerçek kullanıcı yanlış seçenek seçebilir.

**Ablasyon (taze_tur4, aynı kayıtlı cevaplardan; ≤2 soruyla doğru).** Yalnız kural %21,3 · yalnız L250 %51,7 ·
yalnız Y %66,3 · L250 + Y %73,0 · kural + L250 + Y (T'siz) %71,9 · tam sistem (T anlaşmazlıkta) %77,5. Kazancın çoğu
L250 ile Y'nin birlikte oylanmasından gelir; T'nin katkısı küçüktür (taze_tur5'te tam sistem ile L250 + Y aynı:
42/53). Kurallar doğruluğu artırmaz, T'siz satırlarda soru sorulan komut sayısını 45'ten 32'ye indirir. Uyarısız
yanlışın 26'dan (yalnız Y) 8'e (tam sistem) inişi oylamadan gelir.

**LoRA adaptörleri (geliştirme kümesinde, 102 komut, yalnız model, ilk plan).** Doğru plan: T (adaptörsüz) 31, L250 64,
Y 65. Bu küme geliştirmede kullanıldı; görülmemiş tablo sonucu değildir.

**Sonuç kontrolü (sonradan hesaplandı, 2026-12-17; ön kayıtta yoktu).** taze_tur4 kaydından, dondurma-3 koduyla,
model çalıştırılmadan: sonuç kontrolü kapalıyken uyarısız yanlış yalnız Y'de 31, açıkken 26; tam sistemde 9 → 8.
Doğru cevaba gereksiz uyarı 0. Doğruluğu değiştirmez; küçük bir doğrulama sonucudur.

Kilitli küme taze_tur4'ün yerine geçmez: 8 tablosunun hepsi geliştirmede kullanıldı. İkisi birlikte okunur: tablo
tanıdıkken sistem komutların neredeyse hepsini çözüyor; kayıp, tablo yeni olduğunda ortaya çıkıyor.

Uygulama P5'i ölçüm koduyla aynı giriş noktasından kullanır (eşdeğerlik 116/116, `eval/egitim/p5_esdegerlik.py`);
kullanıcı hiçbir rolü değiştirmezse ölçülen son sistemle (dondurma-5c) birebir aynı davranır. Komut satırı (`python -m nlu`) ise yalnız
kural sistemini kullanır, P5'e bağlı değildir.

### Bilinen sınırlar

- **Farklı değerler:** "kaç farklı şehir var", "hangi kategoriler var" gibi farklı değerleri listeleme ya da sayma
  şemada yok.
- **Boş filtresi:** "fiyatı boş olan ürünler" gibi boş hücre koşulu kurulamaz.
- **Rakamlı sütun adında "ilk N":** adında sayı geçen sütunda kurallar o sayıyı "ilk N" sanabilir ("Tüketim Miktarı
  (m3)" → ilk 3). Arayüzün örnek komutları bu yüzden "ilk N" kalıbını kullanmaz.
- **Ret zayıf:** şemayla ifade edilemeyen istekler çoğu zaman reddedilmiyor, soru ya da uyarıyla sürüyor (kilitli
  kümede anlamamalı komutlardan 1/7 reddedildi).
- **Kimlik ve saat sütununda sayısal filtre:** kural sistemi bu sütunlarda sayı karşılaştırması kurmaz; yalnız modeller
  kurabilir.
- **CPU'da yavaş:** NVIDIA kartı olmayan bilgisayarda (CPU) bir komut yaklaşık 40–46 sn sürer; GPU'da 5–7 sn.
- **İki adımlı sorular:** grup sonrası filtre ("toplam satışı 1 milyonu geçen bölgeler"), iki tarih arasındaki fark
  gibi iki hesap gerektiren komutlar tek planla ifade edilemez.

## Kurulum ve kullanım

### Hızlı başlangıç: Baslat.bat'a çift tıklayın

Proje klasöründeki **`Baslat.bat`** dosyasına çift tıklayın. Uygulama tarayıcıda (http://localhost:8501) açılır.
Kapatmak için siyah pencereyi kapatın ya da pencerede Ctrl+C'ye basın; model sunucusu da kapanır.

İlk açılışta başlatıcı şunları kendisi yapar (internet gerekir; sonraki açılışlarda bu adımlar atlanır):

- **Python 3.14:** bilgisayarda yoksa [uv](https://github.com/astral-sh/uv) ile kullanıcı klasörüne kurar (yönetici
  izni gerekmez).
- **Sanal ortam ve paketler:** `.venv` klasörünü oluşturur, `requirements.txt`'yi kurar. Bu dosya değişmedikçe
  yeniden kurmaz.
- **Model dosyaları:** eksikse indirir ve SHA256 özetiyle doğrular. Bunlar llama.cpp (NVIDIA kart varsa CUDA, yoksa
  CPU derlemesi), Gemma-4-E4B temel modeli (4,6 GB, Hugging Face) ve iki LoRA adaptörüdür. İndirme yarıda kalırsa bir
  sonraki açılışta kaldığı yerden sürer. Adresler tek dosyada durur: [kurulum/kaynaklar.json](kurulum/kaynaklar.json).
- **Model sunucusu ve uygulama:** sunucuyu arka planda başlatır, hazır olmasını bekler, ardından uygulamayı açar.
  Uygulama yalnız bu bilgisayardan açılabilir (127.0.0.1).

Bir sorun olursa pencerede Türkçe bir mesaj ve günlük dosyasının yolu yazar. Günlükler
`~/.turkce_veri_asistani/gunluk/` klasöründedir (30 günden eskiler silinir) ve tablo değeri içermez. Model sunucusu
kapalıyken uygulama sayfanın üstünde kırmızı bir uyarı gösterir.

**Hız:** NVIDIA kartlı bilgisayarda (RTX 4050 Laptop) bir komut 5–7 sn sürer. CPU derlemesiyle yaklaşık 40–46 sn sürer
(DEMO.md 1. komut, 2026-12-17).

**OneDrive:** proje OneDrive klasöründeyse başlatıcı uyarır. OneDrive `.venv` klasörünü eşitlemeye çalışır, bu da
yavaşlık ve bozulmaya yol açabilir. En sağlamı projeyi OneDrive dışına taşımaktır. Taşınamıyorsa `TVA_VENV` ortam
değişkeniyle sanal ortam başka bir klasöre konabilir.

### Geliştiriciler için

Elle kurulum ve çalıştırma (başlatıcının yaptığı adımlar):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Arayüz: önce yerel model sunucusu (ayrı terminalde; "listening" yazınca hazır)
.venv\Scripts\python -m nlu.model_sunucu
# sonra uygulama (http://localhost:8501)
.venv\Scripts\streamlit run app\streamlit_app.py

# Komut satırı: görselleştirme olmadan komut -> plan
python -m nlu eval\datasets\satis.csv "Bölgelere göre toplam satışları göster"

# Testler
pytest
```

Model dosyaları varsayılan olarak `~/yerel_modeller` altında aranır (`llama.cpp/`, `gguf/`, `egitim/tam/`). Kök
klasör `TVA_YEREL_MODELLER` ile, alt klasörler `TVA_LLAMA_DIZIN`, `TVA_MODEL_DIZIN` ve `TVA_ADAPTOR_DIZIN` ile
değiştirilebilir. Başlatıcı da aynı değişkenleri kullanır, ayrıca şunları tanır:

| değişken | ne yapar |
|---|---|
| `TVA_VENV` | sanal ortamın yeri |
| `TVA_STREAMLIT_PORT` | uygulamanın portu |
| `TVA_LLAMA_TURU` | `cpu` ya da `cuda`: indirilecek llama.cpp derlemesi |
| `TVA_SUNUCU_BEKLEME` | sunucunun hazır olması için beklenecek süre (sn) |

`kurulum\baslat.ps1 -Denetle` hiçbir şey indirmeden ya da başlatmadan eksikleri listeler. Adım adım bir deneme için [DEMO.md](DEMO.md).

### Arayüzün bilgisayarda tuttuğu dosyalar

Arayüz, kullanıcı verisini repo dışında, `~/.turkce_veri_asistani/` klasöründe tutar (Windows'ta
`C:\Users\<kullanıcı>\.turkce_veri_asistani\`). Hiçbiri git'e girmez. Yüklenen tablonun kopyası saklanmaz: dosya
okunmak için geçici bir klasöre yazılır ve hemen silinir. Günlüklere tablo değeri yazılmaz.

| Yol | İçerik |
|---|---|
| `rol_kararlari.json` | Sütun onayı ekranındaki rol kararları: dosyanın SHA256 özeti, sütun adı ve rol; tablo değeri yok. Aynı dosya yeniden yüklenince belirsiz sütunlar yeniden sorulmaz |
| `anlamlandirma/` | Yerel modelin sütun adlarına bulduğu Türkçe karşılıklar (önbellek; ör. "Sleep Duration" → "uyku süresi"). 2–30 farklı değerli metin sütunlarında bu değerlerin karşılıkları da burada durur (ör. "Male" → "erkek"); satır yok |
| `dosyalar/` | Yalnız eski sürümden kalmış olabilir (yüklenen tabloların kopyası); Temizle menüsü siler |

Uygulamada kenar çubuğundaki **Temizle** menüsünden sohbet temizlenebilir, başka dosyaya geçilebilir ve rol
kararları (onay kutusu işaretlendikten sonra) silinebilir; sütun adı karşılıkları önbelleği silinmez. Elle silmek için (arayüz kapalıyken):

```powershell
Remove-Item -Recurse -Force "$HOME\.turkce_veri_asistani\dosyalar"        # eski sürümden kalan kopyalar
Remove-Item -Force "$HOME\.turkce_veri_asistani\rol_kararlari.json"      # rol kararları: sorular yeniden sorulur
Remove-Item -Recurse -Force "$HOME\.turkce_veri_asistani"                # hepsi
```

Klasör `TVA_UYGULAMA_KLASORU` ortam değişkeniyle değiştirilebilir (testler geçici bir klasör kullanır);
`anlamlandirma/` için ayrı değişken `TVA_ANLAMLANDIRMA`'dır.

## Geçmiş aşamalar (6 Aralık öncesi; geliştirme kümesi)

Bu sayılar sistem geliştirilirken, kuralların yazıldığı **geliştirme kümesinde** ölçüldü; genelleme sonucu değildir.
Ayrıntı: [ROADMAP.md](ROADMAP.md).

| ölçüm | sonuç |
|---|---|
| Kural sistemi, geliştirme kümesi (364 komut), tam plan | %92,9 (338/364) |
| Şablon komutlar, düzeltmelerden sonra | 191/191 |
| İşlem sınıflandırıcısı (TF-IDF + lojistik regresyon) | kural işlem bulamazsa devreye giren yardımcı; geliştirme kümesinde 1 komutta devreye girdi |
| Aynı dönemde görülmemiş veri (ayakkabı + kafe), ilk ölçüm | 14/38 (%36,8) |

Bu farkı kapatmak için yerel dil modeli, LoRA eğitimi ve P5 seçimi eklendi; bugünkü sonuçlar yukarıdaki
"Sonuçlar" tablosundadır.

## Klasörler

| Klasör | İçerik |
|---|---|
| `data/` | Dosya okuma, profilleme, planı pandas ile çalıştırma |
| `nlu/` | Türkçe komut anlama hattı; `schema.py` analiz planı sözleşmesi |
| `viz/` | Grafik türü seçimi ve Plotly grafikleri |
| `app/`, `ui/` | Streamlit arayüzü: giriş noktası, kartlar, Türkçe biçimlendirme, tema |
| `docs/gorseller/` | README görselleri |
| `eval/` | Veri kümeleri, etiketli komutlar, karşılaştırma yöntemleri, deneyler |
| `resources/` | Eşanlam sözlüğü, ek listeleri vb. kural verileri |
| `kurulum/` | Tek tıkla çalıştırma: `baslat.ps1` (Baslat.bat bunu çağırır) ve indirme adresleri (`kaynaklar.json`) |
| `tests/` | pytest testleri |
