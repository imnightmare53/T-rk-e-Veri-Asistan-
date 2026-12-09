"""Donan sürümün parçalarını doğrular (DONDURMA.md, eval/dondurma.json): taze turdan önce çalıştırılır.

    python -m eval.dondurma_dogrula              # sözlükler, eğitim dosyası, veri, model dosyaları
    python -m eval.dondurma_dogrula --yaz        # özetleri yeniden yazar (YALNIZ dondururken)

git dışındaki dosyalar (Gemma/Qwen gguf, models/*.npz) için ad ve sha256 özeti; git içindekiler için de özet
(çalışma kopyasında değişmiş olmasınlar). Kod donan etiketle (git tag) kaydedilir. Eksik ya da farklı dosya varsa
çıkış kodu 1.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
KAYIT = KOK / "eval" / "dondurma.json"
YEREL = Path(os.environ.get("TVA_YEREL_MODELLER", Path.home() / "yerel_modeller"))


def ozet(yol: Path) -> str:
    h = hashlib.sha256()
    with yol.open("rb") as f:
        for parca in iter(lambda: f.read(1 << 20), b""):
            h.update(parca)
    return h.hexdigest()


def dosyalar() -> dict[str, Path]:
    """Donan sürümün dosyaları: anahtar = kayıttaki ad."""
    sonuc = {f"resources/{p.name}": p for p in sorted((KOK / "resources").iterdir()) if p.is_file()}
    sonuc["eval/egitim/islem_egitim.jsonl"] = KOK / "eval" / "egitim" / "islem_egitim.jsonl"
    veri = subprocess.run(["git", "ls-files", "eval/datasets"], cwd=KOK, capture_output=True, text=True).stdout
    for ad in veri.split():
        if ad.endswith((".csv", ".xlsx")):
            sonuc[ad] = KOK / ad
    # Taze tur dosyaları (karar 2026-12-09): içeriklerine bakılmadan özetlenir; eğitim öncesi ve sonrası
    # ölçümün aynı dosyayla yapıldığının kanıtı. Kayıttakiler bu ad listesinden bağımsız kalır.
    for p in sorted((KOK / "eval" / "commands").glob("taze_*.jsonl")):
        sonuc[f"eval/commands/{p.name}"] = p
    for p in sorted((KOK / "eval" / "datasets" / "taze").glob("*")):
        if p.is_file():
            sonuc[f"eval/datasets/taze/{p.name}"] = p
    for p in sorted((KOK / "models").glob("*.npz")):
        sonuc[f"models/{p.name}"] = p
    for p in sorted((YEREL / "gguf").glob("*.gguf")):
        sonuc[f"~/yerel_modeller/gguf/{p.name}"] = p
    return sonuc


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--yaz", action="store_true", help="özetleri yeniden yaz (yalnız dondururken)")
    a = p.parse_args(argv)
    simdi = {ad: ozet(yol) for ad, yol in dosyalar().items()}
    if a.yaz:
        KAYIT.write_text(json.dumps(simdi, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{len(simdi)} dosya yazıldı: {KAYIT.relative_to(KOK)}")
        return 0
    kayit = json.loads(KAYIT.read_text(encoding="utf-8"))
    hata = 0
    for ad, beklenen in kayit.items():
        if ad not in simdi:
            print(f"EKSİK    {ad}")
            hata += 1
        elif simdi[ad] != beklenen:
            print(f"FARKLI   {ad}")
            hata += 1
    for ad in sorted(set(simdi) - set(kayit)):
        print(f"KAYITSIZ {ad} (donan sürümde yoktu)")
    print("tamam: donan sürümle aynı" if not hata else f"{hata} dosya donan sürümden farklı")
    return 1 if hata else 0


if __name__ == "__main__":
    sys.exit(main())
