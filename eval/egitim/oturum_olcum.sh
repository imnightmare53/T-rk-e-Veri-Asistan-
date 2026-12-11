#!/bin/bash
# T, L250, Y aynı oturumda yeniden ölçüm (DONDURMA.md, 2026-12-11 "Ayar aynılığı kontrolü ve yeniden çalıştırma").
# Aynı sunucu ayarları, modeller ardışık; yalnız adaptör değişir. Sunucu: 4 slot, 4096 bağlam/slot, 8 iş parçacığı
# (llama-server varsayılanları; günlükte doğrulanır). Cevaplar model_kaydi.jsonl'e anında yazılır; aynı klasörle
# yeniden çalıştırılınca kaldığı yerden sürer (taze_tur --calistir). Hata çıktısı eklenerek yazılır (2>>).
# Kullanım: bash eval/egitim/oturum_olcum.sh [T] [L250] [Y]     (argümansız: T L250 Y)
# 2026-12-11: bellek darlığında Claude Code arka plan işini iki kez durdurdu; T ve L250 tamamlandı,
# Y'nin kalanı (106/430 kayıtlıydı) kullanıcının kendi terminalinde "bash eval/egitim/oturum_olcum.sh Y" ile, aynı ayarlarla.
set -u
PROJE="C:/Users/Tunahan/OneDrive/Masaüstü/TürkçeVeriAsistanı"
EGT="C:/Users/Tunahan/yerel_modeller/egitim"
GUN="$PROJE/eval/results/2026-12-11_oturum_gunluk.txt"
cd "$PROJE"
MODELLER=("$@"); [ ${#MODELLER[@]} -eq 0 ] && MODELLER=(T L250 Y)
for ad in "${MODELLER[@]}"; do
  case $ad in
    T) LORA=() ;;
    L250) LORA=(--lora "$EGT/tam/adaptor_500_en_iyi.gguf") ;;
    Y) LORA=(--lora "$EGT/tam/adaptor_Y_son.gguf") ;;
  esac
  "$EGT/../llama.cpp/llama-server.exe" -m "$EGT/../gguf/gemma-4-E4B-it-Q4_K_M.gguf" "${LORA[@]}" -ngl 99 -c 4096 \
    --host 127.0.0.1 --port 8080 --jinja --reasoning off --reasoning-budget 0 > "$EGT/tam/sunucu_oturum_$ad.out" 2>&1 &
  PID=$!
  for i in $(seq 1 60); do curl -s -m 2 localhost:8080/health | grep -q ok && break; sleep 3; done
  echo "$(date +%H:%M) $ad sunucu hazır, adaptörler: $(curl -s localhost:8080/lora-adapters)" >> "$GUN"
  .venv/Scripts/python.exe -m eval.taze_tur eval/commands/gelistirme_sablon.jsonl eval/commands/gelistirme_elle.jsonl \
    eval/commands/gelistirme_kullanici.jsonl eval/commands/gelistirme_tur1.jsonl \
    --klasor "eval/results/2026-12-11_oturum_gel_$ad" --calistir --bugun 2026-12-06 \
    > /dev/null 2>> "eval/results/2026-12-11_oturum_gel_$ad.hata.txt"
  echo "$(date +%H:%M) $ad geliştirme bitti (çıkış $?)" >> "$GUN"
  .venv/Scripts/python.exe -m eval.taze_tur taze_tur3.jsonl --taze-tur \
    --klasor "C:/Users/Tunahan/taze_testler/sonuclar/2026-12-11_oturum_taze3_$ad" --calistir --bugun 2026-12-10 \
    > /dev/null 2>> "C:/Users/Tunahan/taze_testler/sonuclar/2026-12-11_oturum_taze3_$ad.hata.txt"
  echo "$(date +%H:%M) $ad taze_tur3 bitti (çıkış $?)" >> "$GUN"
  kill $PID; sleep 5
  curl -s -m 2 localhost:8080/health > /dev/null && echo "$(date +%H:%M) UYARI: sunucu kapanmadı" >> "$GUN"
done
echo "$(date +%H:%M) hepsi bitti" >> "$GUN"
