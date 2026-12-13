"""K satırı etkilenmedi: model yokken 116 geliştirme komutunun kural sonuçları column_matcher değişikliğinden önce
alınan izle birebir aynı (kullanıcı kararı K2, 2026-12-13; eval/k_kural_planlari_sha256.json)."""
import json

import pytest

from eval import k_kural_referansi as r


def test_referans_dosyasi():
    ref = json.loads(r.REFERANS.read_text(encoding="utf-8"))
    assert ref["komut"] == len(ref["izler"]) == 116 and set(ref["dosyalar"]) == {"tur1", "taze_tur3"}
    assert ref["kod"].startswith("9d2dc892")            # column_matcher değişikliğinden önceki commit


def test_k_kural_sonuclari_degismedi_tur1():
    """Her ortamda çalışır (tur1 depoda): referansın ilk 47 izi. taze_tur3 kısmı pytest'te görünmez (conftest taze
    klasörünü gizler); 116'nın tamamı `python -m eval.k_kural_referansi` ve K2 denemesinin 1. adımıyla denetlenir."""
    ref = json.loads(r.REFERANS.read_text(encoding="utf-8"))
    dosyalar, izler = r.kural_izleri(yalniz=("tur1",))
    assert dosyalar["tur1"] == ref["dosyalar"]["tur1"] and len(izler) == 47
    assert izler == ref["izler"][:47]


def test_k_kural_sonuclari_degismedi():
    if not all(y.exists() for _, y, _ in r.kumeler()):
        pytest.skip("taze_tur3 dosyası bu makinede yok")
    ref = json.loads(r.REFERANS.read_text(encoding="utf-8"))
    dosyalar, izler = r.kural_izleri()
    ayni, farkli, sorunlar = r.karsilastir(dosyalar, izler, ref)
    assert sorunlar == [] and (ayni, farkli) == (116, 0)
