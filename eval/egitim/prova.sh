#!/bin/bash
# Canlı prova (eval/egitim/canli_prova.py): sunucuyu dondurulacak ayarla açar, provayı çalıştırır, sunucuyu kapatır.
# Sunucu komutu nlu/model_sunucu.py'den gelir (bayrakların tek kaynağı; 2026-12-11 provasındaki komutla birebir aynı,
# tests/test_model_sunucu.py). 4 slot (llama-server varsayılanı), istem önbelleği istek gövdesinde kapalı.
# Kullanıcının kendi terminalinde çalıştırılır (Claude Code arka planında bellek darlığıyla durabiliyor):
#     bash eval/egitim/prova.sh
PROJE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EGT="C:/Users/Tunahan/yerel_modeller/egitim"
R="C:/Users/Tunahan/taze_testler/sonuclar"
ILERLEME="$R/2026-12-11_prova_ilerleme.txt"
cd "$PROJE" || exit 1
source eval/egitim/sunucu.sh

if ! sunucu_ac "$EGT/tam/sunucu_prova.out"; then
  echo "sunucu açılmadı" > "$ILERLEME"
  exit 1
fi

echo "prova başladı $(date +%H:%M); ilerleme: $ILERLEME"
.venv/Scripts/python.exe -m eval.egitim.canli_prova --cikti "$R/2026-12-11_prova.md" \
  --kayit "$R/2026-12-11_prova_cevaplar.jsonl" 2> "$ILERLEME"
kod=$?
echo "çıkış $kod" >> "$ILERLEME"
echo "prova bitti $(date +%H:%M), çıkış $kod; rapor: $R/2026-12-11_prova.md"
exit $kod
