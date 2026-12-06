"""Kurallı grafik türü seçimi (İG-11): işlem türü + sütun rollerine göre (Mackinlay 1986 tarzı).

    İşlem / roller                                   Grafik
    liste                                            tablo
    ilişki (olcu2 -> X, olcu -> Y)                   dağılım (serpme)
    dağılım + ölçü                                   histogram
    dağılım + yalnız boyut (kategorik dağılım)       sütun
    gruplama yok (tek sayı)                          sayı kartı
    zaman sütunu ya da sayısal zaman boyutu (Yıl)    çizgi (sıralanmışsa: sütun)
    boyut + ölçü / sayım                             sütun

Kullanıcı grafik türünü açıkça istediyse onunki kullanılır; yalnız pasta, en çok PASTA_EN_COK dilimle
(fazlası okunmaz, sütun grafiğe düşülür ve uyarı verilir).
"""
from __future__ import annotations

from nlu.roles import Rol, SutunRolu
from nlu.schema import AnalizPlani, Grafik, Islem

PASTA_EN_COK = 8


def grafik_sec(plan: AnalizPlani, roller: dict[str, SutunRolu], kategori_sayisi: int | None = None,
               istenen: Grafik | None = None) -> tuple[Grafik, str | None]:
    """(grafik, uyarı) döndürür. kategori_sayisi: boyut sütununun farklı değer sayısı (pasta denetimi için)."""
    if istenen is not None:
        if istenen is Grafik.PASTA and kategori_sayisi is not None and kategori_sayisi > PASTA_EN_COK:
            return Grafik.SUTUN, (f"Pasta grafik en çok {PASTA_EN_COK} dilimle okunur; {kategori_sayisi} kategori "
                                  "olduğu için sütun grafik çizildi.")
        return istenen, None
    return _kuralla(plan, roller), None


def _kuralla(plan: AnalizPlani, roller: dict[str, SutunRolu]) -> Grafik:
    if plan.islem is Islem.LISTE:
        return Grafik.TABLO
    if plan.islem is Islem.ILISKI:
        return Grafik.DAGILIM
    if plan.islem is Islem.DAGILIM:
        return Grafik.HISTOGRAM if plan.olcu else Grafik.SUTUN
    if not plan.boyut and not plan.zaman:
        return Grafik.SAYI
    sirali = plan.siralama is not None
    boyut_zaman = plan.boyut is not None and plan.boyut in roller and roller[plan.boyut].ana is Rol.ZAMAN
    if (plan.zaman or boyut_zaman) and not sirali:
        return Grafik.CIZGI
    return Grafik.SUTUN
