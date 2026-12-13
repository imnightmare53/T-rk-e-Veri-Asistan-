"""Ölçüm ortamı: kapatılması gereken uygulamalardan açık olanlar (DONDURMA.md, ölçüm günü prosedürü, adım 2) ve
kapatılamayan sistem bileşenlerinin bellek bilgisi (Edge WebView; DONDURMA.md, "bellek kapıları yeniden tasarlandı").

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
    "Copilot": ("copilot*",),
    "Chrome": ("chrome.exe",),
    "MySQL (mysqld)": ("mysqld.exe",),
    "DCv2 (MSI Center)": ("dcv2.exe",),
}

# Kaçınılmaz sistem bileşenleri: uyarı vermez, yalnız sayısı ve bellek miktarı rapora yazılır (2026-12-13: temiz
# açılışta Teams/Copilot/MSI Center kapalıyken de Windows'un SearchHost'u Edge WebView açıyor).
BILGI: dict[str, tuple[str, ...]] = {
    "Edge WebView": ("msedgewebview2.exe",),
}


def _eslesir(ad: str, kalip: str) -> bool:
    return ad.startswith(kalip[:-1]) if kalip.endswith("*") else ad == kalip


def eslestir(goruntu_adlari: list[str], liste: dict[str, tuple[str, ...]] = KAPATILACAKLAR
             ) -> dict[str, dict[str, int]]:
    """Süreç görüntü adlarından açık olan uygulamalar: uygulama -> {görüntü adı: süreç sayısı}."""
    sayim = Counter(a.lower() for a in goruntu_adlari)
    acik: dict[str, dict[str, int]] = {}
    for uygulama, kaliplar in liste.items():
        bulunan = {ad: n for ad, n in sorted(sayim.items()) if any(_eslesir(ad, k) for k in kaliplar)}
        if bulunan:
            acik[uygulama] = bulunan
    return acik


def _kb(metin: str) -> int:
    """tasklist "Bellek Kullanımı" sütunu ("123.456 K", "123,456 K") -> KB; okunamazsa 0."""
    rakamlar = "".join(c for c in metin if c.isdigit())
    return int(rakamlar) if rakamlar else 0


def tasklist_ayristir(cikti: str) -> list[tuple[str, int]]:
    """tasklist /FO CSV /NH çıktısı -> [(görüntü adı, çalışma kümesi KB)]."""
    return [(r[0], _kb(r[4]) if len(r) > 4 else 0) for r in csv.reader(io.StringIO(cikti)) if r]


def surecler() -> list[tuple[str, int]] | None:
    """Çalışan süreçler: (görüntü adı, çalışma kümesi KB) (Windows: tasklist); başka sistemde ya da hata olursa None."""
    if os.name != "nt":
        return None
    try:
        cikti = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=30,
                               errors="replace").stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return tasklist_ayristir(cikti)


def surec_adlari() -> list[str] | None:
    """Çalışan süreçlerin görüntü adları; okunamazsa None."""
    liste = surecler()
    return None if liste is None else [ad for ad, _ in liste]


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
    return satirlar


def bilgi(liste: list[tuple[str, int]] | None) -> dict[str, dict] | None:
    """Kaçınılmaz sistem bileşenleri: uygulama -> {"surecler": {görüntü adı: sayı}, "calisma_kumesi_mb": toplam}."""
    if liste is None:
        return None
    sonuc = {}
    for uygulama, bulunan in eslestir([ad for ad, _ in liste], BILGI).items():
        kb = sum(k for ad, k in liste if ad.lower() in bulunan)
        sonuc[uygulama] = {"surecler": bulunan, "calisma_kumesi_mb": round(kb / 1024)}
    return sonuc


def bilgi_satirlari(b: dict[str, dict] | None) -> list[str]:
    if not b:
        return []
    return [f"Bilgi: {uygulama} (" + ", ".join(f"{ad} ×{n}" for ad, n in d["surecler"].items())
            + f"): kaçınılmaz sistem bileşeni (Windows SearchHost açar); çalışma kümesi toplam "
            f"{d['calisma_kumesi_mb']} MB" for uygulama, d in b.items()]


def ortam() -> dict:
    """Rapor ve kayıt için ortam denetimi: {"acik": ..., "bilgi": ..., "satirlar": [...]} (süreç listesi tek kez)."""
    liste = surecler()
    acik = None if liste is None else eslestir([ad for ad, _ in liste])
    b = bilgi(liste)
    return {"acik": acik, "bilgi": b, "satirlar": uyari_satirlari(acik) + bilgi_satirlari(b)}
