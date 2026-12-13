"""Ölçüm ortamı: kapatılması gereken uygulamalardan açık olanlar (DONDURMA.md, ölçüm günü prosedürü, adım 2).

Yalnız standart kütüphane: proje ortamı (eval/bilge_gidis_donus.py) ve eğitim ortamı (eval/bilge_bellek_olcum.py,
dosya yolundan yüklenir) ikisi de kullanır. Yalnız uyarır; kapatmaz.
"""
from __future__ import annotations

import csv
import io
import os
import subprocess
from collections import Counter

# uygulama -> süreç görüntü adları (küçük harf). Sonu "*" olan ad önektir. 2026-12-13'te bu makinede görülen adlar.
KAPATILACAKLAR: dict[str, tuple[str, ...]] = {
    "Steam": ("steam.exe", "steamwebhelper.exe", "steamservice.exe"),
    "Epic Games": ("epicgameslauncher.exe", "epicwebhelper.exe", "epiconlineservicesuserhelper.exe"),
    "Riot Client": ("riotclient*",),
    "Teams": ("ms-teams.exe", "msteams.exe", "teams.exe"),
    "OneDrive": ("onedrive.exe", "onedrive.sync.service.exe"),
    "Ollama": ("ollama.exe", "ollama app.exe"),
    "Edge": ("msedge.exe",),
    "Edge WebView": ("msedgewebview2.exe",),
    "Copilot": ("copilot*",),
    "Chrome": ("chrome.exe",),
    "MySQL (mysqld)": ("mysqld.exe",),
    "DCv2 (MSI Center)": ("dcv2.exe",),
}


def _eslesir(ad: str, kalip: str) -> bool:
    return ad.startswith(kalip[:-1]) if kalip.endswith("*") else ad == kalip


def eslestir(goruntu_adlari: list[str]) -> dict[str, dict[str, int]]:
    """Süreç görüntü adlarından açık olan uygulamalar: uygulama -> {görüntü adı: süreç sayısı}."""
    sayim = Counter(a.lower() for a in goruntu_adlari)
    acik: dict[str, dict[str, int]] = {}
    for uygulama, kaliplar in KAPATILACAKLAR.items():
        bulunan = {ad: n for ad, n in sorted(sayim.items()) if any(_eslesir(ad, k) for k in kaliplar)}
        if bulunan:
            acik[uygulama] = bulunan
    return acik


def surec_adlari() -> list[str] | None:
    """Çalışan süreçlerin görüntü adları (Windows: tasklist); başka sistemde ya da hata olursa None."""
    if os.name != "nt":
        return None
    try:
        cikti = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=30,
                               errors="replace").stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return [r[0] for r in csv.reader(io.StringIO(cikti)) if r]


def acik_uygulamalar() -> dict[str, dict[str, int]] | None:
    adlar = surec_adlari()
    return None if adlar is None else eslestir(adlar)


def uyari_satirlari(acik: dict[str, dict[str, int]] | None) -> list[str]:
    """Rapora ve ekrana yazılacak satırlar."""
    if acik is None:
        return ["Süreç listesi okunamadı: temiz ortam denetlenmedi."]
    if not acik:
        return ["Kapatılması gereken uygulamalardan açık olan yok."]
    satirlar = ["UYARI: kapatılması gereken uygulamalar açık (DONDURMA.md, ölçüm günü prosedürü, adım 2):"]
    for uygulama, bulunan in acik.items():
        satirlar.append(f"- {uygulama}: " + ", ".join(f"{ad} ×{n}" for ad, n in bulunan.items()))
    if "Edge WebView" in acik:
        satirlar.append("  (Edge WebView'u başka uygulamalar açar: Teams, Copilot, MSI Center, Widgets; onlar kapanınca "
                        "çoğu kapanır.)")
    return satirlar
