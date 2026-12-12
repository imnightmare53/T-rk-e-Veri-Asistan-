# Türkçe Veri Asistanı

Türkçe doğal dil komutlarıyla veri analizi ve görselleştirme platformu.
KTÜ Bilgisayar Mühendisliği · Mühendislik Tasarımı · 2026-2027 Güz

Yol haritası: [ROADMAP.md](ROADMAP.md) · Donan sistem ve ölçümler: [DONDURMA.md](DONDURMA.md) · Plan şeması: [SEMA.md](SEMA.md)

## Mimari

Kullanıcı bir CSV/XLSX tablo yükler ve Türkçe bir komut yazar ("bölgelere göre toplam satış"). Sistem komutu bir
**analiz planına** (`nlu/schema.py`, [SEMA.md](SEMA.md)) çevirir. Planı pandas ile çalıştırır, uygun grafiği
seçer ve ne yaptığını Türkçe bir cümleyle açıklar. Her şey bilgisayarda çalışır. Veri dışarı çıkmaz; yerel
modele tablonun kendisi değil, yalnız şeması gider.

Son sistem **dondurma-4** git etiketiyle donduruldu. Seçim yolu **P5**'tir (`nlu/secim.py`): kural sistemi ve üç
model cevabı aday olur, sonuç parça parça oylanır, belirsiz kalan parça kullanıcıya sorulur.

```mermaid
flowchart TD
    A["Tablo (CSV / XLSX)"] --> B["data/loader.py<br/>okuma: kodlama, ayraç, ondalık"]
    B --> C["data/reshape.py<br/>toplam satırı atma, geniş → uzun"]
    C --> D["data/profiler.py<br/>sütun tipi, eksik, benzersiz, istatistik"]
    D --> E["nlu/roles.py<br/>sütun rolü: ölçü / boyut / zaman / kimlik"]
    D --> F["nlu/anlamlandirma.py<br/>sütun anlamlandırma (yerel model, önbellekli)"]

    K["Türkçe komut"] --> P
    E --> P
    F --> P

    subgraph P ["Kural sistemi: nlu/planner.py"]
        direction TB
        P1["normalizer + stemmer<br/>kök + ekler (ekler saklanır)"] --> P2["column_matcher + sozluk + anlam<br/>ifade → sütun / değer"]
        P2 --> P3["zaman, dongusel, icerme<br/>zaman ifadeleri, filtreler"]
        P3 --> P4["case_roles<br/>hâl eki → plan rolü (Katkı 1)"]
        P4 --> P5k["intent + siniflandirici<br/>işlem, sıralama"]
        P5k --> P6["plan kurma → kapsam, validator<br/>geçerlilik, otomatik düzeltme + uyarı"]
    end

    K --> M
    subgraph M ["Yerel dil modeli: llama.cpp, Gemma-4-E4B (nlu/yerel_model.py)"]
        direction TB
        M1["L250: LoRA adaptörü, kısa istem"]
        M2["Y: LoRA adaptörü, kısa istem"]
        M3["T: temel model, uzun istem<br/>(yalnız ilk üçü anlaşmazsa)"]
    end

    P --> S["nlu/secim.py: P5 seçimi<br/>parça başına çoğunluk oyu"]
    M --> S
    S -->|"belirsiz parça (en çok 2 soru)"| Q["Kullanıcıya soru<br/>seçenekler + Diğer…"]
    Q --> S
    S -->|"anlaşılamadı"| R["ret / açma isteği"]
    S -->|"plan"| X["data/executor.py<br/>filtre → grupla → sırala → ilk N"]
    X --> V["viz/chart_selector.py + charts.py<br/>grafik türü, Plotly"]
    X --> N["nlu/explain.py<br/>planın Türkçe açıklaması"]
    V --> U["app/streamlit_app.py<br/>arayüz"]
    N --> U
```

### Katmanlar

**1. Veri katmanı (`data/`)**
- `loader.py`: dosyayı okur, kodlamayı, ayracı ve ondalık işaretini kendisi bulur.
- `reshape.py`: toplam satırlarını atar, geniş tabloları uzun biçime çevirir.
- `profiler.py`: her sütunun tipini, eksik ve benzersiz değer oranını, temel istatistiklerini çıkarır.
- `executor.py`: planı pandas'ta SQL sırasıyla çalıştırır (WHERE → GROUP BY → ORDER BY → LIMIT).

**2. Sütunları anlama**
- `nlu/roles.py`: her sütuna bir ana rol (ölçü, boyut, zaman, kimlik) ve izin verilen yan roller verir.
- `nlu/anlamlandirma.py`: İngilizce ya da kısaltmalı sütun adlarına ("Sleep Duration", "top_tutar") Türkçe
  karşılıklar bulur. Kullanıcı bu karşılıkları düzeltebilir.

**3. Kural sistemi (`nlu/planner.py`)**, sırayla:
- `normalizer.py`, `stemmer.py`: komutu köke ve eklere ayırır. Ekler atılmaz, çünkü rol ipucu taşır.
- `column_matcher.py`, `sozluk.py`, `anlam.py`: ifadeleri sütunlara ve değerlere eşler. Kanıtlar veriye duyarlı
  sözlük ve Türkçe kelime vektörleridir.
- `zaman.py`, `dongusel.py`, `icerme.py`, `deger_parcalari.py`: zaman ifadelerini, periyotları ve metin
  filtrelerini çıkarır.
- `case_roles.py`: projenin ana yöntemsel katkısı. Türkçe hâl eki, kelimenin plandaki rolünü belirler:
  "İstanbul'**da**" filtre, "bölgeler**e göre**" gruplama, "satış**ın** ortalaması" ölçüdür.
- `intent.py`, `siniflandirici.py`: işlemi (toplam, ortalama, sayım …) ve sıralamayı bulur.
- `kapsam.py`, `validator.py`, `yerlesme.py`, `iki_istek.py`: sistemin yapamayacağı komutu reddeder, mantıksız
  planı düzeltip uyarır, plana yerleşmeyen kelimeyi sessizce atmaz.

**4. Yerel dil modeli (`nlu/yerel_model.py`, `nlu/model_sunucu.py`)**
- Gemma-4-E4B (Q4_K_M) llama.cpp sunucusunda, ekran kartında çalışır.
- İki LoRA adaptörü (L250, Y) aynı sunucuda yüklüdür. Hangi adaptörün kullanılacağı her istekte ölçekle seçilir.
- Model cevabı JSON şemasına bağlı üretilir (`response_format: json_schema`, sıcaklık 0).

**5. Seçim: P5 (`nlu/secim.py`)**
1. Adaylar: kural planı, L250 ve Y. Bu üçü her parçada anlaşmıyorsa T (temel model, uzun istem) de sorulur.
2. Bütün adaylar aynı sonucu veriyorsa cevap sorusuz verilir.
3. Değilse plan beş parçada oylanır: ret/plan, işlem, ölçü, grup, filtre. Her parçada yarıdan fazla oy alan değer
   seçilir. Çoğunluğu olmayan parça kullanıcıya seçeneklerle sorulur; seçeneklerin yanında "Diğer…" de vardır.
4. İkiden fazla soru gerekecekse, soru yerine komutu biraz açması istenir.
5. Sonuç boşsa ya da filtre hiçbir satırı elemediyse cevap uyarıyla verilir.

**6. Sunum katmanı**
- `viz/chart_selector.py`: işlem türüne ve sütun rollerine göre kurallı grafik seçimi yapar.
- `viz/charts.py`: Plotly grafiklerini üretir.
- `nlu/explain.py`: planı Türkçe cümleye çevirir; kullanıcı sistemin ne yaptığını görüp yanlışsa düzeltir.
- `app/streamlit_app.py`: arayüz.

### Durum

| Bileşen | Durum |
|---|---|
| Veri katmanı, kural sistemi, yerel model, P5 seçimi | tamam, dondurma-4'te donduruldu |
| P5'in uygulamaya taşınması (`nlu/secim.py`) | tamam; ölçüm koduyla eşdeğerlik 116/116 (`eval/egitim/p5_esdegerlik.py`) |
| Komut satırı (`python -m nlu`) | çalışıyor; kural sistemini kullanır (`--model` ile eski kademeli yol), P5'e bağlı değil |
| Grafikler (`viz/`), Streamlit arayüzü (`app/`) | yapılacak |

### Sonuçlar (dondurma-4; ayrıntı [DONDURMA.md](DONDURMA.md))

Ana ölçüt: cevaplanması gereken komutlarda en fazla 2 soruyla doğru plan. Güven aralıkları Wilson %95.

| küme | ≤2 soruyla doğru |
|---|---|
| taze_tur4 (görülmemiş tablolar; ana sonuç, dondurma-3) | 69/89 (%77,5; %67,8–85,0) |
| kilitli küme (görülmemiş komutlar, bir kez ölçüldü) | 34/35 (%97,1; %85,5–99,5) |

## Kurulum

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Kullanım

```powershell
# Komut satırı: görselleştirme olmadan komut -> plan dönüşümünü test etme
python -m nlu eval\datasets\satis.csv "Bölgelere göre toplam satışları göster"

# Testler
pytest

# Arayüz (Faz 3)
streamlit run app\streamlit_app.py
```

### Arayüzün bilgisayarda tuttuğu dosyalar

Arayüz, kullanıcı verisini repo dışında, `~/.turkce_veri_asistani/` klasöründe tutar (Windows'ta
`C:\Users\<kullanıcı>\.turkce_veri_asistani\`). Hiçbiri git'e girmez:

| Yol | İçerik |
|---|---|
| `dosyalar/` | Yüklenen tabloların kopyası; dosya adı, içeriğin SHA256 özetinin ilk 16 karakteri |
| `rol_kararlari.json` | Sütun onayı ekranındaki rol kararları; anahtar dosyanın SHA256 özeti ve sütun adı. Aynı dosya yeniden yüklenince belirsiz sütunlar yeniden sorulmaz |
| `anlamlandirma/` | Yerel modelin İngilizce ya da kısaltmalı sütun adlarına bulduğu Türkçe karşılıklar (önbellek) |

Silmek için (arayüz kapalıyken):

```powershell
Remove-Item -Recurse -Force "$HOME\.turkce_veri_asistani\dosyalar"        # yüklenen dosyalar
Remove-Item -Force "$HOME\.turkce_veri_asistani\rol_kararlari.json"      # rol kararları: sorular yeniden sorulur
Remove-Item -Recurse -Force "$HOME\.turkce_veri_asistani"                # hepsi
```

Klasör `TVA_UYGULAMA_KLASORU` ortam değişkeniyle değiştirilebilir (testler geçici bir klasör kullanır);
`anlamlandirma/` için ayrı değişken `TVA_ANLAMLANDIRMA`'dır.

## Klasörler

| Klasör | İçerik |
|---|---|
| `data/` | Dosya okuma, profilleme, planı pandas ile çalıştırma |
| `nlu/` | Türkçe komut anlama hattı; `schema.py` analiz planı sözleşmesi |
| `viz/` | Grafik türü seçimi ve Plotly grafikleri |
| `app/` | Streamlit arayüzü |
| `eval/` | Veri kümeleri, etiketli komutlar, karşılaştırma yöntemleri, deneyler |
| `resources/` | Eşanlam sözlüğü, ek listeleri vb. kural verileri |
| `tests/` | pytest testleri |
