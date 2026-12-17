# Donan sürüm (taze turdan önce)

**Durum: DONDURULDU** (2026-12-07, git etiketi `dondurma-2026-12-07`). Sistem, sanal kullanıcı akışı ve taze tur
ölçüm betiği yazıldı, geliştirme kümesinde denendi; taze tur bu sürümle ölçülür.

Etiketten sonra `nlu/`, `data/`, `resources/`, `eval/` (ölçüm ve sanal kullanıcı kodu dahil) ve aşağıdaki dosyalar
taze tur bitene kadar değişmez. Doğrulama (taze turdan hemen önce):

    python -m eval.dondurma_dogrula        # taze ve sistem gruplarının sha256 özetleri eval/dondurma.json ile aynı mı

## Kod
- git etiketi `dondurma-2026-12-07` (bu dosyayı içeren commit).
- Python 3.14.0; pandas 3.1.2, numpy 2.5.5, scikit-learn 1.9.1, scipy 1.18.1, openpyxl 3.1.5, requests 2.34.2,
  streamlit 1.68.0, plotly 7.2.0, joblib 1.6.0 (`.venv`).

## Yapılandırma
- `Ayarlar()` varsayılanları; **`red_esigi = 3`** (`nlu/planner.py: RED_ESIGI`). Seçim: maliyet ölçütü (yanlış
  cevap 2, cevaplanabilir komutu reddetmek 1), kademeli sistemin tamamı, elle + kullanıcı (190 komut):
  eşiksiz 34, ≤3 33. **Eşik geliştirme kümesinde neredeyse etkisizdi; seçim tek komuta dayanıyor** (raporda
  yazılır). Taze turda bütün eşiklerin eğrisi (yok, ≤0…≤5) raporlanır; ana sayı ≤3 ile verilir.
- Kademeli: `KademeliPlanlayici`, `KademeAyarlari()` varsayılanları (bütün denetimler açık); kural planı yoksa
  model çağrılmaz; kapsam reddi modele gitmez.
- **Anlam modeli kapalı** (karar 2026-12-07): `Ayarlar.anlam = False` varsayılan; eşik seçimi ve ölçümler bu
  ayarla yapıldı, ölçülen ve sunulan sistem aynı. Ana sayılar `anlam=False` ile verilir.
- **Önceden ilan edilmiş ablasyon:** taze turda `anlam=True` satırı da ölçülür (`--anlam`, `models/anlam_tr.npz`,
  özeti `eval/dondurma.json`'da) ve sonucu ne olursa olsun raporlanır. Gerekçe: anlam modeli kuralların
  tanımadığı kelimelerde yarar; geliştirme kümesinde katkısı yoktu (%92,9 / %92,9), çünkü kurallar o kümenin
  kelimelerini zaten tanıyor. Taze turdaki yeni kelimelerde farklı çıkabilir.

## Yerel dil modeli
| | |
|---|---|
| Dosya | `~/yerel_modeller/gguf/gemma-4-E4B-it-Q4_K_M.gguf` (4 977 171 584 bayt) |
| sha256 | `85a896a047553e842f25297ee5b031d64ff30147d9c4af17b1e4b394cd1fab87` |
| Yedek (sunum, `--qwen`) | `Qwen3.5-4B-Q4_K_M.gguf`, sha256 `00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4`; taze turda ölçülmez |
| Sunucu | llama.cpp `llama-server` build 13043 (commit 6606b17dd), CUDA 12.4 |
| Başlatma | `python -m nlu.model_sunucu` → `-ngl 99 -c 4096 --jinja --reasoning off --reasoning-budget 0`. **dondurma-3'ten beri** iki adaptörle: `--lora adaptor_500_en_iyi.gguf --lora adaptor_Y_son.gguf --lora-init-without-apply`, 4 slot (varsayılan), istekte `cache_prompt: false` ve adaptör ölçekleri (aşağıda, "Dondurma-3") |
| Düşünme | kapalı (`--reasoning off --reasoning-budget 0`; Gemma `enable_thinking=false`'a uymuyor) |
| Bağlam | 4096 jeton (en uzun istem 2709 + cevap 400) |
| İstek | `/v1/chat/completions`, `temperature: 0`, `max_tokens: 400` (`CEVAP_JETON`), `response_format: json_schema` |
| İstem | `nlu/yerel_model.py` (`SISTEM`, 9 örnek, `bicim_duzelt`); kodla birlikte etiketlenir |
| Donanım | RTX 4050 Laptop 6 GB (sürücü 610.78), 16 GB RAM |

**Sıcaklık 0'da da belirlenimsiz:** aynı istem iki çalıştırmada farklı plan verebilir (geliştirme kümesinde
ortak 62 istemin 2'si, ör. "kargosu ulaştırılamamış": bir çalıştırmada `durum == Kayıp`, ötekinde
`durum != Teslim Edildi`). Bu yüzden taze turda modelin ham çıktısı istem özetiyle kaydedilir ve bütün sayılar
o kayıttan hesaplanır; kayıt, sonucun kaynağıdır (yeniden çalıştırmak aynı sayıyı vermeyebilir).

## Sözlükler, eğitim dosyası, veri
sha256 özetleri `eval/dondurma.json`'da: `resources/` (14 dosya: birimler.json, yon.json, yer_kurum.txt,
sozluk.json, ...), `eval/egitim/islem_egitim.jsonl` (işlem sınıflandırıcısı her açılışta bundan eğitilir,
sabit `random_state`), `eval/datasets/` (13 veri dosyası), `models/*.npz` (git dışı), iki gguf (git dışı).

**İki grup (karar 2026-12-09).** `eval/dondurma.json` iki gruptur, doğrulayıcı ikisini ayrı raporlar:
- **taze**: proje DIŞINDA, `C:\Users\Tunahan\taze_testler\` (`eval/taze_klasoru.py`, ortam değişkeni
  `TAZE_KLASORU`; klasör içi düzen serbest, dosyalar adıyla bulunur). Şimdi 6 dosya: `taze_tur2_yz.jsonl`,
  `sarj_istasyonlari.csv`, `taze_tur3.jsonl`, `izbb-hava-kalitesi-olcum-degerleri.csv`,
  `izbb-kultursanat-etkinlikleri.csv`, `izbb-sebzemeyve-hal-fiyatlari.csv`. İçeriklerine bakılmadan, yazıldıkları
  gün eklenir (`--taze-ekle`; kayıtlılar yeniden yazılmaz) ve **hiç değişmez**: farklı ya da eksik taze dosya
  **hatadır** (çıkış kodu 1). Eğitim öncesi (2026-12-08) ve sonrası ölçümün aynı dosyayla yapıldığının kanıtı budur.
  Proje içinde (eski yer: `eval/commands/taze_*.jsonl`, `eval/datasets/taze/`) kalan taze dosya uyarılır.
- **Taşıma (2026-12-09).** Taze dosyalar proje içindeyken kilitlendi (taze_tur3 ve üç İzmir CSV'si bu gün,
  `--taze-ekle`), sonra kullanıcı onları `taze_testler/` altına taşıdı. Kayıt adları `eval/...` yerine
  `~/taze_testler/<ad>` oldu; **özetler aynen korundu** (dosya içeriği değişmedi). Ölçüm betikleri
  (`run_experiments`, `taze_tur`) proje içinde bulamadıkları veri dosyasını bu klasörde adıyla arar.
- **Dil etiketi** açıkça yazılır (`eval/taze_diller.json`; sezgisel `veri_dili` yalnız etiketsiz dosyada):
  dört taze veri dosyasının dördü de **Türkçe sütunlu**.
- **Görülmedi kaydı (2026-12-09).** Kullanıcı `taze_tur3.jsonl`'i düzenlerken ekranında "Updated
  eval\commands\taze_tur3.jsonl +11 -11" ve dosyanın satırları göründü. Oturum kaydı, içerik açılmadan, betikle
  tarandı (yalnız sayılar yazdırıldı). Bu fark iki kez kaydedilmiş (dosya oluşturulurken 69, düzenlenirken 56
  satır), ikisinde de yalnız arayüzün kullanıcıya gösterdiği alana; **modelin bağlamına giren metinde bu
  satırlardan hiçbiri yok (0/69, 0/56)**. Son üç oturumda `taze_tur2_yz.jsonl` ve İzmir CSV'leri için fark kaydı
  yok; `sarj_istasyonlari.csv` için de yok. (`dogrula_planlar.py` farkındaki 2 eşleşme `from pathlib import Path`
  gibi genel kod satırları.) Sonuç: taze tur 3'ün hiçbir satırı görülmedi.
  - Taranan metin, modelin gördüğü her şeydir: kullanıcı mesajları, modelin kendi mesajları ve düşünmesi, araç
    çağrılarının girdileri ve çıktıları, sistem ekleri.
  - Ek tarama, `test_komut_dosyasi_gecerli` hata çıktıları (bu testin iddia mesajı komut metnini yazdırır):
    - Komut metni hiçbir oturumda görünmedi.
    - 2026-12-08/09 oturumunda taze_tur2_yz için yalnız şu satırlar görüldü: test adı (dosya adıyla) ve
      "test_ornek_komutlar.py:22: AssertionError". Bu satır anlamamalı-plan iddiasıdır.
    - Bundan çıkan tek bilgi: taze_tur2_yz'de anlamamalı işaretli bir satırda `beklenen_plan` var. Bu bir
      etiket biçimi bilgisi; komut içeriği değil.
- **Git geçmişi (2026-12-09, yalnız commit kimliği + dosya adı tarandı).**
  - `taze_tur2_yz.jsonl`, `taze_tur3.jsonl`, `sarj_istasyonlari.csv` ve üç `izbb-*.csv` HİÇBİR commit'e girmedi.
    Hep izlenmeyen dosyaydılar, bu yüzden taşıma git'te silme olarak görünmedi.
  - Taze tur 1 (`taze_tur.jsonl`, kapalı tur) bilerek commit edildi (a23d604).
- **Kilitli küme herkese açık kaldı.**
  - Kilitli dosyalar (`kilitli.txt`, `kilitli_plan.csv` şablonu, `kilitli_sutunlar.txt`) yalnız `6315b43`
    commit'inde (2026-12-06 11:21). Sonra hiçbir commit onlara dokunmadı; depodaki plan dosyası 12-06 tarihli
    şablondur.
  - İlk push: 2026-12-06 12:51:28 +0300 (`ffa6494`, origin/main reflog).
  - 2026-12-09 öğleden sonra iki girişsiz kontrol yapıldı. İkisi de kullanıcı gizliye çevirdiğini söyledikten
    sonraydı. API `"private": false, "visibility": "public"` döndürdü; web ve raw adresleri 200 verdi. Yani
    depo bu kontrolde hâlâ herkese açıktı ve push yapılmadı.
  - Kilitli komutlar en az 2026-12-06 12:51'den depo gerçekten gizlenene kadar herkese açıktır. Gizlenme
    zamanı, girişsiz kontrol 404 verdiğinde buraya yazılır.
  - Dönem sonu raporunda yazılmalı. Komutların yazarı kullanıcıdır; sistemi geliştiren (Claude) dosyaları hiç
    açmadı.
- **Testler taze klasörünü okumaz (karar 2026-12-09).**
  - `tests/conftest.py`, test modülleri içe aktarılmadan önce `TAZE_KLASORU`'yu var olmayan bir yere çevirir.
  - Taze komut dosyalarının geçerliliği ayrı betikle denetlenir: `python -m eval.taze_gecerlilik`
    (`eval/komut_denetimi.py`). Betik yalnız dosya adı, satır numarası ve hata türü yazdırır.
  - İlk denetim (2026-12-09): iki dosyada da 0 hata. Uyarılar:
    - taze_tur2_yz satır 43–47: `anlamamali_plani_bos_alan`.
    - taze_tur3 satır 21, 22, 45, 46, 68, 69: `anlamamali_plani_bos_alan`.
  - Bu uyarı, anlamamalı satırda boş bir `beklenen_plan` alanı olduğu anlamına gelir. Ölçüme etkisi yok, çünkü
    anlamamalı komutun planı okunmaz.
  - Eski testin "satır 22: AssertionError"ı bu biçim farkıydı. 22, test dosyasının satırıydı; komut dosyasının
    değil.
- **Kilitli küme proje dışında (karar 2026-12-09):** `C:\Users\Tunahan\taze_testler\kilitli\`
  (`eval/taze_klasoru.py: KILITLI_KLASORU`). Bu alt klasör taze kilidine girmez.
- **Türev çıktılar proje dışında (karar 2026-12-09).**
  - Taze ya da kilitli girdiyle çalışan `run_experiments` (`--cikti`), `sanal_kullanici` (`--ham`) ve
    `taze_tur` (`--klasor`) proje içine yazmayı reddeder. Önerilen yer: `taze_testler\sonuclar\`.
  - `.gitignore` taze ve kilitli adlarını dışarıda tutar.
  - Komut satırı aracının sütun anlamlandırma önbelleği zaten proje dışında (`~/.turkce_veri_asistani/`).
  - Projedeki `eval/anlamlandirma/` önbelleğinin 16 dosyası yalnız geliştirme tablolarına ait (anahtar
    karşılaştırmasıyla doğrulandı).
- **Kilitli grup (karar 2026-12-09):** `eval/dondurma.json`'da ayrı `kilitli` grubu var; `dondurma_dogrula`
  bunu ayrı bir satırda raporlar.
  - `kilitli.txt` ve `kilitli_sutunlar.txt` içerikleri açılmadan, yalnız sha256 özetiyle kilitlendi
    (`--kilitli-ekle`).
  - Taze grubu gibi, farklı ya da eksik dosya hatadır (çıkış kodu 1).
  - `kilitli_plan.csv` kullanıcı doldurduktan sonra `--kilitli-ekle --plan` ile kilitlenecek. O zamana kadar
    raporda "bekliyor" görünür.
- **Taşıma tamam (2026-12-09, kullanıcı taşıdı).**
  - `kilitli.txt`, `kilitli_plan.csv` ve `kilitli_sutunlar.txt` artık `taze_testler\kilitli\` içinde. Git'teki
    silme commit edildi.
  - `eval\results\2026-12-08_taze_tur2_yz_once` artık `taze_testler\sonuclar\` içinde.
  - Bu sonuç klasörü hiçbir commit'e girmedi (`git log --all -- <yol>` boş; `eval/results/` baştan beri
    `.gitignore`'da). Yalnız yol sorgulandı, içeriğe bakılmadı.
  - `.gitignore`'a ayrıca `eval/results/*taze*/` ve `eval/results/*kilitli*/` eklendi.
  - Betikler:
    - `run_experiments` ve `taze_tur` komut dosyasını projede bulamazsa adıyla önce `kilitli\`, sonra taze
      klasöründe arar (`komut_yolu`).
    - `taze_tur --taban <ad>` eski ölçümü `taze_testler\sonuclar\<ad>` içinden okur. Kademeli (ana) satırında
      McNemar yapar ve yalnız sayı yazar, komut metni yazmaz.
- **sistem**: yukarıdaki 37 dosya, etiket `dondurma-2026-12-07`. Geliştirme sürdükçe değişir (ör. K3'te
  `sozluk.json`); farkı **yalnız bilgidir**. Eğitim sonrası ölçümden hemen önce `dondurma-2` etiketiyle yeniden
  kilitlenir, LoRA adaptörünün özeti de girer:
  `python -m eval.dondurma_dogrula --sistem-yaz dondurma-2 --adaptor <adaptör.gguf>` (aynı anda `git tag dondurma-2`).

## Taze tur kuralı (karar 2026-12-07)
- **Yazılım hatası** (çökme, istisna, dosya okunamaması, ölçüm kodunun yanlış saydığı durum) düzeltilebilir.
  Düzeltme ayrı bir commit'tir, raporda hangi komutları etkilediğiyle birlikte yazılır, etkilenen komutlar
  düzeltmeden önceki ve sonraki hâliyle verilir.
- **Anlama / kural hatası** (yanlış sütun, yanlış işlem, yanlış filtre, gereksiz red) **düzeltilmez**; olduğu gibi
  raporlanır. Bu hatalar 2. dönemin iş listesine girer; o turun sayılarını değiştirmez.
- Sınır belirsizse (ör. sözlükte eksik kelime) anlama hatası sayılır.
- Etiketler (beklenen planlar) sistem komutları hiç görmeden yazılır ve tur boyunca değişmez. Etiket hatası
  bulunursa düzeltilmez; raporda ayrıca listelenir.
- Ölçülecek satırlar ROADMAP "Taze tur ölçüm planı"nda; "ilk 2'de doğru" kullanıcının doğru seçeneği seçtiğini
  varsayar, sanal kullanıcı akışı bunu ayrıca ölçer.

## Sanal kullanıcı akışı (`eval/sanal_kullanici.py`, karar 2026-12-07)
- Her veri dosyası bir oturum; komutlar dosya sırasıyla; seçimler sisteme bildirilir (tarih sütunu hafızası
  sonraki komutları etkiler).
- **Soru engelleyici değil:** sistem ilk planı çalıştırıp sonucu gösterir, seçenekleri ve görünümleri altına
  koyar (`nlu/__main__.py` `_isle`). İlk plan doğruysa 0 tık, doğru olan bir seçenekse 1 tık. Plan yoksa
  (anlaşılmadı) yalnız seçenekler gösterilir, cevap için seçim gerekir. `--engelleyici` satırı: arayüz soruyu
  cevaptan önce sorsaydı, seçenek sunulan her komutta ilk plan doğru olsa da 1 tık sayılırdı; bu da raporlanır.
- **Politika a (gerçekçi, ANA SAYI):** kullanıcı yalnız ilk 2 öğeye bakar (ana plan + ilk seçenek/görünüm).
  **Politika b (bilge, ÜST SINIR):** bütün listeye bakar.
- Anlaşılmayan / kısmi komut yeniden yazılmaz, kısmi sonuç istenmez: cevapsız. Anlamamalı: plan da seçenek de
  yoksa doğru red.
- Model cevapları istem özetiyle ham kayda yazılır; `--kayittan` sunucusuz aynı sonucu verir (geliştirme
  kümesinde denendi: aynı).
- Geliştirme kümesi (381, `eval/results/2026-12-07_sanal_kullanici/`): kademeli a = b: 0 tıkta 349, 1 tıkta 7,
  doğru 356/364, yanlış 7, cevapsız 1, anlamamalı red 15/17, toplam 7 tık; engelleyici olsaydı 0 tıkta 337,
  19 tık. Hafıza hiç devreye girmedi: geliştirme kümesindeki tarih sorularında ilk plan zaten doğruydu.

## Taze tur ölçüm betiği (`eval/taze_tur.py`, karar 2026-12-07)
İki aşama:
1. `--calistir` (sunucu açık): model **bütün komutlarda** bir kez çalışır (yalnız model satırı); kademeli düzenin,
   denetim ve eşik satırlarının, anlam ablasyonunun ve sanal kullanıcı oturumlarının sorduğu her istem de sorulur.
   Ham cevaplar istem özetiyle `<klasör>/model_kaydi.jsonl`'e yazılır (yarıda kalırsa kaldığı yerden sürer).
2. Her çalıştırmada bütün satırlar **yalnız bu kayıttan** hesaplanır (sunucu gerekmez). Kayıtta olmayan istem
   sayılır ve raporlanır (0 olmalı).

    python -m eval.taze_tur eval/commands/taze_tur.jsonl --taze-tur --klasor eval/results/<tarih>_taze_tur --calistir
    python -m eval.taze_tur eval/commands/taze_tur.jsonl --taze-tur --klasor eval/results/<tarih>_taze_tur

- **Satırlar:** yalnız kural · yalnız model (zengin girdi: kuralların çözümlemesi istemde, modelin planı tek
  cevap) · **kademeli (ana)** · kademeli önce model (modelin planı seçenek olarak sunulduğunda ilk sıraya,
  kuralınki seçeneğe; yalnız sıra farkı) · denetimler birikimli (kapalı / + aynı tablo, geçerlilik /
  + toplanabilirlik / + hâl eki = ana) · anlam açık (yalnız kural, kademeli) · eşik eğrisi (yok, ≤0…≤5; ana ≤3)
  · sanal kullanıcı (a ana, b üst sınır, a engelleyici).
- **Ölçütler:** ilk planda doğru, ilk 2'de doğru, soru, gereksiz soru (ilk plan doğru, belirsiz etiketli değil),
  kapsama, cevaplananda doğruluk, anlamamalı red, maliyet (yanlış 2, gereksiz red 1, anlamamalıya cevap 2).
- **Önceden belirlenmiş McNemar testleri** (tam, iki yönlü, yalnız cevaplanmalı): kademeli / yalnız kural (ilk 2);
  önce kural / önce model (ilk plan); denetimler açık / kapalı (gereksiz soru yok — **Katkı 1'in kanıtı**) ve
  aynı çift ilk 2'de doğruda (denetimler doğru cevabı kaybettirmemeli).
- Ekrana ve `ozet.md`'ye yalnız özet; komut başına sonuç `komutlar.jsonl`'de (taze turda tur kapanana kadar
  açılmaz, ROADMAP "Taze tur dosyası").
- **Ön kayıt: kısmi cevap ve üç sınıf (karar 2026-12-09; taze içeriği görülmeden yazıldı).**
  - Birincil ölçüt değişmez. Cevaplanabilir komutta ilk plan beklenen planla aynı değilse yanlıştır; kısmi cevap
    da buna dahildir. Anlamamalı komutta yalnız ret doğrudur.
  - Ek ölçüt (`eval/taze_tur.py: sinif`): her komut üç sınıftan birine girer.
    - Doğru: birincil ölçütle aynı.
    - Uyarılı: yanlış ama kullanıcı bir eksiklik işareti görüyor. İşaretler: kısmi cevap uyarısı ("Uygulayamadım",
      "Tanımadığım kelime", "Bu ayrı bir istek"), "kısmen anlaşıldı", cevaplanabilir komutta "anlayamadım",
      seçenekli soru.
    - Sessiz yanlış: işaretsiz yanlış plan ya da anlamamalı komuta düz cevap.
  - Sessiz yanlış oranı, tüm komutlar (cevaplanabilir + anlamamalı) paydada olmak üzere her satırda ayrıca
    raporlanır.
  - Kullanıcı onayı (2026-12-09): cevaplanabilir komutta "anlayamadım" ve seçenekli soru uyarılı sayılır.
  - **Süzgeçli ve süzgeçsiz (2026-12-09).**
    - Kural ile model eşdeğer planı bulunca "Tanımadığım kelime" uyarı değil, sonucun altında küçük bir nottur
      (`PlanSonucu.notlar`). Süzgeçli sayımda (ana) not uyarı sayılmaz.
    - Taze ölçümlerde üç sınıf hem süzgeçli hem süzgeçsiz raporlanır. Süzgeçsiz sayımda not uyarı sayılır.
    - Süzgecin bedeli raporda açıkça yazılır. Geliştirme kümesinde, kayıtlı model planlarıyla:
      - 381'de doğru plandaki 50 uyarının 39'u kalktı.
      - tur 1'de 5 gerçek uyarı sessiz yanlışa döndü (model de aynı yanlış planı buldu).
- **Liste geleneği ve etiket düzeltmesi (karar 2026-12-09).**
  - Soru: sıralamasız listede kullanıcı bir sütun adı verirse o sütun ölçü olsun mu?
  - Geliştirme etiketlerinde adı verilen ama ölçüye yazılmayan sütun 4 kez geçiyor:
    - kullanıcı 10 (şube), kullanıcı 18 (ilçe ve ısınma türü), tur 1:6 (meslek): ölçüde yok;
    - tur 1:58 ("tüm cihaz türleri"): boyutta.
  - Ölçüye yazılan 1 kez: tur 1:7.
  - Çoğunluk kural: listede `olcu` yalnız sıralanan sütundur; sıralamasız listede null (uzun istem kural 14,
    SEMA.md, üreteç).
  - Aykırı etiket düzeltildi: `gelistirme_tur1.jsonl` satır 7'de `olcu` "Quality of Sleep" -> null.
- **Ön kayıt: eşdeğer planlar (karar 2026-12-09).**
  - Doğruluk plan eşitliğiyle belirlenir (`eval/metrics.py: tam_plan_ayni`). Sonuç tablosu eşitliği
    (`tablolar_ayni`, "yürütme doğruluğu") yalnız ikincil ölçüttür; kademeli yolda bir de modelin planını
    elemek için kullanılır (`tablo_ayni`).
  - Yalnız yazım farkı olan filtreler eşit sayılır (`esdeger_filtre`):
    - tek elemanlı `in` ile `==`, tek elemanlı `not in` ile `!=`;
    - tek aylı `ay_in` ile `ay==`, tek yıllı `yil_in` ile `yil==`;
    - listelerde sıra ve tekrar fark etmez.
  - Sonucu değiştirebilecek hiçbir fark eşit sayılmaz.
  - Geliştirme kümelerinde (381, tur 1, kapsam, çoklu; yalnız kural ve kayıtlı modelle kademeli) değişen komut
    0. Etiketler ve kurallar zaten aynı yazımı kullanıyor; kural, modelin farklı yazımına karşı önlemdir.
- Belirlenimlilik: hesaplama iki ayrı süreçte farklı `PYTHONHASHSEED` ile birebir aynı sonucu verdi.

### Geliştirme kümesinde prova (381 komut, `eval/results/2026-12-07_taze_tur_provasi/`)
Bugünkü ölçümlerle karşılaştırma (eşik ≤3):

| satır | prova | bugünkü ölçüm | not |
|---|---|---|---|
| yalnız kural: ilk / ilk 2 / soru / anlamamalı red | 349 / 350 / 13 / 15 | 349 / 350 / 13 / 15 | aynı |
| kademeli: ilk / ilk 2 / soru / anlamamalı red | 349 / **357** / 23 / 15 | 349 / 356 / 23 / 15 | +1: model belirlenimsizliği ("kargosu ulaştırılamamış") |
| eşik eğrisi maliyeti (yok, ≤0…≤5) | 34, 73, 36, 34, 33, 34, 34 | 34, 73, 36, 34, 33, 34, 34 | aynı |
| sanal kullanıcı a: 0 tık / 1 tık / doğru | 349 / 8 / 357 | 349 / 7 / 356 | aynı komut (+1) |
| yalnız model, elle 151 | 111 | 110 (model seçimi v5) | kural çözümlemesi o günden beri değişti; belirlenimsizlik |

Provada ayrıca: önce model ilk planda 353 (önce kural 349; 7'ye 3, p = 0,34); denetimler gereksiz soruyu
21'den 9'a indirdi (12'ye 0, p < 0,001), ilk 2'de doğru değişmedi (357 / 357); anlam açıkken kademeli ilk 2'de
355 (kapalı 357). Geliştirme kümesi sayıları kanıt değildir.

### Dondurmadan önce düzeltilen yazılım hatası
Prova sırasında bulundu: işlev kelimeleri listesindeki "mi"/"mı", "mu"/"mü" aynı Türkçe karaktersiz yazılışa
düştüğü için hangisinin işlev kelimesi sayılacağı süreçten sürece değişiyordu (`PYTHONHASHSEED`). Kuralların
planı etkilenmiyordu (üç tohumda 381 komutun planı, seçenekleri, açıklanamayan kelimeleri aynı), ama modelin
istemi 4 komutta değişiyor, kayıttan yeniden hesaplama bu istemleri bulamıyordu. Düzeltme `nlu/normalizer.py`
(`_ascii_karsiliklari`, tam yazılış kontrolü bütün kümeye); test `tests/test_dondurma.py::test_cozumleme_tohumdan_bagimsiz`
(eski kodda kalır, yenisinde geçer).

### Aynı türden ikinci hata (2026-12-09)
2026-12-09 kademeli ölçümünde 1 istem kayıtta bulunamadı: tur 1:35 ("… devam yüzdesi 70i geçen …"). Gövde ayırıcı,
kesin sınırlı kelimede ("70i", "2024te") aynı uzunluktaki "belirtme" ve "iyelik" çözümlemelerini kümeden geçirip
yalnız ek sayısına göre sıralıyordu; seçim tohuma bağlıydı (8 tohumdan 1'inde farklı). Düzeltme `nlu/stemmer.py`
(`_sinirli_cozumle`: sıra korunarak tekilleştirme, eşitlikte iyelik); test
`tests/test_stemmer.py::test_kesin_sinirli_cozumleme_karma_tohumundan_bagimsiz`. Kayıttaki istem yeni kodun
istemiyle aynı çıktı: model yeniden çağrılmadı, yeniden hesaplamada kayıtta olmayan istem 0; sonuçlar değişmedi.
Gerileme kontrolü (381 + tur 1 + kapsam + çoklu): fark yok.

## Eğitimden ve doğrulamadan çıkarılan tablolar (karar 2026-12-09)
Kilitli kümeyle olası çakışma, ihtiyaten: kilitli kümenin hangi tabloları kullandığını bilmiyoruz (dosyalar
açılmadı). Bu yüzden kullanıcı güvenli yolu seçti; aşağıdaki tablolar ve geliştirme komutları LoRA eğitimine de,
doğrulamasına da girmez:
- sentetik_okul
- sentetik_ik
- ibb_rayli_sistem_2023
- ibb_dogalgaz_aylik
- ibb_muze_ziyaretci (yalnız doğrulamadaydı)

Doğrulama: gerçek ayakkabı komutları (17) + sentetik sigorta hasar (100). Eksilen eğitim örnekleri kalan tablolara
aynı oranla (yeni alan 200'e proje tablosu 82) yeniden üretildi (`eval/egitim/uretec.py: KILITLI_IHTIYAT`).
Kuralların geliştirme ölçümü bu tabloları kullanmaya devam eder; yalnız modelin eğitim verisinden çıktılar.

## İyileştirme turu ve tur 1 (karar 2026-12-10)
Dondurma-2 öncesi iyileştirme turu (A kimlik sütunu, B ölçek rolü, C tek satır / grup karşılaştırma /
kategorik-sayısal ilişki kalıpları, D eşikte model, E kural-model ortak sıralaması) tur 1'in 25 hatasına bakılarak
tasarlandı. **Bu turdan sonra tur 1 "görülmemiş tablo" göstergesi değildir**; yalnız ara kontrol olarak raporlanır.
Görülmemiş veri kanıtı taze kümeler (tur bitince bir kez) ve kilitli kümedir (dönem sonu, dokunulmaz).
Her adımda 381 (+ kapsam, çoklu) bozulan / düzelen komut listesi raporlanır.

## Dondurma-2 ve taze tur 3 ön kaydı (karar 2026-12-10; taze sonuçtan ÖNCE yazıldı)
- **Sürüm:** git etiketi `dondurma-2` (bu bölümü ve `eval/dondurma.json` sistem grubunu içeren commit; sistem grubu
  `--sistem-yaz dondurma-2 --adaptor ~/yerel_modeller/egitim/tam/adaptor_500_en_iyi.gguf` ile yazıldı).
  - **Ana sistem: adaptörsüz** (Gemma-4-E4B Q4_K_M, uzun istem). **İkincil: LoRA 250** (`adaptor_500_en_iyi.gguf`,
    500 adımlık eğitimin 250. adımı, kısa istem).
  - Kademeli ana satır: önce kural, denetimler açık, eşik ≤3, anlam kapalı; iyileştirme turu A–E dahil.
- **Taze set:** `taze_tur3.jsonl` (`~/taze_testler/`, veri dosyaları aynı klasörde adıyla). `taze_tur2_yz` eğitim
  öncesi bir kez ölçüldüğü için bu ölçümün seti değildir.
- **Görülmedi teyidi (bu tur, 2026-12-10):**
  - `dondurma_dogrula`: taze grubundaki 6 dosya kilitli hâlleriyle aynı (sha256), yani 2026-12-09'dan beri
    değişmedi.
  - `git log --all -- '*taze_tur3*'`: 0 commit.
  - İyileştirme turunda (A–E) taze klasöründe yalnız dosya adları listelendi (`ls`) ve özet doğrulaması
    çalıştırıldı; dosya içeriği açılmadı, okunmadı, aranmadı. Tur, tur 1 ve 381'e bakılarak yapıldı.
  - Oturum kayıtlarının içerik taramasını (2026-12-09'daki gibi) bu kez yapmadım: betiğin taze dosyayı okuması
    gerekiyordu, otomatik izin denetimi engelledi. 2026-12-09 taraması: 0/69.
- **Ana ölçüt:** kademeli (ana) satırında ilk planda doğru, sonuç eşdeğerliğiyle (`eval/metrics.py:
  Degerlendirici`: beklenen planla aynı plan, ilişkide sütun sırası önemsiz, ya da aynı boş olmayan sonuç tablosu).
- **Yan ölçütler:** katı plan eşleşmesi (`tam_plan_ayni`, ilk ve ilk 2), ilk 2'de doğru, uyarısız yanlış (sessiz
  yanlış; payda tüm komutlar), anlamamalı komutlarda ret, soru oranı (soru sorulan / tüm komutlar), gereksiz soru
  oranı (ilk planı doğru, belirsiz etiketli olmayan cevaplanmalı komutta soru / cevaplanmalı komutlar),
  tesadüfi eşdeğerlik sayısı (H2 türü). Sonuncusu komutlar açılmadan ayrılamaz; bu yüzden **üst sınır** olarak
  sayılır: ilk planı yalnız sonuç tablosu eşitliğiyle doğru sayılan cevaplanmalı komut sayısı.
- **Sayısal hedefler (kademeli ana satır, sonuçtan önce):**
  - ilk planda doğru ≥ %65;
  - ilk 2'de doğru ≥ %80;
  - uyarısız yanlış ≤ %5 (tüm komutlar);
  - soru oranı ≤ %40 (tüm komutlar);
  - 381'de bozulma yok: iyileştirme turundan önceki ölçüme (`2026-12-10_olcut2_*`) göre kademeli ilk / ilk 2 düşmez
    ve yalnız kural bozulan 0. Tur sonu: adaptörsüz 353/358 (önce 353/358), LoRA 250 352/357 (önce 352/357),
    yalnız kural her adımda bozulan 0.
  - Her oranın %95 Wilson güven aralığı verilir (`eval/taze_tur.py: wilson`); "tuttu mu" nokta tahminine göre
    yazılır, güven aralığı ayrıca okunur. Raporda iki yapılandırma yan yana verilir; hedefler ana sisteme
    (adaptörsüz) uygulanır.
- **Bilinen zayıflıklar (sonuçtan önce):**
  - Anlamsız (anlamamalı) komut reddi tur 1'de 0/8 (D adımından sonra; 381'de 14/16).
  - Geliştirme provasında (tur 1, kayıtlı model) soru oranı %57 (27/47): hedef (≤ %40) tur 1'de tutmuyor.
  - tur 1 bu turda ayar için kullanıldı; görülmemiş tablo göstergesi değildir.
- **Kural:** taze tur 3 bir kez ölçülür (iki yapılandırma, iki ayrı klasör `taze_testler/sonuclar/2026-12-10_taze_tur3_{adaptorsuz,lora250}`);
  yalnız `ozet.md` okunur, `komutlar.jsonl` açılmaz. Anlama hataları düzeltilmez (Taze tur kuralı).

### Taze tur 3 sonucu (2026-12-10, dondurma-2 + 5163f24; yalnız ozet.md okundu)
69 komut (cevaplanmalı 63, anlamamalı 6), 3 veri dosyası, Türkçe sütunlu. Kayıtta olmayan istem 0 (iki yapılandırma).
Sonuçlar: `taze_testler/sonuclar/2026-12-10_taze_tur3_{adaptorsuz,lora250}/ozet.md`.

| kademeli (ana) | adaptörsüz (ana sistem) | LoRA 250 (ikincil) | hedef |
|---|---|---|---|
| ilk planda doğru | 26/63 %41,3 (GA %30,0–53,6) | 29/63 %46,0 (GA %34,3–58,2) | ≥ %65: tutmadı |
| ilk 2'de doğru | 29/63 %46,0 (GA %34,3–58,2) | 36/63 %57,1 (GA %44,9–68,6) | ≥ %80: tutmadı |
| uyarısız yanlış | 14/69 %20,3 (GA %12,5–31,2) | 15/69 %21,7 (GA %13,6–32,8) | ≤ %5: tutmadı |
| soru oranı | 25/69 %36,2 (GA %25,9–48,0) | 29/69 %42,0 (GA %31,1–53,8) | ≤ %40: adaptörsüz tuttu |
| katı ilk / ilk 2 | 26 / 29 | 29 / 35 | yan |
| anlamamalı ret | 1/6 | 3/6 | yan |
| gereksiz soru | 9/63 | 11/63 | yan |
| yalnız tablo eşitliğiyle doğru | 0 | 0 | yan |

- Yalnız kural 24/63 (ilk), 25/63 (ilk 2). Yalnız model: adaptörsüz 20/63, LoRA 250 40/63.
- Kademeli, önce model (LoRA 250): ilk 35/63; önce kural / önce model McNemar 1'e 7, p = 0,070.
- **Yazılım hatası (düzeltildi, 5163f24):** açıklama metni döngüsel periyotta (`haftanin_gunu`) KeyError ile
  çöktü; ölçüm 2. aşamada durdu. Yalnız açıklama metni; plan ve sayılar etkilenmez. Hangi komut olduğu açılmadı.
- **Model çıktısı hatası (düzeltilmedi, anlama hatası sayılır):** adaptörsüz modelin 74 cevabının 21'i şemaya
  aykırı (`ek_olculer` var, `olcu` yok) ve plan kurulamadı; bu komutlarda kademeli kurallara düştü. LoRA 250'de
  bu hata 0 (3 ret: veri değiştirme).
- 381 bozulma yok (bkz. ön kayıt). Hedeflerin üçü ana sistemde tutmadı.
- **Onarım (a) denemesi (2026-12-10, kayıtlardan, sunucusuz; yalnız özet okundu):** model cevabında `olcu` boş,
  `ek_olculer` doluysa ilki `olcu` olur (`nlu/yerel_model.py: cevap_coz`, `TVA_MODEL_ONARIMI=1`).
  - 381 ve tur 1: iki yapılandırmada da bu bozukluk yok; hiçbir sayı değişmedi (karar kuralı boş geçti).
  - taze tur 3, adaptörsüz, yalnız model: 21 bozuk cevabın 21'i plana döndü: 10 doğru, 9 uyarısız yanlış,
    2 anlamamalı komuta düz cevap (ret 2/6 → 0/6). Uyarısız yanlış 28 → 39.
  - taze tur 3, adaptörsüz, kademeli (ana): ilk 26 → 28, ilk 2 29 → 31, uyarısız yanlış 14 → 14, soru 25 → 33
    (%36 → %48; hedef ≤ %40), gereksiz soru 9 → 12. LoRA 250: değişiklik yok (bozuk cevabı yok).
  - **Benimsenmedi** (varsayılan kapalı): bozuk cevapların yarısından fazlası doğruya dönmedi; (b) kararı kullanıcıyla.

## Sözlük kapsamı ayrımı (karar 2026-12-10; taze tur 4'ten ÖNCE yazıldı)

Yeniden eğitilen modelin ölçümünde (`eval/taze_tur.py`, "Sözlük kapsamına göre" bölümü) insan yazımı setler
(tur1, taze_tur3, taze_tur4) komut dosyası başına ayrıca, hedef sütunların kavramının yeni eğitim sözlüğünde
(`eval/egitim/kavramlar.yaml`) olup olmamasına göre verilir. Tanım (`eval/egitim/kapsam.py`), sonuç görülmeden
sabitlendi:

- **Hedef sütunlar:** beklenen planın `olcu`, `olcu2`, `ek_olculer`, `boyut` ve filtre sütunları (zaman sütunu
  hariç).
- **Sütun sözlükte var:** YALNIZ sütun adının normal biçimi, sözlükteki bir kavramın ad biçimlerinden (tr / en /
  kisa / ascii, tüm seçenekler; kimlik ve tarih kavramları hariç) ya da ifadelerinden (yalın) birinin normal
  biçimine eşitse. Normal biçim: parantezli birim atılır, bitişik büyük harf ayrılır (DailyUsage -> daily usage),
  küçük harf, Türkçe karaktersiz, harf/rakam dışı karakterler boşluk. Modelin ürettiği Türkçe karşılıklar
  (anlamlandırma) **kullanılmaz** (kullanıcı kararı: sınıflandırma modelin çevirisine bağlı olmasın).
- **Komut sınıfı:** tüm hedef sütunlar var -> "var"; hiçbiri -> "yok"; arada -> "kısmen"; hedef sütunu olmayan
  (ret, anlamamalı, salt sayım) -> "hedef sütun yok".
- **Bilinen sınır (kabul edildi):** eşleşme kelimeye bakar, anlama değil; aynı kelime farklı konuda da eşleşir
  (tur1'de okul tablosundaki `branch`, sözlükteki şube "Branch" ile). Ölçülen şey "model bu sütun adını eğitimde
  gördü mü" sorusudur.
- tur1 (geliştirme, sözlüğün bu sürümüyle): var 1, kısmen 4, yok 34, hedef sütun yok 8 (eşleşen sütunlar: `Age`,
  `branch`). taze_tur3 ve taze_tur4 için sınıflandırma ölçüm betiğinde hesaplanır; dosyalar açılmaz, yalnız
  `ozet.md` okunur.
- Sözlük taze tur 4 ölçümünden sonra değişirse ayrım, ölçümdeki sözlükle (eğitim verisini üreten commit) yapılır.

## Yeniden eğitim deneyi ön kaydı (karar 2026-12-10; eğitimden ve ölçümden ÖNCE yazıldı)

Kod ve eğitim bu kayıttan sonra. Veri: kavram üreteci (`eval/egitim/kavram_uretec.py`, sözlük 53f49e1 ve
sonrası), 200 tablo × 17 komut; tablo düzeyinde bölme, kontrol (doğrulama) tabloları eğitimde yok.

**Karşılaştırılan modeller** (üçü de aynı temel model: `gemma-4-E4B-it`, yerelde Q4_K_M GGUF):
- T: eğitimsiz temel model (uzun istem, `zengin_girdi`; sistemdeki kullanımıyla aynı).
- L250: eski LoRA, adım 250 (`tam/adaptor_500_en_iyi.gguf`; eski veri, 2000 örnek, 157 geliştirme komutu dahil).
- Y: yeni veriyle eğitilecek LoRA. **Yalnız yeni veri** (eski 2000 örnek ve geliştirme komutları yok).
- L250 ve Y aynı LoRA ayarlarıyla: r = 16, öğrenme oranı 2e-4, birikim 4, fp16, kısa istem (`kisa_girdi`), tohum 0,
  Kaggle T4. LoRA'lar kısa istemle ölçülür (eğitimdeki istem).

**Adım seçimi (Y):** yeni kontrol tablolarıyla. Ara doğrulama adım 200, 400, 600 ve sonda (~1 tur). Seçim puanı:
kontrol örneklerinin tümünde sonuç eşdeğerliği (yürütme doğruluğu; ret örneğinde doğru ret nedeni); eşitlikte
erken adım. Ayrık kalıplı örnekler (eğitimde hiç görülmeyen söyleyişler) ve diğerleri **ayrıca** raporlanır;
seçimde ayrı ağırlıkları yok. L250 de aynı kontrol tablolarında, aynı doğrulama koduyla ölçülür (yeni veride
yalnız doğrulama kipi; küçük kod eklentisi).

**Ana ölçüt:** model tek başına ("yalnız model" satırı), insan yazımı ve görülmemiş tablolu setlerde: tur1 +
taze_tur3, cevaplanmalı komutlar (39 + 63 = 102), ilk planda doğru (sonuç eşdeğerliğiyle, `eval/metrics.py`).
Y ile L250 arasında McNemar (tam, iki yönlü, α = 0,05). Birleşik sayı ana sayıdır; tur1 ve taze_tur3 ayrıca
verilir. T de raporlanır (karşılaştırmasız tablo satırı).
- T ve L250'nin taze_tur3 cevapları mevcut model kayıtlarından yeniden hesaplanır (2026-12-10 ölçümü); yalnız Y
  için yeni model çalıştırması yapılır. taze_tur3 dosyası açılmaz; yalnız `ozet.md` ve sayılar okunur.
- **Bilinen yanlılık:** tur1 bir geliştirme setidir ve hataları (tek satır, grup karşılaştırma, kategorik-sayısal
  ilişki) yeni üretecin kalıp seçimini etkiledi; tur1'deki kazanç iyimser olabilir. taze_tur3'ün içeriği üreteci
  etkilemedi (yalnız özet okundu); daha temiz olan odur.

**381 geliştirme komutu (yalnız model, Y ile L250):**
- L250'nin eğitiminde geçen 157 komutta Y için düşüş beklenir (L250 onları gördü); raporlanır, test edilmez.
- Eğitimde geçmeyen 208 komutta anlamlı düşüş olmamalı: McNemar iki yönlü p < 0,05 ve kayıp > kazanç ise ölçüt
  **tutmamış** sayılır.

**Yan ölçütler** (T, L250, Y): kademeli sistemde ilk plan ve ilk 2; sanal kullanıcı başarısı (a, gerçekçi);
uyarısız yanlış; anlamamalı komut reddi; şemaya aykırı cevap sayısı (ek_olculer dolu, olcu boş vb.; onarım kapalı);
sözlük kapsamı ayrımı (var / kısmen / yok, yukarıdaki tanım), set başına.

**Kullanılmayacaklar:** taze_tur4 ve kilitli küme bu aşamada kullanılmaz.

**Karar kuralları (kullanıcı kararı 2026-12-10):**
- **İddia kuralı** (raporda "Y daha iyi" demek için): ana ölçütte Y > L250, McNemar p < 0,05, ve 208 komut ölçütü
  tutmuş. Fark anlamlı değilse raporda yalnız "eğilim" olarak yazılır.
- **Devam kuralı** (hangi adaptörle devam edilir): aşağıdakilerin hepsi tutarsa Y, yoksa L250 kalır.
  1. Ana ölçütte (tur1 + taze_tur3, yalnız model, ilk planda doğru) Y ≥ L250.
  2. 208 görülmemiş komutta anlamlı kayıp yok (yukarıdaki 381 ölçütü).
  3. tur1 + taze_tur3'te: (a) uyarısız yanlış **kademeli sistemde** sayılır (model tek başına uyarı vermediği için
     orada her yanlış uyarısızdır), anlamamalı komutlar dahil tüm komutlarda; Y'li kademeli ≤ L250'li kademeli.
     (b) şemaya aykırı cevap **model tek başına** sayılır; Y ≤ L250.
  4. tur1 yanlılığına karşı: taze_tur3'te tek başına Y ≥ L250 (ilk planda doğru); Y geride kalırsa devam kuralı
     tutmamış sayılır.
- **Ana sistem seçimi** (dondurma-3'te, taze_tur4'ten önce): kademeli sistemde T (uzun istem, adaptörsüz; şimdiki
  ana sistem) ile Y (kısa istem, adaptör) tur1 + taze_tur3'te karşılaştırılır. Ana ölçüt sanal kullanıcı başarısı
  (a, gerçekçi); koşul: kademeli sistemin uyarısız yanlış sayısı T'ye göre artmamalı. Y'nin sanal kullanıcı
  başarısı T'ninkinden yüksekse ve koşul tutuyorsa Y ana sistem olur; eşitlikte ya da koşul tutmazsa T kalır.
  Fark anlamlı değilse (McNemar, sanal kullanıcı başarısı üzerinde) raporda "eğilim" olarak yazılır; seçim yine bu
  kuralla yapılır. Y devam kuralını geçemediyse ana sistem seçimine girmez (T kalır). Ek koşullar (hepsi tutmalı):
  - **Soru oranı** (sanal kullanıcı başarısı seçenek eklenerek şişirilebilir): Y'li kademelinin soru oranı en fazla
    %40 ve T'ninkinden en fazla 5 yüzde puanı yüksek (tur1 + taze_tur3, anlamamalı dahil tüm komutlar; raporlardaki
    soru oranı tanımı).
  - **taze_tur3 tek başına:** Y'li kademelinin taze_tur3'teki sanal kullanıcı başarısı T'ninkinin gerisinde kalırsa
    Y ana sistem olmaz.

## Bilinen sorunlar (dondurma-3'ten önce koda dokunulmaz)

- **Kısaltılmış kimlik adları ölçü sanılabiliyor** (2026-12-10): kavram üreteci tam üretiminde `insaat_projesi_125`
  tablosunun kimlik sütunu `prj_cd` (kısa stil), `rolleri_belirle` tarafından ölçü olarak tanındı. Komutlarda
  kimlik sütunu geçmez; etkisi o tablonun 17 eğitim örneğinin istemindeki profil. Kullanıcı kararı: tablo olduğu
  gibi kalır (gerçekçi gürültü). `nlu/roles.py`'ye dondurma-3'ten önce dokunulmaz.

## taze_tur3 geliştirme kümesi sayılır (kullanıcı kararı 2026-12-11)

Seçim ve parça sorusu tasarımının tavan analizi 381, tur1 ve taze_tur3'te yapılır. Bu analizden sonra taze_tur3
de tur1 gibi **görülmemiş veri göstergesi değildir**; yalnız ara kontrol olarak raporlanır. Yeniden eğitim
deneyinin taze_tur3 ölçümü (yukarıdaki ön kayıt) tavan analizinden ÖNCE yapılır ve önceden yazılan kurallarla
değerlendirilir. taze_tur3 komutları yine açılmaz; analiz betiği yalnız sayıları yazar. Görülmemiş veri kanıtı:
taze_tur4 (dondurma-3'ten sonra, bir kez) ve kilitli küme.

## Yeniden eğitim deneyi: ara sonuçlar (kontrol 340, Kaggle, 2026-12-11)

| | tümü (340) | ayrık (89) | kalan (251) | ret nedeni yanlış | geçerli JSON |
|---|---|---|---|---|---|
| L250 (yalnız doğrulama) | 224 | 61 | 163 | 18 | 340 |
| Y, adım 200 | 283 | 74 | 209 | 1 | 340 |
| Y, adım 400 | 271 | 69 | 202 | 8 | 340 |
| Y, adım 600 | 300 | 77 | 223 | 0 | 340 |
| **Y, adım 765 (son; seçilen)** | **311** | 76 | 235 | 1 | 339 |

Doğrulama süresi: L250 1059 sn, Y adım 200 1111 sn, adım 400 1093 sn, adım 600 1089 sn, adım 765 1099 sn. Eğitim
8,0 sn/adım, toplam 6148 sn. Seçim kuralıyla (tümünde doğru, eşitlikte erken adım) **adım 765** seçildi
(`en_iyi` = `son`). Yerel kopya: `C:/Users/Tunahan/yerel_modeller/egitim/tam/adaptor_Y/`.

- Adım 765'teki tek bozuk JSON (ayrık, `pay` komutu): iç içe nesnede bir kapanış parantezi eksik. Kaggle
  doğrulaması kısıtsız üretimle yapılır; yerel sunucu `json_schema` ile kısıtladığı için bu tür hata orada oluşmaz.
- Adım 400'deki düşüş geçici: 8 ret nedeni hatasının 7'si `tabloda_yok` yerine `anlamsiz`.
- **L250'nin 18 yanlış ret nedeni** (beklenen -> verilen): `anlamsiz` -> `veri_degistirme` 5 (örn. "kendini
  tanıt"); `tabloda_yok` -> serbest metin ("veri setinde bulunmayan sütun" vb., şemadaki ad değil) 8,
  -> `veri_degistirme` 3, -> `veri_seti_yok` 1; `tahmin` -> `veri_degistirme` 1. Yani L250'nin hatalarının
  yarısı nedeni şemadaki adla yazmamaktan geliyor; yerel sunucuda ret nedeni şemada `enum` ile kısıtlı
  (`nlu/yerel_model.py`), bu yüzden bunların bir kısmı orada doğru ada düşebilir (kontrol ölçümü kısıtsızdır).
- Y adım 765'in tek yanlış ret nedeni: `tahmin` -> `tabloda_yok` ("seneye temizlik sureis ne kadar olur").
- **Kazanç nereden geliyor:** adım 200'den 765'e kazancın neredeyse tamamı eğitimde görülen kalıplarda (kalan
  +26 örnek, ayrık +2). Ayrık parçada adımlar arasında fark yok (74, 77, 76). Bu yüzden adım 765'in kontrol
  kümesindeki %91,5'i insan yazımı komutlar için **beklenti olarak kullanılmaz**.
- **Gelecek deneyler için ders** (bu deneyde seçim kuralı değişmez): adım seçimi ayrık parçaya (eğitimde görülmeyen
  söyleyişler) göre yapılmalı; bütün kontrol örnekleri görülen kalıplara yakın kayboluyor.

**Rapor dili (kullanıcı kararı 2026-12-11):**
- "Ezber değil, genelleme" yazılmaz. Yazılan: Y'nin kazancı ayrık kalıplarda +14,6, kalanda +18,3 puan (adım 200).
  L250 de ayrıkta kalandan 3,6 puan iyi; ayrık örnekler kendiliğinden biraz kolay olabilir. 89 örnekte bu fark
  gürültü içinde; ayrık kalıplar da aynı üretecin kelimeleriyle kurulu.
- Seçilen adımın 340 örnekteki puanı dört adımın en iyisi olduğu için iyimserdir: raporda "doğruluk" değil
  **"seçim puanı"** diye geçer. Asıl doğruluk tur1 + taze_tur3 ölçümünden gelir.
- L250'nin 18 ret nedeni hatası, çıktılar indirilince verilen ve beklenen nedene göre gruplanır. Ret adları eski
  ve yeni veride aynı dört ad (veri_degistirme, anlamsiz, tahmin, tabloda_yok); fark adlarda değil dağılımda:
  eski eğitimde tabloda_yok 16, yeni eğitimde 121 örnek. Gruplama farkın ne kadarının bu dağılımdan geldiğini
  gösterecek.

## Dönüşüm kontrolü (2026-12-11, ana ölçümden önce)

Y (adım 765) GGUF'a dönüştürüldü (`tam/adaptor_Y_son.gguf`, `convert_lora_to_gguf.py`). Yerel sunucuda (Q4_K_M
temel model), kontrol kümesinden tohum 0 ile seçilen 100 örnekte, Kaggle'daki puanlamayla (kısıtsız üretim)
çalıştırıldı; L250 aynı örneklerde kontrol (`eval/egitim/donusum_kontrol.py`, `eval/results/2026-12-11_donusum_kontrol/`).

| adaptör | Kaggle | yerel | fark | ayrık (29): Kaggle -> yerel |
|---|---|---|---|---|
| L250 | 69 | 68 | -1 | 18 -> 19 |
| Y | 88 | 88 | 0 | 21 -> 24 |

Düşüş benzer (Y'de yok): dönüşümde sorun görülmedi. Not: L250 kısıtsız üretimde bir örnekte `ek_olculer` içine
nesne yazdı (Kaggle'da o örnekte yazmamıştı); puanlama bunu yanlış sayar (sunucuda şema kısıtlı, oluşmaz).

## Ön kayıt–kod denetimi (2026-12-11, Y'nin insan yazımı setlerde ölçümünden önce)

Ön kayıttaki her ölçüt kodla karşılaştırıldı. Kod ön kayda göre düzeltildi; ön kayıt değişmedi.

- **Ret nedeni.** Kontrol kümesinde (adım seçimi) ret beklenen örnekte doğru = ret ve neden aynı
  (`eval/egitim/dogrulama.py`); Kaggle paketindeki `beklenen_ret` 40 ret örneğinin kaynağıyla aynı. İnsan
  yazımı setlerde beklenen neden yok: anlamamalı komutta doğru = plan da seçenek de yok (neden sayılmaz);
  cevaplanmalı komutta ret yanlıştır. Ön kayıtla uyumlu.
- **Fark 1 (düzeltildi): okunamayan cevap ret sayılıyordu.** Yalnız model satırında şemaya aykırı / kesik /
  sunucu hatalı cevap anlamamalı komutta "doğru ret" sayılıyordu (plan yok). Artık yalnız gerçek ret sayılır
  (`eval/taze_tur.py`, `Sonuc.bozuk`). Etkisi: T, taze_tur3, yalnız model anlamamalı reddi 2/6 -> 0/6 (2 bozuk
  cevap); karar kurallarında kullanılmıyor.
- **Fark 2 (düzeltildi): şemaya aykırı cevap ayrı sayılmıyordu.** Özetteki "cevapsız/hatalı" sunucu hatalarını
  da içeriyordu. Artık hata türleri ayrı: şemaya aykırı (plan kurulamadı: şemaya aykırı alan ya da geçersiz
  JSON), kesik (400 jetonda), sunucu. Komut başına `model_hata` alanı.
- **Fark 3 (eklendi): karar kurallarını hesaplayan kod yoktu.** `taze_tur --taban` yalnız kademeli satırında ve
  tek sette McNemar yapıyordu. `eval/egitim/yeniden_egitim_karar.py`: ana ölçüt (tur1 + taze_tur3 birleşik ve
  ayrı, yalnız model, Y-L250 McNemar), 381 ölçütü (157 / 208 ayrımı L250 eğitim dosyasının `kaynak` alanından:
  157'nin hepsi geliştirme dosyalarındaki satırla eşleşti, hiçbiri anlamamalı değil; 365 = 157 + 208), devam
  kuralının dört koşulu, iddia kuralı, ana sistem seçimi (sanal kullanıcı McNemar, soru oranı, taze_tur3 tek
  başına), yan ölçütler. Komut başına sonuçlara `set` alanı eklendi (tur1 ile 381 aynı klasörde).
- **Puanlama kipi** her raporun başında yazılır (`taze_tur` özeti, karar raporu, dönüşüm kontrolü).
- T ve L250 mevcut kayıtlardan yeni klasörlere yeniden hesaplandı (`eval/results/2026-12-11_yeniden_gel_*`,
  `taze_testler/sonuclar/2026-12-11_yeniden_taze3_*`): kayıtta olmayan istem 0; sayılar eski özetlerle aynı
  (yalnız Fark 1'in satırı ve sonradan eklenen sözlük kapsamı bölümü farklı).
- Uyumlu bulunanlar: ilk planda doğru (sonuç eşdeğerliği, `Degerlendirici`); kademeli uyarısız yanlış (tüm
  komutlar, süzgeçli = ana sınıf, ön kayıt 2026-12-09); soru oranı (kademeli, tüm komutlar); model onarımı
  kapalı; LoRA'lı kayıtta kısa istem; Y için yeni kayıt klasörü (L250'nin kaydı aynı kısa istemle aynı özeti
  verir, karışmamalı).

### İki tanım (kullanıcı kararı 2026-12-11, Y'nin sonuçlarından önce)

1. **Şemaya aykırı cevap** (devam kuralı 3b): modelin cevabından plan kurulamadı (şemaya aykırı alan, ör. `olcu`
   boş `ek_olculer` dolu; geçersiz JSON) **ya da cevap 400 jetonda kesildi** (modelin kendi davranışı, kullanıcıya
   bozuk cevap olarak döner). Gerçek sunucu hataları (bağlantı, çökme) kurala girmez, ayrı raporlanır. Payda:
   tur1 + taze_tur3'ün bütün komutları (116), model tek başına.
2. **Sanal kullanıcı başarısı** (ana sistem seçimi): cevaplanmalı 102 komutta, politika a ile 0 ya da 1 tıkla doğru
   sonuca ulaşılan komutlar. Anlamamalı komutlar ayrı raporlanır (uyarısız yanlış koşulunda zaten sayılıyorlar).
   Bu tanım şimdiki iki seçenekli sistem içindir; parça sorusu tasarımında yeni ön kayıtla 0/1/2 soru eğrisine
   geçilir.

Soru oranı koşulu yazıldığı gibi kalır.

### Ayar aynılığı kontrolü ve yeniden çalıştırma (kullanıcı kararı 2026-12-11)

Kural (kullanıcı): Y'nin çalışacağı ayarlar T ve L250 kayıtlarındakiyle birebir aynı değilse T ve L250 de Y ile
aynı oturumda yeniden çalıştırılır.

- Aynı olanlar: llama.cpp build 13043 (dosyalar 2026-12-07 tarihli), temel GGUF sha256 `85a896a0…` (yukarıdaki
  tabloyla aynı), sunucu (4 slot, slot başına 4096 bağlam, 8 iş parçacığı; başlangıç günlükleri aynı), istemler
  (kayıttan yeniden hesaplamada kayıtta olmayan istem 0: istem özetleri birebir aynı), istek gövdesi
  (sıcaklık 0, `max_tokens` 400, json_schema; kayıtlardan sonra yalnız cevap okuma kodu değişti).
- **Aynı olmayan: T'nin kayıtları.** İstem özeti şemayı içermez; bu yüzden "kayıtta olmayan istem 0" şema
  farkını yakalamaz. Kayıttaki istemler canlı sunucuya yeniden soruldu (ham cevap karşılaştırması):
  - L250, geliştirme (tur1 + elle, 100 istem): 99 aynı, 1 farklı (`==` ile tek elemanlı `in`; bilinen
    belirlenimsizlik düzeyi).
  - T, geliştirme: 100 istemin 3'ü aynı. Kaydın 434 cevabının 431'inde `ek_olculer` alanı yok: cevaplar
    kapsam genişletmesinden (2026-12-08) önceki şemayla üretilmiş, kayıt klasörden klasöre taşınmış.
  - T, taze_tur3 (69 yalnız model istemi; yalnız sayı yazıldı): 50 aynı, 19 farklı. Kayıt güncel şemayla
    (74 cevabın 74'ünde `ek_olculer` var), ama fark bilinen belirlenimsizliğin çok üstünde.
- **Sonuç:** T, L250 ve Y aynı oturumda (aynı sunucu ayarları, ardışık; yalnız adaptör değişir), boş yeni
  klasörlerde çalıştırılır: geliştirme 428 komut (`--bugun 2026-12-06`, sıra şablon, elle, kullanıcı, tur1) ve
  taze_tur3 (`--bugun 2026-12-10`). Karar kuralları bu üç ölçümle hesaplanır. Bu, ön kayıttaki "T ve L250'nin
  taze_tur3 cevapları mevcut kayıtlardan yeniden hesaplanır" maddesinin yerine geçer (kullanıcı kararı, Y'nin
  sonucu görülmeden). Kayıttan hesaplanan eski sayılar ayrıca bir satırda verilir, karar için kullanılmaz.
- Yan bulgu: önceki turlarda geliştirme kümesindeki T sayıları eski şemalı cevaplardan hesaplanmıştı.

### Rapor ve tavan analizi kuralları (kullanıcı kararı 2026-12-11, ölçüm sürerken, sonuçlardan önce)

- **Eski şemalı T'nin etkisi raporlanır:** önceki turlarda eski T cevaplarına dayanan sonuçlar (381 yalnız model
  T -> L250 292 -> 312 p=.013; görülmemiş 208 komut 157 -> 172 p=.028; tablosu eğitimde olmayan 191 komut
  p=.090; tur1 19 -> 19; tur sonu kademeli sayıları ve taze_tur3 T satırları) listelenir ve aynı karşılaştırma yeni
  oturumla tekrar verilir. Raporda yeni sayılar kullanılır; eskiler kısa açıklamayla ayrı durur.
- **Kararlar ayrı satırlarda:** devam kuralı (Y, L250'nin yerini alır mı) ve iddia kuralı (Y > L250, McNemar
  p < 0,05, 208 ölçütü) ayrı tablolarda; her koşul sayısıyla ve geçti / kaldı bilgisiyle.
- **Tavan analizi yalnız bu oturumun cevaplarıyla** (`2026-12-11_oturum_*` klasörleri) yapılır; eski kayıtlar
  kullanılmaz.

### Yeniden eğitim deneyi: sonuç (2026-12-11, aynı oturumda T, L250, Y)

Puanlama kipi: eval.taze_tur komut başına sonuçları (sonuç eşdeğerliği, json_schema kısıtlı, model onarımı kapalı,
yalnız modelde okunamayan cevap ret sayılmaz); tam rapor proje dışında (`taze_testler/sonuclar/2026-12-11_karar.md`),
`eval/egitim/yeniden_egitim_karar.py` ile.

- **Ölçüm:** `eval/egitim/oturum_olcum.sh`. Claude Code bellek darlığında arka plan işini iki kez durdurdu
  (L250 geliştirme 411/430'da, Y geliştirme 106/430'da); iki kez de kaldığı yerden aynı ayarlarla sürdü (yarım
  satır yoktu), Y'nin kalanı kullanıcının kendi terminalinde. Doğrulama: her model ve küme için kayıt 430 / 74
  farklı istem, iki kez sorulan 0, kayıtta olmayan 0; komut 428 (191 + 163 + 27 + 47) ve 69; sunucu hatası 0.
- **L250 dosyası:** `adaptor_500_en_iyi.gguf` 250. adımın ağırlıkları (adındaki 500 toplam adım). Doğrulama:
  `adaptor_500/en_iyi` yeniden dönüştürüldü, sha256 birebir aynı (941ed9eb…); `adaptor_500/rapor.json` en iyi adım
  250. 500. adım `adaptor_500_son.gguf` (cfb7d481…), kullanılmadı.
- **Ana ölçüt** (tur1 + taze_tur3, 102 cevaplanmalı, yalnız model ilk): T 31, L250 64, Y 65; Y'nin düzelttiği 14,
  bozduğu 13, p = 1,000. tur1: L250 24, Y 29 (6 / 1, p = .125); taze_tur3: L250 40, Y 36 (8 / 12, p = .503).
- **208 görülmemiş geliştirme komutu:** L250 183, Y 171; düzelttiği 6, bozduğu 18, p = .023: ölçüt tutmadı.
  L250 eğitiminde geçen 157: L250 145, Y 133 (1 / 13), raporlanır, test edilmez.
- **Devam kuralı: L250 kalır.** 1. ana ölçüt Y ≥ L250 65 / 64 geçti; 2. 208 ölçütü kaldı; 3a. kademeli uyarısız
  yanlış 16 / 15 kaldı; 3b. şemaya aykırı 6 / 0 kaldı; 4. taze_tur3 36 / 40 kaldı.
- **İddia kuralı: eğilim** (Y > L250 65 / 64 geçti; p = 1,000 kaldı; 208 ölçütü kaldı).
- **Ana sistem: T kalır** (Y devam kuralını geçmedi; ayrıca uyarısız yanlış Y 16 / T 14, soru oranı Y %44,8 > %40).
  Sanal başarı Y 71 / T 56 (18 / 3, p = .001) ve taze_tur3 sanal başarı 36 / 29 Y lehine, ama koşullar tümüyle
  sağlanmadığı için karar değişmez.
- **T'nin şemaya aykırı cevapları (yan bulgu):** yeni oturumda T geliştirmede 80, tur1 + taze_tur3'te 35 komutta
  plan kuramadı; geliştirmedeki 81 cevabın hepsi aynı hata: sayım komutunda `olcu` boş, `ek_olculer` dolu
  ("'ek_olculer' için önce 'olcu' verilmelidir", nlu/schema.py). Örnek: "Her bölgede kaç satış var". Eski şemalı
  T kayıtlarında bu alan olmadığı için hata da yoktu; L250 ve Y kısa istemle bu hatayı yapmıyor (0 ve 3).
- **Eski şemalı T'ye dayanan sonuçlar** (yalnız model, T -> L250): 381 cevaplanmalı önce 292 -> 312 p=.013, yeni
  248 -> 328 (91 / 11); görülmemiş 208 önce 157 -> 172 p=.028, yeni 140 -> 183 (51 / 8); tablosu eğitimde olmayan
  191 önce 149 -> 160 p=.090, yeni 130 -> 171 (48 / 7); tur1 önce 19 -> 19, yeni 13 -> 24 (12 / 1). Yeni
  sayılar kullanılır. L250'nin T'ye üstünlüğü yeni oturumda büyüyor: 381'de eski kayıtta doğru olup yeni
  oturumda yanlış olan 62 T komutunun 47'si yukarıdaki şemaya aykırı cevap (ters yönde 1 komut).

### Sayım kuralı (sistem değişikliği; kullanıcı kararı 2026-12-11, yeni ön kayda yazılacak)

- **Kural** (`nlu/yerel_model.py`, `cevap_coz`): işlem sayım, `olcu` boş, `ek_olculer` dolu → `ek_olculer` atılır;
  başka alana dokunulmaz. Liste, dağılım, eğilim kapsam dışı ("satışları sil" → liste örneği). Onarım (a)'nın
  tersi (o, ek ölçüyü `olcu` yapıyordu; yürütücü ölçülü sayımı toplama çevirdiği için uyarısız yanlış üretiyordu).
- **Karar ölçütü** (kullanıcı): geliştirme kümesi (428), kademeli sistem, T: doğru artmalı ve uyarısız yanlış
  artmamalı; yalnız model ayrıca; taze_tur3 yalnız kontrol. Kayıtlı cevaplara uygulandı, model yeniden çalıştırılmadı
  (`eval/egitim/sayim_kurali_karar.py`; klasörler `2026-12-11_kurali_*`, kayıtta olmayan istem 0).
- **Sonuç: benimsendi.** Kademeli T 391 → 392 doğru (düzelen 1, bozulan 0), uyarısız yanlış 0 → 0. Yalnız model T:
  47 plan kurtuldu, 38 doğru, 9 uyarısız yanlış (2'si anlamamalı); doğru 261 → 299, uyarısız yanlış 99 → 106; 33
  şemaya aykırı cevap kalıyor (sayım dışı). L250 ve Y'de etkisiz (kurtulan 0). taze_tur3 (kontrol): kademeli T 27 →
  29, uyarısız yanlış 14 → 14; yalnız model T 17 kurtulan, 11 doğru, 6 uyarısız yanlış.
- **Donmuş yapılandırmanın parçası:** `SAYIM_KURALI = True`, ortam değişkeni yok; her taze_tur raporunun puanlama
  kipi satırında kuralın durumu yazar. 2026-12-11 kararları (devam, iddia, ana sistem) kuralsız ölçümle verildi,
  değişmez. `2026-12-11_oturum_*` klasörlerinin ozet/komutlar dosyaları kuralsızdır; bu klasörler bugünkü kodla
  yeniden hesaplanırsa kural açık olur.

### Tavan analizi (2026-12-11; yalnız bu oturumun cevaplarıyla)

`eval/egitim/tavan_analizi.py`, rapor proje dışında (`taze_testler/sonuclar/2026-12-11_tavan.md`; taze_tur3 yalnız
sayılar). Adaylar: kural (ilk plan + ilk seçenek), T (kuralsız ve kurallı ayrı havuzlarda), L250, Y; yalnız model ilk
plan. Anlaşma sonuca göre. Parçalar: işlem (islem + pay + siralama), ölçü, grup (boyut + zaman), filtre.
Ana küme (tur1 + taze_tur3, 102 cevaplanmalı), tam havuz (T kuralsız ya da kurallı, ikisi aynı): a) 26, b) 1,
c) 42, d) 11, e) 22. Tamamlayıcılık L250–Y: ikisi de doğru 51, yalnız L250 13, yalnız Y 14, en az biri 78; T, L250,
Y'den doğru olan model sayısı 0 / 1 / 2 / 3: 23 / 20 / 37 / 22 (T kurallı: 23 / 19 / 27 / 33).

## Dondurma-3: seçim sistemi ve taze_tur4 ön kaydı (2026-12-11; taze_tur4 açılmadan ve ölçülmeden ÖNCE)

**Sürüm:** git etiketi `dondurma-3` (bu bölümü ve `eval/dondurma.json` sistem grubunu içeren commit; sistem grubu
`--sistem-yaz dondurma-3 --adaptor ~/yerel_modeller/egitim/tam/adaptor_500_en_iyi.gguf --adaptor
~/yerel_modeller/egitim/tam/adaptor_Y_son.gguf` ile yazıldı). taze_tur4'ün 9 tablosu ve komut dosyası `taze`
grubunda (`--taze-ekle`; özetler kullanıcının değerleriyle 10/10 aynı).

**Sistem (dondurma-3'te donar):**
- Adaylar: kural sistemi (ilk plan), T (temel model, uzun istem, sayım kuralı açık), L250 (`adaptor_500_en_iyi.gguf`,
  250. adım), Y (`adaptor_Y_son.gguf`, 765. adım). Hepsi tek llama-server'da (-ngl 99 -c 4096, --jinja
  --reasoning off --reasoning-budget 0, 4 slot (llama-server varsayılanı), istem önbelleği kapalı: istek gövdesinde
  `cache_prompt: false`); iki adaptör `--lora-init-without-apply` ile yüklü,
  adaptör istek başına ölçekle seçilir.
- **Arayüz de ölçülen sunucu ayarıyla çalışır** (4 slot, istem önbelleği kapalı, aynı bayraklar ve adaptörler),
  çünkü slot sayısı ve istem önbelleği cevabı değiştiriyor (aşağıda, tekrar edilebilirlik). Sunucu bayrakları tek
  yerde tanımlanır (`nlu/model_sunucu.py`); arayüz, prova ve ölçüm sunucuyu oradan başlatır. İstek gövdesi
  uygulamada ve ölçümde aynı (`nlu/yerel_model.plan_istek_govdesi`).
- Seçim: **P5, parça başına eşit çoğunluk.** Parçalar ret/plan, işlem (islem + pay + siralama), ölçü (olcu, olcu2,
  ek_olculer), grup (boyut + zaman), filtre. Bütün adaylar sonuçta anlaşıyorsa sormadan o cevap. Değilse her
  parçada oyların yarısından fazlasını alan değer alınır; yoksa o parça sorulur ("Diğer…" seçeneğiyle). İkiden
  fazla soru gerekecekse soru yerine komutu biraz açması istenir. Birleştirilen plan önce çalıştırılır; kurulamaz
  ya da çalışmazsa oybirliği olmayan parçalar sorulur. Plan kuramayan model cevabı aday sayılmaz.
- **T beklenmez:** kural, L250 ve Y her parçada anlaşıyorsa (hepsi ret ya da planları her parçada aynı) T sorulmaz.
  Kayıtlı cevaplarla doğrulandı: sonucu hiçbir komutta değiştirmiyor (geliştirmede 116 komutun 33'ünde T
  beklenmedi).
- **İstekler sıralı, bağlam 4096** (karar): önce L250 ve Y, sonra gerekiyorsa T. Paralel çalışma yok.
- **Sonuç kontrolü açık:** sonuç boşsa ya da filtre hiçbir satırı elemiyorsa cevap uyarıyla verilir.
- Tutarlılık kontrolü yok (geliştirme kümesinde hiç tetiklenmedi). P5r alınmadı (aşağıda).
- **Hafıza ölçümde kapalı:** komutlar birbirinden bağımsız ölçülür. Arayüzde açık olursa raporda ayrı bir özellik
  olarak anlatılır, ölçülmez.
- taze_tur4, canlı provadaki akışla ölçülür (canli_prova.py'deki P5 ve sanal kullanıcı). P5'in uygulamaya taşınması
  ölçümden sonra yapılır. Taşınan kodun geliştirme kümesinde ve taze_tur4'ün kayıtlı aday cevaplarında aynı çıkışı
  verdiği, yalnız uyuşmazlık sayısını basan bir betikle denetlenir. Uyuşmazlık çıkarsa ölçülen akış esas alınır ve
  taşınan kod ona göre düzeltilir.
- **Adaptör ölçeği her istekte açık** (bulgu 2026-12-11, dondurma-3 hazırlığında): bu sunucu `--lora-init-without-apply`
  ile de `/lora-adapters`'ta ölçeği 1.0 bildiriyor ve "lora" alanı olmayan isteğe adaptörleri uyguluyor ("lora"sız
  istek ile ölçek 0'lı istek farklı cevap verdi). Ölçüm istekleri ölçeği zaten açıkça veriyordu (prova etkilenmedi).
  Uygulama tarafı düzeltildi: `nlu/yerel_model.YerelModel`, sunucuda tam olarak bu iki adaptör yüklüyse plan ve sütun
  anlamlandırma isteklerinde bütün adaptörleri 0 ölçekle gönderir ve uzun istemi seçer (T). Sunucuda doğrulandı:
  tur1'in ilk 5 komutunda arayüzün isteği ile provanın T isteği ham cevapta 5/5 aynı. Başka sunucularda (tek
  adaptör, adaptörsüz) davranış değişmedi. Böylece taze_tur4'ün sütun anlamlandırması da temel modelle üretilir.

**Ölçüm kümesi:** taze_tur4, dondurma-3'ten sonra, **bir kez**, canlı. Dosya açılmaz; betik yalnız sayıları ve
özeti yazar. Kayıtlar (ham cevaplar, rapor, ilerleme) repo dışında kalır (`taze_testler/sonuclar/taze_tur4_*`);
Claude yalnız özet sayıları okur. Göreli tarihler için "bugün" kilit günüdür: 2026-12-11. Kilitli küme bu aşamada kullanılmaz. taze_tur4 kilitlenince dosyaların SHA256 değerleri bu ön kayda
eklenir (aşağıda). Dosya biçimi `eval/beklenen_dogrula.py` ile denetlenir (yalnız sayı ve hata türü basar).

Doğrulayıcı çıktısı (kullanıcı çalıştırdı, 2026-12-11; `python -m eval.beklenen_dogrula
~/taze_testler/taze_tur4/taze_tur4_beklenen.jsonl`): satır 99; cevaplanmalı 89; anlamamalı 10; alternatifli
komut 12; alternatif (toplam) 103; n serbest alternatif 1; ret nedeni yazılı 10; hata 0, uyarı 0. Tablo: 9.

SHA256 (`~/taze_testler/taze_tur4/`, 2026-12-11; kullanıcı hesapladı, dosyalar açılmadı):

```
c9cba1bcf17317282c1a1d608455f28c8a2e12cbae4cd4e096f0ca8df335e86e *Airline_Delay_Cause.csv
2bdf5da8da644fbc182b8993a6db81c783242d6bcc0a9545a91aaee36487551b *Spotify-2000.csv
a2fa32c0dd5e625762de335601bc620176357ba948fb5d1a32ecf0e19ac02f0c *countries_of_the_world.csv
98b455563be807cbc9fe438f1c31b8518ed18a5ba0b447f970f4bbab999869d0 *hourly_transportation_sentetik.csv
0875ba237a09b92ef4ea6ad14812e3ff8817887f129030e48f17a757e9cbb077 *imdb_top_1000.csv
627890898cbdf2b0d08847b3a8fe824395a432222d17b5958deadb47dbee317d *istanbul-dams-daily-occupancy-rates.xlsx
b903937ef6e71ade91649e806650dd63f3664ba54a81d284e6063d82c83170a4 *taze_tur4_beklenen.jsonl
5745f32bd370c98d25d8b852326cedf09236ab18c41521c7c1ed4f0d6bbe341a *taze_tur4_komutlar_v7.md
822fc05092e11e0a7d70aa149ca0a1dba8aade118d833214458835955b9b8c4d *temizlik_notu.md
c6d57b8e39271816868397246284814f3c1472578329bdb71aa9624423412890 *toplu_uret.py
f6ccb8ab76045fbf3bffde94689dcc194ad050771dfd6fa2a97337471f00dcf0 *tsl_dataset.csv
9dbf3adb1a2495afc6c0d1ff9a19190c007f75641550458f839493a601051947 *turkey_car_market.csv
fd7458965b6377222d0ffb52b8dc6d291cd76f56a83d9efa78c86d727032ff03 *veriler.csv
```
Ölçüm betiği başlarken bu değerleri denetler; biri tutmazsa ölçüm başlamaz.

**Ölçüm** (kullanıcının terminalinde): `bash eval/egitim/taze4_olcum.sh` (`eval/egitim/taze4_olcum.py`; sunucuyu
`nlu/model_sunucu.py` komutuyla açar ve kapatır). Başlangıç kontrolleri sırasıyla: kod commitli (çalışma kopyasında
değişiklik yok), SHA256 (13 dosya), anlamlandırma önbelleği (aşağıda), her komutun tablosu taze_tur4 klasöründen
çözülüyor (aynı adlı bir proje tablosu yerine geçmesin) ve 9 tablo kullanılıyor, sunucudaki adaptörlerin adı ve
sırası. Biri tutmazsa ölçüm başlamaz ve kayıt yazılmaz. Kayıt zaten varsa yeniden başlamaz (ölçüm bir kez).
Kontroller uydurma tablolarla test edildi (`tests/test_taze4_baslangic.py`).

**Yarıda kalırsa** (`bash eval/egitim/taze4_olcum.sh --devam`): kayıttaki ham cevaplar yeniden kullanılır, kalan
komutlar sorulur. Dondurulan ayar tekrar edilebilir (30/30), bu yüzden sürdürmek baştan çalıştırmakla aynı sonucu
verir. Sürdürme yolu sunucusuz doğrulandı: provanın 116 kayıtlı cevabı bu yoldan geçirilince prova raporunun
sayıları birebir çıktı (iki puanlamada da; T sorulan 84, ortalama 12,71 sn). Sunucu hatasında ölçüm durur; cevap
"okunamadı" sayılmaz. `--devam` yalnız kayıttaki başlangıç kontrolü geçmişse ve kod aynıysa çalışır.

**Sentetik tablo:** taze_tur4'ün 9 tablosundan biri (toplu taşıma), İBB veri sitesine ulaşılamadığı için İBB'nin
sütun yapısıyla üretilmiş sentetik bir tablodur. Sonuçlar tablo tablo ve bu tablo hariç (88 komut) ayrıca verilir.

**Sütun anlamlandırma önbelleği:** ölçüm, önbellekte olmayan tablonun sütun karşılıklarını modelle bir kez üretip
`eval/anlamlandirma/<anahtar>.json` dosyasına yazar (`eval/taze_tur.anlamlandirma_uret`). Sonraki çalıştırmalar bu
dosyaları yeniden okur (anahtar, tablonun profilinden hesaplanır). Sunucu bu adımda kapanırsa ölçüm durur
(karşılıksız sürmek sistemi değiştirirdi). Bu yüzden:
- **Ölçüm başlarken** (SHA256 denetiminden sonra) betik taze_tur4'ün 9 tablosunun anahtarını hesaplar. Klasörde
  bu anahtarlardan biriyle dosya varsa ölçüm başlamaz. Betik yalnız sayıyı basar; dosya adı ya da içerik basmaz.
  `--devam`da bu denetim yapılmaz (dosyalar ölçümün ilk çalıştırmasında oluştu; ilk çalıştırmanın sonucu kayıtta).
- **Ölçüm sırasında oluşan dosyalar** açılmaz ve commitlenmez; taze_tur3'ünkiler gibi git'in dışında kalır.
- Bugünkü durum: klasörde 19 dosya var. 16'sı commitli, geliştirme tablolarının (DONDURMA.md). 3'ü commitsiz,
  2026-12-10 18:53–18:54'te taze_tur3 ölçümü sırasında oluştu. Bu tarihten sonra klasörde yeni dosya oluşmadı.

**Sanal kullanıcı:** doğru planı bilir. ret/plan sorusunda doğru olanı seçer; parça sorusunda beklenen değeri
seçer; beklenen değer seçeneklerde yoksa "Diğer…" ile verir. Beklenen cevapta alternatif varsa bir komut içinde
tek alternatife bağlı kalır (`eval/BEKLENEN_BICIM.md`).

**Puanlama** (`eval/BEKLENEN_BICIM.md`; `Degerlendirici(genis=True)`):
- Ana doğruluk sonuç eşdeğerliğiyle ölçülür (aynı plan ya da aynı boş olmayan sonuç tablosu); katı eşleşme yan
  ölçüt.
- eğilim: zaman ayrıntısı (gün, ay, yıl) serbest; ölçü, zaman sütunu ve filtre karşılaştırılır (boyut da).
- dağılım: sütun ve filtre karşılaştırılır; aralık sayısı serbest.
- ilişki: iki sütunun sırası önemsiz.
- ilk n: satırlar değil sıralama sütununun ilk n değeri; sınırdaki eşitlik önemsiz; `"n": "*"` ise yalnız sütun
  ve yön.
- Alternatifler (`|`, plan listesi, `alternatif_planlar`): herhangi biri.
- Anlamamalı: **ana ölçüt "ret verdi mi"**; ret nedeni yan ölçüt.

**Ölçütler** (taze_tur4, cevaplanmalı ve anlamamalı ayrı sayılarla):
- **Ana başarı ölçütü: en fazla 2 soruyla doğru** (cevaplanmalı komutlar). Gerekçe: sistem tasarım gereği en fazla 2
  parça soruyor; daha fazlası gerekince soru yerine komutu açması istenir.
- Aynı tabloda yan ölçütler: sorusuz doğru, **en fazla 1 soruyla doğru**, **ortalama soru sayısı** (payda: bütün
  komutlar; açma isteği 1 etkileşim), soru oranı (payda: bütün komutlar), uyarısız yanlış (soru ve uyarı olmadan
  verilen yanlış; anlamamalıda düz cevap), açma isteği sayısı, anlamamalıda doğru ret, sonuç kontrolünün doğru
  cevaplara gereksiz uyarısı, "Diğer" ile gelen doğrular.
- Diğer yan: komut başına ortalama süre, T'nin beklenmediği komut sayısı, ret nedeni doğru (kural sistemi neden
  vermez), katı eşleşme.
- Referans satırları (karar için değil): tek başına L250, tek başına Y, tek başına kural sistemi (soru yok).
- **Eski hedef tutmadı:** başta konan "0–1 tıklamayla doğru" hedefi geliştirme kümesinde tutmadı (≤1 soruyla doğru
  102'de 77; 25 komut ya 2 soru istiyor ya da hiç doğruya ulaşmıyor). Ana ölçüt bu yüzden ≤2.

**Geliştirme kümesindeki sayılar** (tur1 + taze_tur3: 116 komut, 102 cevaplanmalı, 14 anlamamalı; geniş
puanlama; beklenti olarak değil, karşılaştırma için). Bu kümede seçim yapıldı (politika, havuz, kontroller);
taze_tur4'te daha düşük sonuç beklenir.

| | simülasyon (kayıtlı cevaplar, önbellek açık) | canlı prova (dondurulacak ayar) |
|---|---|---|
| sorusuz doğru | 55 | 55 |
| ≤1 soruyla doğru | 77 | 77 |
| **≤2 soruyla doğru** (payda 102) | 86 | 84 |
| **soru oranı** (payda 116) | 51/116 (%44,0) | 50/116 (%43,1) |
| ortalama soru (payda 116) | 0,56 | 0,53 |
| açma isteği | 2 | 3 |
| uyarısız yanlış | 8 | 9 |
| anlamamalı: doğru ret | 3/14 | 4/14 |
| sonuç kontrolünün gereksiz uyarısı | 5 | 5 |
| "Diğer" ile doğru | 4 | 4 |
| T sorulan komut | 116 (kayıtta hepsi vardı) | 84 |
| komut başına ortalama süre | — | 12,7 sn |

Canlı prova: commit d196fac, `eval/egitim/prova.sh`, rapor `taze_testler/sonuclar/2026-12-11_prova.md`. Süre kural
ve modellerin toplamıdır (istekler sıralı, önbellek kapalı). Adayların cevabı 6 komutta simülasyondakinden farklıdır
(kayıtlar önbellek açıkken alınmıştı). Geliştirme kümelerinde alternatif ve `"n": "*"` yok; eski ve geniş puanlama
bu 116 komutta aynı sayıları verir.

**Bilinen sınırlamalar:**
- **Anlamamalı komutlarda ret zayıf:** geliştirmede 14'te 3. Seçim kuralları reddi iyileştirmiyor (P5r sonucu
  aşağıda).
- **Tekrar edilebilirlik** (`eval/egitim/tekrar_olcum.py`, 30 istem, iki çalıştırma birbiriyle): istem önbelleği
  açıkken T'nin ham cevabı 30'un 19'unda aynıydı. Önbellek kapalıyken T, L250 ve Y 30/30 aynı. Slot sayısı da
  cevabı değiştiriyor (önbelleksiz 4 slot ile tek slot arasında T 17/30 aynı). Bu yüzden ayar "4 slot, önbellek
  kapalı" olarak sabit. Simülasyon sayıları önbellek açıkken alınmış kayıtlardan gelir.

**P5r (alınmadı):** L250 ve Y aynı nedenle ret diyorsa ret. Kabul kuralı önceden yazıldı (anlamamalı doğru ret
artar, ≤2 soruyla doğru en çok 1 azalır, uyarısız yanlış artmaz). Sonuç P5 ile birebir aynı: 116 komutun hiçbirinde
L250 ve Y aynı nedenle ret demedi (ikisinin ret dediği tek komutta nedenler farklı). İlk koşul tutmadı, P5 kaldı.

**Puanlama değişikliğinin geliştirmedeki etkisi** (yalnız model doğruları; eski → geniş; alternatifli komutlar elle
11, kullanıcı 8, taze_tur3 8): elle T 105→109, L250 131→135, Y 110→115; kullanıcı T 11→12, L250 15→17, Y 11→15;
taze_tur3 T 29→30, Y 36→37; kural, şablon ve tur1 değişmedi. Seçim tablosu (116) değişmedi; 208 kontrolünde ≤1
199→200, ≤2 204→205. Yeniden eğitim kararı (L250 kalır, ana sistem T) eski puanlamayla verildi; değiştirilmez.

### taze_tur4 sonucu (2026-12-11 19:14–19:38, dondurma-3 = ce9dc38; yalnız özet rapor okundu)

Rapor proje dışında: `taze_testler/sonuclar/taze_tur4_olcum.md`; ham cevaplar (`taze_tur4_cevaplar.jsonl`) ve
komutlar açılmadı. Rapordaki kod commit'i `ce9dc38` (commitlenmemiş değişiklik yok). Başlangıç kontrolleri: SHA256
13/13, ölçümden önce anlamlandırma önbelleğinde taze_tur4 dosyası 0. Komut: 99 (89 cevaplanmalı, 10 anlamamalı),
9 tablo. T 80 komutta soruldu (19'unda beklenmedi). Komut başına ortalama süre 11,25 sn (kural + modeller).
Güven aralıkları %95 Wilson (`eval/taze_tur.wilson`).

**P5 + sonuç kontrolü:**

| ölçüt | toplam (99; 89 cevaplanmalı) | sentetik tablo hariç (88; 79 cevaplanmalı) |
|---|---|---|
| **≤2 soruyla doğru (ana ölçüt)** | **69/89 %77,5 (GA %67,8–85,0)** | **67/79 %84,8 (GA %75,3–91,1)** |
| ≤1 soruyla doğru | 60/89 %67,4 (GA %57,1–76,3) | 59/79 %74,7 (GA %64,1–83,0) |
| sorusuz doğru | 41/89 %46,1 (GA %36,1–56,4) | 40/79 %50,6 (GA %39,8–61,4) |
| soru oranı (payda: bütün komutlar) | 43/99 %43,4 (GA %34,1–53,3) | 37/88 %42,0 (GA %32,3–52,5) |
| ortalama soru (payda: bütün komutlar) | 0,58 | 0,56 |
| uyarısız yanlış (payda: bütün komutlar) | 8/99 %8,1 (GA %4,2–15,1) | 5/88 %5,7 (GA %2,5–12,6) |
| açma isteği | 4 | 3 |
| "Diğer" ile doğru | 5 | 5 |
| anlamamalı: doğru ret | 8/10 | 7/9 |
| sonuç kontrolünün doğruya gereksiz uyarısı | 0 | 0 |
| katı eşleşme (son plan) | 62/89 | 60/79 |

**Tablo tablo** (her tabloda 11 komut; veriler.csv'de 9 cevaplanmalı + 2 anlamamalı, diğerlerinde 10 + 1):

| tablo | sorusuz | ≤1 | ≤2 | soru oranı | uyarısız yanlış | anlamamalı ret |
|---|---|---|---|---|---|---|
| Airline_Delay_Cause.csv | 6 | 9 | 10/10 | 5/11 | 0 | 1/1 |
| Spotify-2000.csv | 6 | 8 | 10/10 | 4/11 | 0 | 1/1 |
| countries_of_the_world.csv | 6 | 9 | 9/10 | 4/11 | 0 | 1/1 |
| hourly_transportation_sentetik.csv (sentetik) | 1 | 1 | 2/10 | 6/11 | 3 | 1/1 |
| imdb_top_1000.csv | 5 | 7 | 7/10 | 5/11 | 0 | 1/1 |
| istanbul-dams-daily-occupancy-rates.xlsx | 5 | 7 | 8/10 | 3/11 | 1 | 1/1 |
| tsl_dataset.csv | 2 | 5 | 8/10 | 9/11 | 0 | 1/1 |
| turkey_car_market.csv | 7 | 9 | 10/10 | 4/11 | 0 | 0/1 |
| veriler.csv | 3 | 5 | 5/9 | 3/11 | 4 | 1/2 |

**Hedeflere göre durum.** Bu ön kayıt ≤2 ana ölçütüne sayısal hedef koymadı. Aşağıdaki hedefler dondurma-2 ön
kaydından (kademeli ana satır için yazılmıştı); "tuttu mu" nokta tahminine göre. "İlk planda doğru" burada sorusuz
doğruya, "0–1 tıklamayla doğru" ≤1 soruyla doğruya karşılık gelir (yukarıda, "Eski hedef tutmadı").

| hedef | toplam | sentetik hariç |
|---|---|---|
| sorusuz (ilk planda) doğru ≥ %65 | %46,1: tutmadı | %50,6: tutmadı |
| ≤1 soruyla (0–1 tık) doğru ≥ %80 | %67,4: tutmadı | %74,7: tutmadı |
| uyarısız yanlış ≤ %5 | %8,1: tutmadı | %5,7: tutmadı |
| soru oranı ≤ %40 | %43,4: tutmadı | %42,0: tutmadı |
| ≤2 soruyla doğru (ana ölçüt; sayısal hedef yok) | %77,5 | %84,8 |

Geliştirme kümesindeki canlı provayla (116 komut, aynı akış) karşılaştırma: ≤2 soruyla doğru %82,4 (84/102) →
%77,5; ≤1 %75,5 → %67,4; sorusuz %53,9 → %46,1; anlamamalı doğru ret 4/14 → 8/10; uyarısız yanlış 9/116 → 8/99.

**Referans satırları** (karar için değil; tek başına aday, soru yok):

| aday | ilk planda doğru (toplam) | sentetik hariç | uyarısız yanlış (toplam / hariç) | anlamamalı ret (toplam / hariç) | okunamayan cevap | ret nedeni doğru |
|---|---|---|---|---|---|---|
| kural | 19/89 %21,3 (GA %14,1–31,0) | 18/79 %22,8 | 56 / 48 | 6/10 / 5/9 | 0 | — |
| L250 | 46/89 %51,7 (GA %41,5–61,8) | 45/79 %57,0 | 46 / 37 | 6/10 / 5/9 | 0 | 2/6 |
| Y | 59/89 %66,3 (GA %56,0–75,3) | 58/79 %73,4 | 31 / 22 | 9/10 / 8/9 | 0 | 8/9 |

T tek başına verilmez (yalnız kural, L250 ve Y anlaşmadığında soruldu). Referans satırları ön kayıt gereği karar
için kullanılmaz; 2026-12-11 kararları (devam L250, ana sistem) değişmez.

**Notlar:**
- Sentetik tablo toplamı belirgin biçimde düşürüyor: ≤2 soruyla doğru 2/10, uyarısız yanlışın 3'ü bu tabloda.
- Uyarısız yanlışların 4'ü veriler.csv'de (9 cevaplanmalı komutta ≤2 soruyla doğru 5).
- Okunamayan (şemaya aykırı ya da kesik) model cevabı 0.
- taze_tur4 bu ölçümle **harcandı**. Ölçüm sırasında `eval/anlamlandirma/` altında oluşan dosyalar commitlenmez.

## Dondurma-4: sütun rolü son kural seti ve kilitli küme ön kaydı (2026-12-11; kilitli küme açılmadan ÖNCE)

Dondurma-4 son sistemdir; uygulamada dondurma-4 kullanılır. Seçim sistemi (P5, sanal kullanıcı, sunucu ayarı, iki
adaptör, istemler) dondurma-3 ile aynıdır; değişen yalnız sütun rolü kuralıdır. Kod: dal `sutun-rolu-son`
(`nlu/roles.py`, `nlu/planner.py: _periyot_gruplamasi`, `resources/sutun_rolleri.json`). Deneme ve gerekçeler:
`eval/rol_deneme/RAPOR.md`.

### Neden

taze_tur4 hata analizinde 20 hatanın yaklaşık 9'u sütun rolü kuralıyla açıklanıyordu. Kontrollü denemede doğrulanan
hipotezler:
- `number_of_X` ve `No_of_X` biçimli sayım sütunları "number" ve "no" kelimesi yüzünden kimlik oluyordu ve model
  şemasında ölçü olarak seçilemiyordu.
- 0-23 değerli saat sütunu toplanamayan (yoğun) ölçü oluyordu.

### Değişen kurallar

1. **Ön işlem:** eşleşme kelime bazındadır. Baş kelime, parantez içi ve sayılar atıldıktan sonra kalan son
   kelimedir; "X of Y" kalıbında X'tir. Ondalık kısmı sıfır olan sayılar tam sayı sayılır.
2. **Sayı kalıbı → ölçü:** sayısal sütunun baş kelimesi bir sayı/miktar kelimesiyse ya da adı "number/no of X",
   "num X" biçimindeyse sütun ölçüdür, adında kimlik kelimesi olsa da. Gerekçe: gözlenen hata.
3. **Günün saati → kategori:** koşullar:
   - baş kelime saat, saati ya da hour;
   - dolu değerlerin hepsi 0-23 arası tam sayı;
   - en az 12 farklı değer;
   - adda süre kelimesi yok (süre, duration, çalışma, mesai, hours, haftalık, günlük, aylık, yıllık, weekly, daily,
     monthly).
   Tarihte saat bilgisi yoksa "saatlere göre" bu sütunla gruplanır. Gerekçe: gözlenen hata.
4. **Sıra:** bugünkü tarih ve sayısal zaman kuralları kimlik kuralından önce kalır. Gerekçe: denemenin 2. sürümünde
   kimlik önce geldi; "Ay No" (1-12) kimlik oldu ve 4 geliştirme komutu bozuldu.
5. **Ad sütunu istisnası:** baş kelimesi name, ad, isim ya da title (ekli biçimleri dahil) olan ve adında kimlik
   kelimesi olmayan sütunu kod biçimli değerler kimlik yapmaz; sütun kategori olur ve belirsiz işaretlenir. Bu kural
   ilk öneride yoktu, **deneme sırasında eklendi**: deneme tablosundaki route_name ("Hat A1") bugünkü kuralla kimlik
   oluyordu. Son sette baş kelimeye bağlandı.
6. **Belirsiz işareti:** rolü değiştirmez; arayüz tablo yüklenirken bir kez sorar. Konduğu durumlar:
   - adda kimlik kelimesiyle birlikte sayı ya da saat kelimesi var ve rol sayı kalıbından gelmedi;
   - rol kimlik ama sütunda ondalık değer var;
   - baş kelime saat, günün saati koşulu tutmuyor, değerler 23'ü aşmayan tam sayılar ve adda süre kelimesi yok;
   - ad sütunu istisnası uygulandı.

### Denenip çıkarılan kurallar

- **Değerleri 1..N olan sütun kimliktir:** gözlenmiş bir hatayı çözmüyordu, ama bu sütunlarla sıralamayı ve kural
  sisteminin karşılaştırma filtresini kapatıyordu (deneme komutları C5, C6). Index ve row_index bugünkü gibi ölçü.
- **Kimlik listesine yeni kelimeler** (uuid, guid, serial, ref, reference, identifier ve Türkçe çekimler):
  gözlenmiş bir hatayla ilgili değiller; Türkçe ekler zaten atılıyor.
- **Saat filtresi dönüştürme yolu:** denemede hiç tetiklenmedi, denenmemiş sayıldı.

### Rol düzeltmesinin kanıtı

- **taze_tur4 hata analizi:** 20 hatanın yaklaşık 9'u rol kuralıyla açıklanıyor.
- **Kontrollü denemeler (eval/rol_deneme/):**
  - 33 deneme sütununun 33'ü beklenen rolde ve beklenen belirsiz işaretiyle.
  - 14 deneme komutunda P5, ≤2 soruyla doğru 8 → 10 (payda 12). Eski kurala göre bozulan 0; A3 ve C1 düzeldi;
    C5 sorusuz doğru.
  - Rolü değişen sütun: geliştirme tablolarında 0 (207 sütun), eğitim tablolarında 0 (1873 sütun).
  - Geliştirme kümelerinde yalnız kural sistemiyle bozulan komut 0.
  - Testler: eski 1196 testin hepsi geçti; yeni testlerle hepsi geçiyor.
  - Dalın üretim kodu deneme koduyla birebir aynı çıktıyı verdi.
- **116 geliştirme komutu (tur1 47 + taze_tur3 69), modellerle, canlı prova akışıyla:**
  - Ham model cevapları dondurma-3 provasıyla 116/116 aynı.
  - Rapordaki bütün sayılar aynı (≤2 soruyla doğru 84/102).
- **Düzeltmenin görülmemiş tablolardaki etkisi ölçülmedi.** Rolü değişen sütunlar yalnız deneme tablolarında var;
  taze_tur4 yeniden ölçülmedi, yeni bir taze tur yok.

### Kilitli küme: ne ölçer

- Kilitli küme son sistemi (dondurma-4) bir kez ölçmek için kullanılır. Dondurma-3 ile karşılaştırma yapılmaz:
  kilitli küme geliştirme tablolarında ve bu tablolarda hiçbir sütunun rolü değişmedi. İki sistem burada aynı sonucu
  verir; kilitli küme rol düzeltmesini ölçemez.
- Ölçtüğü şey **"görülmemiş komut, görülmüş tablo"**:
  - Komutlar kullanıcının 2026-12-05'te yazdığı kilitli komutlardır.
  - Tablolar `eval/datasets`'teki 8 geliştirme tablosudur.
- taze_tur4 ise "görülmemiş tablo" ölçüyordu. **Ana sonuç yine taze_tur4'tür.**
- Kilitli komutlar 2026-12-06 12:51'den depo gizlenene kadar GitHub'da herkese açıktı (yukarıda, "Kilitli küme
  herkese açık kaldı"). Sistemi geliştiren taraf dosyaları hiç açmadı.

### Kilitli küme: beklenen cevaplar

- Beklenen cevaplar, dondurma-4 kilitlendikten sonra sistemi geliştirmeyen tarafça doğrudan BEKLENEN_BICIM'de
  yazılır. Dosya: `~/taze_testler/kilitli/kilitli_beklenen.jsonl`. 2026-12-05 tarihli şablon CSV
  (`kilitli_plan.csv`) ve dönüştürme betiği kullanılmaz.
- Kesin komut sayısı, başlık satırları çıkarıldıktan sonra, beklenen cevap dosyası yazılırken belirlenir.
- Ölçümden önce şunlar kayda geçer:
  - komut sayısı (cevaplanmalı ve anlamamalı);
  - dosyanın SHA256 özeti: DONDURMA.md'ye ve `python -m eval.dondurma_dogrula --kilitli-ekle` ile
    `eval/dondurma.json`'un kilitli grubuna;
- Göreli tarihler ("bu ay", "geçen yıl") için **"bugün" 2026-12-11'dir**. Beklenen cevaplar bu tarihe göre yazılır;
  ölçüm `--bugun 2026-12-11` ile çalışır (betik başka bir tarihle başlamaz).
- Dosya kayda geçtikten sonra değişmez; değişirse ölçüm başlamaz.
- Beklenen cevapları yazan taraf (sohbetteki Claude), rol kural setini öneren taraftır ama kodu yazmadı. Kural seti,
  kilitli komutlar görülmeden donduruldu; bu yüzden beklenen cevaplar sistemi etkileyemez.

### Kilitli küme: ölçüm

- **Betik:** `bash eval/egitim/kilitli_olcum.sh --bugun 2026-12-11` (`eval/egitim/kilitli_olcum.py`). Dondurma-4
  commit'inde kilitlidir. Kullanıcının terminalinde bir kez çalışır. Yarıda kalırsa `--devam` ile yalnız kayıttaki
  cevaplarla sürer.
- **Akış ve metrikler taze_tur4'tekilerle aynı:**
  - tek sunucu, iki adaptör, 4 slot, istem önbelleği kapalı;
  - P5 (T'li havuz), sonuç kontrolü açık, sanal kullanıcı, geniş puanlama;
  - ana ölçüt "en fazla 2 soruyla doğru" (cevaplanmalı);
  - P5 tablosu (sorusuz, ≤1, ≤2, soru oranı, ortalama soru, açma, uyarısız yanlış, ret, Diğer, gereksiz uyarı);
  - katı eşleşme;
  - referans satırları: tek başına kural, L250, Y.
- **Gruplar:** toplam; LoRA eğitimine girmeyen 4 tablo (sentetik_okul, sentetik_ik, ibb_rayli_sistem_2023,
  ibb_dogalgaz_aylik); diğer 4 tablo (satis, sentetik_hastane, ibb_dogalgaz_musteri, ibb_muze_ziyaretci; müze
  yalnız LoRA doğrulamasından çıkarılmıştı); tablo tablo.
- **Ölçüm denetimleri taze_tur4'tekilerle aynı.** Sunucuya istek gitmeden şunlar denetlenir; biri tutmazsa ölçüm
  başlamaz:
  - çalışma kopyası temiz (donmuş kod);
  - kilitli gruptaki bütün dosyaların SHA256'sı tutuyor (beklenen cevap dosyası kayıtlı olmalı);
  - 8 tablonun SHA256'sı dondurma-4 sistem grubundakiyle aynı;
  - her komutun tablosu bu 8 tablodan biri;
  - 8 tablonun anlamlandırma önbelleği var (commitli; ölçüm yeni karşılık üretmez);
  - sunucudaki adaptörler beklenen adlarda ve sırada.
- Betik yalnız sayı basar. Cevaplar ve rapor proje dışına yazılır (`~/taze_testler/sonuclar/kilitli_*`). Claude
  yalnız özet raporu okur.
- **Belirsiz işareti ölçümde yok sayılır:** ölçümde arayüz yoktur, soru sorulmaz; kuralların verdiği rol kullanılır.

### Bilinen sınırlar (bu düzeltmenin dışında, değişmeyecek)

1. Planlayıcı kimlik ve saat sütunlarında sayı karşılaştırması kurmaz. Kural sistemi bu filtreleri kuramıyor,
   modeller kurabiliyor.
2. Kimlikle sıralama yapılamaz; SEMA ve model şeması değişmedi (deneme komutu C6).
3. "X sayısı" komutlarında X'i sayan sütunu toplama kuralı yok (deneme komutu A2; beklenti değişmedi).
4. Kimliğin toplamı istendiğinde modeller başka bir sütunu topluyor (deneme komutu C4).

**Risk:** sayım sütunu olan tablolarda "X sayısı" komutları uyarısız yanlışa dönebilir. Eskiden sayım sütunu kimlik
olduğu için adaylar ayrışıyor ve soru soruluyordu; artık aynı yanlış sayıma anlaşabiliyorlar (deneme komutu A2).

### Kilit

- Etiket `dondurma-4`.
- `eval/dondurma.json` sistem grubu bu etiketle yeniden kilitlenir (`--sistem-yaz dondurma-4`, iki adaptörle).
- SEMA.md "Sütun rolleri" bölümü aynı commit'te güncellenir.

### Kilitli küme beklenen cevap dosyası kaydı (2026-12-11, ölçümden ÖNCE)

Dosya `~/taze_testler/kilitli/kilitli_beklenen.jsonl`. Beklenen cevapları dondurma-4'ten (451a5c5) sonra sistemi
geliştirmeyen taraf (sohbetteki Claude) yazdı. Sistemi geliştiren taraf dosyayı açmadı; aşağıdaki sayıları
doğrulayıcı çıktısından ve ölçüm okuyucusunun (`eval.run_experiments.ornekleri_oku`) yalnız sayı basan denetiminden
aldı.

- **SHA256:** `a9d3ff6be20e65154aeb5373ea01cab65372e1f09f9467172a1f002dba798c7e`. Kilitli gruba
  `python -m eval.dondurma_dogrula --kilitli-ekle` ile eklendi.
- **Komut:** 42 (35 cevaplanmalı, 7 anlamamalı); 8 tablonun hepsi kullanılıyor.
  - LoRA eğitimine girmeyen 4 tabloda 22 komut;
  - diğer 4 tabloda 20 komut.
- **Satırlar:** 52 boş olmayan satırın 10'u `//` ile başlayan açıklama satırıdır (2 genel not, her tablonun başında
  1 başlık). Ölçüm okuyucusu bunları atlar.
- **Alternatifler:** 17 komut alternatifli, toplam 56 alternatif; 2'si serbest n alternatifi.
- **Ret nedeni:** 7 anlamamalı komutun 7'sinde yazılı.
- **Doğrulayıcı:** 0 hata, 1 uyarı (`bos_sonuc`, satır 35).
- **Bugün:** 2026-12-11.

Notlar (beklenen cevapları yazan tarafın):
1. kilitli.txt'deki 49 satırın 7'si veri seti etiketi olmayan ayraç satırıydı; gerçek komut sayısı 42.
2. 7 anlamamalı komutun 6'sı plan şemasıyla ifade edilemeyen isteklerdir:
   - iki sütunun satır bazında ortalaması;
   - iki grubun sayılarını karşılaştırıp seçme;
   - boş değer filtresi ("hâlâ çalışanlar");
   - iki sütun arasındaki fark (iki komut);
   - yıllar arası değişime göre sıralama.

   7. komut tabloda olmayan bir yılı (2024) soruyor. Bunları anlamamalı saymak, beklenen cevapları yazanın kararıdır.
3. Satır 35'teki `bos_sonuc` uyarısı biliniyor. O komutun doğru sonucu boştur (tabloda 65 yaşından büyük çalışan
   yok); bu komutta yalnız plan eşleşmesi sayılır. Geniş puanlama zaten planları karşılaştırır.
4. Beklenen cevaplar SEMA geleneklerine göre yazıldı ("listele" komutlarında olcu boş ve tüm sütunlar). Yorum farkı
   olabilecek 13 komut "belirsiz" diye etiketlendi; çoğunda birden fazla doğru cevap kabul ediliyor.

Ölçüm, bu commit'ten sonra kullanıcının terminalinde bir kez çalışır: `bash eval/egitim/kilitli_olcum.sh --bugun 2026-12-11`.

### Kilitli küme sonucu (bir kez)

Ölçüm 2026-12-11 22:58'de, ön kayıttaki betikle bir kez yapıldı (`bash eval/egitim/kilitli_olcum.sh --bugun 2026-12-11`,
çıkış 0; `--devam` gerekmedi).

- **Kod:** commit `2a5022a` (dondurma-4 sistemi; 451a5c5'ten sonra yalnız bu belgedeki kayıt ve kilit değişti).
- **Başlangıç kontrolleri:** kilitli SHA256 3/3; tablo SHA256 8/8; anlamlandırma önbelleği 8/8; sunucuda iki
  adaptör.
- **Komutlar:** 42 (35 cevaplanmalı, 7 anlamamalı). T 32 komutta soruldu. Komut başına ortalama süre 12,01 sn.

Rapor `~/taze_testler/sonuclar/kilitli_olcum.md` (proje dışında). Yalnız özet rapor okundu; cevaplar ve komutlar
açılmadı.

**Ana ölçüt: en fazla 2 soruyla doğru (cevaplanmalı), Wilson %95 güven aralığıyla**

| küme | ≤2 soruyla doğru | Wilson %95 |
|---|---|---|
| **toplam** | **34/35 (%97,1)** | %85,5–%99,5 |
| LoRA eğitimine girmeyen 4 tablo | 15/15 (%100) | %79,6–%100 |
| diğer 4 tablo | 19/20 (%95,0) | %76,4–%99,1 |

Karşılaştırma için (aynı ölçü, başka küme; ana sonuç): taze_tur4 69/89 (%77,5; Wilson %67,8–%85,0), sentetik tablo
hariç 67/79 (%84,8; %75,3–%91,1).

**P5 + sonuç kontrolü, tablo tablo**

Sütunlar: Sorusuz = sorusuz doğru; ≤1 / ≤2 = en fazla 1 / 2 soruyla doğru; Soru = soru oranı (payda bütün komutlar);
Ort. = ortalama soru; Açma = açma isteği; Uy.yanlış = uyarısız yanlış; Diğer = "Diğer" ile doğru; Ret = anlamamalı,
doğru ret; Ger.uyarı = sonuç kontrolünün doğruya gereksiz uyarısı.

| küme (komut: cevaplanmalı / anlamamalı) | Sorusuz | ≤1 | ≤2 | Soru | Ort. | Açma | Uy.yanlış | Diğer | Ret | Ger.uyarı |
|---|---|---|---|---|---|---|---|---|---|---|
| **toplam** (42: 35 / 7) | 26 | 33 | 34 | 14/42 (%33,3) | 0,40 | 1 | 2 | 3 | 1/7 | 3 |
| LoRA eğitimine girmeyen 4 tablo (22: 15 / 7) | 9 | 14 | 15 | 12/22 (%54,5) | 0,68 | 1 | 1 | 3 | 1/7 | 3 |
| diğer 4 tablo (20: 20 / 0) | 17 | 19 | 19 | 2/20 (%10,0) | 0,10 | 0 | 1 | 0 | 0/0 | 0 |
| sentetik_okul.csv (6: 5 / 1) | 4 | 5 | 5 | 2/6 | 0,33 | 0 | 0 | 0 | 0/1 | 1 |
| sentetik_ik.xlsx (6: 4 / 2) | 1 | 4 | 4 | 5/6 | 1,17 | 0 | 0 | 3 | 0/2 | 1 |
| ibb_rayli_sistem_2023.csv (5: 3 / 2) | 2 | 2 | 3 | 3/5 | 0,80 | 1 | 0 | 0 | 1/2 | 0 |
| ibb_dogalgaz_aylik.xlsx (5: 3 / 2) | 2 | 3 | 3 | 2/5 | 0,40 | 0 | 1 | 0 | 0/2 | 1 |
| satis.csv (5: 5 / 0) | 5 | 5 | 5 | 0/5 | 0,00 | 0 | 0 | 0 | 0/0 | 0 |
| sentetik_hastane.csv (6: 6 / 0) | 5 | 5 | 5 | 0/6 | 0,00 | 0 | 1 | 0 | 0/0 | 0 |
| ibb_dogalgaz_musteri.csv (5: 5 / 0) | 5 | 5 | 5 | 0/5 | 0,00 | 0 | 0 | 0 | 0/0 | 0 |
| ibb_muze_ziyaretci.xlsx (4: 4 / 0) | 2 | 4 | 4 | 2/4 | 0,50 | 0 | 0 | 0 | 0/0 | 0 |

**Uyarısız yanlışlar** (2 komut):
- sentetik_hastane'de 1 cevaplanmalı komut. Toplamda kaçırılan tek komut budur.
- ibb_dogalgaz_aylik'te 1 anlamamalı komut uyarı verilmeden cevaplandı. Diğer 5 reddedilmeyen anlamamalı komutta
  sistem soru sordu ya da uyardı.

**Katı eşleşme** (son plan, payda cevaplanmalı):
- toplam 24/35 (Wilson %52,0–%81,4);
- LoRA eğitimine girmeyen 4 tablo 12/15;
- diğer 4 tablo 12/20.

**Referans satırları (karar için değil): tek başına aday, soru yok**

| küme | aday | ilk planda doğru | uyarısız yanlış | anlamamalı: ret | okunamayan cevap | ret nedeni doğru |
|---|---|---|---|---|---|---|
| **toplam** | kural | 18/35 | 20 | 0/7 | 0 | — |
| **toplam** | L250 | 25/35 | 14 | 1/7 | 0 | 1/1 |
| **toplam** | Y | 28/35 | 13 | 0/7 | 1 | 0/0 |
| LoRA eğitimine girmeyen 4 tablo | kural | 7/15 | 13 | 0/7 | 0 | — |
| LoRA eğitimine girmeyen 4 tablo | L250 | 9/15 | 11 | 1/7 | 0 | 1/1 |
| LoRA eğitimine girmeyen 4 tablo | Y | 10/15 | 12 | 0/7 | 0 | 0/0 |
| diğer 4 tablo | kural | 11/20 | 7 | 0/0 | 0 | — |
| diğer 4 tablo | L250 | 16/20 | 3 | 0/0 | 0 | 0/0 |
| diğer 4 tablo | Y | 18/20 | 1 | 0/0 | 1 | 0/0 |

T tek başına verilmez: T yalnız kural, L250 ve Y anlaşmadığında soruldu. Seçim ve soru düzeni, en iyi tek adaya (Y)
göre 6 komut fazla doğru cevap verdi (28 → 34) ve uyarısız yanlışı 13'ten 2'ye indirdi.

**Çekinceler**

1. **taze_tur4'ün yerine geçmez.** Kilitli küme "görülmemiş komut, görülmüş tablo" ölçer: 8 tablonun hepsi
   geliştirmede kullanıldı ve anlamlandırma önbellekleri hazırdı. Ana sonuç taze_tur4'tür (69/89). İkisi birlikte
   okunmalıdır: tablo tanıdıkken sistem komutların neredeyse hepsini çözüyor; kayıp, tablo yeni olduğunda ortaya
   çıkıyor.
2. **Örnek küçük.** 35 cevaplanmalı komutta bir komut yaklaşık 3 puandır; güven aralığı %85,5–%99,5'tir.
   15/15 ile 19/20 arasındaki fark anlamlı değildir. LoRA eğitimine girmeyen tablolarda daha kötü bir sonuç
   görülmedi, ama bu küçük örnekle eğitim tablolarına özgü bir avantaj olmadığı da kanıtlanmış olmaz.
3. **Puanlama cömert olabilir; katı eşleşme 24/35 alt sınırdır.**
   - 17 komutta toplam 56 alternatif kabul edildi ve 13 komut "belirsiz" diye etiketlendi.
   - Beklenen cevaplar sistemle aynı SEMA geleneklerine göre yazıldı.
   - Son planın beklenen planla birebir aynı olduğu komut sayısı (katı eşleşme, 24/35, Wilson %52,0–%81,4), sonucun
     temkinli alt sınırıdır.
4. **Anlamamalı komutları reddetme 1/7.** Sistem, şemayla ifade edilemeyen isteklerin çoğunu sessizce yanlış
   cevaplamadı (yalnız 1 uyarısız yanlış). Ama yalnız 1 tanesini reddetti; 5'inde soru ya da uyarıyla devam etti.
   Bu, sistemin bilinen bir sınırıdır ve raporda yazılır.

**Ölçüm dönemi bu sonuçla kapandı.** Sistem dondurma-4'tür ve artık değişmez: yeni eğitim, kural değişikliği ya da
iyileştirme turu yapılmaz. Bundan sonraki işler yalnız arayüz, rapor ve sunumdur.

## Dondurmadan sonra nlu/ değişiklikleri: arayüz (2026-12-12, arayuz dalı)

Ölçüm dönemi kapandıktan sonra yalnız arayüz için yapıldı. Karar mantığı (P5 oylaması, kurallar, istemler,
adaptörler) değişmedi; eşdeğerlik denetimi (`eval/egitim/p5_esdegerlik.py`) her değişiklikten sonra 116/116.

- **`Secici(rol_uzerine_yaz=...)` ve `kullanici_rolleri`** (`nlu/secim.py`): sütun onayı ekranındaki rol kararları.
  Verilmezse, boşsa ya da hiçbir rol değişmiyorsa aynı planlayıcı nesnesi kullanılır, davranış dondurma-4'tür.
  Rol değişirse planlayıcının kopyası kurulur. Kopya asıl nesneye sızmaz (`tests/test_arayuz_yardimcilar.py`).
  Arayüz yalnız otomatik rolden farklı kararları gönderir.
- **`diger_secenekleri` hata düzeltmesi** (`nlu/secim.py`): olmayan `SutunRolu.rol` alanını okuyordu. Ölçü ve grup
  sorularında "Diğer…" çökerdi. `.ana` / `.olabilir` ile düzeltildi; tarih sütunları zaman gruplaması olarak sunulur.
  Fonksiyon ölçümde kullanılmadı (ölçümde "Diğer"i sanal kullanıcı verdi), ölçülen sayıları etkilemez.

**Bilinen sınır (kurallar, değişmeyecek):** adında sayı geçen sütunda kurallar o sayıyı "ilk N" sanabilir:
"İlçe bazında en yüksek Dogalgaz Tüketim Miktarı (m3)" → ilk 3. Arayüzün örnek komut şablonları bu yüzden "ilk N"
kalıbını kullanmaz (`ui/ornekler.py`).
- **Geliştirme komutlarındaki etkisi: 0/116.** 116 komut (tur1 47 + taze_tur3 69) 6 tabloda; hiçbirinde adında
  sayı geçen sütun yok, sınır bu kümede tetiklenemedi. Kural planında sahte "ilk N" 0, P5'in son planında 0.
  Sayım 2026-12-12'de 2026-12-11 provasının kayıtlı cevaplarıyla yapıldı (`p5_esdegerlik` ile aynı yol).
- `eval/datasets/` içinde adında sayı geçen sütunu olan tek tablo `ibb_dogalgaz_aylik.xlsx` ("(m3)"). Ölçülen
  kümelerde (taze_tur4, kilitli) etkisi sayılmadı; o kümeler açılmaz.

## Dondurma-5 ön kaydı: anlam modeli (2026-12-13; taze_tur5 açılmadan ve ölçülmeden ÖNCE)

Bitirme dönemi planının (docs/YOL_HARITASI_BITIRME.md) dondurma-5 ön kaydının ilk bölümüdür. Sürüm, sistem
grubu, SHA256 ve ölçüm betiği gibi geri kalan maddeler taze_tur5'ten önce eklenir. taze_tur5'in tabloları ve
komutları bu yazı yazılırken hazırlanmadı; hiçbiri görülmedi.

### Ana sistem: K (sütun eşleştiricide anlam modeli yok)

- **KeNet ana yolda değil (kullanıcı kararı 2026-12-13).** Gerekçe: embedding deneyinin sınamasında 116 örneğin
  hiçbirinde tahmini değiştirmedi (`eval/results/embedding_deneyi_sinama.md`; ayarda 80 örneğin 4'ünde
  değiştirdi). Eşiği geçtiği 10 sınama örneğinin hepsinde kuralların zaten seçtiği sütunu seçti.
- Kod silinmez. KeNet bugün de ana yolda değil: `Ayarlar.anlam = False` varsayılan (karar 2026-12-07, yukarıda),
  arayüz planlayıcıya anlam modeli vermez (`ui/oturum.py`), komut satırında yalnız `--anlam` ile açılır. Bu karar
  dondurma-5'te bu durumu korur; koda değişiklik gerekmedi.

### Bilge'nin ürüne girme kuralı (kullanıcı kararı 2026-12-13)

Satırlar, ayarlar ve ölçütler: `eval/EMBEDDING_DENEYI_KARARLAR.md`, "taze_tur5 embedding ablasyonu" (K ve K+Bilge;
Bilge τ 0,75, kök biçim, `sts` istemi, CPU float32). İki satır taze_tur5'in aynı komutlarında, her biri bir kez
ölçülür.

**K+Bilge ürüne ancak şu üç şart birlikte sağlanırsa girer:**

- **(a)** Birincil ölçütte (en fazla 2 soruyla doğru, cevaplanmalı komutlar) K'den McNemar kesin testine göre
  anlamlı biçimde iyi (p < 0,05 ve K+Bilge'nin doğru sayısı K'ninkinden fazla); **ya da** anlamlı fark yok
  (p ≥ 0,05) ama T'nin çağrılma oranı K'ninkinden düşük (T'nin sorulduğu komut sayısı, aynı komutlarda, daha az)
  ve komut başına ortalama süre K'ninkinden kısa.
- **(b)** Uyarısız yanlış sayısı K'ninkinden fazla değil (taze_tur4'teki tanım: soru ve uyarı olmadan verilen
  yanlış; anlamamalıda düz cevap; bütün komutlar).
- **(c)** Komut başına ortalama süre K'ninkini en fazla 1,0 sn aşıyor (süre: kural + anlam modeli + dil
  modelleri; Bilge'nin yüklenmesi ve tablo başına sütun kodlama hariç, ayrıca raporlanır).

**Şartlar sağlanmazsa** üründe K kalır; Bilge raporda "ölçüldü, alınmadı" diye geçer ve sayıları olduğu gibi
verilir. Sonuç beklenenden farklı çıksa da kural değiştirilmez.

**Atıf (Bilge ürüne girerse):** "Bilge ile geliştirilmiştir (Built with Bilge – bilge.gov.tr/license)" uygulamanın
"hakkında" bölümüne (bağlantılı) ve postere eklenir; ad ve marka kısıtları `eval/EMBEDDING_DENEYI_KARARLAR.md`'de,
lisans dosyaları `licenses/bilge/`'de.

**Süre ölçüm koşulu (kullanıcı kararı 2026-12-13):** K ve K+Bilge'nin süreleri aynı koşulda ölçülür: aynı makine,
Gemma sunucusu açık (dondurma-5 sunucu ayarıyla), başka model yüklü değil (Ollama dahil; ölçümden önce denetlenir ve
raporda yazılır). İki satır aynı oturumda, art arda ölçülür.

**KeNet satırları taze_tur5'te yok (kullanıcı kararı 2026-12-13).** taze_tur4'te KeNet ("anlam açık") satırı
ölçülmedi (`eval/egitim/taze4_olcum.py`'de anlam modeli satırı yok); kural gereği taze_tur5'in ölçümüne de
alınmaz. Eski `eval/taze_tur.py`'deki "anlam açık" satırları taze tur 1–3'ün sonuçlarını ürettiği için koddan
silinmez; taze_tur5 o betikle ölçülmez.

## Sonradan eklenen not: sanal kullanıcı politikası b'nin adı (2026-12-13)

Yukarıdaki metin değiştirilmedi. Sanal kullanıcının "b" politikası kodda (`eval/sanal_kullanici.py`,
`eval/taze_tur.py`), bu belgede ve ölçüm çıktılarında **"bilge" (b, üst sınır)** adıyla geçer. Raporlarda,
sunumda ve posterde adı **"kâhin kullanıcı (oracle, üst sınır)"** olarak yazılır; ilk geçtiği yere şu not konur:
"Kodda ve ön kayıtta 'bilge' (b) adıyla geçer; Bilge modeliyle ilgisi yoktur." Politikanın tanımı ve sayıları
değişmez; yalnız raporlardaki adı değişir. Gerekçe: Bilge-embedding-1B modeli de aynı raporda geçeceği için iki
ad karıştırılabilir (eval/EMBEDDING_DENEYI_KARARLAR.md).

## Dondurma-5 ön kaydı: taze_tur5 kilidi ve başlangıç kontrolleri (2026-12-13; taze_tur5 ölçülmeden ÖNCE)

**Kilit.** taze_tur5 kümesi kullanıcı tarafından hazırlandı ve `~/taze_testler/taze_tur5/` altına kondu. 7 dosyanın
SHA-256 değerleri içerik açılmadan alındı: `eval/taze_tur5_sha256.txt` (5 tablo, komut dosyası
`taze_tur5_komutlar_v1 .md`, beklenen cevap dosyası `taze_tur5_beklenen .jsonl`; iki adda uzantıdan önce boşluk
var, adın parçasıdır). Tablolar ve beklenen cevap dosyası `eval/dondurma.json`'un taze grubuna da eklendi
(`--taze-ekle`); komut dosyası (.md) yalnız `eval/taze_tur5_sha256.txt`'te. Bu dosyalar bundan sonra değişmez.
Beklenen cevap dosyası 65 satırdır (satır sayısı; içerik okunmadı).

**Bilinen durum (kullanıcının bildirdiği, 2026-12-13):** `eval/beklenen_dogrula` taze_tur5'te 10 komutta
`plan_calismiyor` veriyor. Neden: tablolarda metin olarak duran sayı sütunları; değerden sütun türü özelliği
(yol haritası 3–4. hafta) henüz yok. Bu özellik dondurma-5'ten önce yapılır. Beklenen cevaplar bu yüzden
değiştirilmez.

**Başlangıç kontrolleri** (taze_tur5 ölçüm betiği; biri tutmazsa ölçüm başlamaz ve kayıt yazılmaz; liste
dondurma-5'te tamamlanır):

1. `python -m eval.beklenen_dogrula "~/taze_testler/taze_tur5/taze_tur5_beklenen .jsonl"` hatasız geçmeli
   (hata 0). Betik yalnız sayıları ve hata türünü basar.
2. 7 dosyanın SHA-256 değerleri `eval/taze_tur5_sha256.txt` ile aynı olmalı.

**Değerden sütun türü yapıldı (2026-12-13, taze_tur5 ölçülmeden önce).** `data/loader.py`: birim işaretli sayılar
(`₺ TL TRY $ € £ %` ve `km m² kg dk kişi …` gibi bir liste; listede olmayan işaret metin kalır), boşluklu binlik
(`1 250 000`) ve sayı sütunundaki yer tutucular (`- .. x yok bilinmiyor …`, sütunun yarısından azsa) okunur. Yüzde
12,5 olarak saklanır (0,125 değil). Bir sütunda birden çok birim varsa sütun metin kalır ve uyarı verilir. Birim
`df.attrs["birimler"]` ve `SutunProfili.birim`'de. Kullanıcı kararları K1a (yalnız sayılar; il/ay/kimlik yok), K2a
(yer tutucu boş + uyarı), K3a (yüzde 12,5). Tasarım genel biçimlerden yapıldı; taze_tur5 dosyaları açılmadı.
Denetim: geliştirme tablolarının (241 dosya, taze/kilitli hariç) sütun türleri, birimleri ve uyarıları değişiklik
öncesi ve sonrası birebir aynı (geliştirme ölçümü bu yüzden değişemez); 1539 test geçti. Ardından
`beklenen_dogrula` taze_tur5'te **bir kez** çalıştırıldı: hata 0, uyarı 0 (önce 10 `plan_calismiyor`); 60 kayıt
(53 cevaplanmalı, 7 anlamamalı). Başlangıç kontrolü 1 ve 2 tutuyor (7 dosyanın SHA-256'sı aynı).

## Dondurma-5: Bilge canlı bağlantısı (2026-12-13; taze_tur5 ölçülmeden ÖNCE)

**Karar (kullanıcı, 2026-12-13):** (b) Bilge, eğitim ortamında (`yerel_modeller/egitim/venv`: torch 2.11.0+cu128,
transformers 5.27.0, sentence-transformers 6.3.0; deneydeki ortamın aynısı, paketleri güncellenmez) ayrı bir sunucuda
çalışır: `nlu/bilge_sunucu.py`, `eval/egitim/bilge_sunucu.bat`, yalnız `127.0.0.1:8081`. Proje ortamı (torch'suz)
`nlu/bilge_istemci.py` ile HTTP üzerinden konuşur; vektörler float32 baytlarının base64'üdür (yuvarlama yok).
Sunucu günlüğüne metin yazılmaz.

**Kimlik (ön kayıt):** `eval/bilge_kimlik.json` (`python -m eval.bilge_kimlik`). Arşivin SHA-256'sı kayıtlı değerle
(`8f270631…2d88`) aynı; arşivin içindeki 13 dosyanın SHA-256'sı model klasöründekilerle aynı (2026-12-13). Sürümler
deneyin CPU float32 vektörlerinin kaydından (`models/embedding/bilge_sinama_cpu_float32.json`). **İş parçacığı 8
(torch) / 8 (torch arası):** deneyde ayarlanmamıştı; eğitim ortamının varsayılanı 8 (OMP_NUM_THREADS ve
MKL_NUM_THREADS tanımsız, 2026-12-13'te okundu); sunucu bunu açıkça ayarlar, `.bat` iki değişkeni boşaltır. Sunucu
`/saglik`'ta sürümleri, SHA-256'ları, aygıtı (cpu), dtype'ı (float32), istemi, toplu boyunu (32), vektör boyunu
(2048) ve iş parçacığı sayılarını bildirir; ölçüm bunları `eval/bilge_kimlik.json` ile karşılaştırır, tek fark
ölçümü başlatmaz (`nlu.bilge_istemci.kimlik_farklari`).

**Modlar:** `kapali` (varsayılan; karar kuralı sonuçlanana kadar arayüz ve geliştirme), `istege_bagli` (yalnız
K+Bilge ürüne girerse; hata olursa uyarı + K), `zorunlu` (YALNIZ taze_tur5'in K+Bilge satırı). `zorunlu` modda K'ya
düşen kod yoktur; bağlantı reddi, zaman aşımı (/kodla: max(30 sn, metin sayısı × 1 sn); aşağıdaki "zaman sınırı ve
gönderilemeyen cevaplar" bölümü), HTTP 200 dışı, bozuk JSON, vektör sayısı/boyutu/dtype farkı, NaN, istek numarası
atlaması (sunucu yeniden başlamış ya da başka istemci) ve bitişte sayaç/pid farkı ya da gönderilemeyen cevap ölçümü
durdurur ve geçersiz kılar.

**Gruplama (ek 4):** Deneyde 346 metin tek seferde kodlandı (sıralı liste, toplu 32). Ölçümde bu mümkün değil
(ifadeler komut işlenirken ortaya çıkar); ölçümdeki gruplama: tablo yüklenince tablonun bütün sütun metinleri tek
istekte, anlam katmanına giden her ifade tek başına tek istekte (`nlu.bilge_istemci.GrupluBilgeModeli`; ölçüm ve
gidiş-dönüş betiği aynı sınıfı kullanır). Gruplama deneydekinden farklı olduğu için gidiş-dönüş betiğinin tahmin
adımı iki gruplamayla da çalışır ve ikisinde de 116/116 tutmalıdır.

**Gidiş-dönüş doğrulaması** (`python -m eval.bilge_gidis_donus`; bir kez, gerçek sunucuyla, dondurma-5'ten önce;
sonuç buraya yazılır): (1) kimlik; (2) açılış ölçümleri; (3) ısınma: 5 + 20 tek ifade, HTTP dahil ortanca ≤ 300 ms;
(4) kart örneği çiftler halinde, 4 hanede 0,8556 ve 0,2099 (deneydeki CPU float32) ve kart değerlerine (0,8548 /
0,2082) uzaklık ≤ 0,02; (5) 346 metin deney gruplamasıyla, `bilge_sinama_cpu_float32.npz`'ye en büyük mutlak fark
≤ 1e-5; (6) 116 sınama örneğinin ilk tahminleri (τ 0,75, kök) deneydeki CPU float32 tahminleriyle (a) deney
gruplamasında ve (b) ölçüm gruplamasında 116/116 aynı; (7) aynı ifade iki kez bit düzeyinde aynı; (8) bitiş
denetimi. Biri kalırsa K+Bilge taze_tur5'te ölçülmez; durum kullanıcıyla değerlendirilir.

**Gidiş-dönüş, 1. çalıştırma (2026-12-13 20:13; `eval/results/2026-12-13_bilge_gidis_donus.md`): 5. adımda DURDU**
("/kodla: zaman aşımı"). 1–4 geçti (kimlik; Gemma açık; E2; ısınma ortancası 208 ms; kart 0,8556 / 0,2099). Neden:
346 metnin tek isteği deneyde 48,39 sn sürmüştü (`models/embedding/bilge_sinama_cpu_float32.json`), istemcinin sınırı
30 sn'ydi; sınır kaydı göz önüne alınmadan konmuştu. Sunucu çökmedi, işi bitirdi; cevap gönderilirken istemci bağlantıyı
kapatmıştı (WinError 10053), süre günlüğe yazılmadı. Ortam ölçüm günü koşulunda değildi: bilgisayar 19:59'da yeniden
başlatılmıştı, ama açılış uygulamaları açıktı (iki sunucu dışındaki süreçler 12,1 GB özel bellek; sistem taahhüdü
29,7 / 30,6 GB; Bilge'nin çalışma kümesi yükleme sonunda 943 MB'a kırpılmıştı, yükleme 59,6 sn, deneyde 15 sn). Bu
çalıştırmanın açılış ölçümleri eşik için KULLANILMAZ; E1 sayıları temiz ortamdaki yeniden çalıştırmadan alınır.

## Dondurma-5: zaman sınırı ve gönderilemeyen cevaplar (2026-12-13, 1. gidiş-dönüşten sonra; taze_tur5 ölçülmeden ÖNCE)

**Karar (kullanıcı, 2026-12-13).**

1. **Ölçümdeki /kodla zaman sınırı = max(30 sn, metin sayısı × 1 sn)** (`nlu.bilge_istemci`, `ZAMAN_ASIMI_SN`,
   `METIN_BASINA_SN`; /saglik 30 sn). Gerekçe: deneyde CPU float32'de metin başına yaklaşık 140 ms (346 metin
   48,39 sn; tablo sütunları 7–12 metinde ortanca 1,43 sn, metin başına ~200 ms); 1 sn/metin bunun ~7 katı (en kötü
   durumdaki ~200 ms'ye göre 5 katı). Tek ifade (deneyde 245 ms) ve 30 metne kadar tablolar 30 sn'de kalır (tek ifadede
   ~120 kat pay). Sınır taze_tur5 tablolarına bakılmadan, yalnız isteğin metin sayısından hesaplanır; sunucu en çok 512
   metin kabul eder (en çok 512 sn). Bilgisayarın bellek baskısında yavaşlaması (1. çalıştırmada yükleme 4 kat) bu
   payın içinde kalmalı; kalmazsa ölçüm geçersizdir, sınır ölçüm sırasında değiştirilmez.
2. **Gidiş-dönüş betiğinin 5. adımı** (346 metin, deneydeki gibi tek istek; isteği bölmek sentence-transformers'ın
   uzunluğa göre sıralayıp grupladığı toplu işleri değiştirir): çağrıya özel sınır **max(300 sn, ölçüm formülü)**
   (300: 48,39 × 5 ≈ 240, yukarı yuvarlandı; 346 metinde formül 346 sn verdiği için sınır 346 sn; kullanıcı kararı
   2026-12-13). Aynı istemci kullanılır (istek numarası ve bitiş denetimi tek istemcinin sayacına bağlı). 6b
   (ölçüm gruplaması) ölçümün kendi sınırıyla çalışır. 5. adım süreyi rapora yazar.
3. **Gönderilemeyen cevaplar:** sunucu süreyi cevabı göndermeden önce ölçer; istemci bağlantıyı kapatmışsa
   (ConnectionAbortedError, ConnectionResetError, BrokenPipeError) günlük satırı yine yazılır, sonuna
   "GÖNDERİLEMEDİ (tür)" eklenir; `/saglik`'ta `gonderilemeyen_sayisi` (kimlik karşılaştırmasına girmez). Bitiş
   denetimi `gonderilemeyen_sayisi == 0` şartını da arar; alan yoksa da kalır.
4. **Temiz ortam uyarısı:** gidiş-dönüş betiği başlangıçta ölçüm günü prosedürünün 2. adımındaki uygulamalardan açık
   olanları rapora ve ekrana yazar (`eval/temiz_ortam.py`; uyarı, adım kaldırmaz).

**Bellek eşikleri (ek 2): formül şimdi yazıldı, sayılar YALNIZ gidiş-dönüş betiğinin açılış ölçümlerinden
hesaplanır** ve taze_tur5'ten tek komut çalışmadan, dondurma-5 etiketinden önce buraya yazılır:

> **Değişti (2026-12-13, 2. gidiş-dönüşten sonra):** E1 ve E2 kaldırıldı (E1'in sanal yarısı E5 olarak aynen
> kaldı), yerine E4–E6 ve E3-son geldi; gerekçe ve sayılar: "Dondurma-5: bellek kapıları yeniden tasarlandı"
> (dosyanın sonu). Aşağıdaki liste ön kayıt geçmişi olarak değiştirilmeden duruyor. **3. gidiş-dönüşten sonra
> (2026-12-13):** E3 ve E3-son kapı olmaktan çıktı (bilgi), yerine E4-boyunca geldi: "Dondurma-5: E3 kapı olmaktan
> çıktı; E4-boyunca" (dosyanın sonu).

- **E1** (sunucular başlamadan, her şey kapalıyken): boş fiziksel bellek ≥ Bilge tepe çalışma kümesi + Gemma çalışma
  kümesi + ölçüm süreci çalışma kümesi + 2 GB; boş sanal bellek (commit) ≥ Bilge tepe özel + Gemma özel + ölçüm
  süreci özel + 4 GB; ikisi de yarım GB'ye yukarı yuvarlanır (`eval.bilge_gidis_donus.esik_onerisi`).
- **E2** (iki sunucu yüklü, K+Bilge satırının ilk komutundan önce): boş fiziksel bellek ≥ 2 GB.
- **E3** (ısınma kapısı): 20 tek ifadenin ortancası ≤ 300 ms (deneyin gecikme kapısı; HTTP dahil).
- **Sunucu açılış bekleme sınırı:** en az 120 sn, ölçülen (SHA + yükleme) süresinin 3 katı.

Not (2026-12-13): model yüklenmeden yalnız torch'u (cu128) içe aktarmak eğitim ortamında 0,76 GB çalışma kümesi ve
1,86 GB özel bellek (commit) tutuyor; float32 ağırlıklar 1.268.058.112 × 4 bayt = 5,07 GB. Gemma'nın bellek kullanımı
ölçülmedi (tahmin 1–1,5 GB); gerçek değer gidiş-dönüş betiğinin açılış ölçümünden alınır.

**Mühür ve deneme hakkı (S1 ve ek 1):** İki satır da bitmeden hiçbir ara sonuç (doğruluk, sayım, kısmi metrik)
ekrana, günlüğe ya da dosyaya yazılmaz; ekranda yalnız "[K] 12/60" biçiminde ilerleme. Yapı: `eval/taze5_muhur.py`
(cevaplar yalnız bellekte; puanlayıcı yalnız iki satır bitince çağrılabilir; hata olursa rapora yalnız "GEÇERSİZ" ve
neden; başka hataların iletisi komut metni içerebileceği için yazılmaz), testleri `tests/test_taze5_muhur.py`. Altyapı
hatasıyla geçersiz olan ve hiçbir sayısı görülmemiş ölçüm yeniden denenebilir; **en fazla 3 deneme**. Her denemenin
numarası, başlangıç ve bitiş zamanı ve sonucu (tamamlandı / GEÇERSİZ: neden) betik tarafından aşağıdaki "taze_tur5
deneme kayıtları" bölümüne ve `~/taze_testler/sonuclar/taze_tur5_denemeler.jsonl`'a yazılır; bitiş satırı olmayan
deneme de sayılır.

**Sıra (S2):** K satırı Bilge sunucusu KAPALIYKEN ölçülür (ön kayıt: başka model yüklü değil); sonra Bilge başlatılır,
ısınma ve E2 kontrolü, ardından K+Bilge satırı. İki satır aynı oturumda, art arda.

## Dondurma-5: ölçüm günü prosedürü (taze_tur5)

Ölçüm kullanıcının kendi terminalinde çalışır. Ölçüm betiği (`eval/taze5_olcum.py`) henüz yazılmadı; aşağıda
"betik" diye geçen kontrolleri o yapar, biri tutmazsa ölçüm başlamaz.

1. **Önceki hazırlık:** çalışma kopyası temiz, dondurma-5 etiketi atılmış; `python -m eval.dondurma_dogrula` "tamam";
   `python -m eval.bilge_kimlik --denetle` "aynı"; bu bölümdeki eşik sayıları yazılmış.
2. **Bilgisayarı yeniden başlat.** Açılışta yalnız bir terminal aç; Claude ve başka uygulama açma. Başlangıçta
   kendiliğinden açılanları kapat (tepsi simgesi > Çıkış/Quit; tepside yoksa Görev Yöneticisi > Görevi sonlandır).
   Kapatılacaklar (2026-12-13'te bu makinede açılışta açık olanlar; süreç adları `eval/temiz_ortam.py`):
   - **Steam** (steam, steamwebhelper, steamservice)
   - **Epic Games** (EpicGamesLauncher, EpicWebHelper, EpicOnlineServicesUserHelper)
   - **Riot Client** (RiotClient…)
   - **Teams** (ms-teams)
   - **OneDrive** (OneDrive, OneDrive.Sync.Service; adım 4)
   - **Ollama** (ollama, ollama app; adım 3)
   - **Edge** (msedge). **Edge WebView** (msedgewebview2) 2026-12-13'ten beri bu listede değil: kaçınılmaz sistem
     bileşeni (temiz açılışta Windows SearchHost açıyor); betikler yalnız süreç sayısını ve çalışma kümesini bilgi
     satırı olarak rapora yazar.
   - **Copilot** (copilotapp, copilotapphost)
   - **Chrome** (chrome; arka planda çalışmayı sürdürüyorsa tepsiden çık)
   - **MySQL** (mysqld; Windows hizmeti `MySQL80`: yönetici terminalinde `net stop MySQL80`, ölçümden sonra
     `net start MySQL80`)
   - **DCv2** (MSI Center)

   Gidiş-dönüş betiği başlangıçta bunlardan açık olanı yazar (ölçüm betiği de aynı denetimi yapacak).

   **Şarja takılı, güç modu "En iyi performans"** (Ayarlar > Sistem > Güç ve pil > Güç modu; 2026-12-13'te
   eklendi). Betik şarj durumunu, güç planını ve güç modunu rapora yazar; uymuyorsa UYARI yazar (kapı değil).
   MSI Center/Cooler Boost ayarı prosedüre girmez.
3. **Ollama'yı kapat** (tepsi simgesi > Quit); `tasklist | findstr /i ollama` boş olmalı.
4. **OneDrive'ı kapat** (tepsi simgesi > Ayarlar ve yardım > OneDrive'ı kapat; eşitlemeyi duraklatmak yetmez).
5. **Sunucular açılmadan, her şey kapalıyken:** `.venv\Scripts\python -m eval.bellek_kapilari --e5` (2026-12-13'te
   E1'in yerine geldi): ortam denetimi (açık uygulamalar uyarısı + Edge WebView bilgi satırı), Gemma (llama-server)
   ve Bilge (8081) kapalı mı, **E5** (boş sanal bellek ≥ 17,5 GB); sonuç `eval/results/e5_son.json`'a yazılır.
   Gidiş-dönüş ve ölçüm betiği bu kaydı okur: aynı açılışa ait ve en çok 30 dk önce alınmış olmalı, yoksa E5 KALDI.
   Ölçüm betiği ayrıca: taze dosyaların ve kimliğin SHA-256'ları; `beklenen_dogrula` hatasız; Ollama ve başka model
   süreci yok. Tutmazsa: önce 2–4 yeniden; yine tutmazsa sayfa dosyası büyütülebilir (yalnız çökmeye karşı güvenlik
   ağı; E4-boyunca yine geçerli). Hassasiyet düşürülmez, Bilge ekran kartına alınmaz, Gemma'nın ayarı değişmez.
6. **Gemma sunucusu** (`python -m nlu.model_sunucu`, dondurma ayarıyla); betik hazır olmasını bekler. Bilge sunucusu
   kapalı olmalı (8081 portu kapalı; betik denetler).
   **Konsol (2026-12-14'te, geliştirme denemesinden sonra eklendi): ölçüm betiği çalışırken terminal penceresine
   tıklamayın, metin seçmeyin.** Windows konsolu seçim sürerken yazmayı durdurur ve betik de beklemede kalır
   (geliştirme denemesinde ısınma satırı yazılırken yaklaşık 45 dk böyle beklendi). Betik ayrıca ölçüm boyunca
   konsolun Hızlı Düzenleme'sini kapatır (`SetConsoleMode`) ve bitince eski hâline döndürür; durum rapora yazılır
   (kapı değil). Bölüm: "Dondurma-5 ön kaydı eki: geliştirme denemesi".
7. **K satırı.**
8. **Bilge sunucusu** (`eval\egitim\bilge_sunucu.bat`); betik açılış bekleme sınırı içinde hazır olmasını bekler;
   kimlik karşılaştırması; **E4** (Bilge çalışma kümesi ≥ 5500 MB); **E6** (boş sanal ≥ 2 GB); ısınma (5 + 20 tek
   ifade; **E3** bilgi, kapı değil). (2026-12-13'te E2'nin yerine E4 ve E6 geldi; 3. gidiş-dönüşten sonra E3 kapı
   olmaktan çıktı.)
   **Güç kısması (2026-12-13'te, K2'den sonra eklendi):** betik Bilge sürecinin Windows güç kısmasını (EcoQoS)
   süreç açıldığı anda, yüklemeden önce kapatır ve geri okuyarak doğrular; sunucu hazır olunca sunucunun bildirdiği
   süreçte yeniden doğrular. Uygulanamaz ya da doğrulanamazsa ölçüm GEÇERSİZ. Başlangıç kontrollerinde aynı ayar
   örnek bir süreçte denenir; tutmazsa ölçüm başlamaz (deneme hakkı yanmaz). Bölüm: "Bilge sürecinin güç kısması
   kapalı".
   **8b. Soğuma (2026-12-13'te eklendi):** 300 sn sabit bekleme (`eval.olcum_kaydi.SOGUMA_SN`); betik bekler ve
   kalan süreyi yazar. Ardından betik sunucuda yeni **bellek penceresi** açar (E4-boyunca bundan sonra sayılır).
9. **K+Bilge satırı** (`zorunlu` mod).
10. **Son kontroller:** **E3-son** (3. adımın aynı 20 ifadesi; bilgi, kapı değil); bitiş denetimi (Bilge sayaçları,
    pid, gönderilemeyen cevap 0, bellek penceresi 8b'de açılan); **E4-boyunca** (8b'deki pencereden beri Bilge
    çalışma kümesi hiçbir örnekte < 5500 MB değil); **E4-son** (Bilge çalışma kümesi ≥ 5500 MB); Bilge sürecinin
    güç kısması hâlâ kapalı (geri okunur; 2026-12-13'te eklendi). Biri kalırsa ölçüm
    GEÇERSİZ (deneme hakkından sayılır). Eşiksiz kayıtlar rapora yazılır: E3/E3-son, bütün /kodla gecikmeleri, ısı
    ve işlemci performansı (evre başına; 2026-12-14'ten beri evre süresiyle), güç durumu. Ardından mühür açılır, puanlama ve rapor; deneme kaydı.
11. Sunucuları kapat; OneDrive'ı yeniden aç, `net start MySQL80`.

Gemma'nın ısınması ve iki satırın içindeki komut sırası "ısınma ve sıra kararı"na bağlı (açık); karar buraya
eklenecek.

**Isınma ve sıra kararı, karara bağlanan kısım (kullanıcı kararı 2026-12-13):** K ile K+Bilge satırı arasında
300 sn sabit soğuma beklemesi (adım 8b). Gerekçe: iki satır benzer ısıl durumda başlasın, süre karşılaştırması
((a) ve (c) şartları) adil olsun. Gemma'nın ısınması ve satırların içindeki komut sırası hâlâ açık.

## Sonradan eklenen not: llama.cpp sürümü ve `--lora` uyarısı (2026-12-13; taze_tur5 ölçülmeden ÖNCE)

Yukarıdaki metin değiştirilmedi. **llama.cpp build 13043'te (commit 6606b17dd) kalır, taze_tur5 ölçümü ve
sonrasındaki ablasyonlar bitene kadar güncellenmez.** Çalıştırma komutu (`nlu/model_sunucu.py`) değişmez.

`llama-server` açılırken şu uyarıyı veriyor: "DEPRECATED: argument '--lora' specified multiple times, use
comma-separated values instead (only last value will be used)". **Bu sürümde uyarı zararsız:** iki adaptör de
yükleniyor ve her istekte doğru seçiliyor. 2026-12-13'te doğrulandı (kodda ve dosyalarda değişiklik yapılmadan):

- **Sunucu listesi:** `nlu.model_sunucu` komutuyla (iki `--lora` ve `--lora-init-without-apply`) açılan sunucuda
  `/lora-adapters` iki adaptör bildiriyor: id 0 `adaptor_500_en_iyi.gguf` (L250), id 1 `adaptor_Y_son.gguf` (Y).
- **Canlı ayrışma denemesi:** aynı istem, sıcaklık 0, `cache_prompt: false`. T (0,0), L250 (1,0), Y (0,1) ve
  ikisi birden (1,1) dört farklı cevap verdi; L250 ve Y tekrarında cevap aynıydı. Yalnız son adaptör yüklü olsaydı
  bu ayarların bazıları aynı cevabı verirdi. Yan bulgular: `"lora"` alanı olmayan istek (1,1) ile aynı cevabı
  veriyor (bilinen durum, "Dondurma-3"te çözüldü). Var olmayan id (2) hata vermiyor, istek temel modelle (T)
  cevaplanıyor.
- **Tek adaptörlü sunucuyla karşılaştırma (2026-12-11, `taze_testler/sonuclar/2026-12-11_gecikme.md`):** birleşik
  sunucunun ham cevapları, tek `--lora` ile açılan oturum sunucularının (`eval/egitim/oturum_olcum.sh`) kayıtlarıyla
  L250'de 113/116, Y'de 114/116 aynı. "L250" isteklerine Y uygulanmış olsaydı bu oran elde edilemezdi (yalnız
  L250'nin doğru bildiği 13, yalnız Y'nin doğru bildiği 14 komut var).
- **Sürüm değişmedi:** `llama-server --version` build 13043 (commit 6606b17dd); `~/yerel_modeller/llama.cpp/`
  altında 2026-12-07'den sonra değişen dosya yok. taze_tur4 (%77,5) ve kilitli küme bu sürümle ölçüldü.
- **Ölçüm koruması:** `eval/egitim/taze4_olcum.py` ve `kilitli_olcum.py` başlamadan önce `/lora-adapters` listesinin
  tam olarak `[adaptor_500_en_iyi.gguf, adaptor_Y_son.gguf]` olduğunu denetliyor, değilse ölçüm başlamıyor
  (`adaptor_denetimi`). Bu ölçümler yapıldığına göre iki adaptör de yüklüydü.

Sonuç: geçmiş ölçümler (taze_tur4, kilitli küme) bu uyarıdan etkilenmedi. Risk yalnız llama.cpp güncellenirse
var: ileriki bir sürüm uyarıda yazdığı gibi yalnız son `--lora` değerini (Y) yükleyebilir. Bu yüzden sürüm
sabit kalır. `eval/taze5_olcum.py` de aynı adaptör denetimini yapacak (docs/YOL_HARITASI_BITIRME.md, "Bekleyen
altyapı", G).

## Dondurma-5: bellek kapıları yeniden tasarlandı (2026-12-13, 2. gidiş-dönüşten sonra; taze_tur5 ölçülmeden ÖNCE)

**Bu değişiklik taze_tur5'e bakılmadan yapıldı.** Dayandığı üç çalıştırmanın hepsi yalnız geliştirme verisini
kullandı (deneyin 346 sınama metni, 116 sınama örneği, 8 geliştirme tablosu); taze_tur5 kilidi açılmadı, taze
dosyalardan tek komut çalıştırılmadı. Kullanıcı kararı (2026-12-13).

**Kanıt (raporların kopyası):** `docs/deneyler/dondurma5_on_kayit/` (`.gitattributes`: `* -text`, baytlar
değişmez). Kopyalar `eval/results/`'taki kaynaklarla SHA-256'da aynı (2026-12-13'te karşılaştırıldı):

| Dosya | SHA-256 |
|---|---|
| `2026-12-13_bilge_gidis_donus.md` (1. gidiş-dönüş, 20:13; ortam temiz değildi) | `0c889e0d6bd8d51684452068aaf646877ccbb1e8e2083a95bbeb986928d76230` |
| `2026-12-13_bilge_gidis_donus_2.md` (2. gidiş-dönüş, 21:05) | `a992a9342640e3b206f568df078862b13a3f134547d3b0e20e6e4377ca762653` |
| `2026-12-13_bilge_bellek.md` (bellek / bf16 ölçümü, 21:02) | `f3668faa3d789ae897994c7522e7132b241611ce514f61e9c9695ace4692d0d8` |
| `2026-12-13_bilge_bellek.json` (aynı ölçümün ham sayıları) | `26efd8a7b071819f279d66210b2801b9c8f3bb9ce80f963e9bd6f5ecc92088ea` |
| `2026-12-13_bilge_gidis_donus_3.md` (3. gidiş-dönüş, 21:31; temiz ortam, yeni koşullarla; ayrı commit'le eklendi) | `ffb60537d173c105751af19a0a9fd2dcd50ba3ce9ea7c9a873c32828619146ff` |

**Eski koşullar** ("zaman sınırı ve gönderilemeyen cevaplar" bölümü): **E1**, sunucular başlamadan boş fiziksel
bellek ≥ Bilge tepe çalışma kümesi + Gemma çalışma kümesi + ölçüm süreci çalışma kümesi + 2 GB (2. gidiş-dönüşün
sayılarıyla 11,5 GB) ve boş sanal bellek ≥ Bilge tepe özel + Gemma özel + ölçüm süreci özel + 4 GB (17,5 GB);
**E2**, iki sunucu yüklüyken boş fiziksel bellek ≥ 2 GB.

**Neden ulaşılamaz (bu makine: 16 GB fiziksel, 16085 MB):**

- **E1 fiziksel (11,5 GB):** temiz açılışta (bellek ölçümü, yalnız Edge WebView açıkken) boş fiziksel bellek 8930 MB
  (8,7 GB). 16 GB'lık makinede açılıştan sonra bu kadar boş fiziksel bellek kalmıyor.
- **E2 (2 GB boş fiziksel):** 2. gidiş-dönüşte iki sunucu yüklüyken boş fiziksel 550 MB. Üç sürecin çalışma kümesi
  toplamı (Bilge 5660 + Gemma 3517 + betik 232 = 9409 MB) temiz açılıştaki boş miktarı (8930 MB) zaten aşıyor.
- Bellek ölçümünün (bf16 sorusu) sonucu: Python'dan erişilebilen bf16 kopyası yok (modele ait olmayan tensörler
  0,0 MB; modelin tensörleri yalnız float32, 4837,3 MB). Yükleme sonu özel bellek 8726 MB = kütüphaneler 1857 +
  tensörler 4837 + açıklanamayan 2032 MB; ama çalışma kümesi 5663 MB ≈ tensörler 4837 + kütüphanelerin çalışma
  kümesi 759. Yani açıklanamayan ~2 GB yalnız taahhütte (commit), fiziksel bellekte değil: sanal bellekten pay
  alıyor, fiziksel belleği doldurmuyor. Bu yüzden E1/E2'nin fiziksel ölçütü modelin gerçek ihtiyacını iki kez
  fazla sayıyordu (açıklanamayan 2 GB + "boş kalsın" payı).
- Buna rağmen 2. gidiş-dönüş bu koşullarda bütün doğruluk ve hız adımlarını geçti: vektörler 346/346 bit düzeyinde
  aynı, tahminler 116/116 (iki gruplamada), ısınma ortancası 184,4 ms, 346 metin 51,2 sn (deneyde 48,39), bitiş
  denetimi temiz. Raporundaki tek KALDI eski E2'ydi.

**Yeni koşullar ve neyi önledikleri** (`eval/bellek_kapilari.py`; ayrı soruları ayrı ölçüyorlar: "model fiziksel
bellekte mi?" çalışma kümesi, "ayırma başarısız olup çöker mi?" boş sanal bellek, "yavaşladı mı?" gecikme):

- **E4: Bilge çalışma kümesi ≥ 5500 MB**, K+Bilge'nin ilk komutundan önce ve ölçüm sonunda (bitiş denetiminin
  bildirdiği bellekten). Önlediği: Windows'un Bilge'nin sayfalarını diske atması (1. gidiş-dönüşte çalışma kümesi
  943 MB'a kırpılmıştı; yükleme 59,6 sn, temiz ortamda 12,3 sn). Eşik: model tensörleri 1.268.058.112 × 4 bayt =
  4837 MB (ölçümden değil kimlikten; tensör sayımı da 4837,3) + sentence-transformers içe aktarıldıktan sonraki
  kütüphane çalışma kümesi 759 MB (bellek ölçümü) = 5596 MB, 5500'e aşağı yuvarlandı. Yalnız tensörleri (4837)
  eşik almak yetmezdi: çalışma kümesi kütüphaneleri de içerdiği için modelin ~700 MB'ı diske atılmışken bile o
  eşik geçilirdi. 5500, kütüphaneler tam yerindeyken modelden en çok ~100 MB'ın dışarıda olmasına izin verir.
- **E5: boş sanal bellek ≥ 17,5 GB, sunucular başlamadan önce** (`python -m eval.bellek_kapilari --e5`; prosedür
  adım 5). Eski E1'in sanal yarısı, formül aynen: 2. gidiş-dönüşün açılış ölçümleriyle Bilge tepe özel 8842 + Gemma
  özel 4356 + betik özel 570 + 4096 = 17864 MB, yarım GB'ye yukarı → 17,5 GB. Önlediği: sunucular yüklenirken ya da
  ölçüm sırasında bellek ayrılamayıp bir sürecin çökmesi (açıklanamayan 2 GB dahil bütün taahhüdün sığması).
- **E6: boş sanal bellek ≥ 2 GB, iki sunucu yüklü, K+Bilge'nin ilk komutundan önce.** Önlediği: adım 5'ten sonra
  açılan bir şeyin payı yemesi ve ölçüm sırasında büyüyen belleğin sığmaması. 2. gidiş-dönüşte yüklemeden bitişe
  büyüme ~290 MB (Bilge tepe özel +128, Gemma +27, betik +136); 2 GB bunun ~7 katı.
- **E3: 20 tek ifadenin ortancası ≤ 300 ms**, ilk komuttan önce (aynen). **E3-son:** aynı 20 ifade ölçüm sonunda,
  bitiş denetiminden önce; geçmezse ölçüm GEÇERSİZ (deneme hakkından sayılır). Önlediği: bellek baskısının
  ölçüm sırasında getirdiği yavaşlama (E4 sayfaların yerinde olduğunu, E3-son gerçekten hızlı çalışıldığını
  gösterir).

  > **Değişti (2026-12-13, 3. gidiş-dönüşten sonra):** E3 ve E3-son kapı değil, bilgi; yerine E4-boyunca. Bkz.
  > "Dondurma-5: E3 kapı olmaktan çıktı; E4-boyunca" (dosyanın sonu).

Sanal sınır sabit değil: sayfa dosyası kendiliğinden büyüyebiliyor (1. çalıştırmada 30566 MB, 2.'de 28417 MB).
Koşullar o andaki boş miktara bakar.

**Bugünkü raporlarda:**

| Koşul | 3. gidiş-dönüş (temiz) | 2. gidiş-dönüş | bellek ölçümü (bf16) | 1. gidiş-dönüş (temiz değildi) |
|---|---|---|---|---|
| E4, ilk komuttan önce (≥ 5500) | 5665 GEÇER | 5660 GEÇER | 5663 GEÇER (yükleme sonu) | 943 KALIR |
| E4, sonda (≥ 5500) | 5801 GEÇER (bitiş denetimi) | 5792 GEÇER (bitiş denetimi) | 5814 GEÇER (346 metinden sonra) | (5. adımda durdu) |
| E5 (≥ 17,5 GB = 17920 MB) | 21590 MB GEÇER (ölçüldü: `--e5`, 21:29:58, aynı açılış) | ölçülmedi (sunucular betikten önce açıktı); tahmin 7990 + 8753 + 4356 + 570 ≈ 21669 MB GEÇER | 21119 MB GEÇER (başlangıç) | tahmin 1041 + 8726 + 4356 + 574 ≈ 14697 MB KALIR |
| E6 (≥ 2 GB = 2048 MB) | 7606 GEÇER | 7990 GEÇER | (Gemma kapalıydı; uygulanmaz) | 1041 KALIR |
| E3 (≤ 300 ms) | 187,3 GEÇER | 184,4 GEÇER | (ölçmüyor) | 208,4 GEÇER |
| E3-son (≤ 300 ms) | 266,7 GEÇER (en çok 280,1) | ölçülmedi | (ölçmüyor) | (durdu) |

Yeni koşullar temiz olmayan 1. çalıştırmayı reddediyor, 2. çalıştırmayı ve bellek ölçümünü geçiriyor (eski E2
tersini yapıyordu: 1.'yi 2532 MB ile geçirmiş, 2.'yi reddetmişti). E3-son ve doğrudan ölçülmüş E5, gidiş-dönüşün
3. çalıştırmasıyla gösterilecek (temiz ortam; rapor ayrı commit'le bu klasöre eklenir).

**3. gidiş-dönüş (2026-12-13 21:31, ek):** bütün satırlar GEÇTİ: E5, kimlik, Gemma açık, E4, E6, E3, kart örneği,
vektörler (346/346 bit düzeyinde aynı, 52,2 sn), tahminler (iki gruplamada 116/116, doğru 83), kararlılık, E3-son,
bitiş denetimi (118 istek, hata 0, gönderilemeyen 0), E4-son. Not: ortanca E3'te 187,3 ms, E3-son'da 266,7 ms (eşik
300); E4-son 5801 MB olduğu için Bilge'nin sayfaları yerindeydi. Yavaşlamanın nedeni ayrıca incelenecek; bu not
koşulları değiştirmiyor.

**Değişen kod:** `eval/bellek_kapilari.py` (eşikler, `--e5` komutu, kaydın okunması: aynı açılış, en çok 30 dk),
`eval/bilge_gidis_donus.py` (0. Ortam'da E5 kaydı; 2. adımda E4 ve E6; 8. adımda E3-son ve E4-son; eski
`esik_onerisi` kaldırıldı), `eval/temiz_ortam.py` (Edge WebView uyarı listesinden bilgi satırına geçti: süreç sayısı
ve çalışma kümesi toplamı). Ölçüm betiği (`eval/taze5_olcum.py`, yazılmadı) aynı modülü kullanacak.

## Dondurma-5: E3 kapı olmaktan çıktı; E4-boyunca, eşiksiz kayıtlar, güç modu ve soğuma (2026-12-13, 3. gidiş-dönüşten sonra; taze_tur5 ölçülmeden ÖNCE)

**Bu değişiklik taze_tur5'e bakılmadan yapıldı.** Dayandığı tek veri 3. gidiş-dönüşün raporu
(`docs/deneyler/dondurma5_on_kayit/2026-12-13_bilge_gidis_donus_3.md`); o çalıştırma yalnız geliştirme verisi
kullandı (346 sınama metni, 116 sınama örneği, 8 geliştirme tablosu), taze_tur5 kilidi açılmadı. Kullanıcı kararı
(2026-12-13). Isınma için ayrı bir tanı denemesi yapılmadı (kullanıcı kararı); karar aşağıdaki gerekçeye dayanır.

**Gerekçe.** E3'ün amacı bellek taşmasını, yani Windows'un Bilge'nin sayfalarını diske atmasının getirdiği
yavaşlamayı yakalamaktı. Bu makinede (MSI Thin GF63 12VE, i5-12450H, ince kasa; Gemma ekran kartında, `-ngl 99`)
gecikme ısıdan da etkileniyor: 3. gidiş-dönüşte E3 187,3 ms, E3-son 266,7 ms (eşik 300); ama E4-son 5801 MB, yani
Bilge'nin sayfaları yerindeydi. Gerçek ölçüm çok daha uzun sürer: taze_tur4'te 99 komut 24 dk sürdü (11,25
sn/komut); taze_tur5'te 60 komut × 2 satır, açılış ve kapılarla birlikte tahminen 30–35 dk, ekran kartı (Gemma)
sürekli çalışır. E3, K satırından sonra ölçüldüğü için bu ısınma E3'ü de bellekle ilgisiz bir nedenle eşiğin üstüne
çıkarabilir ve deneme hakkı yakabilir. Bellek sorusu doğrudan bellekle ölçülür.

**1. E3 ve E3-son kapı değil; yerine E4-boyunca.**
- Bilge sunucusu ayrı bir iş parçacığında sürecin çalışma kümesini 1 sn'de bir okur (`BELLEK_ARALIGI_SN`); ayrıca her
  /kodla isteğinin başında ve sonunda ve her /saglik'ta okur. Pencere açıldığından beri en düşük değeri tutar
  (`nlu/bilge_sunucu.py`, `BellekPenceresi`). /saglik'ta `bellek_penceresi`: numara, başlangıç, örnek sayısı,
  okunamayan örnek sayısı, en düşük çalışma kümesi ve zamanı, iki örnek arasındaki en uzun aralık.
- Sunucu hazır olunca ilk pencere (no 0) kendiliğinden açılır. Ölçüm betiği adım 8b'deki soğumadan sonra, K+Bilge'nin
  ilk komutundan hemen önce `POST /bellek_penceresi` ile yenisini açar (istemci: `bellek_penceresi_baslat`). Bu istek
  /kodla sayacını artırmaz. Bitiş denetimi pencerenin numarasının değişmediğini denetler (başka biri yeni pencere
  açıp düşük değeri silmişse ölçüm geçersiz).
- **E4-boyunca** (`eval/bellek_kapilari.py`, `e4_boyunca`): pencere boyunca en düşük Bilge çalışma kümesi ≥ 5500 MB
  (E4'ün eşiği, gerekçesi aynı). Örnek yoksa ya da bir örnek okunamadıysa "hiçbir anda" gösterilemez: KALDI. Kalırsa
  ölçüm GEÇERSİZ (deneme hakkından sayılır). Pencere E3-son'un 20 ifadesini de kapsar (bitiş denetimine kadar).
- E4 (ilk komuttan önce) ve E4-son aynen kalır. E3 ve E3-son aynı 20 ifadeyle ölçülmeye devam eder, rapora bilgi
  olarak yazılır (`eval/olcum_kaydi.py`, `isinma_bilgisi`). 300 ms eşiği kaldırıldı.
- Örnekleme 1 sn'de bir olduğu için 1 sn'den kısa bir düşüş, bir isteğin başına ya da sonuna denk gelmedikçe
  görülmeyebilir. Gerçek bir sayfa atma saniyeler sürer ve ardından gelen istek sayfaları geri getirene kadar görünür
  kalır (1. gidiş-dönüşte çalışma kümesi 943 MB'ta kalmıştı).

**2. Eşiksiz kayıtlar (kapı değil, yalnız rapora).**
- E3 ve E3-son: 20 tek ifadenin ortancası ve en çoğu (HTTP dahil).
- Ölçüm boyunca bütün /kodla istekleri: istemci her başarılı istek için metin sayısını, kendi ölçtüğü süreyi (HTTP
  dahil) ve sunucunun bildirdiği süreyi kaydeder (`BilgeIstemcisi.gecikmeler`; metin kaydedilmez). Özet tek ifadeli ve
  çok metinli (tablo) istekler için ayrı: sayı, ortanca, p90, en çok (`gecikme_ozeti`).
- Isı ve işlemci performansı: 5 sn'de bir (`IsiKaydedici`, Windows PDH sayaçları, İngilizce adlarla; yönetici yetkisi
  gerekmez): işlemci performansı (% taban hız), frekans, ısıl bölge sıcaklığı (ACPI bölgesi, çekirdek sıcaklığı
  değil), pasif kısma sınırı, kısma nedeni. Evre başına özet (ör. K satırı, soğuma, K+Bilge satırı, son kontroller).
  Sayaçlar açılamazsa rapor bunu yazar, ölçüm sürer.

**3. Güç.** Prosedüre (adım 2) "şarja takılı, güç modu En iyi performans" eklendi. Betik şarj durumunu, güç planını
ve güç modunu (Windows güç modu GUID'i: `ded574b5-…` En iyi performans, `00000000-…` Dengeli, `961cc777-…` En iyi güç
verimliliği) rapora yazar; uymuyorsa UYARI yazar, ölçümü durdurmaz (`guc_durumu`, `guc_satirlari`). MSI Center /
Cooler Boost ayarı eklenmedi (kullanıcı kararı).

**4. 300 sn soğuma.** K ile K+Bilge satırı arasında sabit 300 sn bekleme (prosedür adım 8b; `SOGUMA_SN`,
`soguma_bekle`). Bilge'nin yüklenmesinden, kimlik karşılaştırmasından, E4, E6 ve E3'ten sonra; bellek penceresi
beklemeden sonra açılır. Gerekçe: iki satır benzer ısıl durumda başlasın, süre karşılaştırması ((a) ve (c) şartları)
adil olsun. Isı kaydı iki satırın başlangıçtaki durumunu evre başına raporlar.

**Değişen kod:** `nlu/bilge_sunucu.py` (bellek penceresi, örnekleyici, `POST /bellek_penceresi`), `nlu/bilge_istemci.py`
(gecikme kaydı, `bellek_penceresi_baslat`, bitiş denetiminde pencere), `eval/bellek_kapilari.py` (`e3` ve `E3_MS`
kaldırıldı, `e4_boyunca`), `eval/olcum_kaydi.py` (yeni), `eval/bilge_gidis_donus.py` (E3/E3-son bilgi; 3. adımdan
sonra pencere; 8. adımda E4-boyunca; güç satırı, gecikme ve ısı özeti). Gidiş-dönüş betiği bu değişiklikten sonra
gerçek sunucuyla yeniden çalıştırılmadı (kullanıcı kararı: yeni prova yok); sahte sunucuyla testler ve bir kez sahte
sunucuyla uçtan uca çalıştırma (kod yolu) yapıldı. Ölçüm betiği (`eval/taze5_olcum.py`, yazılmadı) bu modülleri
kullanacak.

## Dondurma-5: Bilge sürecinin güç kısması kapalı (2026-12-13, K2 denemesinden sonra; taze_tur5 ölçülmeden ÖNCE)

**Bu değişiklik taze_tur5'e bakılmadan yapıldı.** Dayandığı veri yalnız geliştirme verisiyle yapılan K2 denemesi
(`eval/bilge_kural_denemesi.py`; tur1 ve taze_tur3'ün 116 komutu, yalnız kural planları) ve ardından yapılan
inceleme; taze_tur5 kilidi açılmadı. Kullanıcı kararı (2026-12-13).

**Gözlem.** K2'de Bilge'nin tek ifade gecikmesi ortanca 580 ms çıktı (gidiş-dönüşlerde 185–245 ms); sütun kodlama
tablo başına yaklaşık 4 sn (deneyde yaklaşık 1,4 sn), yükleme 117 sn (3. gidiş-dönüşte 53 sn). Isı kısması
görülmedi, E4 geçti. Sütun metinleri gidiş-dönüştekilerle birebir aynı olduğu hâlde üç kat yavaştı; yani neden metin
uzunluğu değildi.

**Neden: Windows'un güç kısması (EcoQoS).** K2 ve ölçüm betiği Bilge sunucusunu kendi penceresi olmayan bir alt
süreç olarak başlatır (bat -> cmd -> eğitim ortamının python.exe'si -> asıl Python); gidiş-dönüşlerde sunucu
kullanıcının açtığı kendi konsol penceresindeydi. Windows penceresiz süreci arka plan işi sayıp kısabilir. İnceleme
ölçümü: Bilge K2'deki yolla açıldı, aynı sunucuda aynı 20 ifade (E3'ün ifadeleri, 5 ısınma sayılmadı) kısma ayarı
değiştirilerek beş kez ölçüldü:

| Bilge sürecinde güç kısması | tek ifade ortancası |
|---|---|
| Windows'a bırakıldı (K2'deki durum) | 585 ms, sonra 561 ms |
| zorla kapatıldı | 214 ms, sonra 188 ms (3. gidiş-dönüşte 187,3 ms) |
| zorla açıldı | 1052 ms |

Kısma açık kalsaydı Bilge'nin komut başına ek süresi K2'de ortalama 0,90 sn ölçüldü (karar kuralının (c) şartı
1,0 sn); kısma kapalıyken yaklaşık 0,3–0,45 sn tahmin edilir (komut başına 1,62 istek × 190–270 ms). (c) şartı,
Bilge'nin kalitesiyle ilgisiz bir işletim sistemi ayarına bağlı kalmamalı.

**Kural.**
- `eval/guc_kismasi.py`: `SetProcessInformation(ProcessPowerThrottling)` ile ControlMask'te EXECUTION_SPEED açık,
  StateMask'te kapalı (bu süreçte kısma kapalı, Windows'un sezgisi devre dışı); ardından `GetProcessInformation` ile
  geri okunur. Yönetici yetkisi gerekmez.
- Ölçüm betiği (`eval/taze5_olcum.py`, `BilgeSureci`) ayarı başlattığı süreç ağacının bütün süreçlerine, açıldığı
  andan itibaren her yoklamada (0,2 sn) yeni doğanlara da uygular; böylece yükleme de kısmasız olur. Sunucu hazır
  olunca sunucunun /saglik'ta bildirdiği süreç (pid) ağaçta olmalı ve geri okunan durum "kapalı" olmalı; ölçüm
  sonunda (bitiş denetiminden sonra) yeniden okunur. Biri tutmazsa ölçüm GEÇERSİZ (deneme hakkından sayılır).
- **Deneme hakkı yanmadan:** Bilge K satırından sonra açıldığı için asıl sürece ayar ancak deneme başladıktan sonra
  uygulanabilir. Bu yüzden başlangıç kontrollerinde aynı yolla (cmd -> eğitim ortamının python.exe'si -> asıl Python)
  kısa bir örnek süreç açılır, ayar uygulanır ve asıl Python'da geri okunur (`kisma_on_denetimi`). Tutmazsa ölçüm
  başlamaz ("ÖLÇÜM BAŞLAMADI", deneme hakkı harcanmaz).
- Durum rapora yazılır: ön denetim, "sunucu hazır" ve "ölçüm sonunda" satırları (pid, ControlMask, StateMask).
- K2 betiği (`eval/bilge_kural_denemesi.py`) aynı kapıyı kullanır.
- Gemma (llama-server) kullanıcının kendi konsolunda açılır ve ekran kartında çalışır; bu ayar ona uygulanmaz
  (K ve K+Bilge satırlarında aynı koşul).

**Değişen kod:** `eval/guc_kismasi.py` (yeni), `eval/taze5_olcum.py` (`BilgeSureci`: ağaç kısması ve
`kisma_dogrula`; `kisma_on_denetimi`; K+Bilge satırında iki doğrulama), `eval/bilge_kural_denemesi.py`. Testler:
`tests/test_guc_kismasi.py` (gerçek alt süreçte uygulama ve geri okuma; cmd ağacı), `tests/test_taze5_olcum.py`.

**Ürün için not:** Bilge ürüne girerse (karar kuralı) aynı ayar ürün tarafında da gerekecek; yol haritası,
"Bekleyen altyapı" (H).

## Dondurma-5 ön kaydı eki: geliştirme denemesi (2026-12-14; taze_tur5 ölçülmeden ÖNCE)

**Bu ek taze_tur5'e bakılmadan yazıldı.** Dayandığı veri yalnız geliştirme verisi (tur1); taze_tur5 kilidi
açılmadı, taze dosyalardan tek komut çalıştırılmadı.

**Deneme.** `python -m eval.taze5_olcum --gelistirme` (commit `2f45a47`), tur1'in 47 komutu (39 cevaplanmalı,
8 anlamamalı, 3 tablo), 2026-12-13 23:33 – 2026-12-14 00:42; kullanıcı kararı E3 (2026-12-13). Amaç yalnız ölçüm
betiğini asıl ölçümdeki yolla uçtan uca çalıştırmaktı: deneme defteri, deneme hakkı ve deneme commit'i yok. Kod yolu
baştan sona tamamlandı: E5, E4, E6, E4-boyunca ve E4-son GEÇTİ; bitiş denetimi istek 118, hata 0, gönderilemeyen 0;
Bilge sürecinin güç kısması iki kez "kapalı" doğrulandı; mühür ancak iki satır bitince açıldı.

**Kural (kullanıcı kararı 2026-12-13).** Bu denemeden sonra **yalnız teknik hatalar düzeltilir.** Denemenin
doğruluk sayılarına göre hiçbir eşik, ayar, politika, istem, sütun eşleştirme eşiği ya da karar kuralı değişmez.
Denemenin sayıları (≤2 soruyla doğru: K 35/39, K+Bilge 34/39; anlamamalı doğru ret: ikisinde de 0/8; karar kuralı
sonucu "girmez") taze_tur5 için beklenti değildir: tur1 seçimlerin yapıldığı geliştirme verisidir. Bilge'nin ürüne
girip girmeyeceğine yalnız taze_tur5 karar verir ("Bilge'nin ürüne girme kuralı").

**Denemeden sonra incelenen iki konu (2026-12-14).**

1. **Süre: 69 dk (tahmin 25–30 dk).** Isı kaydında "Gemma ısınması" evresi 553 örnek (yaklaşık 46 dk) sürdü, ama
   ölçülen ısınma 38,9 sn. Evrenin içinde ölçülmeyen kısım ısınmadan önceki hazırlık (aynı adımlar sunucusuz
   yaklaşık 5 sn) ve ısınma satırının konsola yazılmasıdır. Evre boyunca işlemci boştaydı (performans ortancası %60,
   sıcaklık ortancası 50,9 °C; iki satırda %177–182 ve 91–93 °C). En olası neden: konsol penceresinde seçim
   yapılınca Windows konsolu yazmayı durdurur, betik de bekler. Sütun anlamlandırma ayrı evreydi ama önbellekten
   geldiği için 5 sn'den kısa sürdü (örnek düşmedi). **Sonuçları etkilemez:** komut süreleri, Bilge açılışı ve
   bellek kapılarının ölçüldüğü aralıklarda konsola yazılmaz. **Teknik düzeltme** (commit `7b08298`): ısı kaydı her
   evrenin duvar saati süresini yazar (örneksiz evreler de); sütun anlamlandırma süresi ayrı satır; ölçüm boyunca
   konsolun Hızlı Düzenleme'si kapalı (`SetConsoleMode`, bitince eski hâline döner; durum rapora, kapı değil);
   prosedürün 6. adımına "pencereye tıklamayın" notu.
   **Asıl ölçüm için süre tahmini** (60 komut, 5 tablo): anlamlandırma 5 yeni tablo yaklaşık 2–4 dk, Gemma ısınması
   0,7 dk, K satırı yaklaşık 11 dk, Bilge açılışı ve E3 yaklaşık 1 dk, soğuma 5 dk, K+Bilge satırı yaklaşık 11,5 dk,
   kalan yaklaşık 1 dk: **toplam yaklaşık 31–35 dk.** E5'in 30 dk'sı E5 kaydı ile betiğin başlaması arasında
   denetlenir, ölçümün süresinden etkilenmez. Bilge açılış sınırı (167 sn) yalnız Bilge'nin açılışına uygulanır.

2. **Anlamamalı doğru ret 0/8: puanlama hatası değil, gerçek davranış.** 2026-12-11 canlı provasının (commit
   `d196fac`; `taze_testler/sonuclar/2026-12-11_prova_cevaplar.jsonl`) ilk 47 kaydı (tur1) bugünkü puanlamayla
   yeniden puanlandı: anlamamalı doğru ret 0/8, ≤2 soruyla doğru 35, uyarısız yanlış 3; denemenin K satırıyla aynı.
   O gün raporlanan 4/14'ün dördü de taze_tur3'ten (4/6). Bu 8 komutta dört adaydan "ret" diyen en çok bir tane
   (kural, L250 ya da Y); P5 ret için oyların yarısından fazlasını ister, plan tarafı çoğunlukta olduğu için ret
   sorusu da sorulmaz. T'nin bu komutlardaki okunamayan cevapları ret değil, kurulamayan plandır. Bilinen sınırlama
   ("Anlamamalı komutlarda ret zayıf"; karşılaştırma: taze_tur4 8/10, kilitli küme 1/7). Kod değişmedi.

**Kanıt (E1, kullanıcı kararı 2026-12-13): raporların kopyası.** `docs/deneyler/dondurma5_on_kayit/`
(`.gitattributes`: `* -text`, baytlar değişmez). Kopyalar `eval/results/`'taki kaynaklarla SHA-256'da aynı
(2026-12-14'te karşılaştırıldı):

| Dosya | SHA-256 |
|---|---|
| `2026-12-13_bilge_kural_denemesi.md` (K2, 22:45; commit `d808307`) | `a60959bfb3d65302eae4649e933bb385ca58d996f0d17128106093f576da236a` |
| `2026-12-13_2333_taze5_gelistirme_denemesi.md` (geliştirme denemesi, 23:33; commit `2f45a47`) | `1475cd9fa9ff7d639269ca35966240f4559a46de3c1f12d8d4d43e607e357fd8` |

## Dondurma-5b: bağlam taşması (2026-12-14; taze_tur5 deneme 1'den sonra, deneme 2'den önce; hiçbir sonuç görülmeden)

**Deneme 1'de hiçbir sonuç görülmedi.** Mühür açılmadı, puanlayıcı hiç çağrılmadı. Rapor
(`~/taze_testler/sonuclar/taze_tur5_olcum_deneme1.md`) yalnız GEÇERSİZ satırını ve "Hiçbir sonuç hesaplanmadı."
cümlesini içerir. Cevaplar yalnız bellekteydi; diske yazılmadı, süreçle birlikte kayboldu. Hiçbir komut metni, model
cevabı, doğruluk ya da kısmi sayı ekrana, günlüğe ya da dosyaya yazılmadı. **taze_tur5'ten öğrenilen tek bilgi
içeriksiz bir jeton sayısıdır:** bir komutun T istemi 4463 jeton, bağlam 4096. Bu, istemin uzunluğudur (tablonun
sütunları ve değerleri, komutun uzunluğu); modelin cevabı ya da doğruluğu hakkında bilgi vermez.

**Ne oldu.** Deneme 1 (2026-12-14 09:56:44–10:03:49; kayıt commit `2586623`) K satırında GEÇERSİZ: "Gemma
sunucusu: 25. komut, T: sunucu: HTTPError (satır K, komut 24)" (25. komut sorulurken durdu; 24 son kaydedilen komut).
Gemma sunucusunun günlüğü (kullanıcı okudu): "request (4463 tokens) exceeds the available context size (4096
tokens)", HTTP 400. Sunucu çökmedi; günlükteki "failed to restore kv cache" satırları önbellekten yükleme hatasıdır,
sunucu sonra normal sürdü. İstem uzunluğu yalnız tabloya ve komuta bağlıdır: değişiklik olmasaydı deneme 2 de aynı
komutta aynı hatayla düşerdi.

**Bağlam 4096'da kalır** (dondurulmuş ayar; "Yerel dil modeli" tablosu: 16 GB bellekte 8192 ile arka plan işleri
bellek yetersizliğinden kapatılmıştı). İstemler, adaptörler, sunucu komutu, P5, eşikler, karar kuralı, sanal kullanıcı,
mühür ve deneme sınırı da değişmez.

**Ürün bu durumda ne yapıyordu (dondurma-5).** `nlu/secim.py`'deki `ModelIstemcisi.sor` HTTP 400 dahil her hatayı
`SunucuKapali`'ye çeviriyordu. Tek bir adayın taşması bütün komutu durduruyor, cevap veren adaylar (kural, L250, Y)
da kullanılmıyordu; arayüz sunucu açıkken "Model sunucusu kapalı" diyordu. Bu teknik bir hatadır: yanlış ileti ve
kullanılabilir adayların atılması. Ölçüm (`canli_adaylar`, `sunucu_hatasinda_dur=True`) aynı yolu izleyip
GEÇERSİZ oluyordu.

**Geçmiş ölçümlerde taşma: 0.** taze_tur4 (99 komut, 2026-12-11 19:14–19:38, tek seferde) ve kilitli küme
("`--devam` gerekmedi") her sunucu hatasında duran yolla (`sunucu_hatasinda_dur=True`) ölçüldü ve durmadan bitti;
taşma olsaydı dururlardı. Önceki sayılar bu değişiklikten etkilenmez. "Bağlam" satırındaki "en uzun istem 2709"
o tablolar için doğruydu.

**Karar (kullanıcı, 2026-12-14): ürün de ölçüm de değişir, kural aynı.**

1. **Tanım:** YALNIZ HTTP 400 ve cevap gövdesinde `error.type` tam olarak `exceed_context_size_error`
   (`nlu.yerel_model.baglam_tasmasi_mi`). Bu tür llama.cpp build 13043'ün `llama-server-impl.dll` dosyasında var ve
   canlı doğrulandı (aşağıda).
2. **Sonuç:** o aday cevap veremedi sayılır, yani bozuk aday (şemaya aykırı ve kesik cevapla aynı): aday sayılmaz,
   karar kalan adaylarla verilir, komut ve ölçüm sürer; anlamamalı komutta ret sayılmaz. İstemci `finish_reason`
   yerine `BAGLAM_TASMASI` verir; ürün (`nlu.secim.model_adayi`), ölçüm (`eval.egitim.canli_prova.cevabi_coz`) ve
   kayıttan yeniden çözüm aynı yoldan geçer. Ölçümde hata türü `tasma` (`eval.taze_tur.hata_turu`). T'nin sorulup
   sorulmayacağı kuralı (`t_beklenmez`) bozuk adayı üründe de ölçümde de zaten dışarıda bırakıyordu; değişmedi.
3. **Başka her hata eskisi gibi:** üründe `SunucuKapali`; ölçümde GEÇERSİZ (başka 400, gövdesi okunamayan ya da
   türü olmayan 400, 5xx, zaman aşımı, bağlantı). Gemma ısınmasında ve sütun anlamlandırmada taşma da GEÇERSİZ.
4. **İki satıra (K, K+Bilge) aynı kural.**
5. **Rapor:** satır ve model başına taşma sayısı, içeriksiz tek satırla, GEÇERSİZ raporunda da. Örnek: "bağlam
   taşması (…; bitirilen komutlarda): K: T 1; K+Bilge: T 1". Komut metni, komut numarası ya da sonuç yok; ekrana
   yazılmaz. Sayım komut bitince yapılır: GEÇERSİZ bir denemede yarıda kalan komutun taşması sayılmaz (satırda
   "bitirilen komutlarda" yazar); geçerli ölçümde bütün komutlar bittiği için sayı tamdır.

**Değişen dosyalar** (bu bölümle aynı commit; etiket `dondurma-5b`): `nlu/yerel_model.py` (tanım),
`nlu/secim.py` (ürün), `eval/egitim/canli_prova.py`, `eval/taze_tur.py`, `eval/taze5_olcum.py` (sayım, rapor,
ısınma), `tests/test_baglam_tasmasi.py` (yeni), `tests/test_taze5_olcum.py`. Sistem grubunun 47 dosyası (veri,
sözlükler, modeller, adaptörler) değişmedi; `eval/dondurma.json`'da yalnız etiket `dondurma-5b` oldu.

**Doğrulama (2026-12-14; taze veri kullanılmadı):**

- **Testler:** bütün takım 1739 geçti, 1 atlandı, 1 beklenen başarısızlık (xfail; ikisi de önceden vardı). Yeni testler sahte bir llama-server ile (gerçek HTTP): tanıma (9 durum); ürün istemcisi;
  `Secici` (taşan L250, Y ya da T bozuk, diğerleri kullanılır, karar verilir); başka hatalar eskisi gibi; ölçümde
  `sor` ve `canli_adaylar`; ürün ve ölçüm aynı adayları verir (3 geliştirme komutu × 3 taşan model); taze5 uçtan
  uca (taşma sürer ve rapora yazılır; ısınmada taşma GEÇERSİZ; satırda başka hata GEÇERSİZ, rapor taşma satırını
  içerir, sonuç içermez).
- **K kural referansı** (`python -m eval.k_kural_referansi`): 116/116 aynı, 0 farklı.
- **Canlı** (gerçek Gemma sunucusu; geliştirme tablosu `satis.csv`; komut uydurma dolguyla uzatıldı):
  - Ham gövde: `{"error":{"code":400,"message":"request (4537 tokens) exceeds the available context size (4096
    tokens), try increasing it","type":"exceed_context_size_error","n_prompt_tokens":4537,"n_ctx":4096}}`.
  - Ürünün gerçek yolu (`Secici.anla` → `Secici.adaylar` → `ModelIstemcisi.sor`), yalnız T'nin uzun istemi taşınca:
    L250 ve Y cevap verdi (plan), T bozuk aday oldu, karar "plan". `SunucuKapali` yok, yani arayüz "sunucu kapalı"
    demez (bozuk adayı "okunamadı" diye gösterir).
  - Üç modelin istemi de taşınca: üçü de bozuk aday, karar kuralın cevabıyla verildi; `SunucuKapali` yok.
  - Sunucu kapalı bir adreste: `SunucuKapali`, eskisi gibi.

**Deneme hakkı.** Deneme 1 kullanıldı (GEÇERSİZ, altyapı; sayı görülmedi). Deneme 2 bu sürümle (`dondurma-5b`)
yapılır; üst sınır yine 3. Ölçüm günü prosedürü aynen geçerli; 1. adımdaki "dondurma-5 etiketi" bundan sonra
"dondurma-5b etiketi" diye okunur. `dondurma-5` etiketi yerinde kalır: deneme 1'in sistemi odur. Deneme 1'in sütun
anlamlandırma dosyaları kayıtlı (aşağıda); betik deneme 2'de bunların aynı kaldığını denetler.

## Dondurma-5c: Bilge istek kimliği ve çevrimdışı istek ön denetimi (2026-12-14; taze_tur5 deneme 2'den sonra, deneme 3'ten önce; hiçbir sonuç görülmeden)

**Deneme 2'de hiçbir sonuç görülmedi.** Mühür açılmadı, puanlayıcı hiç çağrılmadı. Rapor
(`~/taze_testler/sonuclar/taze_tur5_olcum_deneme2.md`) yalnız GEÇERSİZ satırını içerir. Cevaplar yalnız bellekteydi;
diske yazılmadı. Hiçbir komut metni, model cevabı, doğruluk ya da kısmi sayı ekrana, günlüğe ya da dosyaya yazılmadı.
**taze_tur5'ten öğrenilen tek bilgi içeriksiz bir uzunluktur:** bir tablonun istek kimliği 64 karakteri aştı. Bu,
komut dosyasındaki tablo alanının uzunluğudur; modelin cevabı ya da doğruluğu hakkında bilgi vermez.

**Ne oldu.** Deneme 2 (2026-12-14 10:28:12–10:45:28; kayıt commit `ef2f618`) K+Bilge satırında, komutlardan önceki
sütun kodlama evresinde GEÇERSİZ: "BilgeHatasi: /kodla: HTTP 400 (kimlik_gecersiz) (satır K+Bilge, komut None)".
K satırı bitti (bağlam taşması: T 1; dondurma-5b kuralı çalıştı). Bilge sunucu günlüğü (yalnız yol, durum, metin
sayısı, süre): ısınmanın 25 isteği ve 4 tablonun sütun isteği 200, 5. tablonun sütun isteği `400 metin=0`.

**Neden.** Sunucu kimliği en çok 64 karakter kabul ediyordu (`nlu/bilge_sunucu.py`). İstemci tablonun sütun isteğine
kimlik olarak `"tablo:" + veri` veriyordu (`veri` = komut dosyasının tablo alanı, klasör öneki dahil). taze_tur5'in
tablo adları (`eval/taze_tur5_sha256.txt`; yalnız uzunluk ölçüldü): 8, 13, 9, 51, 23 karakter, hepsi ASCII, boşluksuz.
Önekle 51 karakterlik ad 64'ü aştı. Geliştirme denemesi ve gidiş-dönüşlerin adları kısaydı (tur1'de en uzun kimlik 49),
hata görünmedi. Hata belirlenimliydi: değişiklik olmasaydı deneme 3 de aynı yerde düşerdi.

**Değişiklik (kullanıcı kararı 2026-12-14).**

1. **Tek ortak kural** (`nlu/bilge_kurallari.py`): `istek_denetimi(kimlik, metinler)` (kimlik ≤ 64, metin listesi
   boş değil, ≤ 512 metin, her metin boş olmayan bir metin, ≤ 500 karakter; sunucunun 400 nedenleri aynı sırayla) ve
   `tablo_kimligi(sıra, tablo)`. Sunucunun istek çözücüsü, istemci (göndermeden önce) ve ön denetim aynı fonksiyonu
   çağırır. Sınırlar değişmedi.
2. **Kimlik tablo adından bağımsız:** `tablo:<sıra>-<SHA-256(ad) ilk 12 hane>` (taze_tur5'te 20 karakter). Kimlik
   yalnız bir etikettir: sunucu onu cevapta geri yansıtır, vektörleri etkilemez. Ad sunucuya gitmez.
3. **İstemcide kodlama hatası BilgeHatasi:** istek gövdesinin UTF-8'e çevrilmesi `try` dışındaydı; çevrilemeyen bir
   metin `UnicodeEncodeError` olarak çıkıp planlayıcının `except Exception`'ında sessizce yutulabilirdi (komut K'ya
   düşerdi). Artık zorunlu modda BilgeHatasi (ölçüm GEÇERSİZ), isteğe bağlı modda uyarı.
4. **Bilge istek ön denetimi** (`eval/bilge_on_denetim.py`), başlangıç kontrollerinde, deneme hakkı sayılmadan ÖNCE;
   tutmazsa ÖLÇÜM BAŞLAMADI. Ölçümle aynı kod yolu (`Olcum.calistirici(anlam=True)`, `BilgeAnlam.tablo_icin` ve
   `hazirla`, `eslestir`) sunucusuz bir istemciyle çalışır: gövde sunucunun kendi istek çözücüsüne verilir, tutarsa sıfır
   vektör döner. Sıfır vektörle hiçbir eşik geçilmez, bu yüzden anlam katmanı her çözülemeyen dizinin tamamını ve bütün
   2–4 kelimelik alt dizilerini sorar (olası ifade isteklerinin en geniş kümesi). Eşleşen dalda ifade zayıf
   eşleşmelerle genişleyebilir; o metin de komutun kök metninin ardışık bir parçasıdır (testle gösterildi), bu yüzden
   her komutun bütün kelimelerinin kök metni üst sınır olarak ayrıca denetlenir. E3 ısınma ifadeleri de ölçümdeki
   kimliklerle denetlenir. Ağ isteği yok (ne Bilge ne Gemma), diske bir şey yazılmaz (önbellek, anlamlandırma, kayıt
   yok; test: Python denetim kancası dosya yazma, klasör, silme ve ağ bağlantısı olaylarını engeller ve kaydeder,
   kayıt boş). Çıktı yalnız sayı.

**Sunucunun 400 döndürebileceği durumlar ve karşılığı:** `kimlik_gecersiz`, `cok_metin`, `metin_uzun`,
`bos_liste`, `metin_gecersiz` ön denetimde aynı fonksiyonla; `json_bozuk` (çevrilemeyen metin) ön denetimde
(UTF-8 denemesi) ve istemcide BilgeHatasi; `json_nesne_degil` istemci her zaman nesne gönderir; http.server'ın kendi
400'leri (bozuk istek satırı, uzun ya da çok başlık), 404 ve 501 istekleri urllib kurduğu ve yollar sabit olduğu için
olmaz. 500 (`kodlama_hatasi`, `boyut_uyusmuyor`) 400 değildir, çevrimdışı öngörülemez; olursa ölçüm eskisi gibi
GEÇERSİZ.

**Ön denetim taze_tur5'te bir kez çalıştırıldı (2026-12-14; yalnız sayılar):** SHA-256 7/7; komut denetimi hata 0;
tablo başına sütun metni 8, 8, 10, 5, 10, en uzun 11, 14, 11, 22, 21 karakter, kimlik 20 karakter; ifadeler (eşleşmesiz
dal) 93 olası istek, en uzun 25 karakter; üst sınır (komut kök metni) en uzun 77 karakter (sınır 500); E3 ısınma 45
istek, en uzun 16 karakter, kimlik en uzun 13; toplam 143 istek, hepsi geçerli. **GEÇTİ.** Sütun anlamlandırma
dosyaları deneme 2'nin kaydıyla aynı kaldı.

**Değişmeyenler:** Bilge modeli, τ 0,75, kök biçim, istem, sütun metinleri, gruplama (tablo başına tek istek, ifade tek
başına), sunucunun sınırları, Gemma, adaptörler, bağlam 4096, P5, eşikler, karar kuralı, sanal kullanıcı, mühür, deneme
sınırı. Sistem grubunun 47 dosyası değişmedi; `eval/dondurma.json`'da yalnız etiket `dondurma-5c` oldu.

**Değişen dosyalar** (bu bölümle aynı commit; etiket `dondurma-5c`): `nlu/bilge_kurallari.py` (yeni),
`nlu/bilge_sunucu.py`, `nlu/bilge_istemci.py`, `eval/bilge_on_denetim.py` (yeni), `eval/taze5_olcum.py`,
`tests/test_bilge_on_denetim.py` (yeni). Ürün (arayüz) Bilge'yi kullanmıyor; etkilenmez.

**Doğrulama:** bütün takım 1769 geçti, 1 atlandı, 1 beklenen başarısızlık (önceden vardı); K kural referansı 116/116
aynı, 0 farklı. Yeni testler: ortak kural ve sunucu aynı nedeni verir (13 durum); kimlik addan bağımsız ve kısa; deneme
2'nin durumu (önek + 51 karakterlik ad) gerçek HTTP ile artık 400 değil; çevrilemeyen metin BilgeHatasi, sunucuya
gitmez; kurala aykırı istek gönderilmez; ön denetim geliştirme kümesinde (tur1, 47 komut) geçer, diske yazmaz, ağa
çıkmaz, tablo adı, komut ya da sütun adı basmaz; Gemma'ya sormaz; eşleşen dalda her ifade komutun kök metninin
parçası; uzun sütun metni, 513 sütun, uzun komut KALIR; kalırsa ÖLÇÜM BAŞLAMADI, deneme defteri açılmaz.

**Deneme hakkı.** Deneme 1 ve 2 kullanıldı (ikisi de GEÇERSİZ, altyapı; sayı görülmedi). Deneme 3 bu sürümle
(`dondurma-5c`) yapılır; üst sınır 3, artırılmaz. Ölçüm günü prosedürü aynen geçerli; 1. adımdaki etiket bundan sonra
`dondurma-5c` diye okunur. `dondurma-5` ve `dondurma-5b` etiketleri yerinde kalır: deneme 1 ve 2'nin sistemleri
onlardır.

**Kural (kullanıcı kararı 2026-12-14, deneme 3'ten ÖNCE): Deneme 3 de teknik bir nedenle GEÇERSİZ olursa hak sayısı
artırılmaz; Bilge "ölçülemedi" sayılır ve ürüne girmez.**

### taze_tur5 deneme kayıtları (ölçüm betiği yazar)
- Deneme 1: başladı 2026-12-14T09:56:44
- Deneme 1: bitti 2026-12-14T10:03:49, GEÇERSİZ: OlcumGecersiz: Gemma sunucusu: 25. komut, T: sunucu: HTTPError (satır K, komut 24)
- Deneme 1: sütun anlamlandırma dosyaları (5): `5909f7aa4dba1231.json` b3289bc5365eca23d495e1823d3d2d3150e94cac26919f202bc213a678c180ec, `81f53483d5ed4fc8.json` 221b46241492aa9745e10759bbccd698ce9a2b7c4ef9c79643438333272350f7, `b014ad9fd1f4d276.json` 6ef1a275d34757a4e00e18e3a11a2737ea59f804333c94af3410c8cae1281485, `bb28743106fe2203.json` c95c9535c727d5fdcc656580e9e3e032b4f113b6bbd3e3b141fa3dcc2896eedb, `d0f83c4c5cec3423.json` 17a77aea851b6e07d1bc56fd0716317e0f73386cc6529adc05b6939a51a9c4a9
- Deneme 2: başladı 2026-12-14T10:28:12
- Deneme 2: bitti 2026-12-14T10:45:28, GEÇERSİZ: BilgeHatasi: /kodla: HTTP 400 (kimlik_gecersiz) (satır K+Bilge, komut None)
- Deneme 2: sütun anlamlandırma dosyaları (5): `5909f7aa4dba1231.json` b3289bc5365eca23d495e1823d3d2d3150e94cac26919f202bc213a678c180ec, `81f53483d5ed4fc8.json` 221b46241492aa9745e10759bbccd698ce9a2b7c4ef9c79643438333272350f7, `b014ad9fd1f4d276.json` 6ef1a275d34757a4e00e18e3a11a2737ea59f804333c94af3410c8cae1281485, `bb28743106fe2203.json` c95c9535c727d5fdcc656580e9e3e032b4f113b6bbd3e3b141fa3dcc2896eedb, `d0f83c4c5cec3423.json` 17a77aea851b6e07d1bc56fd0716317e0f73386cc6529adc05b6939a51a9c4a9
- Deneme 3: başladı 2026-12-14T11:36:55
- Deneme 3: bitti 2026-12-14T12:05:04, tamamlandı
- Deneme 3: sütun anlamlandırma dosyaları (5): `5909f7aa4dba1231.json` b3289bc5365eca23d495e1823d3d2d3150e94cac26919f202bc213a678c180ec, `81f53483d5ed4fc8.json` 221b46241492aa9745e10759bbccd698ce9a2b7c4ef9c79643438333272350f7, `b014ad9fd1f4d276.json` 6ef1a275d34757a4e00e18e3a11a2737ea59f804333c94af3410c8cae1281485, `bb28743106fe2203.json` c95c9535c727d5fdcc656580e9e3e032b4f113b6bbd3e3b141fa3dcc2896eedb, `d0f83c4c5cec3423.json` 17a77aea851b6e07d1bc56fd0716317e0f73386cc6529adc05b6939a51a9c4a9

## taze_tur5 sonucu (2026-12-14; deneme 3, `dondurma-5c` = df37baf; yalnız özet rapor okundu)

**Deneme geçmişi (üst sınır 3 deneme; üçü de kullanıldı):**

| deneme | sistem | sonuç | neden |
|---|---|---|---|
| 1 | `dondurma-5` | GEÇERSİZ (sayı görülmedi) | K satırı, 25. komut: T isteği bağlamı aştı (HTTP 400 `exceed_context_size_error`); ürün bunu "sunucu kapalı" sayıyordu. Düzeltme: dondurma-5b (bağlam taşmasında o aday cevap veremedi sayılır). |
| 2 | `dondurma-5b` | GEÇERSİZ (sayı görülmedi) | K+Bilge satırı, sütun kodlama: Bilge istek kimliği 64 karakteri aştı (HTTP 400 `kimlik_gecersiz`). Düzeltme: dondurma-5c (kimlik addan bağımsız, çevrimdışı ön denetim). |
| 3 | `dondurma-5c` | **GEÇERLİ, tamamlandı** (11:36:55–12:05:04) | İstek 141, hata 0, gönderilemeyen 0; Bilge pid ve bellek penceresi aynı; E4, E4-boyunca, E5, E6 GEÇTİ; Bilge kimliği ön kayıtla aynı; güç kısması başta ve sonda kapalı. Bağlam taşması: K'de T 1, K+Bilge'de T 1 (dondurma-5b kuralıyla sayıldı). |

**Kural:** "Bilge'nin ürüne girme kuralı" (bu belgede, 2026-12-13; ölçümden önce yazıldı, değiştirilmedi).
Sanal kullanıcı: kâhin kullanıcı (oracle, üst sınır; kodda 'bilge' (b), Bilge modeliyle ilgisi yok).

**Sonuç (60 komut: 53 cevaplanmalı, 7 anlamamalı; 5 tablo):**

| şart | K | K+Bilge | sonuç |
|---|---|---|---|
| birincil: en fazla 2 soruyla doğru | 42/53 (%79,2; %95 Wilson %66,5–%88,0) | 42/53 (%79,2) | yalnız K 0, yalnız K+Bilge 0; McNemar p = 1,0000 |
| (a) anlamlı iyi, ya da fark yok + T daha az + süre daha kısa | — | T'nin sorulduğu komut 40/60 (K 38/60), süre daha uzun | **KALDI** |
| (b) uyarısız yanlış K'den fazla değil | 6 | 6 | GEÇTİ |
| (c) ortalama süre farkı ≤ 1,0 sn | 10,44 sn | 10,64 sn | GEÇTİ |

**Karar: K+Bilge ürüne GİRMEZ (ölçüldü, alınmadı).** Üründe K kalır; ürün kodu Bilge'siz (arayüz anlam modeli
kullanmıyor, `ui/oturum.py`; Bilge kodu yalnız ölçüm için depoda kalır). Atıf gerekmiyor (yalnız ürüne girerse
gerekiyordu). Sonuç beklenenden farklı da olsa kural değiştirilmez.

**Ana sistem K'nin taze_tur5 sayıları (kâhin kullanıcıyla, üst sınır):** sorusuz doğru 33, ≤1 soruyla 38, ≤2 soruyla
42/53; soru sorulan komut 18/60 (%30,0), ortalama soru 0,42; açma isteği 5; uyarısız yanlış 6/60; "Diğer" ile doğru 3;
anlamamalıda doğru ret 4/7; sonuç kontrolünün doğruya gereksiz uyarısı 2; T'nin sorulduğu komut 38/60 (%63,3);
komut başına süre ortalama 10,44 sn, ortanca 9,89 sn. Hedeflerle (docs/YOL_HARITASI_BITIRME.md): ≤2 soruyla doğru
%79,2 < %80; uyarısız yanlış %10,0 > %5; soru sorulan oran %30,0 < %35 (sağlandı); süre 10,44 > 8 sn; anlamamalıda
ret 4/7 (hedef ≥ 9/10).

**Kanıt** (`docs/deneyler/taze_tur5_sonuc/`, `.gitattributes` `* -text`; kopya ile kaynak
`~/taze_testler/sonuclar/` SHA-256 aynı):

| dosya | bayt | SHA-256 |
|---|---|---|
| `taze_tur5_olcum_deneme3.md` (rapor) | 8713 | e0bd48c698679f27b8651a211f96002a1c5f22ceb3e9a2c0bfdada5a898c670e |
| `taze_tur5_cevaplar_deneme3.jsonl` (ham cevaplar, 120 satır = 60 komut × 2 satır) | 250453 | a0637ebe730ad239b3348711fd5eb7b3000a61fdc2a30d4544b8a0dc5278e715 |
| `taze_tur5_olcum_deneme1.md` | 167 | 5134c2543441f9a8706b90ec65a77b02a47c7cce8cf4a1727e6fcb69e27aeaee |
| `taze_tur5_olcum_deneme2.md` | 322 | 80828302c1e2a35508461d44a87c2083b9c27e1fd6c49cd910d8c8e188dc6c62 |
| `taze_tur5_denemeler.jsonl` (deneme defteri) | 2269 | a3e8938465391bd12994e5949de940c0121c14ac7a1d4c7e2ee1692e1706bde9 |

Ham cevaplar dosyası kopyalanırken açılmadı; bu bölümdeki sayılar yalnız özet rapordan alındı.

**Sonradan eklenen: bileşen ablasyonu (2026-12-14; ölçümden sonra kayıttan hesaplandı, ön kayıtta yoktu).** K
satırının kayıtlı aday cevaplarından, yeni model çalıştırılmadan, `eval/ablasyon.py` ile aynı kombinasyon ve
puanlamayla (`docs/deneyler/taze_tur5_sonuc/ablasyon_taze5.py` → `ablasyon_taze5.md`). Tam sistem ölçümdeki 42/53'ü
verdi; kayıttaki planlar ile ham cevaptan yeniden kurulum her satırda aynı. En fazla 2 soruyla doğru: yalnız kural
28/53, yalnız L250 34/53, yalnız Y 38/53, kural + L250 + Y (T'siz) 40/53, L250 + Y 42/53, tam sistem 42/53. Bu kümede
T'li tam sistem T'siz L250 + Y'nin önünde değil; 53 komutta 1–2 komutluk farklar gürültü içinde. Posterdeki ablasyon
grafiği önceki ölçümün (taze_tur4, 89 komut) sayılarıyla kalır. Bu hesap için ham cevaplar dosyası betikle okundu;
biçimi anlamak için ilk 3 kayıt (aday planları) bir kez ekrana yazdırıldı. Ölçüm bittikten sonra olduğu için
sonuca etkisi yok.

## Model ve adaptör dosyalarının SHA256 kaydı (kayıt tarihi: 2026-12-17)

Ürünün kullandığı dosyalar, `~/yerel_modeller` altında (git'te değil). Özetler 2026-12-17'de hesaplandı; tarihler
dosyaların değiştirilme tarihidir.

| dosya | boyut (bayt) | değiştirilme tarihi | sha256 |
|---|---|---|---|
| `gguf/gemma-4-E4B-it-Q4_K_M.gguf` (temel model, T) | 4977171584 | 2026-12-07 14:04 | `85a896a047553e842f25297ee5b031d64ff30147d9c4af17b1e4b394cd1fab87` |
| `egitim/tam/adaptor_500_en_iyi.gguf` (L250) | 139562112 | 2026-12-10 00:59 | `941ed9eb0d5ef541bbdbf06cd20eea4a9f323703a5ada5b7e5880ac509ab3057` |
| `egitim/tam/adaptor_Y_son.gguf` (Y) | 139562112 | 2026-12-11 09:53 | `2082ec05c17b902c295c2c8519c59bb72796a36b9b454552f22b3b876c0d20f3` |
| `llama.cpp/llama-server.exe` (build 13043) | 10240 | 2026-12-07 07:21 | `af418a9d7aa3330cd7d1e7736a3b529cc981297db3f240d9f772dd2b305d6908` |
| `llama.cpp/` klasörü, 56 dosya (`sha256sum *` çıktısının sha256'sı) | — | — | `030dfb4006d242e1dc1e297050ab585ac04e63224c9a0fddec96eabf903c1451` |

- Temel model: sha256 yukarıdaki kayıtla aynı (`85a896a0…`, "Yerel dil modeli").
- L250: sha256 2026-12-11 kaydıyla aynı (`941ed9eb…`, "Yeniden eğitim deneyi: sonuç"); taze_tur4'ten önceki bir kayıtla doğrudan eşleşir.
- Y: daha önce yazılmış bir sha256 kaydı yok. Değiştirilme tarihi (2026-12-11 09:53) taze_tur4'ten (2026-12-11 19:14)
  ve taze_tur5'ten (2026-12-14) önce: iki ölçümde de aynı dosyanın kullanıldığına **dolaylı kanıttır**, kesin kanıt değildir.
- `llama-server.exe` ince bir başlatıcıdır; asıl kod klasördeki DLL'lerdedir (klasör özeti bu yüzden ayrıca yazıldı).
  Bu derleme CUDA'lıdır (NVIDIA ekran kartı gerekir).

## Ana sonuç ve son sistem (kullanıcı kararı 2026-12-17)

İlk dondurulmuş sistem (dondurma-3) görülmemiş tablolarda %77,5 aldı ve ablasyon bu ölçümde yapıldı. Ardından sütun
türü bulma, saat gruplaması gibi iyileştirmeler eklendi; uygulamanın kullandığı son sistem (dondurma-5c) başka
görülmemiş tablolarda %79,2 aldı.

- **Ana sonuç ve ablasyon:** taze_tur4, 69/89 (%77,5; GA %67,8–85,0), `dondurma-3` = ce9dc38.
- **Son sistem:** taze_tur5, 42/53 (%79,2; GA %66,5–88,0), `dondurma-5c` = df37baf.
- İki ölçüm farklı sistemlerle yapıldığı için **birleştirilmez** (aşağıdaki farklar). Ablasyon dondurma-5c'de yeniden
  çalıştırılmaz: taze_tur4 komutları artık görülmüş sayılır.
- Davranış referansı artık **dondurma-5c**. 2026-12-17 itibarıyla dondurma-5c'den sonra nlu/, data/, resources/, viz/,
  app/ ve ui/ altında commit yok.
- Ana katkı cümlesi (README.md ve posterle aynı): "Türkçe komutu, iki yerel LoRA modelinin ve kuralların plan parçaları
  üzerinde oylanmasıyla denetlenebilir bir analiz planına çeviren ve anlaşmazlık olan parçayı kullanıcıya soran sistem
  (P5)." Hâl eki kuralları ana katkı değil, kural adayının parçasıdır (ROADMAP.md, "Katkılar").

### dondurma-3 ile dondurma-5c arasındaki karar mantığı farkları

`git diff dondurma-3 dondurma-5c -- app ui nlu data viz resources`: 33 dosya, +5294 / −20 satır. Karar mantığını
değiştirenler:

- **Sütun rolleri (dondurma-4):** `nlu/roles.py`, `resources/sutun_rolleri.json`; son kural seti (sayı, saat, süre, ad
  kelime listeleri).
- **Saat gruplaması:** `nlu/planner.py`; tarih sütununda saat bilgisi yoksa "saatlere göre" günün saati sütununa göre
  gruplanır.
- **Anlam eşiği:** `nlu/column_matcher.py`; benzerlik eşiği modelden okunur (Bilge 0,75). Ana sistem K'de anlam modeli
  yok, bu yüzden etkisi olmamalı.
- **Bağlam taşması (dondurma-5b):** `nlu/yerel_model.py`; istem bağlamı aşarsa o aday "cevap veremedi" sayılır (önce
  "sunucu kapalı" sayılıyordu).
- **Oran hesabı:** `data/executor.py`; payda 0 olunca uyarı.
- **Dosya okuma ve profil:** `data/loader.py`, `data/profiler.py`; değerlerden sütun türü (birimli sayılar, binlik
  ayırıcı, yer tutucular).
- **Seçim kodu:** `nlu/secim.py` (yeni); taze_tur4'te P5 ölçüm kodundaydı, şimdi ürünün giriş noktası (eşdeğerlik
  116/116).
- **Bilge:** `nlu/bilge_*.py` (4 yeni dosya); ürüne girmez, yalnız taze_tur5 K+Bilge satırı için.

Yalnız arayüzü etkileyenler: `app/streamlit_app.py`, `ui/*`, `viz/charts.py`, `viz/gorunum.py`. Model dosyaları:
yukarıdaki SHA256 kaydı.

### Sonuç kontrolünün etkisi (sonradan hesaplandı, 2026-12-17; ön kayıtta yoktu)

Soru: referans tablosunda yalnız Y'nin uyarısız yanlışı 31, ablasyonda 26; fark nereden geliyor? taze_tur4 kaydından
(`~/taze_testler/sonuclar/taze_tur4_cevaplar.jsonl`), dondurma-3 çalışma ağacında (`tva_olcum`, ce9dc38; sistem dosyası
farkı yok, aday uyumsuzluğu 0, tam P5 69/89), model çalıştırılmadan, `eval/ablasyon.py` ile aynı kombinasyonlarda
`kontrollu(..., sonuc=False)` ile yeniden hesaplandı. Betik proje dışında kaldı; yalnız toplu sayılar yazıldı.
taze_tur5 dosyaları açılmadı.

| kombinasyon | ≤2 soruyla doğru (açık = kapalı) | uyarısız yanlış, kontrol kapalı | uyarısız yanlış, kontrol açık |
|---|---|---|---|
| yalnız kural | 19/89 | 56 | 55 |
| yalnız L250 | 46/89 | 46 | 41 |
| yalnız Y | 59/89 | 31 | 26 |
| L250 + Y | 65/89 | 6 | 6 |
| kural + L250 + Y (T'siz) | 64/89 | 13 | 13 |
| tam P5 | 69/89 | 9 | 8 |

- 31 ile 26 arasındaki farkın tamamı sonuç kontrolünden gelir (referans satırı uyarıya bakmaz, ablasyon bakar).
- Sonuç kontrolü doğruluğu değiştirmez; doğru cevaba gereksiz uyarı her satırda 0. Tam sistemde yalnız 1 yanlışı
  uyarıya çevirir. Küçük bir doğrulama sonucudur, ana sonuç değildir. 26 → 8 inişi oylamadan gelir (L250 + Y: 6).
