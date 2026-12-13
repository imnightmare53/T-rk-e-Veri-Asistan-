@echo off
rem Bilge vektor sunucusu (nlu\bilge_sunucu.py): egitim ortami, yalniz 127.0.0.1:8081. Paket kurmaz.
rem Olcum gunu proseduru: DONDURMA.md, "Dondurma-5: olcum gunu proseduru".
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
set OMP_NUM_THREADS=
set MKL_NUM_THREADS=
"%USERPROFILE%\yerel_modeller\egitim\venv\Scripts\python.exe" -X utf8 "%~dp0..\..\nlu\bilge_sunucu.py" --port 8081 %*
