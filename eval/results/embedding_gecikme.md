# Embedding deneyi: gecikme (2026-12-13 17:04)
Kod: commit `d3c2469e9491`

## Gecikme (ayar kümesinin ifadeleri; ilk 5 ısınma)

| Model | Aygıt | dtype | Gemma | Yükleme (sn) | Tek ifade ortanca (ms) | p90 (ms) | Bir tablonun sütunları, ortanca (ms) |
|---|---|---|---|---|---|---|---|
| bge-m3 | cpu | float32 | açık | 7.6 | 61.7 | 63.9 | 106.4 |
| bge-m3 | cpu | float32 | kapalı | 7.7 | 61.1 | 63.8 | 103.3 |
| bge-m3 | cuda | float32 | kapalı | 8.9 | 13.7 | 17.5 | 22.7 |
| bilge | cpu | bfloat16 | açık | 15.0 | 994.9 | 1040.9 | 6606.5 |
| bilge | cpu | float32 | açık | 15.1 | 244.5 | 271.9 | 1429.8 |
| bilge | cpu | bfloat16 | kapalı | 15.4 | 992.8 | 1035.0 | 6813.3 |
| bilge | cpu | float32 | kapalı | 14.5 | 236.9 | 275.9 | 1378.5 |
| bilge | cuda | bfloat16 | açık | 10.2 | 17.8 | 23.0 | 27.9 |
| bilge | cuda | bfloat16 | kapalı | 12.8 | 17.9 | 23.4 | 26.6 |
| K+R küçük | cpu | float32 | kapalı | – | 0.0484 | – | – |

Ölçüm sırasında Ollama'da yüklü model yoktu (sunucu günlüğünde 10:25'ten sonra model yükleme ya da üretim isteği yok; görev listesinde model çalıştıran süreç yok). Gemma açık koşulunda sunucu boştaydı (istek gönderilmedi).