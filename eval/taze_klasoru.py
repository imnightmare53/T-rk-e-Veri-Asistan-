"""Taze tur dosyalarının yeri (karar 2026-12-09): proje dışında, C:/Users/<kullanıcı>/taze_testler/.

Taze komut ve veri dosyaları OneDrive'daki proje klasöründe durmaz; böylece git'e, Colab paketine ya da
araçların dosya taramasına girmezler. Klasör TAZE_KLASORU ortam değişkeniyle değiştirilebilir. Klasör içindeki
düzen serbesttir (alt klasör olabilir): dosyalar adıyla bulunur, adlar tekildir.

Komut dosyalarındaki "veri" alanı eski biçimde ("taze/x.csv") kalabilir: proje içinde bulunamayan veri dosyası
bu klasörde adıyla aranır.
"""
from __future__ import annotations

import os
from pathlib import Path

TAZE_KLASORU = Path(os.environ.get("TAZE_KLASORU") or Path.home() / "taze_testler")
TAZE_ONEKI = "~/taze_testler/"                     # dondurma.json'daki kayıt adlarının öneki
VERI_UZANTILARI = (".csv", ".xlsx", ".xls")


def taze_dosyalari() -> dict[str, Path]:
    """Kayıt adı -> yol: klasördeki taze_*.jsonl komut dosyaları ve veri dosyaları."""
    if not TAZE_KLASORU.is_dir():
        return {}
    sonuc = {}
    for p in sorted(TAZE_KLASORU.rglob("*")):
        if p.is_file() and (p.suffix.lower() in VERI_UZANTILARI
                            or (p.name.startswith("taze_") and p.suffix == ".jsonl")):
            sonuc[TAZE_ONEKI + p.name] = p
    return sonuc


def taze_yolu(ad: str) -> Path | None:
    """Dosya adına (ya da "taze/x.csv" gibi göreli ada) göre klasördeki dosya; yoksa None."""
    ad = Path(ad).name
    for kayit, yol in taze_dosyalari().items():
        if kayit == TAZE_ONEKI + ad:
            return yol
    return None


def veri_yolu(veri_klasoru: Path, veri: str) -> Path:
    """Komuttaki "veri" alanı -> dosya yolu: önce proje (eval/datasets), yoksa taze klasörü."""
    yol = veri_klasoru / veri
    if yol.exists():
        return yol
    return taze_yolu(veri) or yol
