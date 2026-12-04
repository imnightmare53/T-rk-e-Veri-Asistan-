"""Etiketli örnek komutların şemaya uygun olduğunu doğrular."""
import json
from pathlib import Path

import pytest

from nlu.schema import AnalizPlani

KOK = Path(__file__).resolve().parent.parent
DOSYALAR = sorted((KOK / "eval" / "commands").glob("*.jsonl"))


@pytest.mark.parametrize("dosya", DOSYALAR, ids=lambda p: p.name)
def test_komut_dosyasi_gecerli(dosya):
    for satir in dosya.read_text(encoding="utf-8").splitlines():
        if not satir.strip():
            continue
        kayit = json.loads(satir)
        assert (KOK / "eval" / "datasets" / kayit["veri"]).exists()
        AnalizPlani.from_dict(kayit["beklenen_plan"])
        alternatifler = kayit.get("alternatif_planlar", [])
        if alternatifler:
            assert kayit["belirsiz"], f"Alternatif planı olan komut belirsiz işaretlenmeli: {kayit['komut']}"
        for plan in alternatifler:
            AnalizPlani.from_dict(plan)
