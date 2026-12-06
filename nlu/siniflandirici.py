"""İşlem sınıflandırıcısı (Faz 1e, melez yol; karar 2026-12-06).

Komut metninden işlemi (toplam, ortalama, sayım, ...) tahmin eden küçük bir model: karakter n-gram TF-IDF +
kelime n-gram TF-IDF + lojistik regresyon (scikit-learn). Eğitim kümesi eval/egitim/islem_egitim.jsonl
(eval/egitim/islem_uret.py üretir; geliştirme ve kilitli komutlar eğitimde yoktur).

Sistemdeki yeri (melez): kurallar bir işlem kelimesi bulduysa kural karar verir. Kurallar işlem bulamazsa
(Niyet.kaynak == "varsayilan") ve sınıflandırıcının güveni GUVEN_ESIGI'ni geçerse onun tahmini kullanılır.
B3 baseline'ında ise işlemi her zaman sınıflandırıcı belirler.

Model ilk kullanımda eğitilir (bir saniyeden kısa) ve bellekte tutulur; diske model dosyası yazılmaz, aynı eğitim
dosyası her seferinde aynı modeli verir (sabit random_state).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from nlu.schema import Islem
from ortak.metin import ascii_katla, tr_kucuk_harf

KOK = Path(__file__).resolve().parent.parent
EGITIM = KOK / "eval" / "egitim" / "islem_egitim.jsonl"
GUVEN_ESIGI = 0.6


def _metin(komut: str) -> str:
    """Büyük/küçük harf ve Türkçe karakter farkı modeli bölmesin: 'Ortalama' = 'ortalama' = 'ORTALAMA'."""
    return ascii_katla(tr_kucuk_harf(komut))


def egitim_ornekleri(yol: Path = EGITIM) -> tuple[list[str], list[str]]:
    metinler, etiketler = [], []
    for satir in yol.read_text(encoding="utf-8").splitlines():
        if satir.strip():
            d = json.loads(satir)
            metinler.append(_metin(d["komut"]))
            etiketler.append(d["islem"])
    return metinler, etiketler


@lru_cache(maxsize=1)
def _model():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import FeatureUnion, Pipeline

    if not EGITIM.exists():
        return None
    metinler, etiketler = egitim_ornekleri()
    model = Pipeline([
        ("ozellik", FeatureUnion([
            ("karakter", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2)),
            ("kelime", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True)),
        ])),
        ("sinif", LogisticRegression(max_iter=3000, C=4.0, random_state=0)),
    ])
    model.fit(metinler, etiketler)
    return model


def islem_tahmini(komut: str) -> tuple[Islem, float] | None:
    """(en olası işlem, olasılığı). Eğitim dosyası yoksa None."""
    model = _model()
    if model is None:
        return None
    olasiliklar = model.predict_proba([_metin(komut)])[0]
    i = int(olasiliklar.argmax())
    return Islem(model.classes_[i]), float(olasiliklar[i])
