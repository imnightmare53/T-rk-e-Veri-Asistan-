#!/bin/bash
# taze_tur4 ölçümü (ön kayıtlı, BİR KEZ; DONDURMA.md): sunucuyu nlu/model_sunucu.py komutuyla açar, ölçümü
# çalıştırır, sunucuyu kapatır. Kullanıcının kendi terminalinde çalıştırılır:
#     bash eval/egitim/taze4_olcum.sh            # ilk çalıştırma
#     bash eval/egitim/taze4_olcum.sh --devam    # yarıda kaldıysa: kayıttaki cevaplarla sürer
# Çıktılar proje dışında: ~/taze_testler/sonuclar/taze_tur4_{olcum.md,cevaplar.jsonl,ilerleme.txt}
PROJE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EGT="C:/Users/Tunahan/yerel_modeller/egitim"
R="C:/Users/Tunahan/taze_testler/sonuclar"
ILERLEME="$R/taze_tur4_ilerleme.txt"
cd "$PROJE" || exit 1
source eval/egitim/sunucu.sh

if ! sunucu_ac "$EGT/tam/sunucu_taze4.out"; then
  echo "sunucu açılmadı" >> "$ILERLEME"
  exit 1
fi

echo "ölçüm başladı $(date +%H:%M) $*; ilerleme: $ILERLEME"
echo "--- $(date '+%Y-%m-%d %H:%M') başlangıç $*" >> "$ILERLEME"
.venv/Scripts/python.exe -m eval.egitim.taze4_olcum "$@" 2>> "$ILERLEME"
kod=$?
echo "çıkış $kod" >> "$ILERLEME"
case $kod in
  0) echo "ölçüm bitti $(date +%H:%M); rapor: $R/taze_tur4_olcum.md" ;;
  3) echo "ölçüm yarıda kaldı (sunucu). Sürdürmek için: bash eval/egitim/taze4_olcum.sh --devam" ;;
  *) echo "ölçüm başlamadı ya da durdu (çıkış $kod); ayrıntı: $ILERLEME" ;;
esac
exit $kod
