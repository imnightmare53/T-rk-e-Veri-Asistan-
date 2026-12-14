"""Bilge /kodla isteğinin kuralları: kimlik üretimi ve istek denetimi, TEK yerde (dondurma-5c, 2026-12-14).

Sunucu (nlu/bilge_sunucu.istek_coz), istemci (nlu/bilge_istemci.BilgeIstemcisi, göndermeden önce) ve ölçümün
çevrimdışı ön denetimi (eval/bilge_on_denetim.py) aynı fonksiyonu çağırır; kurallar kopyalanmaz.

Neden (taze_tur5 deneme 2, GEÇERSİZ): tablo kimliği "tablo:" + komut dosyasındaki `veri` alanıydı; uzun bir tablo
adında 64 karakteri aştı, sunucu 400 kimlik_gecersiz döndü. Kimlik artık tablo adından bağımsızdır: sıra numarası +
adın SHA-256 özetinin ilk 12 hanesi (en çok "tablo:" + sıra + "-" + 12 karakter). Kimlik yalnız bir etikettir: sunucu
onu cevapta geri yansıtır, vektörleri etkilemez.

Bu modül torch ve numpy gerektirmez (sunucu eğitim ortamında, istemci proje ortamında çalışır).
"""
from __future__ import annotations

import hashlib
from typing import Any

EN_COK_METIN = 512          # bir istekte en çok metin
EN_UZUN_METIN = 500         # bir metnin en çok karakteri (Python str uzunluğu, JSON çözüldükten sonra)
EN_UZUN_KIMLIK = 64         # kimliğin en çok karakteri
OZET_HANE = 12


def tablo_kimligi(sira: int, tablo: str) -> str:
    """Tablonun sütun isteğinin kimliği: 'tablo:<sıra>-<SHA-256(ad)[:12]>'. Ad kimliğe girmez (gizli kalır, uzunluğu
    kimliği etkilemez)."""
    if not isinstance(sira, int) or isinstance(sira, bool) or sira < 1:
        raise ValueError("sıra 1 ya da büyük bir tam sayı olmalı")
    ozet = hashlib.sha256(str(tablo).encode("utf-8", "surrogatepass")).hexdigest()[:OZET_HANE]
    return f"tablo:{sira}-{ozet}"


def istek_denetimi(kimlik: Any, metinler: Any) -> str | None:
    """/kodla isteğinin içerik kuralları. Dönüş: None (geçer) ya da sunucunun 400 nedeni (kimlik_gecersiz,
    bos_liste, cok_metin, metin_gecersiz, metin_uzun). Sıra sunucudakiyle aynıdır (ilk tutmayan kural döner)."""
    if kimlik is not None and (not isinstance(kimlik, str) or len(kimlik) > EN_UZUN_KIMLIK):
        return "kimlik_gecersiz"
    if not isinstance(metinler, list) or not metinler:
        return "bos_liste"
    if len(metinler) > EN_COK_METIN:
        return "cok_metin"
    if not all(isinstance(m, str) and m.strip() for m in metinler):
        return "metin_gecersiz"
    if any(len(m) > EN_UZUN_METIN for m in metinler):
        return "metin_uzun"
    return None
