# Ölçüm betiklerinin ortak parçası (source edilir): sunucuyu nlu/model_sunucu.py'nin komutuyla açar.
# Bayrakların tek kaynağı nlu/model_sunucu.komut() (dondurma-3); betikler bayrak yazmaz.
#     sunucu_ac <günlük dosyası>   -> SUNUCU_PID; sunucu hazır değilse 1 döner
# Çağıran betik proje kökünde olmalı ve .venv kurulu olmalı.

sunucu_ac() {
  local gunluk="$1" arg
  local -a ARGS=()
  while IFS= read -r arg; do
    ARGS+=("$arg")
  done < <(.venv/Scripts/python.exe -m nlu.model_sunucu --argumanlar | tr -d '\r')
  if [ "${#ARGS[@]}" -lt 3 ]; then
    echo "sunucu komutu alınamadı (python -m nlu.model_sunucu --argumanlar)" >&2
    return 1
  fi
  "${ARGS[@]}" > "$gunluk" 2>&1 &
  SUNUCU_PID=$!
  trap 'kill $SUNUCU_PID 2>/dev/null' EXIT
  local i
  for i in $(seq 1 60); do
    if curl -s -m 2 localhost:8080/health | grep -q ok; then return 0; fi
    if ! kill -0 "$SUNUCU_PID" 2>/dev/null; then break; fi
    sleep 3
  done
  echo "sunucu açılmadı; günlük: $gunluk" >&2
  return 1
}
