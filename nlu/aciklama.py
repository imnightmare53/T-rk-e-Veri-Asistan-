"""Açıklanamayan kelime sayacı (kademeli melez yolun yönlendirme sinyali, karar 2026-12-07).

Bir kelime şu durumlarda AÇIKLANMIŞ sayılır:
  - bir sütun / değer eşleşmesinin, zaman ifadesinin ya da hâl eki rol ipucunun aralığına düşüyorsa;
  - sayı, tarih, noktalama ya da işlev kelimesiyse;
  - kökü ya da yazılışının başı bilinen bir komut kelimesiyse: işlem, sıralama, karşılaştırma, zaman, kapsam,
    fiil-ölçü ve olay sözleri (ilgili modüllerden) + resources/komut_kelimeleri.txt (fiiller, soru sözleri,
    genel adlar).
Geri kalanlar açıklanamayan kelimelerdir: "ulaştırılamamış", "kafeyi", "dah", "aynı". Plandaki güven puanı
doğru planı yanlıştan ayırmıyor (elle kümesinde güven eşiği doğruluğu artırmıyor, yalnız doğru cevapları atıyor);
bu sayı ise reddetme, kullanıcıya soru ve model çağırma kararının girdisidir.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from nlu.normalizer import KELIME, Token
from nlu.sozluk import KAYNAKLAR
from ortak.metin import ascii_katla

if TYPE_CHECKING:
    pass

EN_KISA_ONEK = 4     # bilinen kelime başlarıyla önek eşleşmesi bu uzunluktan kısa kelimelerde yapılmaz


@lru_cache(maxsize=1)
def bilinen_kelimeler() -> tuple[frozenset[str], tuple[str, ...]]:
    """(tam eşleşen kökler, önek olarak eşleşen başlar) - Türkçe karaktersiz."""
    from nlu import case_roles, intent, zaman
    tam: set[str] = set()
    for satir in (KAYNAKLAR / "komut_kelimeleri.txt").read_text(encoding="utf-8").splitlines():
        if satir.strip() and not satir.startswith("#"):
            tam.add(ascii_katla(satir.strip()))
    tam |= set(intent.ISLEM_KELIMELERI) | {intent.SAPMA_KOKU, intent.STANDART_KOKU} | intent.SAYIM_KELIMELERI | intent.COK_KELIMELERI | intent.AZ_KELIMELERI
    tam |= intent.HANGI_KELIMELERI | intent.GORE_KELIMELERI | set(intent.YON_KELIMELERI)
    tam |= set(intent.GRAFIK_GUCLU) | set(intent.GRAFIK_ZAYIF) | intent.GRAFIK_ARDINDAN
    tam |= case_roles.BUYUK_KELIMELERI | case_roles.KUCUK_KELIMELERI | case_roles.SAYI_KELIMELERI
    tam |= set(case_roles.OLUMSUZ_KELIMELER)
    tam |= set(zaman.SIRA_SOZCUKLERI) | set(zaman.BIRIMLER) | set(zaman.MEVSIMLER)
    onekler: set[str] = set()
    ust = json.loads((KAYNAKLAR / "ustunluk.json").read_text(encoding="utf-8"))["sifatlar"]
    onekler |= set(ust)
    onekler |= set(json.loads((KAYNAKLAR / "fiil_olculeri.json").read_text(encoding="utf-8"))["fiiller"])
    olay = json.loads((KAYNAKLAR / "olaylar.json").read_text(encoding="utf-8"))
    for d in olay["olaylar"].values():
        onekler |= {ascii_katla(k) for k in d.get("komut", ())}
    kapsam = json.loads((KAYNAKLAR / "kapsam.json").read_text(encoding="utf-8"))
    for anahtar in ("degistiren_kokler", "atlanan_sonlar", "gelecek_kelimeleri", "gelecek_baslari"):
        onekler |= {ascii_katla(k) for k in kapsam.get(anahtar, ())}
    tam = {ascii_katla(k) for k in tam}
    return frozenset(tam), tuple(sorted(o for o in onekler if len(o) >= 3))


def _bilinen(t: Token) -> bool:
    tam, onekler = bilinen_kelimeler()
    kok, yuzey = ascii_katla(t.kok), ascii_katla(t.yuzey)
    if kok in tam or yuzey in tam:
        return True
    return len(yuzey) >= EN_KISA_ONEK and any(yuzey.startswith(o) for o in onekler)


def aciklanamayan(tokenler: list[Token], adimlar: dict[str, Any], plan: Any = None) -> list[Token]:
    """Komutun açıklanamayan kelimeleri (sırasıyla). plan verilirse olumsuz fiil kuralı plana göre uygulanır."""
    from nlu.planner import OLUMSUZ_FIIL       # döngüsel içe aktarma: planlayıcı bu modülü kullanır
    kapsanan: set[int] = set()
    for anahtar in ("eslesmeler", "zamanlar", "rol_ipuclari", "icermeler"):
        for x in adimlar.get(anahtar, ()) or ():
            kapsanan |= set(range(x.bas, x.bit))
    # olumsuz fiil bir "hariç" filtresine dönüştüyse açıklanmıştır: "teslim edilmemiş" -> durum != Teslim Edildi
    if plan is not None and any(f.op in ("!=", "not in") for f in plan.filtreler):
        for i in sorted(kapsanan):
            if i + 1 < len(tokenler) and OLUMSUZ_FIIL.search(ascii_katla(tokenler[i + 1].yuzey)):
                kapsanan.add(i + 1)
    return [t for i, t in enumerate(tokenler)
            if i not in kapsanan and t.tur == KELIME and not _bilinen(t)]
