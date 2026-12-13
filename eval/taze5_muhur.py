"""taze_tur5 ölçümünün mühürü ve deneme defteri (dondurma-5; kullanıcı kararı S1, 2026-12-13).

Kural: iki satır (K ve K+Bilge) da bitmeden hiçbir ara sonuç (doğruluk, sayım, kısmi metrik) ekrana, günlüğe ya da
dosyaya yazılmaz. Bu, yapıyla sağlanır:

  - MuhurluOlcum cevapları YALNIZ BELLEKTE tutar; diske yazan bir yolu yoktur.
  - Puanlayıcı (metrik hesaplayan fonksiyon) yalnız MuhurluOlcum.puanla() üzerinden çağrılabilir; puanla() iki satır
    da tamamlanmadan RuntimeError verir. Cevaplara doğrudan erişim de aynı koşula bağlıdır.
  - Ekrana yalnız ilerleme yazılır: "[K] 12/60" (satır adı, kaçıncı komut / toplam; doğru-yanlış bilgisi yok).
  - olc() bir satırda herhangi bir hata görürse (BilgeHatasi, zaman aşımı, Ctrl+C dahil) ölçümü durdurur ve rapora
    YALNIZ "GEÇERSİZ" satırını yazar; puanlayıcı hiç çağrılmaz. Neden metni: BilgeHatasi ve OlcumGecersiz'de
    iletinin kendisi (komut metni içermez), diğer hatalarda yalnız hata türü (ileti taze komut metni içerebilir).

Deneme defteri: en fazla 3 deneme. Her deneme başında ve sonunda (1) ~/taze_testler/sonuclar/taze_tur5_denemeler.jsonl
ve (2) DONDURMA.md'nin "taze_tur5 deneme kayıtları" bölümüne numara, zaman ve sonuç (tamamlandı / GEÇERSİZ: neden)
yazılır. Bitiş satırı olmayan bir deneme (elektrik kesildi vb.) de sayılır.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, TypeVar

from nlu.bilge_istemci import BilgeHatasi

KOK = Path(__file__).resolve().parents[1]
DONDURMA = KOK / "DONDURMA.md"
DEFTER = Path.home() / "taze_testler" / "sonuclar" / "taze_tur5_denemeler.jsonl"
EN_COK_DENEME = 3
SATIRLAR = ("K", "K+Bilge")
BOLUM = "### taze_tur5 deneme kayıtları (ölçüm betiği yazar)"

T = TypeVar("T")


class OlcumGecersiz(RuntimeError):
    """Ölçüm betiğinin kendi geçersizlik nedenleri (eşik tutmadı, sayaç farkı...). İletide komut metni olmamalı."""


class DenemeSiniri(RuntimeError):
    pass


def _simdi() -> str:
    return datetime.now().isoformat(timespec="seconds")


class DenemeDefteri:
    def __init__(self, defter: Path = DEFTER, dondurma: Path = DONDURMA, en_cok: int = EN_COK_DENEME):
        self.defter, self.dondurma, self.en_cok = defter, dondurma, en_cok

    def kayitlar(self) -> list[dict[str, Any]]:
        if not self.defter.exists():
            return []
        return [json.loads(s) for s in self.defter.read_text(encoding="utf-8").splitlines() if s.strip()]

    def deneme_sayisi(self) -> int:
        return sum(k["olay"] == "basladi" for k in self.kayitlar())

    def _ekle(self, kayit: dict[str, Any], satir: str) -> None:
        self.defter.parent.mkdir(parents=True, exist_ok=True)
        with open(self.defter, "a", encoding="utf-8") as f:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        metin = self.dondurma.read_text(encoding="utf-8") if self.dondurma.exists() else ""
        if BOLUM not in metin:
            metin = metin.rstrip("\n") + f"\n\n{BOLUM}\n"
        self.dondurma.write_text(metin.rstrip("\n") + f"\n{satir}\n", encoding="utf-8")

    def baslat(self) -> int:
        no = self.deneme_sayisi() + 1
        if no > self.en_cok:
            raise DenemeSiniri(f"taze_tur5 için {self.en_cok} deneme hakkı doldu; yeni deneme başlatılmaz.")
        zaman = _simdi()
        self._ekle({"olay": "basladi", "no": no, "zaman": zaman}, f"- Deneme {no}: başladı {zaman}")
        return no

    def anlamlandirma_kaydet(self, no: int, dosyalar: dict[str, str]) -> None:
        """Denemenin sonunda taze_tur5 tablolarının sütun anlamlandırma dosyaları (ad -> SHA-256); içerik yazılmaz.
        Sonraki deneme bu kayda bakar (kullanıcı kararı K8, 2026-12-13)."""
        liste = ", ".join(f"`{ad}` {h}" for ad, h in sorted(dosyalar.items())) or "yok"
        self._ekle({"olay": "anlamlandirma", "no": no, "zaman": _simdi(), "dosyalar": dosyalar},
                   f"- Deneme {no}: sütun anlamlandırma dosyaları ({len(dosyalar)}): {liste}")

    def anlamlandirma_kaydi(self) -> dict[str, str] | None:
        """Son denemenin kaydettiği anlamlandırma dosyaları; kayıt yoksa None."""
        k = [x for x in self.kayitlar() if x["olay"] == "anlamlandirma"]
        return k[-1]["dosyalar"] if k else None

    def bitir(self, no: int, tamamlandi: bool, neden: str | None = None) -> None:
        zaman = _simdi()
        sonuc = "tamamlandı" if tamamlandi else f"GEÇERSİZ: {neden}"
        self._ekle({"olay": "bitti", "no": no, "zaman": zaman, "tamamlandi": tamamlandi, "neden": neden},
                   f"- Deneme {no}: bitti {zaman}, {sonuc}")


class MuhurluOlcum:
    """İki satırın cevapları yalnız bellekte; puanlama iki satır da bitince."""

    def __init__(self, toplam: int, satirlar: tuple[str, ...] = SATIRLAR, ilerleme=sys.stderr):
        self.toplam, self.satirlar, self._ilerleme = toplam, satirlar, ilerleme
        self._cevaplar: dict[str, dict[int, Any]] = {s: {} for s in satirlar}
        self._biten: set[str] = set()

    def kaydet(self, satir: str, sira: int, cevap: Any) -> None:
        if satir not in self._cevaplar or satir in self._biten:
            raise RuntimeError(f"kayıt kabul edilmez: satır {satir!r}")
        if not 1 <= sira <= self.toplam or sira in self._cevaplar[satir]:
            raise RuntimeError(f"geçersiz komut sırası {sira}")
        self._cevaplar[satir][sira] = cevap
        print(f"[{satir}] {len(self._cevaplar[satir])}/{self.toplam}", file=self._ilerleme, flush=True)

    def satir_bitti(self, satir: str) -> None:
        if len(self._cevaplar[satir]) != self.toplam:
            raise OlcumGecersiz(f"{satir} satırında {len(self._cevaplar[satir])}/{self.toplam} komut kaydedildi")
        self._biten.add(satir)

    @property
    def muhur_acik(self) -> bool:
        return self._biten == set(self.satirlar)

    def puanla(self, puanlayici: Callable[[dict[str, list[Any]]], T]) -> T:
        if not self.muhur_acik:
            raise RuntimeError("mühür kapalı: iki satır da bitmeden puanlama yapılamaz")
        return puanlayici({s: [c[i] for i in sorted(c)] for s, c in self._cevaplar.items()})


def gecersizlik_nedeni(hata: BaseException, satir: str | None, sira: int | None) -> str:
    """Rapora ve DONDURMA.md'ye yazılacak neden; komut metni sızmasın diye yalnız güvenli iletiler."""
    yer = f"satır {satir}, komut {sira}" if satir else "satırlar başlamadan"
    if isinstance(hata, (BilgeHatasi, OlcumGecersiz)):
        return f"{type(hata).__name__}: {hata} ({yer})"
    if isinstance(hata, KeyboardInterrupt):
        return f"kullanıcı durdurdu ({yer})"
    return f"{type(hata).__name__} ({yer}; ileti komut metni içerebileceği için yazılmadı)"


SatirFonksiyonu = Callable[[Callable[[int, Any], None]], None]


def olc(satirlar: dict[str, SatirFonksiyonu], toplam: int, puanlayici: Callable[[dict[str, list[Any]]], T],
        rapor_yaz: Callable[[str], None], defter: DenemeDefteri, bicimle: Callable[[T], str] = str,
        ilerleme=sys.stderr) -> T | None:
    """satirlar: {"K": f, "K+Bilge": g}; her fonksiyon kaydet(sira, cevap) ile cevaplarını verir.

    Dönüş: puanlayıcının sonucu ya da None (geçersiz). Rapor ancak sonunda, bir kez yazılır.
    """
    no = defter.baslat()
    muhur = MuhurluOlcum(toplam, tuple(satirlar), ilerleme)
    etkin: dict[str, Any] = {"satir": None, "sira": None}
    try:
        for ad, fonksiyon in satirlar.items():
            etkin.update(satir=ad, sira=None)

            def kaydet(sira: int, cevap: Any, _ad=ad) -> None:
                etkin["sira"] = sira
                muhur.kaydet(_ad, sira, cevap)

            fonksiyon(kaydet)
            muhur.satir_bitti(ad)
    except BaseException as hata:                     # Ctrl+C dahil: her durumda yalnız GEÇERSİZ
        neden = gecersizlik_nedeni(hata, etkin["satir"], etkin["sira"])
        rapor_yaz(f"# taze_tur5 ölçümü: GEÇERSİZ (deneme {no})\n\n{neden}\n\nHiçbir sonuç hesaplanmadı.\n")
        defter.bitir(no, False, neden)
        if isinstance(hata, KeyboardInterrupt):
            raise
        return None
    sonuc = muhur.puanla(puanlayici)
    rapor_yaz(bicimle(sonuc))
    defter.bitir(no, True)
    return sonuc
