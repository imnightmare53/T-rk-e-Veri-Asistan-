#!/bin/bash
# Canlı prova (eval/egitim/canli_prova.py): sunucuyu dondurulacak ayarla açar, provayı çalıştırır, sunucuyu kapatır.
# Sunucu bayrakları tekrar edilebilirlik ölçümündekiyle aynı (taze_testler/sonuclar/2026-12-11_tekrar.md): 4 slot
# (llama-server varsayılanı), istem önbelleği istek gövdesinde kapalı (nlu/yerel_model.plan_istek_govdesi).
# Kullanıcının kendi terminalinde çalıştırılır (Claude Code arka planında bellek darlığıyla durabiliyor):
#     bash eval/egitim/prova.sh
PROJE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EGT="C:/Users/Tunahan/yerel_modeller/egitim"
R="C:/Users/Tunahan/taze_testler/sonuclar"
ILERLEME="$R/2026-12-11_prova_ilerleme.txt"
cd "$PROJE" || exit 1

"$EGT/../llama.cpp/llama-server.exe" -m "$EGT/../gguf/gemma-4-E4B-it-Q4_K_M.gguf" \
  --lora "$EGT/tam/adaptor_500_en_iyi.gguf" --lora "$EGT/tam/adaptor_Y_son.gguf" --lora-init-without-apply \
  -ngl 99 -c 4096 --host 127.0.0.1 --port 8080 --jinja --reasoning off --reasoning-budget 0 \
  > "$EGT/tam/sunucu_prova.out" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null' EXIT

hazir=0
for i in $(seq 1 60); do
  if curl -s -m 2 localhost:8080/health | grep -q ok; then hazir=1; break; fi
  sleep 3
done
if [ "$hazir" != 1 ]; then
  echo "sunucu açılmadı; günlük: $EGT/tam/sunucu_prova.out" | tee "$ILERLEME"
  exit 1
fi

echo "prova başladı $(date +%H:%M); ilerleme: $ILERLEME"
.venv/Scripts/python.exe -m eval.egitim.canli_prova --cikti "$R/2026-12-11_prova.md" \
  --kayit "$R/2026-12-11_prova_cevaplar.jsonl" 2> "$ILERLEME"
kod=$?
echo "çıkış $kod" >> "$ILERLEME"
echo "prova bitti $(date +%H:%M), çıkış $kod; rapor: $R/2026-12-11_prova.md"
exit $kod
