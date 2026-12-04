"""CSV / XLSX dosya okuma (İG-1).

Yapılacaklar (Faz 0):
- Kodlama tespiti: UTF-8, UTF-8-BOM, Windows-1254
- Ayraç tespiti: , ; \t |
- Başlık satırı tespiti
- Anlaşılır Türkçe hata mesajları
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd


class VeriOkumaHatasi(Exception):
    """Dosya okunamadığında kullanıcıya gösterilecek hata."""


def yukle(yol: str | Path) -> pd.DataFrame:
    """Dosyayı uzantısına göre okuyup DataFrame döndürür."""
    raise NotImplementedError("data.loader.yukle henüz yazılmadı (Faz 0)")
