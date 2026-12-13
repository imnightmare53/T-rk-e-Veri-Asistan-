"""Bilge'nin ön kayıttaki kimliği: eval/bilge_kimlik.json (dondurma-5'ten önce, bir kez).

    .venv\\Scripts\\python -m eval.bilge_kimlik            # denetle ve yaz
    .venv\\Scripts\\python -m eval.bilge_kimlik --denetle  # yalnız denetle (dosya yazılmaz)

1. Arşivin (Bilge-embedding-1B.tar) SHA-256'sı kayıtlı değerle (licenses/bilge/README.md: 8f270631…2d88) aynı mı?
2. Arşivin içindeki her dosyanın SHA-256'sı (arşiv açılmadan, akışla) model klasöründeki dosyayla aynı mı?
   Klasörde arşivde olmayan dosya ya da tersi varsa hata.
3. Aynıysa: dosya listesi + deneydeki ayarlar (aygıt, dtype, istem, toplu, boyut, iş parçacığı) + deneydeki sürümler
   (models/embedding/bilge_sinama_cpu_float32.json) eval/bilge_kimlik.json'a yazılır. Ölçüm betiği ve gidiş-dönüş
   betiği sunucunun /saglik kimliğini bununla karşılaştırır (nlu.bilge_istemci.kimlik_farklari).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tarfile
from pathlib import Path

from nlu.bilge_istemci import BEKLENEN_KIMLIK
from nlu.bilge_sunucu import IS_PARCACIGI, MODEL_ADI, MODEL_DIZIN, STS, TOPLU, dosya_sha256, klasor_sha256

KOK = Path(__file__).resolve().parents[1]
ARSIV = MODEL_DIZIN.parent / f"{MODEL_ADI}.tar"
ARSIV_SHA256 = "8f270631e16abb8292fbee70e6e9d7f0b654f5496274f3d35c7646fc62772d88"
DENEY_BILGISI = KOK / "models" / "embedding" / "bilge_sinama_cpu_float32.json"
BOYUT = 2048                                   # config.json hidden_size; 1_Pooling word_embedding_dimension


def arsiv_ici_sha256(arsiv: Path) -> dict[str, str]:
    """Arşivdeki dosyalar; yol arşivin kök klasörüne göre ('Bilge-embedding-1B/' öneki atılır)."""
    sonuc = {}
    with tarfile.open(arsiv) as t:
        for uye in t:
            if not uye.isfile():
                continue
            parcalar = Path(uye.name).parts
            yol = "/".join(parcalar[1:] if parcalar[0] == MODEL_ADI else parcalar)
            h, f = hashlib.sha256(), t.extractfile(uye)
            while blok := f.read(2 ** 22):
                h.update(blok)
            sonuc[yol] = h.hexdigest()
    return sonuc


def kimlik_olustur(sha: dict[str, str], surumler: dict[str, str]) -> dict:
    return {
        "aciklama": "Bilge'nin ön kayıttaki kimliği (dondurma-5). Üreten: python -m eval.bilge_kimlik.",
        "model": MODEL_ADI, "aygit": "cpu", "dtype": "float32", "havuzlama": "mean", "normalize": True,
        "istem": STS, "toplu": TOPLU, "boyut": BOYUT,
        "torch_is_parcacigi": IS_PARCACIGI, "torch_arasi_is_parcacigi": IS_PARCACIGI,
        "is_parcacigi_kaynagi": "deneyde ayarlanmadı; eğitim ortamının varsayılanı (torch.get_num_threads() = 8, "
                                "get_num_interop_threads() = 8; OMP_NUM_THREADS ve MKL_NUM_THREADS tanımsız), "
                                "2026-12-13'te okundu",
        "surumler": {k: surumler[k] for k in ("torch", "transformers", "sentence_transformers")},
        "surum_kaynagi": "models/embedding/bilge_sinama_cpu_float32.json (deneyin CPU float32 vektörleri)",
        "arsiv": ARSIV.name, "arsiv_sha256": ARSIV_SHA256,
        "sha256": sha,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--denetle", action="store_true", help="yalnız denetle, dosya yazma")
    a = ap.parse_args(argv)
    print(f"1. Arşiv: {ARSIV}")
    arsiv_sha = dosya_sha256(ARSIV)
    if arsiv_sha != ARSIV_SHA256:
        print(f"   FARKLI: {arsiv_sha} (kayıtlı {ARSIV_SHA256})")
        return 1
    print("   SHA-256 kayıtlı değerle aynı")
    print("2. Arşivin içi ile model klasörü")
    ic, klasor = arsiv_ici_sha256(ARSIV), klasor_sha256(MODEL_DIZIN)
    farklar = sorted(d for d in set(ic) | set(klasor) if ic.get(d) != klasor.get(d))
    for d in farklar:
        print(f"   FARKLI: {d}: arşiv {ic.get(d, 'yok')[:12]}, klasör {klasor.get(d, 'yok')[:12]}")
    if farklar:
        return 1
    print(f"   {len(ic)} dosyanın hepsi aynı")
    kimlik = kimlik_olustur(ic, json.loads(DENEY_BILGISI.read_text(encoding="utf-8"))["surumler"])
    if a.denetle:
        if not BEKLENEN_KIMLIK.exists():
            print(f"3. {BEKLENEN_KIMLIK.name} yok")
            return 1
        ayni = json.loads(BEKLENEN_KIMLIK.read_text(encoding="utf-8")) == kimlik
        print(f"3. {BEKLENEN_KIMLIK.name}: {'aynı' if ayni else 'FARKLI'}")
        return 0 if ayni else 1
    BEKLENEN_KIMLIK.write_text(json.dumps(kimlik, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"3. Yazıldı: {BEKLENEN_KIMLIK.relative_to(KOK)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
