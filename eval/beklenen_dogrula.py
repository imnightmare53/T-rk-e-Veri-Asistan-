"""Beklenen cevap dosyasının biçim doğrulayıcısı (eval/BEKLENEN_BICIM.md; karar 2026-12-11).

Dosyayı okur; yalnız SAYILARI ve HATALARI (satır numarası ve hata türü) basar. Komut metni, sütun adı, değer,
hata iletisi gibi içerikten hiçbir şey basmaz: taze ve kilitli dosyalar bununla açılmadan denetlenir.

    python -m eval.beklenen_dogrula <dosya.jsonl> [--veri-yok]      # --veri-yok: tabloya karşı denetimi atla

Hata türleri:
  json                 satır JSON değil
  alan_eksik           "veri" ya da "komut" yok
  beklenen_yok         ne "beklenen_plan" ne "anlamamali": true
  ikisi_birden         hem "beklenen_plan" hem "anlamamali": true
  cok_alternatif       "|" birleşimleri ve liste toplam 32'yi aşıyor
  plan_gecersiz        bir alternatif şemaya uymuyor (bilinmeyen işlem, eksik ölçü, geçersiz yön vb.)
  n_gecersiz           siralama.n ne pozitif tam sayı ne "*"
  ret_nedeni_gecersiz  "ret" değerlerinden biri izin verilenlerden değil
  ret_cevaplanmalida   "ret" alanı cevaplanmalı komutta
  veri_yok             tablo dosyası bulunamadı ya da okunamadı
  sutun_yok            planda tabloda olmayan sütun
  plan_calismiyor      plan tabloda çalışmıyor (sütun türü uymuyor vb.)
  bos_sonuc            (uyarı) plan çalışıyor ama sonuç boş: sonuç eşdeğerliği bu alternatifte kullanılamaz
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from nlu.yerel_model import RET_NEDENLERI  # noqa: E402  (tek kaynak)
UYARILAR = {"bos_sonuc"}


def _n_gecerli(d: dict) -> bool:
    s = d.get("siralama")
    if not isinstance(s, dict) or s.get("n") is None:
        return True
    n = s["n"]
    return n == "*" or (isinstance(n, int) and not isinstance(n, bool) and n > 0)


def denetle(yol: Path, veri_denetimi: bool = True) -> tuple[Counter, list[tuple[int, str]]]:
    from eval.metrics import _ayir, beklenenleri_ac
    from nlu.schema import AnalizPlani
    sayilar: Counter = Counter()
    hatalar: list[tuple[int, str]] = []
    tablolar: dict[str, object] = {}

    def tablo(veri: str):
        if veri not in tablolar:
            try:
                from data.loader import yukle
                from data.reshape import duzenle
                from eval.run_experiments import VERI_KLASORU
                from eval.taze_klasoru import veri_yolu
                from data.profiler import profille
                tablolar[veri] = profille(duzenle(yukle(veri_yolu(VERI_KLASORU, veri)).df).df).df   # ölçümdeki tablo
            except Exception:
                tablolar[veri] = None
        return tablolar[veri]

    for no, satir in enumerate(yol.read_text(encoding="utf-8").splitlines(), 1):
        if not satir.strip() or satir.lstrip().startswith("//"):
            continue
        sayilar["satır"] += 1
        try:
            d = json.loads(satir)
        except ValueError:
            hatalar.append((no, "json"))
            continue
        if not isinstance(d, dict) or not d.get("veri") or not d.get("komut"):
            hatalar.append((no, "alan_eksik"))
            continue
        an, bp = bool(d.get("anlamamali")), d.get("beklenen_plan")
        if an and bp is not None:
            hatalar.append((no, "ikisi_birden"))
            continue
        if "ret" in d:
            if not an:
                hatalar.append((no, "ret_cevaplanmalida"))
            elif not isinstance(d["ret"], str) or any(x not in RET_NEDENLERI for x in _ayir(d["ret"])):
                hatalar.append((no, "ret_nedeni_gecersiz"))
            else:
                sayilar["ret nedeni yazılı"] += 1
        if an:
            sayilar["anlamamalı"] += 1
            continue
        if bp is None:
            hatalar.append((no, "beklenen_yok"))
            continue
        sayilar["cevaplanmalı"] += 1
        try:
            acik = beklenenleri_ac(d)
        except ValueError:
            hatalar.append((no, "cok_alternatif"))
            continue
        except (TypeError, AttributeError):
            hatalar.append((no, "plan_gecersiz"))
            continue
        ham = bp if isinstance(bp, list) else [bp]
        if not all(isinstance(p, dict) and _n_gecerli(p) for p in ham + list(d.get("alternatif_planlar", []))):
            hatalar.append((no, "n_gecersiz"))
            continue
        sayilar["alternatif (toplam)"] += len(acik)
        sayilar["alternatifli komut"] += len(acik) > 1
        sayilar["n serbest alternatif"] += sum(s for _, s in acik)
        planlar = []
        for p, _ in acik:
            try:
                planlar.append(AnalizPlani.from_dict(p))
            except (ValueError, KeyError, TypeError, AttributeError):
                hatalar.append((no, "plan_gecersiz"))
                break
        else:
            if not veri_denetimi:
                continue
            df = tablo(d["veri"])
            if df is None:
                hatalar.append((no, "veri_yok"))
                continue
            from data.executor import calistir
            turler = []
            for p in planlar:
                adlar = [p.olcu, p.olcu2, p.boyut, p.zaman.sutun if p.zaman else None, *p.ek_olculer,
                         *(f.sutun for f in p.filtreler), *(f.sutun for f in (p.pay.kosul if p.pay else []))]
                if any(a is not None and a not in df.columns for a in adlar):
                    turler.append("sutun_yok")
                    continue
                try:
                    s = calistir(df, p)
                except Exception:
                    turler.append("plan_calismiyor")
                    continue
                if s.tablo is None or len(s.tablo) == 0:
                    turler.append("bos_sonuc")
            for tur in dict.fromkeys(turler):
                hatalar.append((no, tur))
    return sayilar, hatalar


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m eval.beklenen_dogrula")
    p.add_argument("dosya", type=Path)
    p.add_argument("--veri-yok", action="store_true", help="tabloya karşı denetimi (sütun, çalışma) atla")
    a = p.parse_args(argv)
    if not a.dosya.exists():
        print("dosya bulunamadı")
        return 2
    sayilar, hatalar = denetle(a.dosya, not a.veri_yok)
    out = sys.stdout
    out.reconfigure(encoding="utf-8")
    for ad in ("satır", "cevaplanmalı", "anlamamalı", "alternatifli komut", "alternatif (toplam)",
               "n serbest alternatif", "ret nedeni yazılı"):
        print(f"{ad}: {sayilar.get(ad, 0)}")
    gercek = [(n, t) for n, t in hatalar if t not in UYARILAR]
    uyari = [(n, t) for n, t in hatalar if t in UYARILAR]
    print(f"hata: {len(gercek)}; uyarı: {len(uyari)}")
    for tur, k in sorted(Counter(t for _, t in hatalar).items()):
        print(f"  {tur}: {k}")
    for n, t in hatalar:
        print(f"satır {n}: {t}")
    return 1 if gercek else 0


if __name__ == "__main__":
    raise SystemExit(main())
