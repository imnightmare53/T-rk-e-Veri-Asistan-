"""Anlam modeli: hazır kelime vektörleri (model2vec) ve KeNet ile uyarlanmış (retrofitting) hâli.

Retrofitting (Faruqui vd., 2015, "Retrofitting Word Vectors to Semantic Lexicons"):
hazır vektörleri, eş anlamlılar sözlüğündeki komşularına yaklaştırır, ama özgün vektörden de uzaklaştırmaz:

    q_i  <-  (α · q̂_i  +  Σ_j β_ij · q_j) / (α + Σ_j β_ij)          (10 yineleme)

    q̂_i : kelimenin hazır modeldeki vektörü (sabit çapa: modelin genel bilgisi korunur)
    q_j : sözlükteki komşuları (aynı kümedeki eş anlamlılar; istenirse aynı üst kavramı paylaşanlar)
    β_ij: 1 / komşu sayısı (eş anlam), kardeşlerde ayrıca KARDES_AGIRLIK ile çarpılır

Ablasyon seçenekleri (ROADMAP 1b+, kararlar 1c ve 2c):
    guvenli=True  : çok anlamlı kelimeler (ANLAM_SINIRI'ndan fazla anlamı olan) sözlük ilişkilerine katılmaz
                    ("adet" ~ "regl", "no" ~ "nobelyum" çekimini önlemek için)
    kardes=True   : aynı üst kavramı paylaşan kelimeler de (düşük ağırlıkla) komşu sayılır (ücret, maaş)
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from scipy import sparse

from eval.anlam.kenet import kenet

KOK = Path(__file__).resolve().parents[2]
MODEL_KLASORU = KOK / "models"
TEMEL_MODEL = "minishlab/potion-multilingual-128M"

ALFA = 1.0
YINELEME = 10
ANLAM_SINIRI = 3
KARDES_AGIRLIK = 0.5
EN_COK_KARDES = 50          # üst kavramı çok kalabalık olan kelimelerde (ör. "insan") kardeşler gürültü olur


def temel_model():
    os.environ.setdefault("HF_HOME", str(MODEL_KLASORU / "hf"))
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    from model2vec import StaticModel
    return StaticModel.from_pretrained(TEMEL_MODEL)


def _normal(m: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(m, axis=-1, keepdims=True)
    return m / np.where(n == 0, 1, n)


class AnlamModeli:
    """İfadeyi vektöre çevirir. tablo (uyarlanmış kelime vektörleri) varsa önce ona bakar.

    temel=None: yalnız tablo ("küçük model"). Tabloda olmayan kelimenin vektörü sıfırdır (bilinmiyor);
    ifadenin vektörü bilinen kelimelerin ortalamasıdır, hiçbiri bilinmiyorsa sıfır (benzerlik 0, kanıt yok).
    boyut_mb: modelin diskte kapladığı yer (deney tablosunda raporlanır)."""

    def __init__(self, temel, tablo: dict[str, np.ndarray] | None = None, ad: str = "hazır",
                 boyut_mb: float = 0.0):
        self.temel = temel
        self.tablo = tablo or {}
        self.ad = ad
        self.boyut_mb = boyut_mb
        self._onbellek: dict[str, np.ndarray] = {}
        self._sifir = np.zeros(next(iter(self.tablo.values())).shape if self.tablo else 1, dtype=np.float32)

    def _kelime(self, k: str) -> np.ndarray:
        if k in self.tablo:
            return self.tablo[k]
        if self.temel is None:
            return self._sifir
        if k not in self._onbellek:
            self._onbellek[k] = _normal(self.temel.encode([k])[0])
        return self._onbellek[k]

    def vektor(self, ifade: str) -> np.ndarray:
        ifade = " ".join(ifade.split())
        if not self.tablo:
            return self._kelime(ifade)                     # hazır model: ifadeyi bütün olarak kodlar
        if ifade in self.tablo:                            # çok kelimeli sözlük girdisi: "ara sınav"
            return self.tablo[ifade]
        bilinen = [v for v in (self._kelime(k) for k in ifade.split()) if v.any()]
        return _normal(np.mean(bilinen, axis=0)) if bilinen else self._sifir

    def benzerlik(self, a: str, b: str) -> float:
        return float(self.vektor(a) @ self.vektor(b))


def _komsuluk(kelimeler: list[str], guvenli: bool, kardes: bool) -> sparse.csr_matrix:
    kn = kenet()
    sira = {k: i for i, k in enumerate(kelimeler)}
    uygun = {k for k in kelimeler if not guvenli or kn.anlam_sayisi(k) <= ANLAM_SINIRI}
    satir, sutun, agirlik = [], [], []
    for k in uygun:
        i = sira[k]
        esler = [e for e in kn.esanlamlar(k) if e in uygun]
        for e in esler:
            satir.append(i); sutun.append(sira[e]); agirlik.append(1.0 / len(esler))
        if kardes:
            kardesler = [e for e in kn.kardesler(k) if e in uygun]
            if 0 < len(kardesler) <= EN_COK_KARDES:
                for e in kardesler:
                    satir.append(i); sutun.append(sira[e]); agirlik.append(KARDES_AGIRLIK / len(kardesler))
    n = len(kelimeler)
    return sparse.csr_matrix((agirlik, (satir, sutun)), shape=(n, n))


def _klasor_boyutu(yol: Path) -> float:
    return sum(f.stat().st_size for f in yol.rglob("*") if f.is_file()) / 2**20


def hazir_model(temel) -> AnlamModeli:
    hf = MODEL_KLASORU / "hf" / "hub" / ("models--" + TEMEL_MODEL.replace("/", "--"))
    return AnlamModeli(temel, ad="hazır", boyut_mb=_klasor_boyutu(hf))


def kucuk_model(temel, guvenli: bool = False, kardes: bool = False) -> AnlamModeli:
    """Yalnız uyarlanmış Türkçe kelime tablosu, float16; hazır modele hiç başvurmaz."""
    buyuk = uyarla(temel, guvenli, kardes)
    dosya = MODEL_KLASORU / f"kucuk_g{int(guvenli)}_k{int(kardes)}.npz"
    if not dosya.exists():
        kelimeler = list(buyuk.tablo)
        np.savez_compressed(dosya, kelimeler=np.array(kelimeler),
                            vektorler=np.stack([buyuk.tablo[k] for k in kelimeler]).astype(np.float16))
    veri = np.load(dosya, allow_pickle=False)
    tablo = {k: v.astype(np.float32) for k, v in zip(veri["kelimeler"], veri["vektorler"])}
    return AnlamModeli(None, tablo, ad="küçük", boyut_mb=dosya.stat().st_size / 2**20)


def uyarla(temel, guvenli: bool = False, kardes: bool = False) -> AnlamModeli:
    """KeNet kelimelerini hazır modelle kodlar ve retrofitting uygular. Sonuç models/ altında saklanır."""
    ad = "uyarlanmış" + ("+güvenli" if guvenli else "") + ("+kardeş" if kardes else "")
    dosya = MODEL_KLASORU / f"retro_g{int(guvenli)}_k{int(kardes)}.npz"
    kelimeler = sorted(kenet().kelime_kumeleri)
    if dosya.exists():
        veri = np.load(dosya, allow_pickle=False)
        if list(veri["kelimeler"]) == kelimeler:
            return AnlamModeli(temel, dict(zip(kelimeler, veri["vektorler"])), ad, _boyut(dosya))
    q_hat = _normal(temel.encode(kelimeler).astype(np.float32))
    a = _komsuluk(kelimeler, guvenli, kardes)
    derece = np.asarray(a.sum(axis=1)).ravel()[:, None]
    q = q_hat.copy()
    for _ in range(YINELEME):
        q = (ALFA * q_hat + a @ q) / (ALFA + derece)
    q = _normal(q).astype(np.float32)
    MODEL_KLASORU.mkdir(exist_ok=True)
    np.savez(dosya, kelimeler=np.array(kelimeler), vektorler=q)
    return AnlamModeli(temel, dict(zip(kelimeler, q)), ad, _boyut(dosya))


def _boyut(retro_dosyasi: Path) -> float:
    """Uyarlanmış tablo + yedek olarak kullanılan hazır model."""
    hf = MODEL_KLASORU / "hf" / "hub" / ("models--" + TEMEL_MODEL.replace("/", "--"))
    return retro_dosyasi.stat().st_size / 2**20 + _klasor_boyutu(hf)
