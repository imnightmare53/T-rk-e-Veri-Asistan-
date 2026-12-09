"""Komut dosyası (JSONL) geçerlilik denetimi: yalnız SATIR NUMARASI ve HATA TÜRÜ döner, içerik döndürmez.

Hem geliştirme dosyalarının testi (tests/test_ornek_komutlar.py) hem taze / kilitli dosyaların ayrı denetimi
(eval/taze_gecerlilik.py) bunu kullanır. Karar 2026-12-09: pytest'in iddia mesajları komut metnini yazdırabildiği
için hiçbir test taze_testler klasörünü okumaz; taze dosyalar yalnız bu içerik yazdırmayan denetimden geçer.

Hata türleri:
    json                     satır JSON değil
    alan_eksik               "veri" ya da "komut" yok
    veri_yok                 veri dosyası bulunamadı
    anlamamali_plani_var     anlamamalı komutta dolu bir beklenen_plan var
    anlamamali_plani_bos_alan anlamamalı komutta beklenen_plan alanı var ama boş (null / {}): ölçüme etkisi yok,
                             yalnız biçim farkı (metrics.Ornek anlamamalı komutun planını okumaz)
    plan_eksik               cevaplanmalı komutta beklenen_plan yok
    plan_gecersiz            beklenen plan şemaya uymuyor
    alternatif_belirsiz_degil alternatif planı var ama belirsiz işaretli değil
    alternatif_gecersiz      alternatif plan şemaya uymuyor
"""
from __future__ import annotations

import json
from pathlib import Path

from eval.taze_klasoru import veri_yolu
from nlu.schema import AnalizPlani

KOK = Path(__file__).resolve().parent.parent
VERI_KLASORU = KOK / "eval" / "datasets"
UYARI_TURLERI = {"anlamamali_plani_bos_alan"}     # ölçüme etkisi yok: hata sayılmaz


def _gecerli(d) -> bool:
    try:
        AnalizPlani.from_dict(d)
        return True
    except Exception:                          # noqa: BLE001 - tür yeterli, ayrıntı içerik sızdırabilir
        return False


def satir_hatalari(yol: Path) -> list[tuple[int, str]]:
    hatalar: list[tuple[int, str]] = []
    for no, satir in enumerate(yol.read_text(encoding="utf-8").splitlines(), 1):
        if not satir.strip() or satir.lstrip().startswith("//"):
            continue
        try:
            k = json.loads(satir)
        except json.JSONDecodeError:
            hatalar.append((no, "json"))
            continue
        if not isinstance(k, dict) or "veri" not in k or "komut" not in k:
            hatalar.append((no, "alan_eksik"))
            continue
        if not veri_yolu(VERI_KLASORU, k["veri"]).exists():
            hatalar.append((no, "veri_yok"))
        if k.get("anlamamali"):
            if k.get("beklenen_plan"):
                hatalar.append((no, "anlamamali_plani_var"))
            elif "beklenen_plan" in k:
                hatalar.append((no, "anlamamali_plani_bos_alan"))
            continue
        if "beklenen_plan" not in k:
            hatalar.append((no, "plan_eksik"))
            continue
        if not _gecerli(k["beklenen_plan"]):
            hatalar.append((no, "plan_gecersiz"))
        alternatifler = k.get("alternatif_planlar", [])
        if alternatifler and not k.get("belirsiz"):
            hatalar.append((no, "alternatif_belirsiz_degil"))
        if not all(_gecerli(p) for p in alternatifler):
            hatalar.append((no, "alternatif_gecersiz"))
    return hatalar
