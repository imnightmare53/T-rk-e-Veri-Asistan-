#!/bin/bash
# Kilitli küme ölçümü (ön kayıtlı, BİR KEZ; DONDURMA.md "Dondurma-4"): sunucuyu nlu/model_sunucu.py komutuyla açar,
# ölçümü çalıştırır, sunucuyu kapatır. Kullanıcının kendi terminalinde çalıştırılır:
#     bash eval/egitim/kilitli_olcum.sh --bugun 2026-12-11            # ilk çalıştırma (tarih ön kayıtta)
#     bash eval/egitim/kilitli_olcum.sh --bugun 2026-12-11 --devam    # yarıda kaldıysa: kayıttaki cevaplarla sürer
# Önce: ~/taze_testler/kilitli/kilitli_beklenen.jsonl yazılmış ve kilitlenmiş olmalı
#     (python -m eval.dondurma_dogrula --kilitli-ekle; SHA256 ve komut sayısı DONDURMA.md'ye).
# Çıktılar proje dışında: ~/taze_testler/sonuclar/kilitli_{olcum.md,cevaplar.jsonl,ilerleme.txt}
PROJE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EGT="C:/Users/Tunahan/yerel_modeller/egitim"
R="C:/Users/Tunahan/taze_testler/sonuclar"
ILERLEME="$R/kilitli_ilerleme.txt"
cd "$PROJE" || exit 1
source eval/egitim/sunucu.sh

if ! sunucu_ac "$EGT/tam/sunucu_kilitli.out"; then
  echo "sunucu açılmadı" >> "$ILERLEME"
  exit 1
fi

echo "ölçüm başladı $(date +%H:%M) $*; ilerleme: $ILERLEME"
echo "--- $(date '+%Y-%m-%d %H:%M') başlangıç $*" >> "$ILERLEME"
.venv/Scripts/python.exe -m eval.egitim.kilitli_olcum "$@" 2>> "$ILERLEME"
kod=$?
echo "çıkış $kod" >> "$ILERLEME"
case $kod in
  0) echo "ölçüm bitti $(date +%H:%M); rapor: $R/kilitli_olcum.md" ;;
  3) echo "ölçüm yarıda kaldı (sunucu). Sürdürmek için aynı komuta --devam ekleyin." ;;
  *) echo "ölçüm başlamadı ya da durdu (çıkış $kod); ayrıntı: $ILERLEME" ;;
esac
exit $kod
