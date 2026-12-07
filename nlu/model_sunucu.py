"""Yerel model sunucusunu doğru ayarlarla başlatır (karar 2026-12-07).

    python -m nlu.model_sunucu              # Gemma-4-E4B (seçilen model)
    python -m nlu.model_sunucu --qwen       # yedek: Qwen3.5-4B (daha küçük, ekran kartı zayıfsa)
    python -m nlu.model_sunucu --yazdir     # komutu yalnız yazdır

Ayarlar ve nedenleri:
    --reasoning off --reasoning-budget 0   Gemma enable_thinking=false'a uymuyor; düşünce şema dilbilgisine
                                           tabi değil ve cevap jetonlarını bitirip boş plan bırakıyordu.
    -c 4096                                istem ~2500 jeton (9 örnek + şema özeti); 16 GB bellekte 8192 ile
                                           arka plan işleri bellek yetersizliğinden kapatıldı. Sütun sayısı
                                           artınca istem büyür: YerelModel her istekte istem uzunluğunu
                                           kaydeder ve bağlamın %85'ini geçince uyarır (TVA_MODEL_BAGLAM ile
                                           büyütün).
    -ngl 99                                tüm katmanlar ekran kartında (6 GB VRAM yetiyor).

Dizinler: TVA_LLAMA_DIZIN (llama-server), TVA_MODEL_DIZIN (gguf). Varsayılan ~/yerel_modeller (OneDrive dışı).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

from nlu.yerel_model import SUNUCU

KOK = Path(os.environ.get("TVA_YEREL_MODELLER", Path.home() / "yerel_modeller"))
LLAMA = Path(os.environ.get("TVA_LLAMA_DIZIN", KOK / "llama.cpp"))
GGUF = Path(os.environ.get("TVA_MODEL_DIZIN", KOK / "gguf"))
MODELLER = {"gemma": "gemma-4-E4B-it-Q4_K_M.gguf", "qwen": "Qwen3.5-4B-Q4_K_M.gguf"}
BAGLAM = int(os.environ.get("TVA_MODEL_BAGLAM", "4096"))


def komut(model: str = "gemma", baglam: int = BAGLAM) -> list[str]:
    adres = urlparse(SUNUCU)
    exe = LLAMA / ("llama-server.exe" if os.name == "nt" else "llama-server")
    return [str(exe), "-m", str(GGUF / MODELLER[model]), "-ngl", "99", "-c", str(baglam),
            "--host", adres.hostname or "127.0.0.1", "--port", str(adres.port or 8080),
            "--jinja", "--reasoning", "off", "--reasoning-budget", "0"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--qwen", action="store_true", help="yedek model")
    ap.add_argument("--baglam", type=int, default=BAGLAM)
    ap.add_argument("--yazdir", action="store_true", help="başlatma, komutu yazdır")
    a = ap.parse_args(argv)
    k = komut("qwen" if a.qwen else "gemma", a.baglam)
    if a.yazdir:
        print(" ".join(k))
        return 0
    for yol in (Path(k[0]), Path(k[2])):
        if not yol.exists():
            print(f"Bulunamadı: {yol}", file=sys.stderr)
            return 1
    return subprocess.call(k)


if __name__ == "__main__":
    sys.exit(main())
