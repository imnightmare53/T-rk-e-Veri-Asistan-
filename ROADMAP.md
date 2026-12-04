# Türkçe Veri Asistanı — Yol Haritası

> **Proje:** Türkçe Doğal Dil Komutlarıyla Veri Analizi ve Görselleştirme Platformu
> **Kaynak:** Mühendislik Tasarımı Proje Planı (KTÜ, 2026-2027 Güz) · Danışman: Prof. Dr. Murat Ekinci
> **Sıralama kararı:** Önce **Türkçe komut anlama sistemi**, ardından **görselleştirme/arayüz**.

---

## 0. Plana göre sıralama farkı (önemli)

Resmi planda Aşama 1 = platform (1–7. hafta), Aşama 2 = komut anlama (5–13. hafta). Bu yol haritası sırayı tersine çeviriyor. Bunu güvenle yapabilmek için:

1. **Komut anlama, veri katmanına bağımlıdır.** Sütun eşleştirme ve rol tespiti profilleme çıktısına ihtiyaç duyar. Bu yüzden ilk iş, arayüzsüz ince bir **veri çekirdeği** (yükleme + profilleme + plan yürütücü) yazmaktır.
2. **K1 (7. hafta, "çalışan platform") kilometre taşı kaçırılmamalı.** Çözüm: 6–7. haftada komut kutusunu da içeren **minimal Streamlit arayüzü** çıkarmak. Böylece K1'de danışmana platform + komut anlamanın ilk sürümü birlikte gösterilir.
3. Sıra değişikliğini bir sonraki danışman görüşmesinde kısaca belirtin (gerekçe: projenin özgün katkısı yöntem kısmı; risk tablosundaki "yönteme zaman kalmaması" riskini azaltır).

---

## 1. Hedef mimari

```
turkce_veri_asistani/
├── data/            # Veri katmanı
│   ├── loader.py        # CSV/XLSX okuma, kodlama (UTF-8 / cp1254) ve ayraç tespiti
│   ├── profiler.py      # Tip, eksik oran, benzersiz sayı, temel istatistik
│   └── executor.py      # Analiz planı (JSON) → pandas işlemleri
├── nlu/             # Türkçe komut anlama (projenin özgün kısmı)
│   ├── normalizer.py    # Türkçe küçük harf, noktalama, sayı/tarih ayrıştırma
│   ├── stemmer.py       # Kurallı ek ayırıcı
│   ├── column_matcher.py# n-gram benzerliği + eşanlam sözlüğü
│   ├── roles.py         # ölçü / boyut / zaman / kimlik rolü
│   ├── intent.py        # n-gram + lojistik regresyon + kurallar
│   ├── planner.py       # Bileşenleri birleştirip plan üretir
│   ├── validator.py     # Geçerlilik denetimi + otomatik düzeltme/uyarı
│   └── explain.py       # Planı Türkçe cümleye çevirir (İG-8)
├── viz/
│   ├── chart_selector.py# Kurallı grafik seçimi (İG-11)
│   └── charts.py        # Plotly grafikleri
├── app/
│   └── streamlit_app.py # Arayüz
├── eval/            # Deney düzeneği
│   ├── datasets/        # ≥ 8 veri kümesi
│   ├── commands/        # ≥ 400 etiketli komut (JSONL)
│   ├── baselines/       # B1, B2, B3
│   ├── metrics.py
│   └── run_experiments.py
├── resources/       # eşanlam sözlüğü, ek listesi, kalıp kelimeler
└── tests/
```

### Ara gösterim: Analiz Planı (her şeyin sözleşmesi)

İlk hafta sabitlenmeli. NLU, yürütücü, grafik ve deneyler bu şemaya göre konuşur.

```json
{
  "islem": "toplam",              // toplam | ortalama | sayim | min | maks | dagilim | egilim | liste | iliski
  "olcu": "satis_tutari",         // sayısal sütun ya da null (sayım için); dağılım grafiğinde Y
  "olcu2": null,                  // yalnızca "iliski": ikinci sayısal sütun, dağılım grafiğinde X
  "boyut": "bolge",               // gruplama sütunu ya da null
  "zaman": {"sutun": "tarih", "periyot": "ay"},   // ya da null
  "filtreler": [{"sutun": "yil", "op": "==", "deger": 2024}],
  "siralama": {"yon": "azalan", "n": 5},          // ya da null; "ilk N" de bununla ifade edilir
  "grafik": "sutun",              // sutun | cizgi | pasta | dagilim | histogram | tablo | sayi
  "guven": 0.82,
  "uyarilar": []
}
```

---

## 2. Fazlar

### Faz 0 — Temel ve veri çekirdeği · **Hafta 1–2**
Amaç: NLU'nun üzerinde çalışacağı zemin. Arayüz yok.

- [ ] Literatür notları: NL4DV, nvBench/NL2VIS, Eviza, Mackinlay, Sherlock, Zemberek (1–2 sayfalık özet; rapora girecek)
- [x] Python ortamı (`venv`), `requirements.txt` (pandas, openpyxl, plotly, streamlit, scikit-learn, pytest), GitHub uzak deposu
- [x] **Analiz planı JSON şemasını** sabitle (`nlu/schema.py`, dataclass veya JSON Schema)
- [x] `loader.py`: CSV/XLSX, UTF-8 / Windows-1254 tespiti, ayraç tespiti, başlık satırı tespiti, anlaşılır hata mesajları (İG-1)
- [x] `profiler.py`: sütun başına tip, eksik oranı, benzersiz sayısı, temel istatistik (İG-2)
- [x] `executor.py`: plan → pandas (filtre, grupla, topla/ortalama/sayım/min/maks, sırala, ilk N, aylık/yıllık özet) (İG-4)
- [x] Executor için birim testleri: her işlem pandas ile çapraz kontrol
- [ ] İlk 3 örnek veri kümesi (satış, eğitim, sağlık) — Türkçe başlıklı

**Çıktı:** `plan → sonuç tablosu` uçtan uca çalışıyor (plan elle yazılıyor).

---

### Faz 1 — Türkçe komut anlama hattı · **Hafta 2–6**
Projenin kalbi. Her adım ayrı modül; her biri ayrı ayrı kapatılabilir olmalı (ablasyon için şart).

#### 1a. Normalizasyon ve gövdeleyici (Hafta 2–3)
- [ ] Türkçe küçük harf: `I→ı`, `İ→i` (Python `str.lower()` yanlış yapar, kendi fonksiyonunu yaz)
- [ ] Noktalama ve kesme işareti: `2024'te`, `İstanbul'daki` → kök + ek
- [ ] Sayı ifadeleri: "ilk 5", "en çok 10", "beş" → 5
- [ ] Tarih ifadeleri: "2024'te", "son 3 ay", "geçen yıl", "ocak ayında", "2023-2024 arası"
- [ ] Kurallı ek ayırıcı: çoğul (-lar/-ler), iyelik (-ı/-i/-sı/-si), hâl ekleri (-a/-e, -da/-de, -dan/-den, -ın/-in, -nın/-nin), -ki, "göre" kalıbı. Ünlü uyumu ve kaynaştırma harfleri (y, n, s) dahil
- [ ] Test: "satışların → satış", "bölgeye → bölge", "aylara → ay", "müşterilerin → müşteri"

#### 1b. Sütun ifadesi eşleştirme (Hafta 3–4) — İG-9
- [ ] Sütun adlarını da normalize et (`Satış_Tutarı`, `satis tutari`, `SatisTutari` aynı şeye dönmeli; ASCII-katlama: ş→s, ğ→g…)
- [ ] Komutta 1–3 kelimelik n-gram adaylarını çıkar
- [ ] Puan = karakter 3-gram benzerliği (Jaccard/cosine) + eşanlam sözlüğü eşleşmesi + tam kök eşleşmesi bonusu
- [ ] `resources/esanlam.json`: ciro↔gelir↔satış tutarı, şehir↔il, adet↔miktar…
- [ ] Değer eşleştirme: "İstanbul'daki" → `sehir == "İstanbul"` (kategorik sütun değerlerinde arama → filtre)
- [ ] Eşik + belirsizlik: iki aday yakınsa alternatifleri döndür (İG-12)

#### 1c. Anlamsal sütun rolü (Hafta 4) 
- [ ] Kurallar: sayısal + yüksek benzersizlik → ölçü; düşük kardinalite → boyut; tarih ayrıştırılabilir → zaman; her satırda benzersiz + ad ipucu (`id`, `no`, `kod`) → kimlik
- [ ] Ad ipuçları: "yıl", "ay", "tarih" → zaman; "no", "kod", "tc" → kimlik
- [ ] Tuzak testleri: sayısal posta kodu, yıl sütunu (sayı ama zaman/boyut), 1–5 puan sütunu

#### 1d. Niyet/işlem çıkarımı (Hafta 4–5)
- [ ] Önce kurallar: "toplam", "ortalama", "kaç tane", "en çok/en yüksek", "dağılım", "zamanla/aylık/eğilim", "karşılaştır"
- [ ] Sonra sınıflandırıcı: karakter n-gram TF-IDF + `LogisticRegression` (scikit-learn), şablon komutlarla eğit
- [ ] Birleştirme: güçlü kural eşleşmesi varsa kural, yoksa sınıflandırıcı; ikisinin güveni plana yazılır
- [ ] Grafik türü açıkça söylenmişse ("pasta grafikte", "çizgi ile") yakala → plana zorunlu grafik olarak yaz

#### 1e. Plan üretimi, geçerlilik, açıklama (Hafta 5–6) — İG-8, İG-10
- [ ] `planner.py`: tüm parçaları JSON plana birleştir
- [ ] `validator.py` kuralları:
  - kategorik/kimlik sütunun ortalaması/toplamı alınamaz → sayım öner
  - eğilim istendi ama zaman sütunu yok → uyarı
  - pasta grafik + 12'den fazla kategori → sütun grafiğe düşür
  - filtre değeri sütunda yok → en yakın değeri öner
- [ ] `explain.py`: "Bölgeye göre gruplandı, satış tutarı toplandı, 2024 yılı filtrelendi."
- [ ] `chart_selector.py` (kurallı, Mackinlay tarzı):

| İşlem / roller | Grafik |
|---|---|
| boyut + ölçü toplam/ortalama | sütun |
| zaman + ölçü (eğilim) | çizgi |
| boyut payı, ≤ 6–8 kategori | pasta |
| ölçü + ölçü (`iliski`: olcu2 → X, olcu → Y) | dağılım |
| tek ölçü dağılımı | histogram |
| tek sayı sonucu | sayı kartı |
| ilk N / liste | tablo veya yatay sütun |

**K2'nin erken sürümü:** `python -m nlu "Bölgelere göre toplam satışları göster" veri.csv` komut satırından doğru plan + sonuç üretiyor.

---

### Faz 2 — Komut veri kümesi ve değerlendirme · **Hafta 3–12** (paralel yürür)
Risk tablosundaki en yüksek risk bu; **3. haftada başla**, sona bırakma.

- [ ] Etiketleme kılavuzu (1 sayfa): bir komutun beklenen planı nasıl yazılır, belirsiz komut nasıl işaretlenir
- [ ] ≥ 8 veri kümesi: satış, eğitim, sağlık, ulaşım, enerji, nüfus (TÜİK/açık veri), spor, e-ticaret
- [ ] Komut üretimi (hedef ≥ 400, ideal ~600):
  - şablonlarla üretilen (~%50): `"{boyut}lara göre {islem} {olcu}"` + ek çekimleri
  - elle yazılan (~%30)
  - arkadaşlardan toplanan gerçek komutlar (~%20) — kısa bir Google Form ile
- [ ] Format: `eval/commands/*.jsonl` → `{"veri": "...", "komut": "...", "beklenen_plan": {...}, "belirsiz": false}`
- [ ] **Eğitim/test ayrımı veri kümesine göre** (test veri kümeleri eğitimde hiç görülmemeli)
- [ ] Baseline'lar:
  - **B1** anahtar kelime tabanlı basit kural sistemi
  - **B2** ek temizleme olmadan doğrudan dize benzerliği ile sütun eşleştirme
  - **B3** yalnızca sınıflandırıcı, geçerlilik denetimi yok
- [ ] `metrics.py`: niyet doğruluğu, sütun eşleştirme P/R/F1, tam plan eşleşmesi, yürütme doğruluğu, uygun grafik oranı, yanıt süresi
- [ ] Ablasyon: `--no-normalize`, `--no-roles`, `--no-validator` bayrakları
- [ ] Hata analizi: yanlış örnekleri kategorize et (ek hatası, eşanlam eksik, belirsizlik, tarih) → kuralları iyileştir → tekrar ölç
- [ ] Belirsiz komutları ayrı alt küme olarak raporla
- [ ] **Veri toplarken kontrol et:** profilde `tarih_olabilir` uyarısı veren bir sütun çıkarsa kısıtlı karışık
      biçim desteği ekle: önce belirsiz olmayan biçimler (`2024-03-15`, Excel tarih hücresi), belirsiz olanlara
      sütunun tamamında tek bir gün/ay kuralı. Satır satır farklı gün/ay yorumu yapılmayacak (sessiz hata riski).

**Hedefler:** sütun eşleştirme F1 ≥ %85 (İG-9) · uygun grafik ≥ %80 (İG-11) · 10.000 satırda < 3 sn

---

### Faz 3 — Görselleştirme ve arayüz · **Hafta 6–11**

#### 3a. Minimal arayüz — K1 için (Hafta 6–7)
- [ ] Streamlit: dosya yükle → profil tablosu → komut kutusu → plan açıklaması → grafik/tablo/sayı
- [ ] Arayüz metinlerinin tamamı Türkçe
- [ ] `st.cache_data` ile yükleme/profil önbelleği

#### 3b. Görselleştirme paneli (Hafta 7–9)
- [ ] Plotly ile 5 grafik türü: sütun, çizgi, pasta, dağılım, histogram + tablo + sayı kartı (İG-5)
- [ ] Otomatik özet paneli: yüklemeden sonra ≥ 3 anlamlı grafik (rol tespitini yeniden kullan) (İG-3)
- [ ] Manuel mod: kullanıcı grafik türü, X/Y ekseni, filtre, gruplama seçer (İG-4, İG-5)
- [ ] Türkçe sayı/tarih biçimi (1.234,56 · "Ocak 2024"), eksen başlıkları Türkçe
- [ ] Dışa aktarma: grafik PNG (`kaleido`), tablo CSV (İG-6)

#### 3c. Komut + görselleştirme entegrasyonu (Hafta 9–11) — İG-7, İG-12
- [ ] Plan düzenleme paneli: sütun / işlem / grafik açılır menülerle değiştir → yeniden çalıştır
- [ ] Belirsizlikte alternatif planları "Bunu mu demek istediniz?" olarak göster
- [ ] Doğrulayıcı uyarılarını görünür kıl
- [ ] Komut geçmişi (oturum içi)
- [ ] Örnek komut önerileri (yeni kullanıcı için, kullanılabilirlik hedefi)

---

### Faz 4 — Kullanıcı testi, rapor, sunum · **Hafta 11–14**
- [ ] 3–5 kişiyle kullanıcı testi: yardım almadan ilk analiz yapabiliyor mu? Gözlem notları
- [ ] Performans ölçümü: 10.000 ve 50.000 satırlık dosyalarla
- [ ] Final raporu: giriş, literatür, yöntem (pipeline şeması), deney düzeneği, sonuç tabloları (baseline + ablasyon), hata analizi, sınırlılıklar
- [ ] Sunum + canlı demo senaryosu (yedek olarak ekran kaydı)

---

## 3. Takvim özeti

| Hafta | Ana iş | Paralel iş | Kilometre taşı |
|---|---|---|---|
| 1 | Ortam, literatür, plan şeması | — | |
| 2 | Loader, profiler, executor | Normalizer başlangıç | |
| 3 | Normalizasyon + gövdeleyici | Etiketleme kılavuzu, veri kümeleri | |
| 4 | Sütun eşleştirme, rol tespiti | Şablon komut üretimi | |
| 5 | Niyet çıkarımı, sınıflandırıcı | Elle komut yazımı | |
| 6 | Planner, validator, grafik seçici | Minimal Streamlit | |
| 7 | Bütünleştirme + test | Komut toplama (form) | **K1:** çalışan platform + komut |
| 8 | Görselleştirme paneli | Baseline B1–B3 | |
| 9 | Manuel mod, dışa aktarma | Metrikler, deney betiği | |
| 10 | Plan düzenleme / alternatifler | İlk deney turu | **K2:** yöntemin tam sürümü |
| 11 | Hata analizi → iyileştirme | Ablasyon | |
| 12 | Son deney turu | Kullanıcı testi | **K3:** deney sonuçları |
| 13 | Rapor yazımı | Hata düzeltmeleri | |
| 14 | Rapor + sunum | Demo provası | **K4:** final |

Danışman görüşmeleri: 2, 4, 6, 8, 10, 12. haftalar (iki haftada bir).

---

## 4. Kurallar ve kısıtlar (her fazda geçerli)

- **LLM/ücretli API yok**, her şey yerelde çalışır; veri dışarı gönderilmez.
- Her NLU bileşeni bağımsız modül + açma/kapama bayrağı (ablasyon için).
- Her modül için `pytest` testi; özellikle gövdeleyici ve executor.
- Git: küçük ve sık commit, haftalık `main`'e birleştirme, GitHub'a push (yedek).
- Kural sözlükleri (`resources/`) kodla değil veri dosyasıyla tutulur → hata analizinde hızlı güncelleme.

## 5. Hemen başlanacak ilk adımlar

1. `venv` + `requirements.txt` + klasör iskeleti
2. `nlu/schema.py` — analiz planı şeması
3. `data/loader.py` + `data/profiler.py` + bir örnek Türkçe CSV
4. `nlu/normalizer.py` — Türkçe küçük harf ve ek ayırıcı + testleri
