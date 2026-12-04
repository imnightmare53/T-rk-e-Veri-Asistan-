# Etiketli komut kümesi

Her satır bir JSON nesnesi (JSONL):

| Alan | Açıklama |
|---|---|
| `veri` | `eval/datasets/` altındaki dosya adı |
| `komut` | Türkçe komut, kullanıcının yazacağı gibi |
| `beklenen_plan` | `nlu/schema.py` biçiminde beklenen plan; belirtilmeyen alanlar varsayılandır |
| `belirsiz` | Birden fazla makul yorum varsa `true` (ayrı alt küme olarak raporlanır) |

## Etiketleme kuralları

**İlişki komutları (`islem: "iliski"`, `grafik: "dagilim"`):**
- "A ile B arasındaki ilişki" → `olcu2` = A (X ekseni), `olcu` = B (Y ekseni)
- "B'yi A'ya göre çiz" → "göre" alan sütun X eksenidir: `olcu2` = A, `olcu` = B

Hedef: ≥ 8 veri kümesi, ≥ 400 komut. Test veri kümeleri eğitimde kullanılmaz.
