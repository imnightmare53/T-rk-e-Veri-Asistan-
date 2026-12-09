"""Etiketli örnek komutların şemaya uygun olduğunu doğrular."""
import json
from pathlib import Path

import pytest

from eval.komut_denetimi import UYARI_TURLERI, satir_hatalari
from nlu.schema import AnalizPlani

KOK = Path(__file__).resolve().parent.parent
DOSYALAR = sorted(p for p in (KOK / "eval" / "commands").glob("*.jsonl")
                  if not p.name.startswith("sutun_eslesme") and "taze" not in p.name and "kilitli" not in p.name)
SUTUN_DOSYALARI = sorted((KOK / "eval" / "commands").glob("sutun_eslesme_*.jsonl"))
TURLER = {"kontrol", "esanlam", "yakin_kavram", "aciklama", "kisaltma", "ingilizce", "tek_olcu", "belirsiz",
          "tuzak", "negatif"}


@pytest.mark.parametrize("dosya", DOSYALAR, ids=lambda p: p.name)
def test_komut_dosyasi_gecerli(dosya):
    """Hata yalnız satır numarası ve türüyle bildirilir (içerik yazdırılmaz; eval/komut_denetimi.py)."""
    assert [h for h in satir_hatalari(dosya) if h[1] not in UYARI_TURLERI] == []


def test_testler_taze_klasorunu_okumaz():
    """Karar 2026-12-09: conftest taze klasörünü var olmayan bir yere çevirir."""
    from eval import taze_klasoru
    assert not taze_klasoru.TAZE_KLASORU.exists() and taze_klasoru.taze_dosyalari() == {}
    assert not any(gizli in p.name for p in DOSYALAR for gizli in ("taze", "kilitli"))


@pytest.mark.parametrize("dosya", SUTUN_DOSYALARI, ids=lambda p: p.name)
def test_sutun_eslesme_dosyasi_gecerli(dosya):
    """Sütun eşleştirme deneyi örnekleri: beklenen sütunlar tabloda gerçekten var, tür ve küme geçerli."""
    from data.loader import yukle
    from data.reshape import duzenle

    sutunlar: dict[str, set] = {}
    gorulen = set()
    for satir in dosya.read_text(encoding="utf-8").splitlines():
        k = json.loads(satir)
        if k["veri"] not in sutunlar:
            sutunlar[k["veri"]] = set(duzenle(yukle(KOK / "eval" / "datasets" / k["veri"]).df).df.columns)
        assert set(k["beklenen"]) <= sutunlar[k["veri"]], k
        assert k["tur"] in TURLER and k["kume"] in ("ayar", "sinama"), k
        assert (k["tur"] in ("negatif", "tuzak")) == (not k["beklenen"]), k
        assert (k["veri"], k["ifade"]) not in gorulen, k
        gorulen.add((k["veri"], k["ifade"]))
