"""Bilge-embedding-1B'nin sütun eşleştiricinin anlam katmanına bağlanması (dondurma-5, K+Bilge satırı; kullanıcı
kararı K1, 2026-12-13).

Anlam katmanı (nlu/column_matcher.py, `_anlam_katmani`) KeNet için yazıldı ve aynen kullanılır: yalnız kuralların
çözemediği kelime dizileri sorulur, önce dizinin tamamı, eşiği geçmezse 2–4 kelimelik alt diziler; kanıt = 0,7 ×
benzerlik. Bilge için değişenler, embedding deneyinde ayarda seçilenler (eval/EMBEDDING_DENEYI_KARARLAR.md):

    eşik (τ)      0,75 (`esik`; KeNet'in 0,65'i yalnız KeNet'te kalır)
    ifade         kök biçim: `tablo` boş, katman her kelimenin kökünü kullanır (deneydeki ifade_temsili ile aynı)
    sütun metni   deneydeki temsil (eval.sutun_deneyi.sutun_temsili: 'CalismaSekli' -> 'çalışma şekil'); gidiş-dönüş
                  betiğinin doğruladığı metinler bunlar (models/embedding/metinler_sinama.json)
    gruplama      nlu.bilge_istemci.GrupluBilgeModeli (ön kayıt, ek 4): tablonun bütün sütun metinleri tek istekte,
                  her ifade tek başına tek istekte; aynı ifade ikinci kez sorulmaz (önbellek)

Sütun metni boş çıkan bir sütun (ör. yalnız işaretlerden oluşan ad) sunucuya gönderilmez; vektörü sıfırdır (benzerlik
0, kanıt yok), KeNet'in bilinmeyen kelimede yaptığı gibi.

Kullanım (ölçüm):

    ortak = BilgeAnlam(istemci)                      # istemci: BilgeIstemcisi (zorunlu mod)
    pl.anlam = ortak.tablo_icin(veri, list(pl.sozluk.sutun_kelimeleri))   # her planlayıcıya kendi tablosu
    sure_sn = pl.anlam.hazirla()                     # sütunlar tek istekte, komutlardan ÖNCE (süre ayrı raporlanır)
"""
from __future__ import annotations

import time
from typing import Callable

import numpy as np

from nlu.bilge_istemci import GrupluBilgeModeli, _duz

BILGE_ESIK = 0.75


def deney_sutun_temsili(ad: str) -> str:
    """Embedding deneyinin sütun metni (eval.sutun_deneyi.sutun_temsili; aynı fonksiyon, kopya değil)."""
    from eval.sutun_deneyi import sutun_temsili
    return sutun_temsili(ad)


class BilgeAnlam:
    """Bütün tablolar için ortak: istemci, ifade önbelleği ve tablo başına sütun vektörleri (GrupluBilgeModeli)."""

    def __init__(self, istemci, temsil: Callable[[str], str] = deney_sutun_temsili):
        self.istemci, self.temsil = istemci, temsil
        self.gruplu = GrupluBilgeModeli(istemci, {})
        self.hazirlama_sn: dict[str, float] = {}        # tablo -> sütun kodlama süresi (ayrı raporlanır)

    def tablo_icin(self, tablo: str, sutun_adlari: list[str]) -> "BilgeTabloAnlami":
        metinler = {ad: _duz(self.temsil(ad)) for ad in sutun_adlari}
        self.gruplu.sutunlar[tablo] = list(dict.fromkeys(m for m in metinler.values() if m))
        return BilgeTabloAnlami(self, tablo, metinler)


class BilgeTabloAnlami:
    """Tek tablo için anlam katmanı arayüzü: esik, tablo, sutun_temsili, vektor."""

    esik = BILGE_ESIK

    def __init__(self, ortak: BilgeAnlam, tablo_adi: str, metinler: dict[str, str]):
        self.ortak, self.tablo_adi, self.metinler = ortak, tablo_adi, metinler
        self.tablo: dict = {}                       # boş: katman kök biçimi kullanır
        self._sifir: np.ndarray | None = None

    def sutun_temsili(self, kelimeler: tuple[str, ...], sutun_adi: str) -> str:
        return self.metinler[sutun_adi] if sutun_adi in self.metinler else _duz(self.ortak.temsil(sutun_adi))

    def vektor(self, metin: str) -> np.ndarray:
        m = _duz(metin)
        if not m:
            if self._sifir is None:
                boyut = self.ortak.istemci.boyut
                if boyut is None:
                    raise RuntimeError("Bilge istemcisi başlatılmadı (boyut bilinmiyor)")
                self._sifir = np.zeros(boyut, dtype=np.float32)
            return self._sifir
        g = self.ortak.gruplu
        g.etkin_tablo = self.tablo_adi
        return g.vektor(m)

    def hazirla(self) -> float:
        """Tablonun sütun metinlerini tek istekte kodlar (ilk ihtiyaçtan önce); süre sn."""
        sutunlar = self.ortak.gruplu.sutunlar.get(self.tablo_adi, [])
        t0 = time.perf_counter()
        if sutunlar:
            self.vektor(sutunlar[0])
        sure = time.perf_counter() - t0
        self.ortak.hazirlama_sn[self.tablo_adi] = sure
        return sure
