# Türkçe Veri Asistanı — Yol Haritası

> **Proje:** Türkçe Doğal Dil Komutlarıyla Veri Analizi ve Görselleştirme Platformu
> **Kaynak:** Mühendislik Tasarımı Proje Planı (KTÜ, 2026-2027 Güz) · Danışman: Prof. Dr. Murat Ekinci
> **Sıralama kararı:** Önce **Türkçe komut anlama sistemi**, ardından **görselleştirme/arayüz**.

## ⭐ Dönem planı (karar: 2026-12-06)

Danışman bu dönem tam sürüm beklemiyor. **Görselleştirme ve arayüz (Faz 3) 2. döneme** kaldı; bu dönem komut
anlama **ölçerek** iyileştirilecek. Dönem sonunda **demo** (komut satırı uçtan uca çalışıyor: komut → plan →
Türkçe açıklama → sonuç tablosu; grafik türü seçiliyor ama çizilmiyor).

1. ✅ Ölçüm düzeneği: `eval/metrics.py` + `eval/run_experiments.py` (2026-12-06). Kararlar: 1a ana ölçü yalnız
   çalıştırılan plan + ayrıca "ilk 3 seçenekte doğru" (H4) · 2a tam plan grafik hariç, grafik ayrı · 3a ayrıca
   yürütme doğruluğu (sonuç tablosu aynı). Kilitli dosyalar yalnız `--kilitli-olcum` ile çalışır. Ablasyon
   `--no-case-roles` adil hale getirildi: zaman ifadeleri (1a) kalır, yalnız 1c'nin ek ayrımları kapanır
2. ✅ Geliştirme kümesi (2026-12-06): şablon 191 (`sablon_uret.py`) + elle 163 (`elle_yazilan.py`, planlar sistem
   çalıştırılmadan yazıldı; kullanıcı kontrolü yapılmadı, raporda belirtilecek) + forum (sonra). 2 görülmemiş veri
   kümesi (`uret_yeni.py`: ayakkabı, kafe). **İlk ölçüm, düzeltmeden önce** (`eval/results/2026-12-06_*_ilk.md`):
   şablon tam plan 157/191 (%82,2) · elle 72/151 (%47,7), anlamamalı 6/12 · elle, görülmüş 8 veri 64/125 (%51,2)
   · **görülmemiş veri (ayakkabı + kafe) 14/38 (%36,8)**: bu sayı genelleme sonucu olarak raporda kalır
   · **kullanıcının yazdığı 27 komut, 5 görülmemiş veri** (`kullanici_yazilan.py`; ham: `kullanici_komutlari.txt`;
   planları kullanıcı onayladı): tam plan **1/22 (%4,5)**, anlamamalı 0/5. 5 komut şemanın dışında (iki tarih farkı,
   boş hücre, iki boyut, grup sonrası filtre): 2. dönem için şema genişletme adayı
3. Ölç → hata analizi → düzelt → tekrar ölç. Düzeltme günlüğü (doğru sayısı; şablon/191 · elle/163 · kullanıcı/27,
   anlamamalılar dahil; her adımda bozulan komutlar sayılır):
   - başlangıç: 157 · 78 · 1
   - D1 sıralama (tekil/çoğul + "hangi" → ilk 1; gruplamasız "en pahalı 5" → satır listesi; gruplamayla
     "listele" = göster; sıralamasız listede ölçü yok; "en uzun/kısa/pahalı/ucuz", "daha çok" + hangi):
     163 · 86 · 5, bozulan 0
   - D2 eşik + olumsuzluk ("üstü/üzeri/altında/aşan/geçen", "ve üzeri" ≥, "en az N" ≥, "en fazla N" ≤, birim
     araya girebilir; "100 bin" → 100000; "hariç/dışında/olmayan" ≠; olumsuz fiil + iki kelimelik değer ≠,
     Karar a): 163 · 93 · 5, bozulan 0
   - D3 sütun adı parçası (zaman ifadesindeki kelime sütun rolü almaz; tek başına niteleyici eşleşme rol almaz,
     istisna: ölçü sütunu, yan yana parçalar, "göre/bazında/her X", "5 müze"/"alan müze"; belirsiz baş kelimeyi
     komşu niteleyici çözer; tarih seçiminde alternatif sütunlar, Karar a): 168 · 98 · 6, bozulan 0
   - D4 İngilizce sütun adları (`resources/ingilizce.json`, 119 kelime + kısaltmalar; dış hata analizi
     paketinden taşındı, KS 1; büyük "I" düzeltmesi eklendi; ablasyon `--no-english`): 189 · 106 · 6, bozulan 0.
     Not: sözlük raylı sistem sütunlarına bakılarak başlatıldı; gerçek etkisi için görülmemiş, İngilizce adlı
     bir veri kümesi gerekir.
   - D5 eş anlam ve "kaç" (dış paket KS 3): iki yönlü eş anlam ("ciro" -> tutar (₺)); "kaç adet/çift/yolcu"
     ve sayılabilir ölçü + "sayısı" toplamdır; "satılan" adet ölçüsünü söyler (`fiil_olculeri.json`); "kaç kişi"
     + tek adsız ölçü (Değer) toplamdır. Paketin hatası düzeltildi: eş anlam başlığı ("satış adedi") bütün
     olarak aranır: 189 · 116 · 7, bozulan 0
   - D6 kapsam denetimi (`nlu/kapsam.py`, dış paket KS 6; ablasyon `--no-scope`): veri değiştirme ("sil",
     "güncelle") ve tahmin ("yarın", "önümüzdeki", "-ecek") istekleri durdurulur. Veride olmayan özel ad
     **Karar 6b**: durdurulmaz, uyarıyla yanıtlanır (verideyse filtre olur): 189 · 118 · 7, bozulan 0
   - D7 sayıyla değer filtresi (dış paket KS 7): "10. sınıflar" / "sınıfı 9 olan" / "42 numara" -> ==, sayı
     verideki değerlerden olmalı ("5 şehir" filtre değil); "1990 doğumlu" -> yil==. Ayrıca D3 düzeltildi: anlam
     modeli açıkken niteleyiciye eklenen anlam kanıtı kuralı atlatıyordu (anlam kanıtı niteleyici gibi sayılır);
     yeni istisnalar "hangi X" ve cümle başında niteleyicisiz çoğul ilgi ("Müzelerin ..."): 189 · 126 · 9, bozulan 0
   - D8–D11 (dış paketin kalan parçaları, KS 4/5/8/9/10/11): yıl içi dönem ve ay aralığı `ay_in`, ay/yıl
     koşulları birleşir (`yil_in`); olay sözlüğü tarih sütununu seçer ("ayrılan" -> AyrilisTarihi, tarihsiz
     kullanımda `dolu`; başka sütunun adındaki kelime olay sayılmaz: "Taburcu şekli"); tarih sütunu yalnız açık
     gruplama ipucuyla eksen olur; değer takma adları ("kız" -> K), iyeliksiz/-lı'sız değer ("Yemek kartıyla",
     "özel sigortalı"), çoklu hariç `not in`; ilişki için iki sayısal yoksa en yakın analiz, `planla` çökmez;
     yoğun ölçü (fiyat, puan, yaş, maaş, izin) işlem söylenmezse ortalama: 189 · 133 · 10, bozulan 0
   - D12 hata analizi 2. tur: işlem yok + eşik + gruplama yok -> satır listesi; üstünlük sıfatı ölçüyü söyler
     (`ustunluk.json`; "başarılı" çıkarıldı); kimlik sütunu yalnız ad parçasıyla anıldıysa gruplanmaz; tek yıl +
     ardışık aylar -> `arasi`; mevsimler -> ay listesi, sayısal Ay sütununda `in`; "toplam kaç" sayımdır; "tercih
     edilen" adet; desteklenmeyen oran/yüzde ve "kaç farklı" anlaşılmadı (kapsam); kategorik dağılımda ölçü yok;
     "-dıkça" ilişki. **Karar değişikliği:** "satış sayısı" artık Satış Adedi'nin eş anlamlısı değil, sayım
     (etiket kuralına uyuldu; eski test güncellendi): 191 · 147 · 11, bozulan 0
   - **Etiket değişikliği (2026-12-07, karar 3a):** üstünlük sorularında Y grupsa yoğun ölçünün ortalaması + ilk 1
     (`eval/commands/README.md`). Gerekçe: aynı kalıba iki etiket verilmişti ("Çay fiyatı en ucuz olan kafe" min,
     "en az ücret alan firma" ortalama); hiçbir genel kural ikisini birden tutturamaz. Değişen: kullanıcı satır 8
     (min -> ortalama), elle satır 81 "Haftalık ders saati en fazla olan ders" (maks -> ortalama). Tam plan
     değişmedi (elle 136, kullanıcı 11); elle ilk 3: 137 -> 138
   - **Etiket değişikliği (2026-12-07, karar 3b):** "satan / satılan" her zaman adet. Değişen: elle "Nisan ayında en çok
     satan şube" (belirsiz, beklenen tutar -> adet, belirsiz değil). Karar 1a: süre ve saat yoğun ölçü
     (`sutun_rolleri.json`): düzelen 1 ("Haftalık ders saati en fazla olan ders"), bozulan 0
   - **0. adım, açıklanamayan kelime sayacı** (`nlu/aciklama.py`, `resources/komut_kelimeleri.txt`): sütun/değer,
     zaman, rol ipucuna bağlanmayan, bilinen komut kelimesi olmayan kelimeler. Güven puanından iyi ayırıyor
     (kullanıcı: ≤1 eşiği 17 cevap %58.8, 1 doğru kaybı, anlamamalı 5/5; güven ≥0.45: 7 cevap %42.9, 8 kayıp)
   - **1. grup, "en / hangi" soruları** (2026-12-07): A süre/saat yoğun; B hedef satırın kendisi ("tek seferde",
     "evin ilçe ve ısınma türü": gösterilecek sütun, gruplama değil); C "en çok + sütun olmayan ad" sayım
     (birleşik fiil, tek genel ölçü ve sayılabilir ölçü anılınca uygulanmaz); D yer/kurum adı ("kafe", "pastane")
     KeNet'ten (`resources/yer_kurum.txt`, `eval/anlam/yer_kurum_uret.py`) tablonun yer sütununa, diğer
     kategorikler seçenek, ilgi ekli yer adı hedef değil; E ilk N'de eşitler gösterilir (yürütücü).
     Düzelen 4, bozulan 0 (şablon 191 · elle 139 · kullanıcı 14). Her kural 2 veri kümesinde test edildi
     (`tests/test_ustunluk_kurallari.py`); yama testi B'de ikinci veri kümesinde yakaladı (kimlik sütunu)
   - **5. grup, desteklenmeyen kısım** (2026-12-07, `nlu/kapsam.py` kismen_desteksiz): "aynı / tekrar eden",
     grup düzeyinde olumsuzluk (değer + "bulunmayan/olmayan" + hemen ardından başka bir gruplanabilir sütun;
     satır düzeyi "tatlı olmayan satışlar" desteklenir), iki tarih arası süre (süre sütunu yok, ≥2 tarih) ->
     kısmen anlaşıldı: "Şunu anladım: …; 'aynı yaştaki' kısmını anlayamadım", kısmi plan yalnız `--kismi` ile ve
     uyarıyla. Kapsam reddi modele gitmez. Açıklanamayan kelime eşiği `Ayarlar.red_esigi` (kapalı; seçimi
     aşağıda). Düzelen 4 (kullanıcı kümesi; tanımı bu komutlardan çıktı, kanıt değil), bozulan 0 ·
     `tests/test_kismi_anlama.py` her yapıyı ikinci veri kümesinde sınar
   - **2. grup, değerin bir kısmı** (2026-12-07, `nlu/deger_parcalari.py`): değerler parçalara ayrılır (boşluk,
     noktalama, harf-rakam sınırı; iki tarafta da kök: "Binası" = "binaları"); bağlanmamış ardışık kelimeler bir
     değerde art arda geçerse filtre ("Ar-Ge", "M2" -> M2-YENIKAPI-…, "2+1", "Güz" -> 2024-2025 Güz). Birden çok
     değere uyarsa hepsi `in`, tek tek değerler seçenek. Eşleşmeyenler: işlev/işlem kelimesi, sayılan varlık
     (ziyaretçi, yolcu), iyelik ekli tür adı ("kargosu"), "en + sıfat"tan sonraki hedef ad, yalnız rakam (değerin
     tamamı değilse), tek harf, değerlerin yarısından çoğunda geçen parça. Tarih sütunu yoksa mevsim/ay adı
     değerdir. 381 komut: düzelen 4, bozulan 0, seçenekli komut 55 -> 56 (bu 4 + "Gazhane" tasarımda
     kullanıldı, kanıt değil). İlk denemede 8 bozulma vardı (ziyaretçi, kargo, "en ucuz kargo şirketi"); son 4
     kural bunlara bakılarak eklendi, "bozulan 0" sağlamlık kanıtı değildir. Bilinen hata: "Gazhane" etikette 4,
     sistemde 5 değer ("Yedikule Gazhane Hangar" de geçiyor); bunun için kural eklenmeyecek
   - **3. grup, iki sütunda aynı tür değer** (2026-12-07): değerleri örtüşen (kesişim küçüğün en az yarısı) ve adı
     kaynak/hedef söyleyen iki sütun yön çiftidir (`resources/yon.json`: çıkış, kalkış, gönderen / varış, alıcı;
     origin / destination). Hâl eki yönü seçer: "-dan/-den" kaynak, "-a/-e" hedef; "X-Y arası" X kaynak, Y hedef,
     ters yön seçenek; "her iki yön / gidiş dönüş" kısmen anlaşıldı (karar 2b). Bulunma ("Trabzon'daki") yön
     söylemez. 381 komut: düzelen 1 ("istanbul-trabzon arası", tasarımda kullanıldı), bozulan 0. Yan düzeltme
     (Grup 2): "[ad] sayısı"ndaki ad değer olmaz ("kargo sayısı" "Hızlı Kargo" değil; geliştirme dışında
     denenirken görüldü). `tests/test_yon.py`: kargo + İngilizce adlı uçuş tablosu
   - **Soru azaltma** (karar 2026-12-07): 381 komutta 56 sorunun 36'sı gereksizdi (ilk plan doğru, komut
     etikette belirsiz değil); 31'i Karar 1b'nin işlem seçeneklerinden. (1) Karar 1b değişti: işlem söylenmemişse
     soru yok; toplanabilir ölçü toplanır, yoğun ölçünün ortalaması alınır ve uyarılır. (2) Tarih sütunu seçimi
     tablo için hatırlanır (`Planlayici.secenek_secildi`, CLI'da seçenek numarası); komutta sütun adı ya da olay
     geçerse o sütun. (3) "[ad] sayısı" kuralı daraltıldı: yalnız kurum/yer türü adı değer olmaz ("kargo
     sayısı"); "kombi sayısı" değerdir (Grup 3'te eklenen kural emlakta kombili evleri saymıyordu). Sonuç: ilk
     planda doğru 360 -> 360, seçeneklerle ulaşılabilir 361 -> 361, soru 56 -> 13, gereksiz 36 -> 7. Etikette
     belirsiz 18 komuttan 11'inde artık soru yok (önce işlem sorusu soruluyordu; 10'unda ilk plan etiketle aynı,
     birinde -bahşiş eğilimi- doğru plan önce de seçeneklerde değildi). Karar (a ile b arası): soru yok, ilk
     plan çalışır; işlem varsayılanla seçildiyse sonucun altında tek tıklık görünüm ("Satır sayısına göre gör" /
     "Toplamına göre gör"; `PlanSonucu.gorunumler`). Ölçümde "soru" değil "alternatif" sayılır; "ilk 2'de doğru"
     = ana plan + ilk seçenek ya da görünüm. 381 komut: soru 13, alternatif 43, ilk 2'de doğru 361 -> 361;
     belirsiz etiketli komutlardan soru ya da alternatif sunulan 14 -> 14. Etiketler değişmedi
   - **Dondurmadan önce (karar 2026-12-07):** sunum senaryosunda bellek ölçümü (Gemma sunucusu + Streamlit +
     tarayıcı aynı anda; 16 GB makinede arka plan işleri bellek yetersizliğinden iki kez kapatıldı). Ölçüldü
     (2026-12-07, `eval/results/2026-12-07_kademeli381/bellek*.csv`, kademeli ölçüm sürerken): GPU 3,3/6 GB
     (model tamamen GPU'da), llama-server 2,6–3,2 GB çalışan / 4,5 GB ayrılmış, Streamlit (taslak) ~0,1 GB,
     Chrome (23 süreç, diğer sekmeler dahil) 1,9–3,4 GB, boş RAM 0,3–2,2 GB, ayrılmış bellek 27,9–29,6 / 30,7 GB
     sınır: sığıyor ama pay dar. Bağlam 4096'nın altına inemez (en uzun istem 2709 + cevap 400 jeton). Arayüz
     Faz 3'te bitince ölçüm tekrarlanır. **Sunum günü listesi:** tarayıcıda yalnız uygulama sekmesi; `mysqld`
     kapalı (~0,6 GB); Claude ve diğer uygulamalar kapalı; sığmazsa yedek `python -m nlu.model_sunucu --qwen`
   Ölç → hata analizi → düzelt → tekrar ölç (bekleyen iyileştirmeler: "1000 üzeri", ay aralığı, iki yönlü eş
   anlam, İngilizce sütun adları, τ, TF-IDF sınıflandırıcı)
4. Baseline B1–B3 + ablasyonlar → H1–H4 tabloları
   - **Melez yol (karar 2026-12-06):** kurallar iskelet, öğrenebilen parçalara model. İlk parça işlem
     sınıflandırıcısı (`nlu/siniflandirici.py`, TF-IDF + lojistik regresyon; eğitim kümesi
     `eval/egitim/islem_uret.py`, 3536 örnek, geliştirme komutları çıkarıldı). Kural işlem bulamazsa ve güven
     ≥ 0.6 ise tahmin kullanılır; sıralama/üstünlük varsa devreye girmez ("en çok" maks değil). Geliştirme
     kümesinde 1 komutta devreye giriyor, bozulan 0 (kurallar zaten kapsıyor; yararı yeni söyleyişlerde ölçülecek).
   - B3 (`--b3`: işlem yalnız sınıflandırıcıdan, denetim yok): tam plan %77.2, çalışmayan plan 9 (tam sistem 0)
   - Ablasyonlar (geliştirme, 364 komut, tam sistem %92.9): `--no-roles` %77.7 · `--no-case-roles` %81.6 ·
     `--no-english` %84.9 · `--no-validator` %90.7 (çalışmayan plan 4) · `--no-anlam` %92.9 (katkı yok: kurallar
     artık kapsıyor; kilitli kümede yeniden bakılacak) · `--no-scope` %92.9 (anlamamalı %64.7 -> %41.2)
   - B1 (`--b1`, `eval/baselines/b1.py`; karar 2026-12-07: 1b basit değer/yıl filtresi var, 2a nlu/ kullanılmaz):
     geliştirme 364 komutta tam plan 49 (%13.5), tam sistem 338 (%92.9). Tablo:
     `eval/results/2026-12-07_baseline_B1_B3.md`. Başlıca hata: ekli sütun adı ("kategorilerine" ↔ "Kategorisi").
   - Sonraki: B2 (eksiz eşleştirme) + sütun F1, H1–H4 tabloları `eval/results/`
   - **Kademeli yerel model (2026-12-07, K3b):** `nlu/kademeli.py`; açıklanamayan kelime varsa Gemma-4-E4B
     (`python -m nlu.model_sunucu`) çağrılır, kural planı ilk plan kalır, modelin farklı planı denetimlerden
     geçerse seçenek olur; sunucu yoksa yalnız kurallar. Model seçimi: `eval/results/2026-12-07_model_secimi/OZET.md`.
     Geliştirme kümesinde elenen sorular Katkı 1'e kanıt sayılmaz (kurallar ve istem bu kümeye bakılarak yazıldı).
     Karar 2026-12-07: kurallar hiç plan bulamadıysa model çağrılmaz. 381 komutluk ilk tam ölçümde
     (`eval/results/2026-12-07_kademeli381/`) bu yolla sunulan 7 model seçeneğinin hepsi anlamamalı komutlardaydı
     ("merhaba", "asdfgh"; şemaya bağlı model her girdiye plan uydurur), yararlı 6 seçeneğin hepsinde kural planı
     vardı. Kural bu ölçüme bakılarak seçildi; geliştirme verisinde kanıt sayılmaz
   - **Taze tur ölçüm planı (karar 2026-12-07):** rapora girecek her şey (kalan hata grupları 5, 2, 3 dahil) bitince
     sistem dondurulur (commit), sonra sanal kullanıcı akışı ve taze tur. Taze turda ölçülecek satırlar: yalnız
     kurallar · yalnız model · kademeli; modele giden komutlarda "önce kural" ve "önce model" sıraları ayrı;
     kademeli düzende denetim açık / kapalı (hâl eki denetimi Katkı 1'in kanıtı buradan gelir). "İlk 2'de doğru"
     kullanıcının doğru seçeneği seçtiğini varsayar, raporda yazılır. Turdan sonra yapılan düzeltmeler o turun
     sayılarını değiştirmez (sayılar dondurulmuş commit'le alınır). Ölçüm betiği `eval/taze_tur.py` (bütün satırlar
     tek model kaydından; DONDURMA.md). **Dondurma: 2026-12-07, etiket `dondurma-2026-12-07`.**
   - **Taze tur dosyası (karar 2026-12-07):** veri `eval/datasets/taze/` klasörüne, komutlar ve etiketler
     `eval/commands/taze_tur.jsonl`'e (geliştirme kümeleriyle aynı JSONL biçimi: `veri` = "taze/<dosya>",
     `komut`, `beklenen_plan`; isteğe bağlı `anlamamali`, `belirsiz` + `alternatif_planlar`). Etiketleri kullanıcı
     yazar, sistem komutları görmeden; düz Türkçe beklenen sonuç ayrı tutulabilir, plana çevirme sistem
     çalışmadan önce yapılır (`python -m nlu <veri> --plan '{...}'` ile denetlenir). Geliştirici (Claude) bu
     dosyaları açmaz: okumaz, yazdırmaz, aramalara katmaz (`eval/datasets/taze/` ve `taze*` arama dışı).
     Ölçüm yalnız `--taze-tur` bayrağıyla çalışır (adında "taze" geçen dosya bayraksız reddedilir;
     `run_experiments --hatalar` ve `llm_deneme` taze dosyada çalışmaz): ekrana yalnız özet tablolar, komut başına
     ham kayıt `eval/results/<tarih>_taze_tur/` klasörüne yazılır ve tur kapanıp sayılar kaydedilene kadar
     geliştirici tarafından açılmaz. Tur kapandıktan sonra hata analizi yapılabilir (2. dönem işi); o andan
     itibaren küme "görülmüş" sayılır.
   - **Reddetme eşiği (Grup 5, karar 2026-12-07):** açıklanamayan kelime eşiği, maliyeti en düşük olan seçilir:
     yanlış cevap 2, cevaplanabilir komutu reddetmek 1, doğru cevap ve anlamamalıyı reddetmek 0 (anlamamalıya cevap
     yanlış sayılır). Kademeli sistemin tamamıyla (Grup 5, 2, 3 bittikten sonra) geliştirme kümelerinde (elle +
     kullanıcı) bir kez seçilir, taze turdan önce sabitlenir; seçilen eşikte "eksik cevap"a düşen doğru kural planı
     sayısı raporlanır. Taze turda kapsama, cevaplananda doğruluk ve anlamamalı reddi ayrı raporlanır. Ön ölçüm
     (yalnız kurallar, 190 komut): ≤0 maliyet 69 (43 doğru plan düşer) · ≤1 47 (8) · **≤2 46 (1)** · ≤3 49.
     Kademeli sistemin tamamıyla (2026-12-07, `eval/results/2026-12-07_kademeli381/esik.txt`, elle + kullanıcı,
     190 komut): eşiksiz 34 · ≤0 67 (46 doğru plan düşer) · ≤1 36 (8) · ≤2 34 (1) · **≤3 33 (0)** · ≤4 34. Fark
     tek komuttan ("bahşiş bırakma eğilimindedir": 4 açıklanamayan kelime, ilk plan zaten yanlış): eşik geliştirme
     kümesinde neredeyse etkisiz. ≤3'te kapsama 172/173, cevaplananda doğruluk %91,9, anlamamalıya cevap 2
   - **Karar 2026-12-07:** kısmi plan kendiliğinden çalıştırılmaz; istenirse "sorunun tamamı değil" uyarısıyla
     gösterilir ve ölçümde cevaplanmamış sayılır. "X-Y arası" (yer çifti) için şema değişmez: X→Y ilk plan, Y→X
     seçenek, "her iki yön" kısmen anlaşıldı (geliştirme kümelerinde 381 komutta 1 kez geçiyor).
   - **Taze tur 1 sonucu (2026-12-08, commit a23d604, `eval/results/2026-12-08_taze_tur/ozet.md`):** 47 komut
     (38 cevaplanmalı, 9 anlamamalı), 3 Kaggle verisi (sütunlar VE değerler İngilizce). Yalnız kural ilk planda
     1/38, yalnız model 20/38, kademeli (ana) ilk 2'de 6/38, anlamamalı red 7/9. Sayılar değişmez. Hata analizi
     (tur kapandıktan sonra): Türkçe kelime ↔ İngilizce sütun ~26, Türkçe değer ↔ İngilizce değer ~8, satır
     kelimesi ("öğrenci") kimlik sütununa 9, doğru kural planı reddedildi 3, dil kalıbı 2-3; modelin doğru
     bildiği 13 komut kurallar reddettiği için modele hiç sorulmadı. **Tur kapandı; 47 komut ve 3 veri artık
     geliştirme verisi:** `eval/commands/gelistirme_tur1.jsonl`, `eval/datasets/tur1/`.
   - **Düzeltmeler (karar 2026-12-08):** her biri ayrı commit ve ayrı ölçüm: 381 komutta gerileme (kademeli ilk 2
     ve anlamamalı reddi korunmalı) + tur 1'in 47 komutunda değişim ("geliştirme" olarak, genelleme değil).
     Ö1 sütun anlamlandırma (model veri başına bir kez sütunların 2-4 ve ≤30 değerli kategorik değerlerin Türkçe
     karşılığını verir; şemayla alınır ve denetlenir; orijinal adlara eklenir; saklanır; kullanıcı düzeltebilir;
     sunucu kapalıysa "sınırlı çalışıyorum" uyarısı) · Ö2 kimlik sütunu (satır başına benzersiz ya da adı
     id/no/kod ile biten) adı açıkça geçmedikçe gruplama/ölçü olmaz · Ö3 Grup 5 red kalıbı, tetikleyen kelime bir
     sütun adının ya da değerin parçasıysa çalışmaz · Ö5 "X ve Y'yi karşılaştır" kalıbı · K2: Grup 5 yapısal reddi
     modele gitmez; komutta ne veri bağı ne Türkçe işlem kelimesi varsa red; bunların dışında kural reddederse ya
     da plan bulamazsa modele sorulur, plan "hiçbiri" seçeneğiyle sunulur (381'de anlamamalı reddindeki düşüş
     raporlanır).
     - **Ö1 ölçümü (2026-12-08, `eval/results/2026-12-08_o1_kademeli/`, önce = dondurma provası + taze tur 1):**
       381 komut: kurallar değişmedi (ilk 349/364, red 15/17); kademeli ilk 2'de 357 -> 356: kayıp tek komut ve
       modelden ("kargosu ulaştırılamamış", Grup 4 olumsuzluk; kademeli istem kuralların çözümlemesini içerdiği
       için istem değişti). Tur 1 (47): yalnız kural ilk 1 -> 8/38, kademeli ilk 2'de 6 -> 15/38, önce model
       6 -> 15/38; anlamamalı red 7/9 -> 2/9 (karşılıklar kelimeleri "açıklanmış" yaptı, Grup 5 eşiği tetiklenmiyor:
       K2'nin konusu). Yan bulgu: modelin karşılıklarına yazım hatası araması kapatıldı ("kıyasla" ~ "asla" ->
       Never). Karşılıklar `eval/anlamlandirma/` (git'te; ölçüm sunucusuz yeniden üretilir), üretim:
       `python -m nlu.anlamlandirma eval/commands/gelistirme_*.jsonl`.
   - **Taze tur 2 (karar 2026-12-08):** yeni veri setleri, en az 2 Türkçe sütunlu ve en az 2 İngilizce/kısaltmalı
     sütunlu; 100+ komut; sonuçlar veri diline göre (Türkçe / İngilizce-kısaltmalı) ayrı raporlanır. Dosya
     kuralları taze tur 1 ile aynı (`eval/datasets/taze/`, `eval/commands/taze_tur.jsonl`, geliştirici açmaz,
     etiketler ölçümden önce commitlenir). Ö1-Ö5 ve K2 bittikten sonra, sistem yeniden dondurularak ölçülür.
   - **Yerel modelin ince ayarı (karar 2026-12-08):** Gemma-4-E4B, QLoRA. Ekran kartı RTX 4050 Laptop 6 GB
     (< 8 GB sınırı) olduğu için **eğitim ücretsiz Colab'da** (T4, hesap türü fp16; `eval/egitim/colab_lora.ipynb`):
     veri üretimi yerelde, adaptör geri indirilir. **Birleştirme yok:** adaptör `convert_lora_to_gguf.py` ile GGUF'a
     çevrilip `llama-server --lora` ile yüklenir; model, ortam ve adaptörler OneDrive dışında
     (`C:\Users\Tunahan\yerel_modeller\`). Kısa istem yalnız sunucuda LoRA adaptörü yüklüyken kullanılır
     (`istem_sec`), yoksa uzun istem. Eğitim verisi: yeni tablolarda (yarısı Türkçe, yarısı İngilizce/kısaltmalı sütunlu) şablonla
     üretilen "şema + kural çözümlemesi + karşılıklar + komut → plan" örnekleri ve elle yazılan 163 komut; her
     örnek tabloda çalıştırılıp doğrulayıcıdan geçer. Model cümlesi eğitime girmez.
     - Sıra: önce **uçtan uca küçük deneme** (50 örnek, birkaç adım LoRA → adaptör GGUF → llama.cpp'de
       `--lora` ile çalıştırma; ekran kartı belleği ve süre raporlanır). Binlerce örnek ancak bu deneme geçince üretilir.
     - Doğrulama kümesi **tablo bazında** ayrılır: bazı tabloların hiçbir örneği eğitimde yer almaz.
     - Etiketi değiştirmeyen gürültü eklenir: Türkçe karakter düşürme, kısaltma (ort, top), harf hatası.
     - E1: ince ayarlı model kısa istemle (kural çözümlemesi ve karşılıklar kalır, 18 kurallık yönerge çıkar)
       çalışır. Uzun istem silinmez, eğitimsiz model için kodda kalır. Raporda "temel model + uzun istem" ve
       "LoRA + kısa istem" ayrı satırlardır. **Kısa istemin gerekçesi eğitim maliyeti ve bağlam payıdır** (eğitim
       örneği ~5 kat kısa: 4096 bağlamda tablo şemasına ve uzun komutlara yer kalır, Colab'da adım süresi ve bellek
       düşer). Çalışma hızına katkısı ölçülmedi: pilot 2'de RTX 4050'de istem 519'a karşı 2499 jeton iken süre
       benzerdi (cevap üretimi baskın; adaptör ~0,5 sn ekliyor), yani hız gerekçe olarak kullanılmaz.
     - E2: reddetme kurallarda kalır; modele reddetme öğretilmez (anlamamalı örnek eğitim verisine girmez).
     - E3: tur 1'in 47 komutu ve kullanıcının 27 komutu eğitime girmez. **Tur 1 yalnız "ara kontrol"dür, kanıt
       sayılmaz:** komutları hata analizinde (2026-12-08) incelendi.
     - **Pilot 1 (2026-12-08, 50 örnek, 10 adım; T4 fp16):** NaN yok, kayıp 1,64 → 0,13, adım başı 8 sn, tepe
       bellek 12,6 GB (ayrılan 14,0 / 15), en uzun örnek 926 jeton. Zincir uçtan uca çalıştı (Colab → GGUF →
       `--lora`). 10 geliştirme komutunda (eğitimde olmayan; 3 şablon, 4 elle, 3 kullanıcı; JSON hepsinde geçerli):
       temel + uzun istem 7/10, LoRA + kısa istem 2/10, temel + kısa istem 2/10, LoRA + uzun istem 7/10, LoRA + kısa
       istem şemasız 4/10. Kaybın çoğu kısa istemden (10 adım yönergenin yerini tutmuyor). LoRA + kısa istem 5
       komutta istenmemiş sıralama (azalan, n=1) ekledi; adaptör tek satırlık hedef biçimini öğrenmişti (şemasız
       çıktı tek satır) ama sunucu şemayla 2 boşluk girintili yazdırıyordu. Sohbet şablonu (HF / sunucu) `<bos>`
       dışında aynı. Kanıt değil, dumanlama testi.
     - **Pilot 2 (2026-12-08, 50 örnek, 10 adım, girintili hedef; doğrulama ve `--devam` denemesi):** `--devam`
       6. adımın kaydından 7. adımdan sürdü; en uzun örnek 957 jeton (aşan 0). Doğrulama (okul tablosu, eğitimde
       yok; gerçek 14, sentetik 10) adım 3/6/9/10: yürütme gerçek 0 / 0,64 / 0,71 / 0,71, sentetik 0 / 0,70 / 0,80 /
       0,80; en iyi adım 9. Şablon karşılaştırması: 3 örnekte sunucunun istemi, jetonları (609/595/493) ve cevap
       biçimi eğitimle **harfi harfine aynı**. Aynı 10 komut: temel + uzun 7/10, LoRA + kısa **4/10** (pilot 1: 2),
       LoRA + uzun 7/10; istenmeyen sıralama 5 → 2 komut; kalan hatalar `yil==` (2, her koşulda) ve "kaç" →
       `toplam` (2). Sorunlar: doğrulamadan sonra eğitimde OOM uyarıları (ayrılan 14,2 / 15,6 GB) ve
       `adim_basi_sn` doğrulama süresini içeriyordu → **Karar (a):** doğrulamadan sonra `torch.cuda.empty_cache()`,
       `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` (betikte, torch'tan önce), rapor `egitim_sn` /
       `dogrulama_sn` ayrı. Eğitim süresi ~12 sn/adım → tam eğitim ~1 sa 40 dk + doğrulama.
     - **Karar 1a (2026-12-08):** eğitim hedefi sunucunun şemalı çıktısıyla harfi harfine aynı biçimde
       (`json.dumps(indent=2, ensure_ascii=False)`, `hedef_metni`). Pilot 2'de sunucunun modele gerçekten verdiği
       istem (`-v --log-file`) ve cevap, eğitim örneğiyle jeton jeton karşılaştırılır
       (`eval/egitim/sablon_karsilastir.py`).
     - **Karar 2a:** doğrulama her ara kayıtta (100 adım) planı tabloda çalıştırır (yürütme doğruluğu,
       `eval/egitim/dogrulama.py`); Colab'a proje kodu ve yalnız doğrulama tabloları gider (`colab_paket.py`).
       Kayıp yalnız cevap jetonlarında. `--en-uzun`'u aşan örnek varsa eğitim başlamaz (kesme/atlama yok). Ara
       kayıtlar Drive'a; `--devam` son kayıttan sürer.
     - **Karar 3a:** 2000 örnek, 1 tur (500 adım). Yeni sentetik tablolarda şablonla üretilen örnekler + elle ve
       şablon geliştirme komutları. **2–3 geliştirme veri seti bütün komutlarıyla eğitimden çıkar** ve doğrulamaya
       girer (gerçek komutlu doğrulama). **Seçim (2026-12-08): `gorulmemis_ayakkabi.csv` ve
       `ibb_muze_ziyaretci.xlsx`** (`--haric`; elle komutları doğrulamada: 17 + 10 = 27; şablon ve kullanıcı
       komutları da eğitime girmez); `sentetik_okul.csv` eğitimde kalır. Sentetik tabloların bir kısmı da yalnız doğrulamadadır (sentetik
       doğrulama). En iyi ara kayıt iki kümenin yürütme doğruluğunun ortalamasıyla seçilir; iki küme ayrı
       raporlanır.
     - **Üreteç alan kuralı (karar 2026-12-09):**
       - Taze veri setlerinin alanları eğitim verisinde hiç kullanılmaz: elektrikli araç şarjı, kültür-sanat
         etkinlikleri, hava kalitesi, hal fiyatları.
       - Doğrulama kümesinin alanları da eğitime girmez: ayakkabı satışı, müze ziyaretçi.
       - Gerekçe: projenin ana iddiası, sistemin görmediği bir veri setini Türkçe komutla birlikte anlamasıdır.
       - Tasarım: `eval/egitim/URETEC_TASARIM.md`. Kilitli tablo listesi ve sütun onayı gelmeden üretime başlanmaz.
       - Tablo ve alan listesi tasarımdan önce kullanıcıya verilir; kilitli kümeyle çakışmayı kullanıcı
         denetler.
       - Üreteç `SEMA.md`'deki şemayı ve gelenekleri (döngüsel zaman yalnız açık işaretle, kısa filtre
         yazımları) izler.
       - Her örneğin planı yürütücüde çalıştırılır; hata ya da boş sonuç veren örnek atılır.
     - **381 üzerindeki eğitim sonrası sonuç "iyileşme" sayılmaz:** geliştirme komutlarının çoğu (elle + şablon)
       eğitim verisindedir; modelin bunları doğru çözmesi ezber olabilir. Eğitimin etkisinin kanıtı yalnız
       `taze_tur2_yz` önce/sonra ölçümü ve dönem sonundaki kilitli kümedir; doğrulama kümesi ara kayıt seçiminde
       kullanıldığı için o da kanıt değil, seçim aracıdır.
     - **Temiz önce/sonra ölçümü `taze_tur2_yz` ile:** eğitimden ÖNCE ve Colab eğitiminden önce, **dondurma
       etiketindeki sürümle** (ayrı bir git worktree'de; değişmiş kodla değil) bir kez ölçülür (yalnız özet tablo),
       eğitimden sonra bir kez daha. Geliştirici dosyayı açmaz.
       - **Eğitim öncesi sonuç (2026-12-08):** etiket b3302f5, temel model (adaptör ölçeği 0), 47 komut (42
         cevaplanmalı, 5 anlamamalı), 1 tablo (Türkçe sütunlu, kaynak "yz"). Kademeli (ana) ilk planda 25/42, ilk 2'de
         33/42; yalnız kural 25/42; yalnız model 30/42; kademeli önce model ilk planda 32/42; anlamamalı red 4/5.
         Özet: `eval/results/2026-12-08_taze_tur2_yz_once/ozet.md`.
       - Önce model (32) ile yalnız model (30) farkı (yalnız sayılar): model çağrılmayan 21 komutta kural planı
         kalır, bunların 3'ünde kural doğru model yanlış, 2'sinde tersi (net +1); modelin planı denetimden elenip
         kurala dönülen 2 komutun 1'inde kural doğru, model yanlış (+1). Model seçeneği ilk sıraya çıkan 12 komutta
         ve modelin kuralla aynı plan verdiği 7 komutta fark yok.
     - **Kilit iki grup (karar 2026-12-09, DONDURMA.md):** `eval/dondurma.json` = **taze** (taze tur komut ve
       veri dosyaları; içerik açılmadan eklenir, hiç değişmez, fark hata) + **sistem** (sözlükler, veri, modeller;
       fark yalnız bilgi). Eğitim sonrası ölçümden hemen önce sistem grubu `dondurma-2` etiketiyle yeniden
       kilitlenir (`--sistem-yaz dondurma-2 --adaptor ...`, adaptör özeti dahil; git etiketi aynı ad). Ölçüm
       raporu iki grubun doğrulama çıktısını içerir.
     - **Varsayılan sıra karar kuralı (karar 2026-12-08):** varsayılan şimdilik "önce kural" kalır. Eğitimden sonra
       **hem** `taze_tur2_yz`'de **hem** bir sonraki temiz sette "kademeli, önce model" ilk planda doğruda "önce
       kural"dan iyiyse varsayılan "önce model" olur. İkisinden biri sağlanmazsa "önce kural" kalır.
     - **Plan kapsamı genişletmesi (karar 2026-12-08, K1-K7 hepsi (a)), veri üreticisinden önce; üretici yeni
       kapsamı içerir.** Gerekçe genellik, ölçülmüş hata değil (381 + tur 1'de yalnız 3 oran komutu, üçü anlamamalı).
       K1 `ek_olculer` (aynı işlem, sıralama ilk ölçüye) · K2 döngüsel `periyot` `ay_adi` / `haftanin_gunu` / `saat`
       ("aylara göre" zaman çizelgesi kalır) + `gun_in`, `saat_arasi` (mevsim için `ay_in` zaten vardı); saat yalnız
       tarih sütununda gerçek saat varsa · K3 `medyan`, `std_sapma` (n-1) · K4 `pay: {kosul}` (yalnız sayım ve
       toplanabilir ölçünün toplamı) · K5 `icerir` / `icermez` (Türkçe büyük-küçük harf, Grup 2 gibi Türkçe
       karaktersiz; dolaylı değer parçası Grup 2'de kalır) · K6 hem kurallar hem model · K7 etiketler geriye dönük
       değişmez; `taze_tur2_yz`'de değişiklik gerekmiyor (kullanıcı denetledi), kilitli kümeyi kullanıcı denetler;
       eğitim sonrası `taze_tur2_yz` iki adımda (yeni kod adaptör 0 / adaptör 1). "Reddetme" = denetim planı
       değiştirir: modelin planı elenir, kuralın planı düzeltilip uyarıyla çalışır (Karar 2a): kategorik sütunda
       medyan/std (sayım), ortalama/medyan/yoğun ölçüyle pay, saatsiz tarihte saat.
       - **Adım 1 (2026-12-08): şema, yürütücü, denetleyici, karşılaştırma** (`tests/test_kapsam_genisleme.py`, 49
         test). Kurallar değişmediği için 381 komut aynı (349/364, anlamamalı 15/17; HEAD ile birebir). Yeni alanlar
         boşken `to_dict()`'e yazılmaz, eski planlar ve etiketler aynı kalır. Tam plan karşılaştırmasında ek ölçüler
         sırasız, pay `islem` alanının parçası.
       - **Yeni geliştirme dosyası** `eval/commands/gelistirme_kapsam.jsonl`: 48 komut (K1 10, K2 10, K3 9, K4 10,
         K5 9; 8'i kontrol: değer listesi, "aylara göre", saatsiz tarih, pay'sız sayım, Grup 2), mevcut geliştirme
         tablolarında, kurallardan önce etiketlendi. Kurallardan önce: tam plan 6/47, anlamamalı 0/1.
       - **Etiket değişikliği (K7.1):** elle 45 "SGK'lı hastaların oranı" anlamamalı → `sayim` + pay (SGK == true;
         belirsiz, seçenek Sigorta Türü == SGK; ikisi aynı satırlar); tur1 37 "ders geçme oranı en yüksek bölüm"
         anlamamalı → pay. Tur1 28 ("ödevlerin yüzde kaçı", iki sütunun oranı) anlamamalı kalır. 381 komut yeni
         etiketle: tam plan 349/365, anlamamalı 14/16 (elle 45 eskiden doğru reddediliyordu, şimdi yanlış sayılır).
       - **Adım 2 / K3 kuralları (2026-12-09):** "medyan", "ortanca" → medyan; "standart sapma", "std" → std_sapma
         her zaman (sözcük çiftine yarım sütun eşleşmesi, ör. "sapması" → "Bütçe Sapması", geçersiz; sütunun adı
         "Standart Sapma" ise sütun kazanır); tek başına "sapma" yalnız tablodaki hiçbir sütunun adında
         geçmiyorsa. "Varyans", "değişkenlik", "yayılım" tanınmaz (K3-1a). Açıklama: "… medyanı alındı",
         "… örneklem standart sapması (n−1) hesaplandı", sütun adları tablodaki özgün adla. Tek kayıtlı grupta
         std tanımsız: değer boş kalır, tabloda "—", hangi gruplar olduğu uyarıyla söylenir. Kademeli yolun
         "komutta ortalama var mı" denetimi önekten ("ort…": Ortahisar, Ortaköy, ortaokul, ortak, ortanca) açık
         kelime listesine çevrildi (`kademeli.ortalama_istendi`). Kategorik sütunda medyan sayıma çevrilir ve
         uyarı kullanıcıya gösterilir (test). `tests/test_k3_medyan_std.py` (33 test). Ölçüm: kapsam K3 9/9
         (önce 0/9), kapsam tam plan 6/47 → 15/47; 381 tam plan 349/365, anlamamalı 14/16, tur 1 dahil bozulan 0.
       - **Belirtisiz tamlama (2026-12-09, genel dil kuralı):** "yaş ortalaması", "tedavi maliyeti toplamı", "fiyat
         medyanı", "yatış süresi standart sapması" (eksiz sayısal sütun + iyelikli işlem kelimesi) artık ilgi ekli
         biçimle ("yaşın ortalaması") aynı rol puanını alır (0,9; önce yalnız tür ipucu 0,4). Plan güveni modeli
         çağırmaz, soru sordurmaz: kullanıcıya gösterilir ve birden çok sayısal aday varken ölçüyü seçer. "ortalama
         yaş" 0,7 ile aynı plan. 381 + tur 1 + kapsam: bozulan 0, düzelen 0 (11 geliştirme komutunda devreye girer,
         planları aynı). `tests/test_belirtisiz_tamlama.py`.
       - **Adım 2 / K5 kuralları (2026-12-09, `nlu/icerme.py`):** "adında / içinde / [sütun]ında / [sütun] türünde X
         geçen", "X içeren / içermeyen" -> `icerir` / `icermez`, değer komuttaki yazılışıyla. "geçen" yalnız bir
         çerçeveyle (adında, içinde, iyelik + bulunma ekli ad, X'ten hemen önce sütun adı) ve X sayı değilken
         kabul edilir ("geçen yıl", "1 milyonu geçen" etkilenmez); "içeren" çerçevesiz de. Sütun: X'ten önceki
         sütun adı; yoksa fiilden sonraki ad ("hatların": bu ad gruplama olmaz); yoksa değerlerinde X geçen tek
         metin sütunu; hiçbiri yoksa kalıp uygulanmaz. Kalıbın kelimeleri değer / zaman / özel ad olarak
         bağlanmaz, açıklanmış sayılır. Açıklama: "Ürün içinde 'kahve' geçenler filtrelendi". Ölçüm: kapsam K5
         9/9 (önce 1/9), düzelen 8, bozulan 0 (381 + tur 1 + kapsam), toplam tam plan 372/451 -> 380/451.
         `tests/test_k5_icerme.py` (16 test).
       - **Karar (a), 2026-12-09: K2, K1, K4 için kural yazılmaz, model öğrenir.** Kurallar bu yapıları yalnız
         TANIR ve modele yönlendirir. Genel kural (`nlu/yerlesme.py`): kuralların tanıyıp plana koyamadığı her parça
         açıklanamamış sayılır. Bu parçalar: güçlü sütun / değer eşleşmesi, zaman ifadesi, oran / pay / yüzde
         kelimesi, gün adı, "saat" ve açık işlem kelimesi. Böyle bir parça varsa komut modele gider. Model
         parçaları yerleştirirse planı ilk sıraya geçer (`model_ilk`), kuralların eksik planı seçenek olur. Model de
         yerleştiremezse kural planı "Şu kısmı uygulayamadım: '…' (neden). Sonuç bu kısım olmadan hesaplandı."
         uyarısıyla kısmi cevaptır. Bilinmeyen kelimeler (≤ eşik) de bu uyarıya girer; hiçbir kelime sessizce
         atlanmaz.
         - Yerleşmiş sayılan durumlar:
           - "kaç satış", "satış sayısı": sayımda satırın kendisi.
           - "toplam kaç": sayım.
           - Kimlik sütunu.
           - Liste planındaki sütunlar.
           - Planda zaman öğesi varken zaman sütunu eşleşmesi.
           - Niteleyici, bulanık ve anlam eşleşmeleri sayılmaz.
         - Oran / yüzde artık kapsam dışı reddi DEĞİL (şemada `pay` var). "Kaç farklı" reddi duruyor.
         - **Ölçüm (yalnız kurallar, HEAD worktree'ye karşı):**
           - Tam plan değişmedi (380/451). Bozulan 0. Düzelen 1: tur 1:45 anlamamalı, artık reddediliyor.
           - 381'de anlamamalı 14/16 değişmedi.
           - Modele giden komut: 381'de 60 -> 63, tur 1'de 30 -> 33 (+6, -3), kapsam'da 15 -> 28.
           - Teşhis: doğru kural planlarında yanlış alarm 0/380, yeni yakalanan 15 komutun hepsinde kural planı
             yanlış.
           - (681e5f9'da) Maliyet: tur 1:47 ve 54 (cevaplanmalı) ile tur 1:45 (anlamamalı), eklenen parçalarla
             eşiği (>3) aşıp "kısmen anlaşıldı" oldu ve artık modele gitmiyordu. Aşağıdaki eşik ayrımı bunu giderdi.
           - Kademeli doğruluk (ilk / ilk 2) sunucu gerektirir, ölçülmedi.
       - **Eşik ayrımı (karar 2026-12-09).**
         - "Kısmen anlaşıldı" eşiğine (>3) yalnız BİLİNMEYEN kelimeler sayılır. Eşik "komutun çoğunu anlamıyorum"
           durumu içindir.
         - Tanınıp yerleşmeyen parçalar yalnız modeli tetikler. Bunlar eğitilmiş modelin çözmesi gereken
           komutlardır; modele ulaşmazlarsa eğitim onlara dokunamaz.
         - Model denendikten SONRA uygulanamayan parça (yerleşmeyen + bilinmeyen) hâlâ 3'ten fazlaysa kısmi cevap
           yerine "kısmen anlaşıldı" denir (`Planlayici.son_karar`). Kademeli yol bunu modelden sonra çağırır:
           `planla(komut, son_karar=False)`. Yalnız kurallar yolunda aynı karar hemen verilir.
         - Ölçüm, yalnız kurallar; üç sürüm: 5d150cd (kuraldan önce) / 681e5f9 / eşik ayrımı.

           | | tam plan | modele giden | anlamamalı reddi | yanlış plan | sessiz yanlış |
           |---|---|---|---|---|---|
           | 381 | 349/365 (aynı) | 60 / 63 / 63 | 14/16 (aynı) | 16 / 17 / 17 | 6 / 4 / 4 |
           | tur 1 | 8/39 (aynı) | 30 / 33 / 36 | 1/8 / 2/8 / 2/8 | 34 | 7 / 4 / 4 |
           | kapsam | 23/47 (aynı) | 15 / 28 / 28 | 0/1 | 19 / 25 / 25 | 11 / 4 / 4 |

           - Sessiz yanlış: kural planı yanlış (ya da anlamamalı komuta plan verilmiş); ne "uygulayamadım"
             uyarısı var ne model çağrısı. 381'deki 4'ünden 1'inde seçenek sorusu var.
           - Kalanlar: elle 87 (Gazhane, bilinen), 137, 153; kullanıcı 4; tur 1: 6, 7, 18, 43; kapsam 6
             ("toplam tutar ve bahşiş"), 8, 14 ("haftanın günlerine göre"), 18 ("hangi gün").
           - Döküm (5d150cd'ye göre modele yeni giden; çıkan yok):
             - 381: +3. Bunların 2'si eksik kural planı (elle 135, kullanıcı 1), 1'i önceden kapsam reddi olan
               oran komutu (elle 45).
             - tur 1: +6. 3'ü eksik plan (12, 16, 19), 3'ü oran reddi (35, 37, 41).
             - kapsam: +13. 7'si eksik plan, 6'sı oran reddi.
             - Toplam 22: 12 eksik plan + 10 oran. Önceki "15" sayısı, reddedilmiş komutları saymayan erken
               teşhisten kalmaydı.
           - tur 1:45 (anlamamalı), 47 ve 54: modele gidiyor; yalnız kurallarda son karar "kısmen anlaşıldı".
         - `tests/test_yerlesme.py` (14 test).
   - **PLANDA (karar 2026-12-09, henüz yapılmadı): tek mesajda birden çok istek.** Örnek: "illere göre toplam
     satışı göster, bir de en çok satan 5 ürünü listele".
     - Basit ve güvenli sürüm: mesaj yalnız açık sınırlardan bölünür. Bu sınırlar ayrı cümleler, "bir de",
       "ayrıca" ve noktalı virgüldür.
     - "ve"den bölünmez, çünkü "ve" filtre değerlerini ve ölçüleri de bağlar.
     - Her parça normal hattan geçer, sonuçlar sırayla gösterilir. Bir parça başarısız olursa diğerleri yine
       gösterilir.
     - Model ve eğitim verisi değişmez. Bu iş model eğitimi Colab'da sürerken yapılabilir.
     - Yapılırsa 381'de gerileme kontrolü yapılır. Ayrıca geliştirme tarafında küçük bir çoklu istek kümesiyle
       ölçülür.
     - **"ve" ile bağlanmış iki istek, durum (2026-12-09, yalnız kurallar, 4 örnek):**
       - 2'sinde uyarı çıkıyor ama plan iki isteğin karışımı:
         - "bölgelere göre toplam satış tutarını göster ve en çok satan 5 şehri listele": ilk isteğe ikincinin
           "ilk 5" sıralaması eklendi. Uyarı yalnız 'şehri' için çıktı.
         - "şehirlere göre ortalama satış adedini ve aylara göre toplam satış tutarını göster": ikincinin "aylara
           göre" kısmı ilk isteğe girdi. Uyarı yalnız 'toplam satış tutarını' için çıktı.
       - 2'si SESSİZ yutuluyor:
         - "Ege'deki toplam satışları göster ve Marmara'daki satış sayısını bul" -> Bölge in [Ege, Marmara]
           toplamı. Sayım düştü.
         - "kliniklere göre ortalama yatış süresini göster ve en pahalı 3 tedaviyi listele" -> ilk isteğe "ilk 3"
           eklendi. "tedavi" zayıf eşleşme olduğu için uyarı çıkmadı.
       - Önerilen tespit: "ve"den sonra kendi emir fiili olan yeni bir yan cümle gelirse ("göster ve … listele",
         "… göster ve … bul") iki istek işareti sayılır. Bu durumda bölmeden "ikinci isteği uygulayamadım: '…';
         ayrı sorun" uyarısı verilir ve komut modele gider. Bölme yine yalnız açık sınırlarda yapılır.
     - **YAPILDI (2026-12-09): iki istek koruması, bölme yok** (`nlu/iki_istek.py`).
       - İşaret 1: "ve"den hemen önce emir kipinde fiil var ve sonraki kısım kendi hedefini getiriyor. Hedef:
         yeni sütun / değer eşleşmesi, "en …", sayı + ad ya da "… göre".
       - İşaret 2: "ve"nin iki yanında ayrı "göre" ve iki yanda da ölçü var.
       - Tek istek sayılanlar:
         - Değerin ya da sütun adının içindeki "ve".
         - Yalnız biçim / sıra değiştiren ikinci kısım.
         - Geri gönderme ("en düşük olanı görüntüle"; tur 1:15'teki yanlış alarmdan, genel kural olarak).
       - İki istek bulunursa ilk plan yalnız "ve"den önceki metinden kurulur. İkinci isteğin hiçbir parçası plana
         girmez. Uyarı: "Bu ayrı bir istek, uygulamadım: '…'. Ayrıca sorabilirsin." Kademeli yolda modele de
         yalnız ilk istek gider.
       - Ölçüm (`eval/commands/gelistirme_coklu.jsonl`, 20 komut, etiketler kurallardan önce yazıldı):
         - Yakalama 10/10, yanlış alarm 0/10, ilk plan doğru 18/20.
         - Yanlış iki plan korumadan bağımsız, eski kusurlar:
           - "bölgelere göre toplam satış adedini ve satış tutarını göster": K1, model işi; uyarı çıkıyor.
           - "Kadın Hastalıkları ve Doğum kliniğinde …": değer eşleşmiyordu, "kadın" Cinsiyet'e bağlanıyordu (sessiz
             hata). DÜZELTİLDİ: uzun eşleşme önceliği, ifadenin içindeki işlev kelimesi ("ve") artık eşleşmeyi
             kesmiyor. Çoklu küme 19/20; 381, tur 1 ve kapsam'da değişen komut 0.
         - 381, tur 1 ve kapsam'da (yalnız kurallar) değişen komut 0.
       - Tam bölücü sonraya kaldı; bu sınır tespitini (`sinir`, `metni_bol`) kullanacak.
       - Rapor notu: 10/10 ve 0/10 geliştirme kümesinin sonucudur. "olanı / hangisi" kuralı tur 1:15'teki bir
         yanlış alarmdan sonra eklendi.
     - **YAPILDI (2026-12-09): bilinmeyen kelime uyarısı, seçenek (b).**
       - Bilinmeyen kelime yüzünden model çağrıldı ve modelin planı eşdeğer çıktıysa uyarı kalkar. Eşdeğer: aynı
         plan ya da aynı sonuç tablosu (`ayni_plan` / `tablo_ayni`). Plan farklıysa ya da model yoksa uyarı kalır;
         modelin planı ilk ya da seçenek olunca uyarıyı o da taşır.
       - (a) reddedildi: satırı anlatan adların listesi veri setine bağlı olur, görülmemiş veride çalışmaz.
       - Metinler ayrıldı:
         - Yerleşmeyen parça: "Uygulayamadım: '…' (neden)."
         - Bilinmeyen kelime: "Tanımadığım kelime: '…'. Sonuç bu kelime dikkate alınmadan hesaplandı."
       - Ölçüm, kayıtlı model planlarıyla (Gemma yeniden çalışmadı):
         - 381: doğru plandaki 50 uyarının 39'u kalktı; yanlış plandaki 10 uyarının 10'u korundu.
         - tur 1: doğru plandaki 3 uyarının 3'ü kalktı; yanlış plandaki 27 uyarının 22'si korundu.
         - tur 1'de 5 uyarı kaybı: model de aynı yanlış planı buldu (23, 34, 38, 65, anlamamalı 53). Bunlar artık
           sessiz yanlış; ölçütün bilinen bedeli.
         - İlk plan doğruluğu değişmedi.
     - **YAPILDI (karar 2026-12-10): ölçüm ölçütü, bütün kümelere** (`eval.metrics.Degerlendirici`; taze_tur ve
       sanal kullanıcı kullanır; etiketler elle değiştirilmedi).
       - Kural 1: ilişkide sütun sırası önemsiz (tur 1'de 4 etiket SEMA'daki "A ile B → olcu2 = A" sırasına
         tersti).
       - Kural 2: plan farklı ama ikisi de çalışıp aynı (boş olmayan) sonuç tablosunu veriyorsa doğru.
         Bedeli: eşdeğerlik o veride geçerlidir (tur 1 "en yüksek stresli kişi": "≥ 8" planı, en büyük değer 8
         olduğu için "en yüksek 1" ile aynı 70 satırı verir).
       - Eski ölçüt (tam plan aynılığı) özetin "eski ölçüt" tablosunda ve `komutlar.jsonl`'de `ilk_kati`,
         `ilk2_kati` olarak yan yana durur. `tam_plan_ayni` değişmedi (sistem `ayni_plan` için kullanır).
       - tur 1:34 ("en çok ödev hangi bölümdeki öğrenciye verilmiş") belirsiz işaretlendi, etiketi aynı.
     - **İyileştirme turu (karar 2026-12-10, A → E; DONDURMA.md: tur 1 artık görülmemiş tablo göstergesi değil).**
       - A (474c75a): kimlik sütunu açık gruplama olmadan grup olmaz. 381 bozulan 0.
       - B: ölçek rolü (tam sayı, en çok 10 farklı değer ya da adında grup kelimesi; SEMA.md "Sütun rolleri").
         İstemde "(sayı, ölçek)" denendi ve geri alındı: temel model okul tablosunda sayım planlarına ek ölçü
         yazdı (145 yeni istemde 35 bozuk cevap); yalnız model 381'de 309 → 293, tur 1'de 26 → 13; kademeli 381
         ilk 353 → 351 (`eval/results/2026-12-10_tur_B_olcek_etiketi_adaptorsuz`). Ölçek yalnız kural tarafında.
       - C: kural kalıpları. Tek satır ("en yüksek olan kişinin mesleği": liste + n = 1, eşitler dahil; nesne
         kategori sütunuysa, "olan" ekliyse ya da açık gruplama varsa tetiklenmez), grup karşılaştırma
         ("karşılaştır / kıyasla" + bir sütunda birden çok değer: o sütun grup), kategorik-sayısal ilişki (rol
         ipucu almamış kategorik sütun da grup). 381 bozulan 0. Üreteç şablonları ERTELENDİ (yalnız yeni eğitimde
         gerekir; bu turda eğitim yok).
       - D: kademeli yolda bilinmeyen kelime eşiği (> 3) aşılınca, komutta tabloya bağlanan bir şey varsa model
         sorulur; denetimlerden geçen model planı ilk (uyarılı), aynı plan / aynı tablo kuralınkini doğrular,
         ret ya da elenme "kısmen anlaşıldı". Bağsız komut ("asdfgh") modele gitmez. 381 değişmedi; tur 1'de bir
         anlamamalı komut ("… her parametre türü açısından kıyasla") ret yerine uyarılı plan alıyor.
       - E: ortak sıralama (tür ihlali, yerleşmeyen parça, kapsam = tanınan bağlar + komuttaki sayılar; eşitlikte
         kural). Liste planında bütün sütunlar görünür sayılır (ilk denemede "tek seferde … hangi şubede" bozuldu).
         381 değişmedi; tur 1'de 2 liste komutu düzeldi (komuttaki sayıyı filtreye koyan model planı ilk).
5. Dönem sonu: **kilitli küme bir kez açılır** (`kilitli_plan.csv` doldurulmuş olmalı), sonuç rapora girer.
   2. dönem için yeni bir kilitli küme yazılır.

Grafik tasarımı (Karar 1–3: çok seri, çok kategori, sütun yönü) 2. döneme bekletildi.

---

## 0. Plana göre sıralama farkı (önemli)

Resmi planda Aşama 1 = platform (1–7. hafta), Aşama 2 = komut anlama (5–13. hafta). Bu yol haritası sırayı tersine çeviriyor. Bunu güvenle yapabilmek için:

1. **Komut anlama, veri katmanına bağımlıdır.** Sütun eşleştirme ve rol tespiti profilleme çıktısına ihtiyaç duyar. Bu yüzden ilk iş, arayüzsüz ince bir **veri çekirdeği** (yükleme + profilleme + plan yürütücü) yazmaktır.
2. **K1 (7. hafta, "çalışan platform") kilometre taşı kaçırılmamalı.** Çözüm: 6–7. haftada komut kutusunu da içeren **minimal Streamlit arayüzü** çıkarmak. Böylece K1'de danışmana platform + komut anlamanın ilk sürümü birlikte gösterilir.
3. Sıra değişikliğini bir sonraki danışman görüşmesinde kısaca belirtin (gerekçe: projenin özgün katkısı yöntem kısmı; risk tablosundaki "yönteme zaman kalmaması" riskini azaltır).

---

## 1. Özgün katkı ve hipotezler

Loader, profiler, executor, arayüz ve grafikler **gerekli mühendislik işleridir, katkı değildir.**
Projenin özgün katkısı komut anlama yöntemi (Faz 1) ve değerlendirme kümesidir (Faz 2).

### Literatürdeki boşluk
- NL2VIS çalışmalarının neredeyse tamamı İngilizce (NL4DV, nvBench, DeepVIS). Çok dilli Chat2VIS
  tamamen büyük dil modeline dayanıyor ve İngilizce dışı NL2VIS çalışmalarının azlığını kendisi belirtiyor.
- Türkçe metinden SQL üretme çalışmaları var (TURSpider, BIRDTurk 2026). BIRDTurk, büyük dil modellerinin
  Türkçe eklerden kaynaklı **şema eşleştirme hataları** yaptığını raporluyor. Bu çalışmalar büyük dil modeline dayanıyor.
- **Türkçe NL2VIS** çalışması bulunamadı. ⚠️ Literatür taramasında doğrulanmalı (Google Scholar, DergiPark,
  YÖK Tez Merkezi); "ilk" iddiası ancak bu taramadan sonra kullanılmalı.

### Katkılar
| # | Katkı | Tür |
|---|---|---|
| Katkı 1 | **Ekler bilgi kaynağı olarak:** Türkçe hâl ekleri analiz planındaki rollere karşılık gelir (`-de` + sayı → zaman filtresi, `-daki` → değer filtresi, `-in` → ölçü, `-e göre` → boyut, `-lık` → periyot). İngilizcede bu bilgi için cümle çözümleyici gerekir; Türkçede kurallı ek ayırıcı yeterlidir. | Yöntem (ana katkı; **karar değişti**, aşağıda) |
| Katkı 2 | **Çekimli ifade ↔ Türkçe sütun adı eşleştirme:** sütun adları da isim tamlaması ve ASCII biçimli olabilir ("satış tutarlarının" ↔ `Satış Tutarı` / `satis_tutari`). Ek ayırma + ASCII sadeleştirme + karakter n-gram + eşanlam sözlüğü. | Yöntem |
| Katkı 3 | **Türkçe NL2VIS değerlendirme kümesi:** ≥ 8 veri kümesi, ≥ 400 komut; belirsizlik, alternatif plan ve olgu etiketli; açık kaynak. | Kaynak (**plan**: henüz yayımlanmadı) |
| Katkı 4 | **Yerel, açıklanabilir, düzeltilebilir sistem:** veri dışarı çıkmaz, sıradan bilgisayarda çalışır, her adımı görünür, aynı girdiye hep aynı çıktı, plan arayüzden düzeltilebilir. | Mühendislik |

**Karar değişti (2026-12-17, gerekçe: ablasyon).** Ana katkı artık P5: "Türkçe komutu, iki yerel LoRA modelinin ve
kuralların plan parçaları üzerinde oylanmasıyla denetlenebilir bir analiz planına çeviren ve anlaşmazlık olan parçayı
kullanıcıya soran sistem (P5)." Katkı 1 (hâl ekleri) kural adayının parçası olarak kalır. Gerekçe: taze_tur4
ablasyonunda yalnız kural %21,3; kurallar eklenince doğruluk artmadı (L250 + Y %73,0 → kural + L250 + Y %71,9), yalnız
soru sayısı azaldı (45 → 32); taze_tur3'te hâl eki denetimi doğruluğu değiştirmedi (McNemar p = 1,0). Ayrıntı:
README.md "Sonuçlar", DONDURMA.md "Ana sonuç ve son sistem". Aşağıdaki eski metin kayıt için olduğu gibi kalır.

Katkı **olmayanlar** (raporda katkı gibi sunulmamalı): loader/profiler/executor, Streamlit, Plotly,
lojistik regresyonun kendisi, kurallı grafik seçimi (Mackinlay 1986).

### Hipotezler ve ölçümler
| Hipotez | Ölçüm | Karşılaştırma |
|---|---|---|
| **H1:** Ek-farkındalıklı eşleştirme sütun eşleştirmeyi iyileştirir | Sütun F1, özellikle `cekimli_sutun` olgulu komutlarda | Önerilen ↔ B2 |
| **H2:** Hâl ekinden rol çıkarımı doğru plan oranını artırır | Tam plan eşleşmesi | `--no-case-roles` ablasyonu |
| **H3:** Geçerlilik denetimi çalıştırılamayan/anlamsız planları azaltır | Yürütme doğruluğu | Önerilen ↔ B3 |
| **H4:** Belirsiz komutlarda doğru yorum ilk 3 alternatifte yer alır | İlk 3'te bulunma oranı | Belirsiz alt küme |

### Rapor için taslak "Katkılar" paragrafı
> 1. Türkçe komutlardaki hâl eklerinin analiz planındaki rollere (filtre, boyut, ölçü, zaman periyodu) karşılık geldiği gözlemine dayanan, büyük dil modeli gerektirmeyen bir komut anlama yöntemi önerilmiştir.
> 2. Çekimli komut ifadelerini Türkçe ve ASCII biçimli sütun adlarıyla eşleştiren, ek ayırma ile karakter n-gram benzerliğini birleştiren bir sütun eşleştirme yöntemi geliştirilmiştir.
> 3. 8 alandan en az 400 komut içeren, belirsizlik ve olgu türleriyle etiketlenmiş bir Türkçe NL2VIS değerlendirme kümesi oluşturulmuş ve açık kaynak olarak yayımlanmıştır.
> 4. Yöntem, veri gizliliğini koruyan, yerel çalışan ve kararlarını açıklayabilen bir platformda uygulanmış; her bileşenin katkısı ablasyon çalışmasıyla ölçülmüştür.

**Danışmana onaylatılacak:** Katkı 1'in ana katkı olarak sunulması (karar değişti 2026-12-17: ana katkı P5, yukarıda); isteğe bağlı yerel dil modeli referans karşılaştırması (Faz 2).

---

## 2. Hedef mimari

```
turkce_veri_asistani/
├── data/            # Veri katmanı
│   ├── loader.py        # CSV/XLSX okuma, kodlama (UTF-8 / cp1254) ve ayraç tespiti
│   ├── profiler.py      # Tip, eksik oran, benzersiz sayı, temel istatistik
│   └── executor.py      # Analiz planı (JSON) → pandas işlemleri
├── nlu/             # Türkçe komut anlama (projenin özgün kısmı)
│   ├── normalizer.py    # Türkçe küçük harf, noktalama, sayı/tarih ayrıştırma
│   ├── stemmer.py       # Kurallı ek ayırıcı: kök + ekler
│   ├── case_roles.py    # Hâl eki → rol çıkarımı (Katkı 1)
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

## 3. Fazlar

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
- [x] Gerçek kamu verisi düzeltmeleri (İBB): sayı biçimi sütun sütun; binlik baskın sütunda bozuk değer boş +
      uyarı ("31,62"); açıklamalı sayı ("2020 (Ocak-Nisan)") + uyarı; Excel "Metadata" sayfası atlanır;
      sütun adındaki parantezli birim atılır ("(m3)")
- [x] `data/reshape.py`: geniş biçim → uzun biçim. En az 3 sütunun adı aynı türden zaman başlığıysa (yıl, ay adı,
      yıl-ay, çeyrek) ve hepsi sayısalsa otomatik çevrilir, kullanıcıya `[Dönüşüm]` satırıyla bildirilir
      (`--genis-kalsin` ile kapatılır). Değer sütununun adı `Değer`; boş hücreler satır olmaz; yanındaki `Toplam`
      sütunu atılır
- [x] Toplam satırları ("Toplam", "Genel Toplam", "Total"…) atılır ve bildirilir: kalsa her şey iki kez sayılırdı
- [ ] Sayısal `Yıl` boyutunda grafik türü: şu an tablo seçiliyor, çizgi grafik olmalı (Faz 3)
- [ ] Yükleme hızı: 108 bin satır 5–17 sn (hücre hücre Python temizliği); 10 bin satır hedefi tutuyor ama hızlandırılmalı
- [ ] Profilde akla yatkın olmayan değer uyarısı (kaynakta bozuk koordinatlar: `410.498.333.333.333`)

**Çıktı:** `plan → sonuç tablosu` uçtan uca çalışıyor (plan elle yazılıyor).

---

### Faz 1 — Türkçe komut anlama hattı · **Hafta 2–6**
Projenin kalbi. Her adım ayrı modül; her biri ayrı ayrı kapatılabilir olmalı (ablasyon için şart).

#### 1a. Normalizasyon ve gövdeleyici (Hafta 2–3)
- [x] Türkçe küçük harf: `I→ı`, `İ→i` (Python `str.lower()` yanlış yapar, kendi fonksiyonunu yaz)
- [x] Noktalama ve kesme işareti: `2024'te`, `İstanbul'daki` → kök + ek
- [x] Sayı ifadeleri: "ilk 5", "en çok 10", "beş" → 5
- [x] Tarih ifadeleri (`nlu/zaman.py`): yıl, ay, tam tarih, "son 3 ay" (verideki son tarihe göre),
      "geçen yıl/bu ay" (bugünün tarihine göre), aralık, "2024'ten beri/sonra/önce/kadar", periyot (aylık, aylara göre)
      Yalnız yıl sayısı aday olarak kalır ("2024'te" / "2024'ten fazla"): rolüne 1c karar verir. Çok anlamlı ay
      adları (ocak, mayıs, ekim, aralık) ancak ipucuyla ay sayılır.
- [ ] Ay listesi/aralığı ("ocak-mart arası", "ocak ve mart"): şemaya `ay_in` işlemi gerekir (şimdilik tanınıyor, filtreye çevrilmiyor)
- [x] Ek ayırıcı **kökle birlikte ekleri de döndürür** (`bölgelere` → kök `bölge`, ekler `[çoğul, yönelme]`); ekler Katkı 1'in girdisi
- [x] Sıfat-fiil: fiil kökü + [edilgen] + -(y)An / -DIK / -mIş (yapıldığı → yap + ıl + dığ + ı); yalnızca `fiil_kokleri` listesindeki köklere
- [x] Kurallı ek ayırıcı: çoğul (-lar/-ler), iyelik (-ı/-i/-sı/-si), hâl ekleri (-a/-e, -da/-de, -dan/-den, -ın/-in, -nın/-nin), -ki, "göre" kalıbı. Ünlü uyumu ve kaynaştırma harfleri (y, n, s) dahil
- [x] Test: "satışların → satış", "bölgeye → bölge", "aylara → ay", "müşterilerin → müşteri"
- [x] Veriye duyarlı sözlük (`nlu/sozluk.py`): sütun adları (tamlama kuralıyla köke indirilir) + kategorik değerler
      + alan sözlüğü (`resources/sozluk.json`) + eşanlamlılar; Türkçe karaktersiz arama
- [x] CLI: `--cozumle` ile kelime kelime çözümleme tablosu
- [ ] Altın standart: ~150 kelime → kök + ekler; çözümleyici doğruluğu (rapor için bileşen değerlendirmesi)

#### 1b. Sütun ifadesi eşleştirme (Hafta 3–4) — İG-9
- [x] Sütun adlarını da normalize et (`Satış_Tutarı`, `satis tutari`, `SatisTutari` aynı şeye dönmeli; ASCII-katlama: ş→s, ğ→g…)
- [x] Komutta çok kelimeli ifadeleri birleştir (en uzun eşleşme; ifadenin ekleri son kelimenin ekleri)
- [x] Puan = kanıt türüne göre sabit puan, adayın en güçlü kanıtı: tam ad / değer 1.0, eşanlam 0.9,
      tamlamanın baş kelimesi 0.8, niteleyici 0.5, bulanık (karakter 3-gram Dice) 0.6 × benzerlik
- [x] `resources/esanlam.json`: ciro→satış tutarı, il→şehir, adet→satış adedi… (tek yönlü; karşılık veride yoksa kullanılmaz)
- [ ] Eşanlam gruplarını iki yönlü yap ("Gelir" sütunlu veride "ciro"): Faz 2'de yeni veri kümeleriyle
- [x] Değer eşleştirme: "İstanbul'daki" → `Şehir == "İstanbul"`; "Marmara bölgesindeki" → tek filtre adayı
- [x] Eşik + belirsizlik: iki aday farkı < 0.15 ise belirsiz, alternatifler döner (İG-12)
- [ ] Kısa kelimelerdeki yazım hataları ("satş") 3-gram ile yakalanmıyor (model deneyinde floret ile birlikte bakılacak)

#### 1b+. Anlam benzerliği katmanı: karma sistem (karar: 2026-12-05)
Olası sorunlar ve önlemler: `RISKLER.md`.
Dil bilgisi kurallarla, kelime anlamı yerel küçük bir modelle. Gerekçe: elle yazılan eşanlam sözlüğü alana özel
ve ölçeklenmiyor; kurumlar (hastane, okul, belediye) KVKK nedeniyle veriyi dış servise gönderemez; büyük dil
modeli özgün katkıyı ortadan kaldırır.
- [ ] **Kendi modelimiz (karar: 2026-12-05):** hazır küçük model (model2vec potion-multilingual-128M) Türkçe
      eş anlam sözlüğüyle uyarlanır: retrofitting (Faruqui vd., 2015). Olası 2. özgün katkı
      - Sözlük: KeNet (Türkçe WordNet, StarlangSoftware; 82 bin kelime, 80 bin eş anlam çifti). İndirme
        `harici/kenet/` (git dışı), bkz. `eval/datasets/KAYNAKLAR.md`. Kapsam: olası kullanıcı kelimeleri 50/51,
        sütun kelimeleri 42/88 (ASCII yazım, türetilmiş kelimeler, İngilizce eksik)
      - Çok anlamlılık (adet ~ regl, no ~ nobelyum, sigorta ~ elektrik sigortası): tüm anlamlar ve "güvenli" çiftler
        (≤3 anlamlı kelimeler) ablasyonla karşılaştırılır; deney kümesine bilerek tuzak örnekler konur
      - Üst kavram (ücret, maaş → düzenli ödeme): yalnız eş anlam ve eş anlam + kardeş kavram (düşük ağırlık)
        ablasyonla karşılaştırılır
      - ASCII sütun adları KeNet kelime listesiyle Türkçeleştirilir (`maas` → maaş, `devamsizlik` → devamsızlık)
      - Elenen: Turkish Semantic Relations Corpus (2026; %98'i LLM üretimi, yayımı belirsiz)
- [x] Model deneyi: `eval/commands/sutun_eslesme.jsonl`, ~160 "ifade → sütun" çifti, türlere ayrılmış (eş anlam,
      üst kavram, ASCII/kısaltma, İngilizce, çok anlamlılık tuzağı, negatif). Önce kullanıcı 30–40 örnek yazar
      (yanlılığı azaltmak için), sonra tamamlanır. Ayar kümesi: satış, hastane, doğalgaz müşteri; sınama kümesi
      (kilitli): okul, İK, müze, raylı sistem, doğalgaz aylık
      Sistemler: kurallar · kurallar + sözlük · kurallar + hazır model · kurallar + bizim model (+ kök yok ablasyonu)
      Ölçüler: ilk-1, MRR, yanlış alarm, boyut, hız; türlere göre ayrı ayrı
- [x] Deney altyapısı: `eval/anlam/` (KeNet okuyucu, Türkçeleştirme, retrofitting), `eval/sutun_deneyi.py`,
      `requirements-deney.txt`; örnekler: 63 kullanıcı + 133 geliştirici (ayar 80, sınama 116)
- [x] İlk sonuç (yalnız ayar kümesi, 2026-12-05): K %63,7 → K+M %72,5 → K+R %72,5–73,8; yanlış alarm %20 sabit.
      Retrofitting varyantları ayar kümesinde ayırt edilemiyor (fark 1 örnek). "Belirsizde model" varyantı işe
      yaramadı (giriş ~ yatış gibi kuruma özel bilgi hiçbir genel modelde yok → kuruma özel eş anlam dosyası)
- [x] Model boyutu: potion-multilingual-128M 507 MB (500 bin parça, çoğu Türkçe dışı). Ürün için yalnız Türkçe
      kelime dağarcığına budanmalı → "K+R küçük": 38 MB
- [x] **Sınama sonucu (bir kez, 2026-12-05; `eval/results/sutun_deneyi_sinama.md`):** K %39,7 · K+M %45,7
      (p=0,016) · K+R %44,0 (p=0,062) · K+R küçük %43,1 (p=0,125). Model hiçbir örneği bozmadı (0 bozulan).
      Karar kuralı K+R küçük'ü seçti. Kuraldaki boşluk: seçilenin K'den anlamlı iyi olması şart koşulmamıştı
      (raporda belirtilecek). Darboğaz eşik: ayarda seçilen τ sınamada yüksek kaldı (yüzey ablasyonu τ 0,35:
      %56,9, yanlış alarm %38,9). Retrofitting doğrulukta hazır modeli geçmedi; kazancı boyut (13 kat)
- [x] **Ürüne alındı (karar c):** `nlu/anlam.py` (model `models/anlam_tr.npz`, git dışı; üretim
      `python -m eval.anlam.kur`), sütun eşleştiricide adım 4. Kuralların çözemediği ardışık kelimeler tek ifade
      olarak sorulur; tamamı eşiği geçmezse en az iki kelimelik en iyi alt dizi. Zaman kelimeleri ("sene") de
      sorulur. Model yoksa yalnız kurallar. 196 örnekte deneyle 194 aynı, 2 farkta ürün doğru (sınama: ölçüm
      sayılmaz). `--no-anlam` bayrağı
- [ ] Eşik ve varyantlar Faz 2'nin yeni komut kümesinde yeniden ölçülür (sınama kümesi artık ayar için kullanılmaz)
- [ ] Plan oluşturucu (1f) yazılınca anlam modeli ona da bağlanır; model yoksa uyarı her modda gösterilir
- [x] Deneyde çıkan kural hataları (düzeltildi; ayar kümesinde K %63,7 → %70,0, K+R küçük → %75,0, yanlış
      alarm 3/15 → 2/15; sınama kümesiyle ölçülmedi):
      - "yıllar" → `yil` bulunamıyordu: Türkçe yazılış alan sözlüğünde bulununca karaktersiz yazılmış sütun
        aranmıyordu → `Sozluk.kayitlar` ikisini birleştirir. "sene" → esanlam.json `yıl`
      - "fatura" → "fatur + a", "satıcı" → "satıç + ı" (kökbulucu): genel Türkçe kelime listesi
        (`resources/genel_kelimeler.txt`, KeNet) bilinmeyen köklerin önüne geçer; eşitlikte ses değişmesi olmayan
        kök ("adı" → ad, at değil)
      - "satıcı adı" → Satış Adedi, "fatura" → Sigorta Türü (bulanık yanlış alarm): gerçek kelime yazım hatası
        sayılmaz; yalnız biri ötekini içeriyorsa aday olur ("tarihli" ~ tarih, "poliklinik" ~ klinik)
      - "satış sayısı" → Satış Tutarı (K1a eziyordu): esanlam.json `satış adedi`
      - ünlü düşmesi ("Taburcu Şekli" → "şekl"): genel listeyle geri konur → "şekil"
- [ ] Modele kural katmanının kök biçimi verilir ("yatış sürelerinin" → "yatış süre"); köklü/köksüz ablasyonu
- [x] Yalnızca sözlükte karşılığı olmayan kelimelerde devreye girer; anlam kanıtı = 0,7 × benzerlik (sözlük kanıtlarının altında)
- [ ] `esanlam.json` satışa özel olmaktan çıkar: küçük genel terim listesi + kuruma özel ek dosya
- [ ] Kategorik değerler modelle eşleşmez (şimdilik; deneyde ayrıca ölçülür)
- [ ] Sentetik verilerde görülen zayıflıklar (deney kümesine girsin):
      "devamsızlık" → `devamsizlik_gun` yalnız 0.5 (baş kelime "gün" olduğu için niteleyici sayılıyor);
      "izin günleri" → `KullanilanIzinGun` 0.5; "personel sayısı" → `PersonelNo` 0.5 (aslında sayım: 1c/1d işi);
      "not" → `final_notu`/`vize_notu` belirsiz (doğru davranış)
- [ ] Türkçe komut ↔ İngilizce sütun adı ("yolcu sayısı" ↔ `passanger_cnt`): İBB raylı sistem verisi

#### 1c. Hâl eki → rol çıkarımı (Hafta 4) — Katkı 1, ana katkı (karar değişti 2026-12-17: ana katkı P5; bkz. "1. Özgün katkı")
- [x] `nlu/case_roles.py`: ek ve kalıplardan plan rolü (2026-12-06; `tests/test_case_roles.py`, `--cozumle`'de
      "Rol ipuçları"). Kararlar: 1a yalnız ipucu + puan, kararı 1f verir · 2a/3a ilgi tamlamasında iki kelimeye
      bakılır, tamlayanın türü belirler (sayısal → ölçü, kategorik → boyut, değer → filtre, kategorik + "sayısı" →
      sayılan); araya eksiz işlem kelimesi girebilir ("kliniklerin ortalama yatış süresi") · puan ekin gücüne göre
      (-daki 0,95 > -da 0,9 > -ın 0,85 > yalın 0,75; yıl + -de 0,85 > yalın yıl 0,5); ek ipucu yoksa yalnız sütun
      türü (0,4 / 0,3) · "2024'ten fazla" karşılaştırmadır, zaman değil · karşılaştırmanın sütunu: soldaki, yoksa
      sağdaki ölçü, yoksa tek ölçü. Ölçü sütunu kestirimi geçicidir (`olcu_sutunlari`; 1d gelince değişir)
  | Kalıp | Örnek | Rol |
  |---|---|---|
  | sayı + bulunma (-de/-da/-te/-ta) | 2024'te | zaman filtresi (`yil==`) |
  | ad + -daki/-deki | İstanbul'daki | değer filtresi |
  | ilgi (-ın/-in/-nın) | satışların | ölçü (neyin hesaplandığı) |
  | yönelme + "göre" | bölgelere göre | boyut |
  | -lık/-lik (zaman kelimesi) | aylık | zaman periyodu |
  | çıkma (-den/-dan) + "fazla/az/büyük" | 1000'den fazla | karşılaştırma filtresi |
- [ ] Rol bilgisi sütun eşleştirme ve niyet çıkarımına ek kanıt olarak verilir (tek başına karar vermez): 1f'de
- [ ] "1000 üzeri/üstünde/altında" kalıpları ("altı" sayı kelimesiyle karışıyor), "en az 5" (sıralama mı eşik mi)
- [x] Tek ölçü kuralı (Karar 4a: yalnız tam bir ölçü sütunu varsa; ölçü konumu: ilgi ekli tamlayan, işlem
      kelimesinden sonra, iyelikli işlem kelimesinden önce): tabloda tek ölçü sütunu varsa, ölçü rolündeki ama hiçbir sütuna eşleşmeyen kelime ona
      bağlanır ve açıklamada belirtilir ("ziyaretçi → Değer, tablodaki tek ölçü olduğu için"). Geniş tablodan gelen
      `Değer` sütunu için gerekli
- [x] Ablasyon bayrağı: `--no-case-roles` (ekler yok sayılır, yalnız sütun türü ipucu; şimdilik `--cozumle`'de,
      1f'de plana bağlanacak)

#### 1d. Anlamsal sütun rolü (Hafta 4) 
- [x] `nlu/roles.py` (2026-12-06; `tests/test_roles.py`, `--profil`'de "rol:" satırı). Kararlar: 1b ana rol + yan
      roller (`Yıl`: zaman + boyut) · 2a sayısal varsayılan ölçü, ≤ 12 değerliyse yan rol boyut; ana rol boyut
      yalnız ad ipucuyla ("sınıf", "kat"…, ≤ 20 değer) · 3a kimlik = adında no/kod/id/tc… ya da kod biçimli metin;
      "hepsi farklı" tek başına yetmez (`Satış Tutarı` ölçü) · 4a sayısal zaman = ad ipucu (yıl/ay/gün, İngilizce
      dahil) + değer aralığı; gün/hafta takvimin çoğunu kapsamalı (süre sütunu "izin günü" zaman değil)
- [x] Ad ipuçları `resources/sutun_rolleri.json`'da; ablasyon `--no-roles` (yalnız veri tipi)
- [x] 1c'nin geçici ölçü kestirimi kaldırıldı; 1c sütun türünü 1d'den alır
- [x] Tuzak testleri: yıl sütunu (zaman + boyut), 1–5 puan (ölçü), sınıf 1–4 (boyut, ay değil), "Ay No" (zaman,
      kimlik değil), izin günü (ölçü), çalışma yılı 1–12 (ölçü)
- [ ] Sayısal posta kodu (adında "posta"/"zip" yok ise yakalanmaz), bozuk koordinat sütunları (`longitude` metin)

#### 1e. Niyet/işlem çıkarımı (Hafta 4–5)
- [x] Kurallar (`nlu/intent.py`, 2026-12-06; `tests/test_intent.py`, `--cozumle`'de "İşlem"). Kararlar:
      1b işlem söylenmemişse belirsiz: ölçü varsa toplam çalışır, ortalama/sayım seçenek ("Bunu mu demek
      istediniz?"); ölçü yoksa yalnız sayım [değişti 2026-12-07: soru sorulmaz; toplanabilir ölçü toplanır, yoğun
      ölçünün ortalaması alınır ve uyarılır; bkz. 4. adım "soru azaltma"] · 2a "en çok/en yüksek" boyut varsa sıralama, yoksa maks · 3a
      "sayısı/kaç": sütun adıysa ölçü ("abone sayısı" ~ gaz_abone_sayisi; önündeki kelime aynı sütunun niteleyicisi),
      değilse sayım ("kayıt sayısı", "hasta sayısı") · 4a "aylık" yalnız periyot, eğilim değil
      Ek: "dağılım grafiği" + iki sayısal sütun → ilişki; "ilk/son N", "en çok satılan 5 şehir" → n; satis.jsonl
      11/11 (ayar için kullanıldı, ölçüm değil)
- [ ] "karşılaştır" (iki değer/grup karşılaştırması) için işlem yok: şimdilik toplam + boyut
- [x] Sonra sınıflandırıcı: karakter n-gram TF-IDF + `LogisticRegression` (scikit-learn), şablon komutlarla eğit
      (2026-12-06: `nlu/siniflandirici.py`, eğitim `eval/egitim/`)
- [x] Birleştirme: güçlü kural eşleşmesi varsa kural, yoksa sınıflandırıcı; ikisinin güveni plana yazılır
      (`Niyet.kaynak = "siniflandirici"`, kanıtta güven; kuralın varsayılanı seçeneklerde kalır)
- [x] Grafik türü açıkça söylenmişse ("pasta grafikte", "çizgi ile") yakala → `Niyet.istenen_grafik` (plana 1f yazar)

#### 1f. Plan üretimi, geçerlilik, açıklama (Hafta 5–6) — İG-8, İG-10
- [x] `planner.py` (2026-12-06; `tests/test_planner.py`): `Planlayici` veri başına bir kez kurulur, `planla(komut)`
      → plan + açıklama + "Bunu mu demek istediniz?" seçenekleri. Her rol için en yüksek puanlı ipucu. Kararlar:
      1a birden çok tarih sütunu: adı geçen, yoksa ilki + diğerleri seçenek · 2a mantıksız plan otomatik düzeltilir
      + uyarı · 3a anlaşılmayan komut: plan yok, "Komutu anlayamadım" + veriye göre örnek komutlar · 4a tarih
      sütunu yoksa "yıllık / yıllara göre" sayısal Yıl sütunu boyut (grafik çizgi). Ek: işlem ve ölçü söylenmemiş,
      tabloda tek ölçü var → seçenekli toplam; "tarihe göre" → zaman ekseni; gruplamasız "ilk N" → liste
      Geliştirici komutları (satis.jsonl) tam plan 11/11 (ayar için kullanıldı, ölçüm değil)
- [x] `validator.py` kuralları (kopya döndürür, uyarı ekler):
  - kategorik/kimlik sütunun ortalaması/toplamı → sayım (sütun boyut olur)
  - ölçü gereken işlemde ölçü yok → sayım; dağılımda sütun yok → sayım
  - ilişki için iki sayısal sütun yok → dağılım / sayım
  - eğilim istendi ama zaman sütunu yok → toplam + uyarı (sayısal Yıl boyutsa ona göre)
  - liste sıralaması için ölçü yok → sıralama kaldırılır
  - zaman filtresi verinin tarih aralığının dışında → uyarı (tarih ve sayısal Yıl sütunlarında)
- [x] Sayısal "Yıl" sütununa tarih aralığı/sınırı yıl sayısına çevrilir (arasi [2023, 2024], ">= 2023"): planner
- [ ] Filtre değeri sütunda yok → en yakın değeri öner (değerler veriden geldiği için şimdilik gerekmiyor;
      arayüzden elle düzenlemede gerekecek)
- [x] `explain.py`: "2024 yılı, Şehir = İstanbul filtrelendi; Bölge sütununa ve aylara göre Satış Tutarı toplandı."
      (sütun adları ekli çekim yerine "X sütununa göre": ASCII/İngilizce adlarda ek uyumu güvenilmez)
- [x] `chart_selector.py` (kurallı, Mackinlay tarzı); istenen grafik önce, pasta en çok 8 dilim:

| İşlem / roller | Grafik |
|---|---|
| boyut + ölçü toplam/ortalama/sayım | sütun |
| zaman sütunu ya da sayısal zaman boyutu (Yıl) + ölçü | çizgi (sıralanmışsa sütun) |
| boyut payı | pasta (yalnız istenirse; "pay" kelimesiyle otomatik seçim: Faz 3) |
| ölçü + ölçü (`iliski`: olcu2 → X, olcu → Y) | dağılım |
| tek ölçü dağılımı / kategorik dağılım | histogram / sütun |
| tek sayı sonucu | sayı kartı |
| liste | tablo |

**K2'nin erken sürümü:** ✅ `python -m nlu veri.csv "Bölgelere göre toplam satışları göster"` komut satırından plan + açıklama + sonuç üretiyor (2026-12-06).

---

### Faz 2 — Komut veri kümesi ve değerlendirme · **Hafta 3–12** (paralel yürür)
Risk tablosundaki en yüksek risk bu; **3. haftada başla**, sona bırakma.

- [ ] Etiketleme kılavuzu (1 sayfa): bir komutun beklenen planı nasıl yazılır, belirsiz komut nasıl işaretlenir
- [ ] ≥ 8 veri kümesi: satış, eğitim, sağlık, ulaşım, enerji, nüfus (TÜİK/açık veri), spor, e-ticaret
      Şu an 8: İBB doğalgaz aylık, doğalgaz müşteri, müze, raylı sistem (gerçek, değiştirilmeden) + satış, hastane,
      okul, insan kaynakları (sentetik; hastane/okul/İK `eval/datasets/uret.py` ile sabit tohumla üretilir).
      Bkz. `eval/datasets/KAYNAKLAR.md`
- [ ] Komut üretimi (hedef ≥ 400, ideal ~600):
  - şablonlarla üretilen (~%50): `"{boyut}lara göre {islem} {olcu}"` + ek çekimleri
  - elle yazılan (~%30)
  - arkadaşlardan toplanan gerçek komutlar (~%20) — kısa bir Google Form ile
- [ ] Format: `eval/commands/*.jsonl` → `{"veri": "...", "komut": "...", "beklenen_plan": {...}, "belirsiz": false}`
- [ ] **Olgu etiketleri** (H1–H4 ölçümü ve olgu bazlı hata analizi için): `"olgular": ["cekimli_sutun", "ascii_sutun",
      "esanlam", "deger_filtresi", "tarih_ifadesi", "gore_kalibi", "goreli_tarih", "siralama"]`
- [ ] **Eğitim/test ayrımı veri kümesine göre** (test veri kümeleri eğitimde hiç görülmemeli)
- [ ] Baseline'lar:
  - **B1** anahtar kelime tabanlı basit kural sistemi
  - **B2** ek temizleme olmadan doğrudan dize benzerliği ile sütun eşleştirme
  - **B3** yalnızca sınıflandırıcı, geçerlilik denetimi yok
- [ ] `metrics.py`: niyet doğruluğu, sütun eşleştirme P/R/F1, tam plan eşleşmesi, yürütme doğruluğu, uygun grafik oranı, yanıt süresi
- [ ] Ablasyon: `--no-normalize`, `--no-case-roles`, `--no-roles`, `--no-validator` bayrakları
- [ ] Hipotez H1–H4 sonuç tabloları (bkz. bölüm 1)
- [ ] *(İsteğe bağlı, danışman onayıyla)* Yerel açık kaynak dil modeliyle **referans** karşılaştırması: doğruluk ↔ hız/kaynak ödünleşimi (sistemin parçası değil)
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
- [ ] Özellik havuzundaki (bölüm 6) Should maddeleri
- [ ] Örnek komut önerileri (yeni kullanıcı için, kullanılabilirlik hedefi)

---

### Faz 4 — Kullanıcı testi, rapor, sunum · **Hafta 11–14**
- [ ] 3–5 kişiyle kullanıcı testi: yardım almadan ilk analiz yapabiliyor mu? Gözlem notları
- [ ] Performans ölçümü: 10.000 ve 50.000 satırlık dosyalarla
- [ ] Final raporu: giriş, literatür, yöntem (pipeline şeması), deney düzeneği, sonuç tabloları (baseline + ablasyon), hata analizi, sınırlılıklar
- [ ] Sunum + canlı demo senaryosu (yedek olarak ekran kaydı)

---

## 4. Takvim özeti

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

## 5. Kurallar ve kısıtlar (her fazda geçerli)

- **LLM/ücretli API yok**, her şey yerelde çalışır; veri dışarı gönderilmez.
- Her NLU bileşeni bağımsız modül + açma/kapama bayrağı (ablasyon için).
- Her modül için `pytest` testi; özellikle gövdeleyici ve executor.
- Git: küçük ve sık commit, haftalık `main`'e birleştirme, GitHub'a push (yedek).
- Kural sözlükleri (`resources/`) kodla değil veri dosyasıyla tutulur → hata analizinde hızlı güncelleme.
- Orijinal veri dosyası asla değiştirilmez.
- Yeni özellik fikirleri doğrudan koda değil, önce özellik havuzuna (bölüm 6) girer.

## 6. Özellik havuzu (MoSCoW önceliklendirmesi)

Proje planındaki risk önlemi: *"Aşama 1 kapsamı minimum çalışan ürünle (MVP) sınırlandırılacak; ek özellikler
yöntem aşamasından sonraya bırakılacaktır."* Yeni özellikler bu tabloya eklenir, önceliğe göre ele alınır.

| Öncelik | Özellik | Maliyet | Faz |
|---|---|---|---|
| **Must** (planda) | Grafik PNG, tablo CSV indirme (İG-6) | Düşük | 3 |
| **Must** (planda) | Planı arayüzden düzeltme (İG-12) | Orta | 3 |
| **Should** | Komut geçmişi: önceki komut ve grafikler oturum boyunca listede, tıklanınca yeniden açılır | Düşük | 3 |
| **Should** | Tablodan elle düzenleme (`st.data_editor`) + geri alma + değiştirilmiş veriyi indirme | Düşük–Orta | 3 sonrası |
| **Could** | Hesaplanmış sütun ekleme ("birim fiyat = tutar / adet"); komutla yapılırsa yeni işlem türü → şema ve etiketleme etkilenir | Orta–Yüksek | 4 |
| **Could** | Birden fazla grafiği panoda toplayıp tek seferde kaydetme (PDF/HTML rapor) | Orta | 4 |
| **Should** (karar 2026-12-11) | **Aday oylaması + parça sorusu:** kural ve model adayları sonuçlarına göre gruplanır; anlaşmazlık olan plan parçası kullanıcıya sorulur ("Diğer…" ve sütunların Türkçe karşılıklarıyla), seçim aynı tablo için hatırlanır. Ayrıntı: bölüm 7, "Seçim ve parça sorusu" | Orta–Yüksek | dondurma-3 öncesi |
| **Won't** (bu dönem) | Türkçe komutla kalıcı silme/ekleme | — | — |
| **Won't** | Birden fazla dosyayı birleştirme, veritabanı bağlantısı | Yüksek | — |

**Veri düzenleme ilkeleri:**
- Orijinal dosya asla değiştirilmez; işlemler bellekteki kopyada yapılır.
- "Çıkar", "hariç tut" gibi komutlar **filtre** olarak yorumlanır (gizleme, silme değil).
  Gerekçe: komut anlama %100 doğru olamaz; yanlış anlaşılan "göster" yanlış grafik üretir,
  yanlış anlaşılan "sil" veri kaybettirir.
- Gerçek düzenleme yalnızca tablodan elle yapılır ve geri alınabilir.

## 7. Sıradaki adımlar

### Güncel sıra (karar 2026-12-11)
1. **Y eğitimi** (Kaggle) ve ön kayıtlı ölçümü (DONDURMA.md, "Yeniden eğitim deneyi ön kaydı"); devam kuralıyla
   adaptör seçimi.
2. **Tavan analizi** (aşağıda), yalnız geliştirme kümelerinde: 381, tur1, taze_tur3.
3. **Seçim ve parça sorusu tasarımı:** örneklerle kullanıcıya sunulur, onaydan sonra kodlanır.
4. Ön kayıt, dondurma-3, taze_tur4 (tek ölçüm), kilitli küme (dönem sonu, bir kez).
5. Sonra yalnız arayüz, rapor, sunum; yeni eğitim ya da iyileştirme turu yok.

Yüzde tahminleri tavan analizinden önce hiçbir belgeye yazılmaz.

### Seçim ve parça sorusu (tasarım ilkeleri, karar 2026-12-11)
- **Aday havuzu:** kural (ilk plan ve alternatifi) ve model adayları (seçilen adaptör, diğer adaptör, adaptörsüz model).
- **Anlaşma sonuca göre:** adaylar planların yazısına göre değil, tabloda çalıştırılınca verdikleri sonuca göre
  karşılaştırılır; aynı sonucu veren adaylar anlaşmış sayılır.
- **Soru sırası:** önce ret mi plan mı; sonra işlem, ölçü, grup, filtre. İkiden fazla parçada ayrılık varsa soru
  sorulmaz; kullanıcıdan komutu biraz açması istenir.
- **Seçenekler:** her soruda "Diğer…" seçeneği; seçeneklerde sütunların Türkçe karşılıkları da görünür.
- **Hafıza:** kullanıcının bir sorudaki seçimi aynı tablo için hatırlanır.

### Tavan analizi (karar 2026-12-11)
Geliştirme kümelerinde (381, tur1, taze_tur3) her komut beş gruptan birine ayrılır:
- a) adaylar anlaştı, cevap doğru;
- b) adaylar anlaştı, cevap yanlış;
- c) adaylar ayrıldı, doğru parça adaylardan birinde var ve en çok 2 soru yetiyor;
- d) adaylar ayrıldı, doğru parça hiçbir adayda yok ("Diğer" gerekir);
- e) ikiden fazla parçada ayrıldılar.

Her adayın katkısı: o aday havuzdan çıkarılınca grupların nasıl değiştiği.
taze_tur3 komutları açılmaz: analiz betiği yalnız sayıları ve özeti yazar.

### Ölçüm eğrisi (seçim tasarımı için)
- 0 soruyla doğru; en çok 1 soruyla doğru; en çok 2 soruyla doğru.
- "Diğer" ile gelen doğrular.
- Ortalama soru sayısı, gereksiz soru sayısı, uyarısız yanlış.
- Komut başına model çağrısı sayısı ve ortalama yanıt süresi.

Sanal kullanıcı parça sorularını da yanıtlayacak biçimde genişletilir (doğru planı bilen politika).

### Eski liste

1. Faz 1a: ek ayırıcı — kökle birlikte **ekleri de** döndürecek (Katkı 1 için şart)
2. Literatür notları (BIRDTurk, TURSpider, Chat2VIS dahil) + Türkçe NL2VIS taraması
3. Danışman görüşmesi: sıra değişikliği, Katkı 1 ana katkı, isteğe bağlı dil modeli karşılaştırması
