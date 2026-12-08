"""Etiketli örnek komutların şemaya uygun olduğunu doğrular."""
import json
from pathlib import Path

import pytest

from nlu.schema import AnalizPlani

KOK = Path(__file__).resolve().parent.parent
DOSYALAR = sorted(p for p in (KOK / "eval" / "commands").glob("*.jsonl") if not p.name.startswith("sutun_eslesme"))
SUTUN_DOSYALARI = sorted((KOK / "eval" / "commands").glob("sutun_eslesme_*.jsonl"))
TURLER = {"kontrol", "esanlam", "yakin_kavram", "aciklama", "kisaltma", "ingilizce", "tek_olcu", "belirsiz",
          "tuzak", "negatif"}


@pytest.mark.parametrize("dosya", DOSYALAR, ids=lambda p: p.name)
def test_komut_dosyasi_gecerli(dosya):
    for satir in dosya.read_text(encoding="utf-8").splitlines():
        if not satir.strip() or satir.lstrip().startswith("//"):   # yorum (ornekleri_oku gibi)
            continue
        kayit = json.loads(satir)
        assert (KOK / "eval" / "datasets" / kayit["veri"]).exists()
        if kayit.get("anlamamali"):
            assert "beklenen_plan" not in kayit, f"Anlamamalı komutun planı olmaz: {kayit['komut']}"
            continue
        AnalizPlani.from_dict(kayit["beklenen_plan"])
        alternatifler = kayit.get("alternatif_planlar", [])
        if alternatifler:
            assert kayit["belirsiz"], f"Alternatif planı olan komut belirsiz işaretlenmeli: {kayit['komut']}"
        for plan in alternatifler:
            AnalizPlani.from_dict(plan)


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
