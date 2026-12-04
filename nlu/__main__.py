"""Komut satırı arayüzü: görselleştirme olmadan dönüşümü test etmek için.

Kullanım:
    python -m nlu <veri.csv|xlsx> "<Türkçe komut>"
    python -m nlu <veri.csv|xlsx>            # etkileşimli mod
"""
from __future__ import annotations

import argparse
import sys

from data.loader import VeriOkumaHatasi, yukle
from nlu.planner import Ayarlar, planla


def _isle(komut: str, df, ayarlar: Ayarlar) -> None:
    try:
        sonuc = planla(komut, df, ayarlar)
    except NotImplementedError as e:
        print(f"[henüz hazır değil] {e}")
        return
    for ad, deger in sonuc.adimlar.items():
        print(f"[{ad}] {deger}")
    print("[Plan]", sonuc.plan.to_json(indent=2))
    # Faz 1e sonrası: açıklama + executor sonucu + seçilen grafik türü


def main(argv: list[str] | None = None) -> int:
    # Windows konsolunda Türkçe karakterlerin bozulmaması için
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8")

    p =argparse.ArgumentParser(prog="python -m nlu", description="Türkçe komut -> analiz planı")
    p.add_argument("veri", help="CSV veya XLSX dosyası")
    p.add_argument("komut", nargs="?", help="Türkçe komut (verilmezse etkileşimli mod)")
    p.add_argument("--no-normalize", action="store_true")
    p.add_argument("--no-roles", action="store_true")
    p.add_argument("--no-validator", action="store_true")
    a = p.parse_args(argv)

    ayarlar = Ayarlar(not a.no_normalize, not a.no_roles, not a.no_validator)
    try:
        yuklenen = yukle(a.veri)
    except VeriOkumaHatasi as e:
        print(f"Veri yüklenemedi: {e}", file=sys.stderr)
        return 1
    df = yuklenen.df
    bilgi = [f"{len(df)} satır, {len(df.columns)} sütun"]
    if yuklenen.kodlama:
        bilgi.append(f"kodlama={yuklenen.kodlama}, ayraç={yuklenen.ayrac!r}, ondalık={yuklenen.ondalik!r}")
    if yuklenen.sayfa:
        bilgi.append(f"sayfa={yuklenen.sayfa}")
    print("[Veri]", " · ".join(bilgi))
    print("[Sütunlar]", ", ".join(df.columns))
    for u in yuklenen.uyarilar:
        print("[Uyarı]", u)

    if a.komut:
        _isle(a.komut, df, ayarlar)
        return 0
    print("Komut girin (çıkmak için boş satır):")
    while komut := input("> ").strip():
        _isle(komut, df, ayarlar)
    return 0


if __name__ == "__main__":
    sys.exit(main())
