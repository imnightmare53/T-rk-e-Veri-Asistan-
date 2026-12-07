# Donan sürüm (taze turdan önce)

**Durum: TASLAK.** Etiket (`dondurma-2026-12-07`) aşağıdaki iki açık madde kapanınca konur:
1. Sanal kullanıcı akışı yazılıp geliştirme kümesinde denenmeli; o da donan sürümün parçasıdır.
2. Anlam modeli kararı (aşağıda "Yapılandırma").

Etiketten sonra `nlu/`, `data/`, `resources/`, `eval/` (ölçüm ve sanal kullanıcı kodu dahil) ve aşağıdaki dosyalar
taze tur bitene kadar değişmez. Doğrulama (taze turdan hemen önce):

    python -m eval.dondurma_dogrula        # 37 dosyanın sha256 özeti eval/dondurma.json ile aynı mı

## Kod
- git etiketi `dondurma-2026-12-07` (taban commit 6af3e58 + eşik ve bu dosya).
- Python 3.14.0; pandas 3.1.2, numpy 2.5.5, scikit-learn 1.9.1, scipy 1.18.1, openpyxl 3.1.5, requests 2.34.2,
  streamlit 1.68.0, plotly 7.2.0, joblib 1.6.0 (`.venv`).

## Yapılandırma
- `Ayarlar()` varsayılanları; **`red_esigi = 3`** (`nlu/planner.py: RED_ESIGI`). Seçim: maliyet ölçütü (yanlış
  cevap 2, cevaplanabilir komutu reddetmek 1), kademeli sistemin tamamı, elle + kullanıcı (190 komut):
  eşiksiz 34, ≤3 33. **Eşik geliştirme kümesinde neredeyse etkisizdi; seçim tek komuta dayanıyor** (raporda
  yazılır). Taze turda bütün eşiklerin eğrisi (yok, ≤0…≤5) raporlanır; ana sayı ≤3 ile verilir.
- Kademeli: `KademeliPlanlayici`, `KademeAyarlari()` varsayılanları (bütün denetimler açık); kural planı yoksa
  model çağrılmaz; kapsam reddi modele gitmez.
- **Açık karar: anlam modeli.** `Ayarlar.anlam` varsayılanı açık (`models/anlam_tr.npz`), ama eşik seçimi ve
  381 komutluk kademeli ölçüm `anlam=False` ile yapıldı (ablasyonda geliştirme kümesinde katkısı yoktu:
  %92,9 / %92,9). Taze turda hangisinin ölçüleceği etiketten önce seçilir.

## Yerel dil modeli
| | |
|---|---|
| Dosya | `~/yerel_modeller/gguf/gemma-4-E4B-it-Q4_K_M.gguf` (4 977 171 584 bayt) |
| sha256 | `85a896a047553e842f25297ee5b031d64ff30147d9c4af17b1e4b394cd1fab87` |
| Yedek (sunum, `--qwen`) | `Qwen3.5-4B-Q4_K_M.gguf`, sha256 `00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4`; taze turda ölçülmez |
| Sunucu | llama.cpp `llama-server` build 13043 (commit 6606b17dd), CUDA 12.4 |
| Başlatma | `python -m nlu.model_sunucu` → `-ngl 99 -c 4096 --jinja --reasoning off --reasoning-budget 0` |
| Düşünme | kapalı (`--reasoning off --reasoning-budget 0`; Gemma `enable_thinking=false`'a uymuyor) |
| Bağlam | 4096 jeton (en uzun istem 2709 + cevap 400) |
| İstek | `/v1/chat/completions`, `temperature: 0`, `max_tokens: 400` (`CEVAP_JETON`), `response_format: json_schema` |
| İstem | `nlu/yerel_model.py` (`SISTEM`, 9 örnek, `bicim_duzelt`); kodla birlikte etiketlenir |
| Donanım | RTX 4050 Laptop 6 GB (sürücü 610.78), 16 GB RAM |

Sıcaklık 0 olsa da tohum sabit değil ve GPU kayan nokta farkları nadiren farklı çıktı verebilir: taze turda
modelin ham çıktısı komut başına kaydedilir, sayılar o kayıttan hesaplanır (yeniden çalıştırmadan).

## Sözlükler, eğitim dosyası, veri
sha256 özetleri `eval/dondurma.json`'da: `resources/` (14 dosya: birimler.json, yon.json, yer_kurum.txt,
sozluk.json, ...), `eval/egitim/islem_egitim.jsonl` (işlem sınıflandırıcısı her açılışta bundan eğitilir,
sabit `random_state`), `eval/datasets/` (13 veri dosyası), `models/*.npz` (git dışı), iki gguf (git dışı).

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

## Sanal kullanıcı akışı
Açık (tasarım onayı bekleniyor). Yazılıp geliştirme kümesinde denendikten sonra bu dosyaya eklenir ve etiketle
birlikte donar; taze tur sonuçları görüldükten sonra değiştirilmez.
