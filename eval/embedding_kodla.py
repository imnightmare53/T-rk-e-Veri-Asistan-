"""Embedding deneyi, model tarafı: vektörler, mantık kontrolü ve gecikme (eval/EMBEDDING_DENEYI_KARARLAR.md).

Bu betik projenin koduna dokunmaz; torch kurulu ortamda çalışır (yerel_modeller/egitim/venv). Proje ortamı
(.venv) metin listesini üretir ve vektörleri okur:

    .venv\\Scripts\\python eval\\embedding_deneyi.py --metinler            # metin listesini yazar
    <egitim>\\venv\\Scripts\\python eval\\embedding_kodla.py kontrol bilge  # mantık kontrolü
    <egitim>\\venv\\Scripts\\python eval\\embedding_kodla.py kodla bilge    # vektörler -> models/embedding/
    <egitim>\\venv\\Scripts\\python eval\\embedding_kodla.py gecikme bilge --aygit cpu --kosul gemma_acik

Model yerleri TVA_MODEL_DIZIN ile değiştirilebilir (varsayılan ~/yerel_modeller).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import sys
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"            # yalnız yerel dosyalar: internete çıkılmaz
os.environ["TRANSFORMERS_OFFLINE"] = "1"

KOK = Path(__file__).resolve().parents[1]
CIKTI = KOK / "models" / "embedding"
SONUCLAR = KOK / "eval" / "results"
MODEL_DIZIN = Path(os.environ.get("TVA_MODEL_DIZIN", Path.home() / "yerel_modeller"))

STS = "Yönerge: Anlamsal olarak benzer metni getirin\nSorgu: "
MODELLER = {
    # ad: (klasör, istem, GPU dtype, özel kod)
    "bilge": ("Bilge-embedding-1B", STS, "bfloat16", True),
    "bge-m3": ("bge-m3", "", "float32", False),
}
ISINMA = 5


def yukle(ad: str, aygit: str, dtype: str | None = None):
    import torch
    from sentence_transformers import SentenceTransformer
    klasor, _, gpu_dtype, ozel = MODELLER[ad]
    dt = getattr(torch, dtype or gpu_dtype)
    return SentenceTransformer(str(MODEL_DIZIN / klasor), device=aygit, trust_remote_code=ozel,
                               model_kwargs={"dtype": dt})


def kodla_liste(model, ad: str, metinler: list[str], toplu: int = 32):
    istem = MODELLER[ad][1]
    return model.encode(metinler, prompt=istem, batch_size=toplu, normalize_embeddings=True,
                        convert_to_numpy=True, show_progress_bar=False)


def benzerlik(model, ad: str, a: str, b: str) -> float:
    v = kodla_liste(model, ad, [a, b])
    return float(v[0].astype("float32") @ v[1].astype("float32"))


def surumler() -> dict:
    import sentence_transformers
    import torch
    import transformers
    return {"torch": torch.__version__, "transformers": transformers.__version__,
            "sentence_transformers": sentence_transformers.__version__}


def kontrol(ad: str, aygit: str, dtype: str | None) -> bool:
    """Ölçümden önce mantık kontrolü (kararlar belgesi). Geçerse True."""
    model = yukle(ad, aygit, dtype)
    a = benzerlik(model, ad, "ürün cinsi", "ürün kategorisi")
    b = benzerlik(model, ad, "ürün cinsi", "bölge")
    print(f"[{ad} {aygit} {dtype or MODELLER[ad][2]}] sim(ürün cinsi, ürün kategorisi) = {a:.4f}")
    print(f"[{ad} {aygit} {dtype or MODELLER[ad][2]}] sim(ürün cinsi, bölge)           = {b:.4f}")
    gecti = a > b
    print(f"  1. kontrol: {'GEÇTİ' if gecti else 'KALDI'}")
    if ad == "bilge":
        x, y, z = "Yarınki toplantı iptal edildi.", "Yarın planlanan görüşme yapılmayacak.", "Borsa endeksi yüzde iki yükseldi."
        s1, s2 = benzerlik(model, ad, x, y), benzerlik(model, ad, x, z)
        k1, k2 = abs(s1 - 0.8548) <= 0.02, abs(s2 - 0.2082) <= 0.02
        print(f"  kart örneği: {s1:.4f} (kart 0.8548, {'tamam' if k1 else 'FARKLI'}), "
              f"{s2:.4f} (kart 0.2082, {'tamam' if k2 else 'FARKLI'})")
        gecti = gecti and k1 and k2
        print(f"  2. kontrol: {'GEÇTİ' if k1 and k2 else 'KALDI'}")
    return gecti


def kodla(ad: str, kume: str, aygit: str = "cuda", dtype: str | None = None) -> None:
    """Varsayılan (GPU, modelin dtype'ı) deneyin vektörleridir: {ad}_{kume}.npz. Başka aygıt/dtype yalnız
    karşılaştırma içindir ve ayrı dosyaya yazılır: {ad}_{kume}_{aygit}_{dtype}.npz."""
    import numpy as np
    metinler = json.loads((CIKTI / f"metinler_{kume}.json").read_text(encoding="utf-8"))
    hepsi = sorted({m for liste in metinler["ifadeler"].values() for m in liste}
                   | {m for liste in metinler["sutunlar"].values() for m in liste})
    model = yukle(ad, aygit, dtype)
    dt = dtype or MODELLER[ad][2]
    ek = "" if (aygit == "cuda" and dt == MODELLER[ad][2]) else f"_{aygit}_{dt}"
    t0 = time.time()
    v = kodla_liste(model, ad, hepsi).astype(np.float32)
    CIKTI.mkdir(parents=True, exist_ok=True)
    np.savez(CIKTI / f"{ad}_{kume}{ek}.npz", metinler=np.array(hepsi), vektorler=v)
    bilgi = {"model": ad, "kume": kume, "metin_sayisi": len(hepsi), "sure_sn": round(time.time() - t0, 2),
             "aygit": aygit, "dtype": dt, "istem": MODELLER[ad][1], "surumler": surumler(),
             "boyut_mb": round(klasor_boyutu(MODEL_DIZIN / MODELLER[ad][0]), 1)}
    (CIKTI / f"{ad}_{kume}{ek}.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(bilgi, ensure_ascii=False, indent=2))


def klasor_boyutu(yol: Path) -> float:
    return sum(f.stat().st_size for f in yol.rglob("*") if f.is_file()) / 2**20


def gecikme(ad: str, aygit: str, kosul: str, dtype: str | None) -> None:
    import torch
    metinler = json.loads((CIKTI / "metinler_ayar.json").read_text(encoding="utf-8"))
    ifadeler = metinler["ifadeler"]["yuzey"]
    if aygit == "cuda":
        torch.cuda.synchronize()
    t0 = time.perf_counter()
    model = yukle(ad, aygit, dtype)
    yukleme = time.perf_counter() - t0

    def sure(liste: list[str]) -> float:
        t = time.perf_counter()
        kodla_liste(model, ad, liste)
        if aygit == "cuda":
            torch.cuda.synchronize()
        return 1000 * (time.perf_counter() - t)

    for m in ifadeler[:ISINMA]:
        sure([m])
    tek = sorted(sure([m]) for m in ifadeler[ISINMA:])
    tablolar = [sure(liste) for liste in metinler["sutunlar"].values()]
    satir = {"model": ad, "aygit": aygit, "dtype": dtype or MODELLER[ad][2], "kosul": kosul,
             "yukleme_sn": round(yukleme, 1), "tek_ifade_ortanca_ms": round(statistics.median(tek), 1),
             "tek_ifade_p90_ms": round(tek[int(0.9 * (len(tek) - 1))], 1), "ifade_sayisi": len(tek),
             "tablo_sutunlari_ortanca_ms": round(statistics.median(tablolar), 1),
             "tablo_sayisi": len(tablolar), "is_parcacigi": torch.get_num_threads(),
             "tarih": time.strftime("%Y-%m-%d %H:%M"), "surumler": surumler()}
    print(json.dumps(satir, ensure_ascii=False))
    SONUCLAR.mkdir(exist_ok=True)
    with open(SONUCLAR / "embedding_gecikme.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(satir, ensure_ascii=False) + "\n")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("is_", choices=["kontrol", "kodla", "gecikme", "ozet"])
    p.add_argument("model", choices=list(MODELLER))
    p.add_argument("--kume", default="ayar", choices=["ayar", "sinama"])
    p.add_argument("--aygit", default="cuda", choices=["cuda", "cpu"])
    p.add_argument("--dtype", choices=["bfloat16", "float32", "float16"])
    p.add_argument("--kosul", default="gemma_kapali", choices=["gemma_kapali", "gemma_acik"])
    a = p.parse_args()
    if a.is_ == "kontrol":
        return 0 if kontrol(a.model, a.aygit, a.dtype) else 1
    if a.is_ == "kodla":
        kodla(a.model, a.kume, a.aygit, a.dtype)
    elif a.is_ == "gecikme":
        gecikme(a.model, a.aygit, a.kosul, a.dtype)
    elif a.is_ == "ozet":
        for f in sorted((MODEL_DIZIN / MODELLER[a.model][0]).rglob("*")):
            if f.is_file() and f.stat().st_size > 1_000_000:
                print(hashlib.sha256(f.read_bytes()).hexdigest(), f.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
