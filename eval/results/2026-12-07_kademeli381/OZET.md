# Kademeli sistemin tamamı, 381 geliştirme komutu (2026-12-07)

Gemma-4-E4B (`python -m nlu.model_sunucu`), bütün denetimler açık, `Ayarlar(anlam=False)`.

| Dosya | İçerik |
|---|---|
| `kademeli381.jsonl`, `ozet_a.txt` | İlk ölçüm (commit 4aa16ff): kural planı yoksa da modele gidiliyordu |
| `kademeli381b.jsonl`, `ozet_b.txt` | İkinci ölçüm: kural planı yoksa model çağrılmaz (karar 2026-12-07) |
| `kademeli381b.py`, `kademeli_ozet.py` | Ölçüm ve özet betikleri (proje kökünden `PYTHONPATH=.` ile) |
| `o2_sonra.json` | Yalnız kurallar, aynı kod (karşılaştırma için) |
| `esik.py`, `esik.txt` | Reddetme eşiği, maliyet ölçütü (eşiksiz kayıttan benzetim; ≤2 ve ≤3 gerçek çalıştırmayla doğrulandı) |
| `bellek.csv`, `bellek2.csv` | Sunum senaryosu bellek örnekleri (Gemma + Streamlit + tarayıcı, ölçüm sürerken) |

| | Yalnız kurallar | Kademeli (a) | Kademeli (b) |
|---|---|---|---|
| Cevaplanmalı 364: ilk 2'de doğru | 350 | 356 | 356 |
| Anlamamalı 17: doğru reddedildi (kısmi teklif = red) | 15 | 8 | 15 |
| Soru / model seçeneği | 13 / 0 | 30 / 19 | 23 / 12 |

Geliştirme kümesi: kurallar, istem ve yönlendirme kuralı bu komutlara bakılarak yazıldı; Katkı 1'e kanıt değildir.
