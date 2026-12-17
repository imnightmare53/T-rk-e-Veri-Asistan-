# Demo senaryosu

Arayüzün bütün durumlarını (plan, soru, uyarı, açma isteği, ret) üç tabloda, 6 komutla gösteren senaryo. Komutlar
bu senaryo için yeni yazıldı; taze_tur3, taze_tur4 ve kilitli kümede geçmiyor (büyük-küçük harf, boşluk ve sondaki noktalama farkı
gözetilmeden metin karşılaştırmasıyla denetlendi).

**Çalıştırma kaydı.** Senaryo gerçek model sunucusuyla (Gemma-4-E4B, L250 ve Y adaptörleri; `python -m
nlu.model_sunucu`) 12.12.2026 13:12'de bir kez çalıştırıldı (kod: `arayuz` dalı, bfc7ef1). Komutlar arayüzün
kullandığı giriş noktasından verildi: `ui/oturum.kur` ile kurulan `Secici.anla`, soruda `Secici.devam`. Aşağıdaki
"Gerçekte" satırları o çalıştırmanın çıktısıdır. Arayüzdeki sonraki işlemler (parça değiştirme, filtre ekleme,
uyarının önerisi, CSV) modelleri çağırmaz; aynı planla her seferinde aynı sonucu verir.

Model cevabı sunucu ayarına bağlıdır (slot sayısı, istem önbelleği; bkz. `nlu/model_sunucu.py`). Sunucu bu
belgedeki komutla açılmazsa adaylar ayrışabilir ve soru ya da açma kararı değişebilir.

| # | Tablo | Komut | Gösterdiği durum |
|---|---|---|---|
| 1 | satis.csv | her bölgenin toplam cirosunu göster | Plan; parça değiştirme, filtre ekleme, Tablo/CSV |
| 2 | satis.csv | en çok satan kategori hangisi | Soru kartı (ölçü), cevapla plan |
| 3 | sentetik_hastane.csv | 2024 yılında yatan hastaların ortalama yaşı | Uyarı: filtre etkisiz; tek sayı |
| 4 | sentetik_hastane.csv | hastaneyi değerlendir | Açma kartı, "Bu örneği kullan" |
| 5 | ibb_dogalgaz_aylik.xlsx | yıllara göre toplam doğalgaz tüketimi | Plan; çizgi grafik |
| 6 | ibb_dogalgaz_aylik.xlsx | gelecek yıl tüketim ne kadar olur | Ret kartı (tahmin) |

Tablolar `eval/datasets/` klasöründedir. Her tablo yüklendikten sonra sütun onayı ekranında rolleri değiştirmeden
"Onayla" denir (rol değişmezse sistem ölçülen son sistemle, dondurma-5c, birebir aynı davranır). Not (2026-12-17):
yukarıdaki çalıştırma kaydı dondurma-5c'den önceki kodla (bfc7ef1) alındı; senaryo 5c ile yeniden çalıştırılmadı.

---

## 1. Plan ve parça değiştirme — satis.csv

**Komut:** `her bölgenin toplam cirosunu göster`

**Beklenen:** "Ciro" Satış Tutarı'na eşlenir; bölge bazında toplam, çubuk grafik.

**Gerçekte:** plan. Kurallar, Model L250 ve Model Y her parçada anlaştı; Model T'ye sorulmadı.

- Başlık: *Bölge bazında toplam Satış Tutarı* · "300 satırın hepsi kullanıldı"
- Anladığım: [Bölge] sütununa göre gruplayıp [Satış Tutarı] sütununun [toplamını] aldım.
- Grafik: yatay çubuk, büyükten küçüğe: İç Anadolu 1.269.024,42 · Marmara 1.119.810,97 · Akdeniz 1.117.892,44 ·
  Karadeniz 929.819,43 · Ege 892.649,10
- Plan: `{"islem": "toplam", "olcu": "Satış Tutarı", "boyut": "Bölge", "grafik": "sutun"}`

**Arayüzde gösterilecekler (modeller çağrılmaz):**

1. "Satış Tutarı" parçasına tıklayın → "Satış Adedi". Başlık *Bölge bazında toplam Satış Adedi* olur; başlığın
   sağında "1 parçayı siz değiştirdiniz (ölçü)" notu çıkar.
2. "+ Filtre ekle" → Sütun: Ürün Kategorisi, Değer: Gıda → "Filtreyi ekle". Başlığa "(Ürün Kategorisi: Gıda)"
   eklenir, sağdaki not "300 satırın 59 tanesi kullanıldı (filtre)" olur.
3. "Tablo" görünümü: Türkçe sayılar, altta toplam satırı. "CSV indir": `;` ayraçlı, `,` ondalıklı dosya.
4. "Sistem nasıl karar verdi?": üç adayın her parçadaki oyu, değiştirilen parça notu, plan JSON'u.

## 2. Soru kartı — satis.csv

**Komut:** `en çok satan kategori hangisi`

**Beklenen:** "Satan" hem adet hem tutar olabilir; ölçü sorulur.

**Gerçekte:** soru. İlk üç aday ayrıştığı için Model T'ye de soruldu. Oylar:

| Parça | Kurallar | Model L250 | Model Y | Model T |
|---|---|---|---|---|
| işlem | toplam, büyükten küçüğe, ilk 1 | toplam, büyükten küçüğe, ilk 1 | kayıt sayısı, büyükten küçüğe, ilk 1 | toplam, büyükten küçüğe, ilk 1 |
| ölçü | Satış Adedi | Satış Tutarı | sütun yok (kayıt sayısı) | Satış Adedi |

İşlemde çoğunluk var (3/4); ölçüde yok. Tek soru soruldu: **"Hangi sütun üzerinden?"** — seçenekler: Satış Adedi ·
Satış Tutarı · sütun yok (kayıt sayısı).

**Cevap:** "Satış Adedi" → plan (modeller yeniden çağrılmaz).

- Başlık: *Ürün Kategorisi bazında toplam Satış Adedi, ilk 1*
- Anladığım: [Ürün Kategorisi] sütununa göre gruplayıp [Satış Adedi] sütununun [toplamını] aldım, sonucu
  [büyükten küçüğe] sıraladım, ilk [1] tanesini aldım.
- Sonuç: Kırtasiye 684
- Sohbette soru kartının yerinde tek satırlık iz kalır: *Sordum: “Hangi sütun üzerinden?” Cevabınız: Satış Adedi*

İsterseniz "ilk [1]" parçasından "5"i seçip beş kategorinin hepsini görün.

## 3. Uyarı: filtre etkisiz — sentetik_hastane.csv

**Komut:** `2024 yılında yatan hastaların ortalama yaşı`

**Beklenen:** Tablodaki bütün yatışlar 2024'te; filtre hiçbir satırı elemez, sonuç kontrolü uyarır.

**Gerçekte:** plan, uyarıyla. Üç aday anlaştı.

- Başlık: *Ortalama Yaş (2024 yılı)* · "2.000 satırın hepsi kullanıldı"
- Anladığım: [2024 yılı] olan satırlarda [Yaş] sütununun [ortalamasını] aldım.
- Sonuç (büyük sayı): **46,41**
- Sarı uyarı: **Uyarı: filtre etkisiz** — "“2024 yılı” koşulunu 2.000 satırın hepsi sağlıyor; filtre sonucu
  değiştirmedi." Düğme: **Bu filtreyi kaldır** (sonuç aynı kalır, uyarı kalkar).
- Altında ikinci, düğmesiz bir uyarı: "Tanımadığım kelime: 'hastaların'. Sonuç bu kelime dikkate alınmadan
  hesaplandı." Seçilen plan Kurallar adayınınkidir ve kuralların uyarısı onunla gelir.
- Plan: `{"islem": "ortalama", "olcu": "Yaş", "filtreler": [{"sutun": "Yatış Tarihi", "op": "yil==", "deger": 2024}]}`

Etkisiz filtre bir bilgidir, hata değildir: sistem başka bir değer önermez.

## 4. Açma kartı — sentetik_hastane.csv

**Komut:** `hastaneyi değerlendir`

**Beklenen:** Hesap, sütun ve hatta yapılıp yapılmayacağı belirsiz; ikiden çok soru gerekeceği için açma istenir.

**Gerçekte:** açma. Oylar:

| Parça | Kurallar | Model L250 | Model Y | Model T |
|---|---|---|---|---|
| ret / plan | plan | ret | ret | plan |
| işlem | kayıt sayısı | ret | ret | ortalama |
| ölçü | sütun yok (kayıt sayısı) | ret | ret | Tedavi Maliyeti (TL) ve Yaş ve Yatış Süresi (gün) |
| grup | Klinik sütununa göre | ret | ret | Klinik sütununa göre |

Mavi kart: **"Komutta 3 parçadan emin olamadım"** — yapılıp yapılmayacağı (plan / ret), hesap (kayıt sayısı / ret /
ortalama), sütun (sütun yok (kayıt sayısı) / ret / Tedavi Maliyeti (TL) ve Yaş ve Yatış Süresi (gün)).
Örnek: **"her Klinik için kaç kayıt var"** (adayların çoğunluğundan yazıldı; kurallar aynı plana çeviriyor).

**"Bu örneği kullan"** → komut gönderilir. **Gerçekte:** plan, üç aday anlaştı.

- Başlık: *Klinik bazında kayıt sayısı*
- Sonuç (ilk altısı): Çocuk Sağlığı ve Hastalıkları 302 · Dahiliye 341 · Genel Cerrahi 288 · Göğüs Hastalıkları 254
  · Kadın Hastalıkları ve Doğum 248 · Kardiyoloji 238
- Tablo görünümünde toplam satırı 2.000.

## 5. Zaman çizgisi — ibb_dogalgaz_aylik.xlsx

**Komut:** `yıllara göre toplam doğalgaz tüketimi`

**Beklenen:** Yıl sütununa göre toplam, çizgi grafik.

**Gerçekte:** plan. Üç aday anlaştı.

- Başlık: *Yıl bazında toplam Dogalgaz Tüketim Miktarı (m3)* · "3.900 satırın hepsi kullanıldı"
- Anladığım: [Yıl] sütununa göre gruplayıp [Dogalgaz Tüketim Miktarı (m3)] sütununun [toplamını] aldım.
- Grafik: çizgi; eksende yıllar ayırıcısız (2015 … 2023), değerler 5.719.602.101,45 (2015), 6.472.231.119,78
  (2017) gibi.

## 6. Ret — ibb_dogalgaz_aylik.xlsx

**Komut:** `gelecek yıl tüketim ne kadar olur`

**Beklenen:** Tahmin isteği; ret.

**Gerçekte:** ret. Kurallar (kapsam denetimi), Model L250 ve Model Y'nin üçü de reddetti; modellerin nedeni
"tahmin".

- Kırmızı kart: **"Bu bir tahmin isteği"** — "Tablo yalnız geçmiş kayıtları içeriyor; ileriye dönük tahmin
  yapmıyorum. Geçmiş dönemleri sorabilirsiniz."
- Örnek düğmeleri: "İlçe bazında toplam Dogalgaz Tüketim Miktarı (m3)" · "her İlçe için kaç kayıt var"

Sistemin ret konusunda zayıf olduğu biliniyor; bu komut, üç adayın birlikte reddettiği bir örnek olarak seçildi.
Senaryo hazırlanırken yapılan denemede iki ret örneği daha üç adayca reddedildi: hastane tablosunda `yarın kaç
hasta yatacak` (tahmin) ve `Dahiliye kliniğindeki hastaların kayıtlarını sil` ("Veriyi değiştiremem" kartı). Bu
ikisi senaryonun bir kezlik çalıştırmasına girmedi.

---

## Denenip vazgeçilenler

Senaryoyu kurarken gerçek sunucuyla denenen, beklenen davranışı vermediği için kullanılmayan komutlar. Sistem
değiştirilmedi; komut değiştirildi.

| Tablo | Komut | Beklenen | Çıkan |
|---|---|---|---|
| satis.csv | bölgelere göre satışlar | Soru (ölçü: Satış Adedi mi Satış Tutarı mı) | Plan: üç aday da Satış Tutarı dedi, soru sorulmadı |
| satis.csv | satışlar nasıl gidiyor | Açma (birden çok belirsiz parça) | Soru: yalnız işlem soruldu (toplam / zamana göre değişim / ortalama); ölçüde çoğunluk vardı |
| sentetik_hastane.csv | ilçelere göre durum | Soru ya da açma | Plan: İlçe bazında kayıt sayısı (Kurallar ve L250 anlaştı; Y "dağılım" dedi, T'nin cevabı okunamadı) |
| sentetik_hastane.csv | 2023 yılında yatan hastaların sayısı | Uyarı: sonuç boş (tabloda 2023 yok) | Soru: grup soruldu (gruplama yok / Yatış Tarihi: yıllara göre) |
| ibb_dogalgaz_aylik.xlsx | tüketim nasıl | Açma | Soru: yalnız işlem soruldu (dağılım / standart sapma / toplam) |

---

## Sunucu ve uygulamayı açma

Proje kökünde, PowerShell'de, iki ayrı pencerede:

```powershell
# 1. Model sunucusu (llama.cpp, localhost:8080). Pencerede "listening" yazısını görünce hazırdır.
.venv\Scripts\python -m nlu.model_sunucu

# 2. Arayüz (tarayıcıda http://localhost:8501 açılır)
.venv\Scripts\streamlit run app\streamlit_app.py
```

Sunucu `~/yerel_modeller` altındaki llama-server'ı, Gemma-4-E4B gguf dosyasını ve L250 ile Y adaptörlerini kullanır
(yerleri `TVA_LLAMA_DIZIN`, `TVA_MODEL_DIZIN`, `TVA_ADAPTOR_DIZIN` ile değiştirilebilir). Sunucu kapalıyken arayüz
açılır ama komut gönderildiğinde "Yerel dil modeli sunucusu kapalı" kartını ve yukarıdaki komutu gösterir. Sunucu
iki adaptör yüklenmeden açılmışsa "Model sunucusu açık ama ölçülen ayarla (iki LoRA adaptörü) başlatılmamış"
kartı çıkar.

Kapatmak için iki pencerede de `Ctrl+C`.

## `~/.turkce_veri_asistani` klasörü

Arayüz kullanıcı verisini repo dışında, `C:\Users\<kullanıcı>\.turkce_veri_asistani\` klasöründe tutar; hiçbiri
git'e girmez. Yüklenen tablonun kopyası saklanmaz (okunup geçici klasörden silinir).

| Yol | İçerik |
|---|---|
| `rol_kararlari.json` | Sütun onayı ekranındaki rol kararları (dosyanın özeti ve sütun adıyla). Aynı dosya yeniden yüklenince belirsiz sütunlar yeniden sorulmaz |
| `anlamlandirma/` | Yerel modelin sütun adlarına bulduğu Türkçe karşılıklar (önbellek). Senaryodaki üç tablo geliştirme tablosu olduğu için onların karşılıkları repodaki `eval/anlamlandirma/`'dan okunur; buraya yazılmaz |

| `dosyalar/` | Yalnız eski sürümden kalmış olabilir (yüklenen tabloların kopyası) |

Demoyu temiz başlatmak için: kenar çubuğundaki **Temizle** menüsü, ya da arayüz kapalıyken:

```powershell
Remove-Item -Recurse -Force "$HOME\.turkce_veri_asistani\dosyalar"        # eski sürümden kalan kopyalar
Remove-Item -Force "$HOME\.turkce_veri_asistani\rol_kararlari.json"      # rol kararları: belirsiz sütunlar yeniden sorulur
Remove-Item -Recurse -Force "$HOME\.turkce_veri_asistani"                # hepsi
```

Klasör `TVA_UYGULAMA_KLASORU`, anlamlandırma önbelleği `TVA_ANLAMLANDIRMA` ortam değişkeniyle başka bir yere
alınabilir (ör. demo için geçici bir klasör: `$env:TVA_UYGULAMA_KLASORU = "$env:TEMP\tva_demo"`).
