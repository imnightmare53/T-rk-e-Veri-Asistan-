"""Uygulama klasöründe (~/.turkce_veri_asistani, TVA_UYGULAMA_KLASORU) kayıtlı kullanıcı verisinin özeti ve silinmesi.

Silinenler: rol kararları (rol_kararlari.json) ve eski sürümün sakladığı tablo kopyaları (dosyalar/; uygulama artık
yüklenen tablonun kopyasını saklamaz).
Sütun adı karşılıkları (anlamlandirma/ önbelleği) kişisel veri değildir; silinmez.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from ui import sutunlar as S


@dataclass
class KayitOzeti:
    dosya_sayisi: int
    bayt: int
    karar_tablo_sayisi: int

    def bos_mu(self) -> bool:
        return self.dosya_sayisi == 0 and self.karar_tablo_sayisi == 0


def _klasor(klasor: Path | None) -> Path:
    return klasor if klasor is not None else S.uygulama_klasoru()


def kayit_ozeti(klasor: Path | None = None) -> KayitOzeti:
    k = _klasor(klasor)
    dosyalar = [p for p in (k / "dosyalar").glob("*") if p.is_file()] if (k / "dosyalar").is_dir() else []
    kararlar = S._hepsi(k / "rol_kararlari.json")
    return KayitOzeti(len(dosyalar), sum(p.stat().st_size for p in dosyalar),
                      sum(1 for v in kararlar.values() if v))


def kayitlari_sil(klasor: Path | None = None) -> None:
    """dosyalar/ ve rol_kararlari.json (yarım kalmış .tmp ile) silinir; anlamlandirma/ kalır."""
    k = _klasor(klasor)
    shutil.rmtree(k / "dosyalar", ignore_errors=True)
    for ad in ("rol_kararlari.json", "rol_kararlari.tmp"):
        (k / ad).unlink(missing_ok=True)


def boyut(bayt: int) -> str:
    """Türkçe biçimde: 512 bayt, 3,4 KB, 1,2 MB."""
    if bayt < 1024:
        return f"{bayt} bayt"
    for birim in ("KB", "MB", "GB"):
        bayt /= 1024
        if bayt < 1024 or birim == "GB":
            return f"{bayt:.1f}".replace(".", ",").replace(",0", "") + f" {birim}"
    raise AssertionError


def ozet_satirlari(o: KayitOzeti) -> list[str]:
    if o.bos_mu():
        return ["Kayıtlı dosya ya da rol kararı yok."]
    satirlar = [f"Rol kararları: {o.karar_tablo_sayisi} tablo için"] if o.karar_tablo_sayisi else []
    if o.dosya_sayisi:
        satirlar.append(f"Eski sürümden kalan tablo kopyaları: {o.dosya_sayisi} dosya, {boyut(o.bayt)}")
    return satirlar
