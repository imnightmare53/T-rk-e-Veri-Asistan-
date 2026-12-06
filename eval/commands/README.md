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

Hedef: ≥ 8 veri kümesi, ≥ 400 komut. Test veri kümeleri eğitimde kullanılmaz.
