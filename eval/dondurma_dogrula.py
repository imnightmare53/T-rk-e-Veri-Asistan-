"""Kilitli dosyaları doğrular (DONDURMA.md, eval/dondurma.json). İki grup ayrı raporlanır (karar 2026-12-09):

    taze    taze tur komut ve veri dosyaları: proje DIŞINDA, ~/taze_testler/ (eval/taze_klasoru.py; karar 2026-12-09,
            önce eval/commands/taze_*.jsonl ve eval/datasets/taze/ altındaydı, özetler aynı kaldı). İçeriklerine
            bakılmadan, yazıldıkları gün eklenir ve HİÇ değişmez: farklı ya da eksik dosya HATADIR (çıkış kodu 1).
            Eğitim öncesi ve sonrası ölçümün aynı dosyayla yapıldığının kanıtıdır.
    sistem  donan sürümün dosyaları (resources/, işlem eğitim dosyası, geliştirme verisi, models/*.npz, gguf'lar,
            LoRA adaptörü). Geliştirme sürdükçe değişir; farkı YALNIZ BİLGİDİR. Ölçümden hemen önce yeni etiketle
            yeniden kilitlenir (ör. eğitim sonrası ölçümden önce "dondurma-2", adaptör özetiyle birlikte).

    python -m eval.dondurma_dogrula                                   # iki grubu doğrula
    python -m eval.dondurma_dogrula --taze-ekle                       # kayıtsız taze dosyaları ekle (eskiler değişmez)
    python -m eval.dondurma_dogrula --sistem-yaz dondurma-2 --adaptor ~/yerel_modeller/.../adaptor.gguf

git dışındaki dosyalar için ad ve sha256 özeti; git içindekiler için de özet (çalışma kopyasında değişmiş
olmasınlar). Kod, sistem grubunun etiketiyle (git tag) kaydedilir.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from eval.taze_klasoru import TAZE_KLASORU, TAZE_ONEKI
from eval.taze_klasoru import taze_dosyalari as _klasordeki_taze

KOK = Path(__file__).resolve().parent.parent
KAYIT = KOK / "eval" / "dondurma.json"
YEREL = Path(os.environ.get("TVA_YEREL_MODELLER", Path.home() / "yerel_modeller"))
YEREL_ONEKI = "~/yerel_modeller/"


def ozet(yol: Path) -> str:
    h = hashlib.sha256()
    with yol.open("rb") as f:
        for parca in iter(lambda: f.read(1 << 20), b""):
            h.update(parca)
    return h.hexdigest()


def yol_coz(ad: str) -> Path:
    """Kayıttaki ad -> dosya yolu ("~/yerel_modeller/..." git dışı model dizinidir)."""
    if ad.startswith(TAZE_ONEKI):
        return _klasordeki_taze().get(ad, TAZE_KLASORU / ad[len(TAZE_ONEKI):])
    return YEREL / ad[len(YEREL_ONEKI):] if ad.startswith(YEREL_ONEKI) else KOK / ad


def kayit_adi(yol: Path) -> str:
    yol = yol.expanduser().resolve()
    try:
        return YEREL_ONEKI + yol.relative_to(YEREL.resolve()).as_posix()
    except ValueError:
        return yol.relative_to(KOK).as_posix()


def proje_icindeki_taze() -> dict[str, Path]:
    """Proje içinde kalmış taze dosyalar (eski yer): olmamalı, raporda uyarılır."""
    sonuc = {f"eval/commands/{p.name}": p for p in sorted((KOK / "eval" / "commands").glob("taze_*.jsonl"))}
    for p in sorted((KOK / "eval" / "datasets" / "taze").glob("*")):
        if p.is_file():
            sonuc[f"eval/datasets/taze/{p.name}"] = p
    return sonuc


def taze_dosyalari() -> dict[str, Path]:
    return _klasordeki_taze()


def sistem_dosyalari() -> dict[str, Path]:
    """Donan sürümün dosyaları (adaptör burada değil: kilitlenirken --adaptor ile verilir, kayıttan okunur)."""
    sonuc = {f"resources/{p.name}": p for p in sorted((KOK / "resources").iterdir()) if p.is_file()}
    sonuc["eval/egitim/islem_egitim.jsonl"] = KOK / "eval" / "egitim" / "islem_egitim.jsonl"
    veri = subprocess.run(["git", "ls-files", "eval/datasets"], cwd=KOK, capture_output=True, text=True).stdout
    for ad in veri.split():
        if ad.endswith((".csv", ".xlsx")) and not ad.startswith("eval/datasets/taze/"):
            sonuc[ad] = KOK / ad
    for p in sorted((KOK / "models").glob("*.npz")):
        sonuc[f"models/{p.name}"] = p
    for p in sorted((YEREL / "gguf").glob("*.gguf")):
        sonuc[f"{YEREL_ONEKI}gguf/{p.name}"] = p
    return sonuc


def karsilastir(kayit: dict[str, str], simdi: dict[str, str]) -> list[tuple[str, str]]:
    """(durum, ad): EKSİK / FARKLI (kayıttaki dosya), KAYITSIZ (kayıtta olmayan dosya)."""
    satirlar = [("EKSİK", ad) if ad not in simdi else ("FARKLI", ad)
                for ad, beklenen in kayit.items() if simdi.get(ad) != beklenen]
    return satirlar + [("KAYITSIZ", ad) for ad in sorted(set(simdi) - set(kayit))]


def dogrula(kayit: dict) -> tuple[int, list[str]]:
    """Hata sayısı (yalnız taze grup) ve rapor satırları."""
    rapor: list[str] = []
    taze = kayit.get("taze", {})
    simdi_taze = {ad: ozet(y) for ad, y in taze_dosyalari().items()}
    simdi_taze |= {ad: ozet(yol_coz(ad)) for ad in taze if ad not in simdi_taze and yol_coz(ad).is_file()}
    taze_sat = karsilastir(taze, simdi_taze)
    hata = sum(d != "KAYITSIZ" for d, _ in taze_sat)
    rapor.append(f"[taze] {len(taze)} dosya kayıtlı")
    for d, ad in taze_sat:
        rapor.append(f"  HATA     {d:<8} {ad}" if d != "KAYITSIZ"
                     else f"  UYARI    KİLİTSİZ {ad} (python -m eval.dondurma_dogrula --taze-ekle)")
    rapor.append("  tamam: taze dosyalar kilitli hâlleriyle aynı" if not hata
                 else f"  {hata} taze dosya değişmiş ya da eksik: ölçüm bu dosyalarla karşılaştırılamaz")
    rapor += [f"  UYARI    PROJE İÇİNDE {ad} (taze dosyalar {TAZE_KLASORU} altında durmalı)"
              for ad in proje_icindeki_taze()]

    sistem = kayit.get("sistem", {})
    dosyalar = sistem.get("dosyalar", {})
    yollar = sistem_dosyalari() | {ad: yol_coz(ad) for ad in dosyalar}
    simdi_sistem = {ad: ozet(y) for ad, y in yollar.items() if y.is_file()}
    sistem_sat = karsilastir(dosyalar, simdi_sistem)
    rapor.append(f"[sistem] etiket {sistem.get('etiket', '?')}, {len(dosyalar)} dosya (farklar yalnız bilgi)")
    rapor += [f"  bilgi    {d:<8} {ad}" for d, ad in sistem_sat]
    if not sistem_sat:
        rapor.append("  tamam: donan sürümle aynı")
    return hata, rapor


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--taze-ekle", action="store_true", help="kayıtsız taze dosyaları ekle (kayıtlılar değişmez)")
    p.add_argument("--sistem-yaz", metavar="ETIKET", help="sistem grubunu bu etiketle yeniden kilitle")
    p.add_argument("--adaptor", action="append", default=[], type=Path, help="sistem grubuna eklenecek LoRA adaptörü")
    a = p.parse_args(argv)
    kayit = json.loads(KAYIT.read_text(encoding="utf-8"))
    if a.taze_ekle or a.sistem_yaz:
        if a.taze_ekle:
            for ad, yol in taze_dosyalari().items():
                if ad not in kayit["taze"]:
                    kayit["taze"][ad] = ozet(yol)
                    print(f"taze eklendi: {ad}")
        if a.sistem_yaz:
            dosyalar = {ad: ozet(y) for ad, y in sistem_dosyalari().items()}
            for yol in a.adaptor:
                dosyalar[kayit_adi(yol)] = ozet(yol.expanduser())
            kayit["sistem"] = {"etiket": a.sistem_yaz, "dosyalar": dosyalar}
            print(f"sistem: {len(dosyalar)} dosya, etiket {a.sistem_yaz}")
        KAYIT.write_text(json.dumps(kayit, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return 0
    hata, rapor = dogrula(kayit)
    print("\n".join(rapor))
    return 1 if hata else 0


if __name__ == "__main__":
    sys.exit(main())
