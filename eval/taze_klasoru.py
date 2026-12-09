"""Taze tur dosyalarının yeri (karar 2026-12-09): proje dışında, C:/Users/<kullanıcı>/taze_testler/.

Taze komut ve veri dosyaları OneDrive'daki proje klasöründe durmaz; böylece git'e, Colab paketine ya da
araçların dosya taramasına girmezler. Klasör TAZE_KLASORU ortam değişkeniyle değiştirilebilir. Klasör içindeki
düzen serbesttir (alt klasör olabilir): dosyalar adıyla bulunur, adlar tekildir.

Komut dosyalarındaki "veri" alanı eski biçimde ("taze/x.csv") kalabilir: proje içinde bulunamayan veri dosyası
bu klasörde adıyla aranır.

Kilitli küme (dönem sonunda bir kez açılır) de proje dışındadır: TAZE_KLASORU/kilitli/ (karar 2026-12-09). Bu alt
klasör taze kilidine girmez (orada kullanıcının doldurduğu plan dosyası durur).

Türev çıktılar (karar 2026-12-09): taze ya da kilitli bir girdiyle çalışan ölçüm betikleri komut başına sonuç, model
kaydı ve özetleri PROJE DIŞINA yazar (cikti_denetle); varsayılan yer TAZE_KLASORU/sonuclar/.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

TAZE_KLASORU = Path(os.environ.get("TAZE_KLASORU") or Path.home() / "taze_testler")
KILITLI_KLASORU = TAZE_KLASORU / "kilitli"
SONUC_KLASORU = TAZE_KLASORU / "sonuclar"
KOK = Path(__file__).resolve().parent.parent
TAZE_ONEKI = "~/taze_testler/"                     # dondurma.json'daki kayıt adlarının öneki
VERI_UZANTILARI = (".csv", ".xlsx", ".xls")


def taze_dosyalari() -> dict[str, Path]:
    """Kayıt adı -> yol: klasördeki taze_*.jsonl komut dosyaları ve veri dosyaları."""
    if not TAZE_KLASORU.is_dir():
        return {}
    sonuc = {}
    for p in sorted(TAZE_KLASORU.rglob("*")):
        if KILITLI_KLASORU in p.parents or SONUC_KLASORU in p.parents:
            continue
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


def komut_yolu(yol: Path) -> Path:
    """Komut dosyası yolu: projede yoksa adıyla önce kilitli klasöründe, sonra taze klasöründe aranır."""
    if yol.exists():
        return yol
    aday = KILITLI_KLASORU / yol.name
    if aday.exists():
        return aday
    return taze_yolu(yol.name) or yol


def sonuc_yolu(ad: Path) -> Path:
    """Eski ölçüm klasörü (taban): verilen yol yoksa TAZE_KLASORU/sonuclar/<ad>."""
    return ad if ad.exists() else SONUC_KLASORU / ad.name


def gizli_girdi(yol: Path) -> bool:
    """Taze ya da kilitli girdi: adında "taze" / "kilitli" geçer ya da taze klasöründedir."""
    ad = yol.name.lower()
    try:
        icinde = TAZE_KLASORU.resolve() in yol.resolve().parents
    except OSError:
        icinde = False
    return "taze" in ad or "kilitli" in ad or icinde


def proje_icinde(yol: Path) -> bool:
    return KOK.resolve() in yol.resolve().parents or yol.resolve() == KOK.resolve()


def cikti_denetle(girdiler: Iterable[Path], ciktilar: Iterable[Path | None]) -> str | None:
    """Gizli girdiyle proje içine çıktı yazılacaksa hata metni; yoksa None."""
    if not any(gizli_girdi(g) for g in girdiler):
        return None
    ici = [str(c) for c in ciktilar if c is not None and proje_icinde(c)]
    if not ici:
        return None
    return (f"Taze / kilitli girdinin ayrıntılı çıktısı proje içine yazılmaz: {', '.join(ici)}. "
            f"Proje dışında bir yer verin (ör. {SONUC_KLASORU / '<tarih>_<ad>'}).")
