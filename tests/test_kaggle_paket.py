"""Kaggle yükleme denetimi sızıntıyı yakalamalı; eğitim betiğinin kısa istemi projedekiyle aynı olmalı."""
import json
import re
import zipfile
from pathlib import Path

from eval.egitim.kaggle_paket import denetle, parcalar
from nlu.yerel_model import KISA_SISTEM


def _ornek(komut, sistem=KISA_SISTEM, veri="satis.csv"):
    return {"veri": veri, "messages": [{"role": "system", "content": sistem},
                                       {"role": "user", "content": f"Tablo: {veri}\nKomut: {komut}\n\nX"},
                                       {"role": "assistant", "content": "{}"}]}


def _zip(tmp_path, adlar=("nlu/a.py", "eval/datasets/ayakkabi.csv")):
    z = tmp_path / "kod.zip"
    with zipfile.ZipFile(z, "w") as f:
        for a in adlar:
            f.writestr(a, a)
    return z


def test_temiz_paket(tmp_path):
    sayi, hatalar = denetle([_ornek("bölgelere göre satış")], [_ornek("x", veri="ayakkabi.csv")], _zip(tmp_path),
                            KISA_SISTEM, {"gizli bir komut metni"}, [])
    assert hatalar == [] and sayi["tam_eslesme"] == 0


def test_sizinti_yakalanir(tmp_path):
    gizli = {"gizli bir komut metni"}
    _, h = denetle([_ornek("Gizli  bir KOMUT metni")], [], _zip(tmp_path), KISA_SISTEM, gizli, [])
    assert any("taze/kilitli" in x for x in h)
    assert all("gizli bir" not in x for x in h)              # içerik yazılmaz
    _, h = denetle([_ornek("a")], [], _zip(tmp_path, ("eval/datasets/kilitli_x.csv",)), KISA_SISTEM, set(), [])
    assert any("yasak" in x for x in h)
    _, h = denetle([_ornek("a", veri="sentetik_okul.csv")], [], _zip(tmp_path), KISA_SISTEM, set(), [])
    assert any("ihtiyat" in x for x in h)
    _, h = denetle([_ornek("a", sistem="uzun sistem")], [], _zip(tmp_path), KISA_SISTEM, set(), [])
    assert any("kısa istem" in x for x in h)
    taze = tmp_path / "t.csv"
    taze.write_bytes(b"nlu/a.py")
    _, h = denetle([_ornek("a")], [], _zip(tmp_path), KISA_SISTEM, set(), [taze])
    assert any("taze veri" in x for x in h)


def test_satir_parcalari():
    assert "en çok satan ürün" in parcalar("12) En çok satan ürün | satis.csv")


def test_egitim_betiginin_kisa_istemi_ayni():
    metin = (Path(__file__).parents[1] / "eval/egitim/lora_egit.py").read_text(encoding="utf-8")
    assert re.search(r'^KISA_SISTEM = "(.*)"$', metin, re.M).group(1) == KISA_SISTEM
