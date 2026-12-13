"""taze_tur5 mühürü: iki satır bitmeden hiçbir ara sonuç yazılmaz; en fazla 3 deneme (S1, 2026-12-13)."""
from __future__ import annotations

import io
import re

import pytest

from eval.taze5_muhur import DenemeDefteri, DenemeSiniri, MuhurluOlcum, OlcumGecersiz, olc
from nlu.bilge_istemci import BilgeHatasi

TOPLAM = 4
ILERLEME = re.compile(r"^\[(K|K\+Bilge)\] \d+/\d+$")


class Puanlayici:
    def __init__(self):
        self.cagri = 0

    def __call__(self, cevaplar):
        self.cagri += 1
        return {s: sum(c == "doğru" for c in l) for s, l in cevaplar.items()}


def _satir(hata_sirasi=None, hata=None):
    def calistir(kaydet):
        for i in range(1, TOPLAM + 1):
            if i == hata_sirasi:
                raise hata
            kaydet(i, "doğru" if i % 2 else "yanlış")
    return calistir


@pytest.fixture
def ortam(tmp_path):
    dondurma = tmp_path / "DONDURMA.md"
    dondurma.write_text("# Dondurma\n\nönceki metin\n", encoding="utf-8")
    return {"defter": DenemeDefteri(tmp_path / "denemeler.jsonl", dondurma), "dondurma": dondurma,
            "raporlar": [], "ilerleme": io.StringIO(), "dosyalar": tmp_path}


def _olc(ortam, satirlar, puanlayici):
    return olc(satirlar, TOPLAM, puanlayici, ortam["raporlar"].append, ortam["defter"], ilerleme=ortam["ilerleme"])


def test_muhur_iki_satir_bitmeden_acilmaz():
    m = MuhurluOlcum(TOPLAM, ilerleme=io.StringIO())
    p = Puanlayici()
    for i in range(1, TOPLAM + 1):
        m.kaydet("K", i, "doğru")
    m.satir_bitti("K")
    with pytest.raises(RuntimeError, match="mühür kapalı"):
        m.puanla(p)
    assert p.cagri == 0


def test_eksik_satir_bitmis_sayilmaz():
    m = MuhurluOlcum(TOPLAM, ilerleme=io.StringIO())
    m.kaydet("K", 1, "x")
    with pytest.raises(OlcumGecersiz):
        m.satir_bitti("K")


def test_ayni_komut_iki_kez_kaydedilmez():
    m = MuhurluOlcum(TOPLAM, ilerleme=io.StringIO())
    m.kaydet("K", 1, "x")
    with pytest.raises(RuntimeError):
        m.kaydet("K", 1, "y")


def test_basarili_olcum_puanlama_sonda_bir_kez(ortam):
    p = Puanlayici()
    sonuc = _olc(ortam, {"K": _satir(), "K+Bilge": _satir()}, p)
    assert sonuc == {"K": 2, "K+Bilge": 2} and p.cagri == 1 and len(ortam["raporlar"]) == 1
    assert "Deneme 1: bitti" in ortam["dondurma"].read_text(encoding="utf-8")
    assert "tamamlandı" in ortam["dondurma"].read_text(encoding="utf-8")


def test_ikinci_satirda_bilge_hatasi_hicbir_sonuc_yazmaz(ortam, capsys):
    p = Puanlayici()
    sonuc = _olc(ortam, {"K": _satir(), "K+Bilge": _satir(3, BilgeHatasi("/kodla: zaman aşımı"))}, p)
    assert sonuc is None and p.cagri == 0
    (rapor,) = ortam["raporlar"]
    assert "GEÇERSİZ" in rapor and "zaman aşımı" in rapor and "satır K+Bilge, komut 2" in rapor
    assert "doğru" not in rapor and not re.search(r"\b\d+/\d+\b", rapor)
    # ekrana ve günlüğe yalnız ilerleme: doğru/yanlış, sayım ya da metrik yok
    satirlar = ortam["ilerleme"].getvalue().splitlines()
    assert satirlar and all(ILERLEME.match(s) for s in satirlar)
    cikti = capsys.readouterr()
    assert cikti.out == "" and cikti.err == ""
    # mühür diske hiçbir cevap yazmadı: yalnız defter ve DONDURMA.md
    assert sorted(p.name for p in ortam["dosyalar"].iterdir()) == ["DONDURMA.md", "denemeler.jsonl"]
    metin = ortam["dondurma"].read_text(encoding="utf-8")
    assert "Deneme 1: başladı" in metin and "Deneme 1: bitti" in metin and "GEÇERSİZ: BilgeHatasi" in metin
    assert metin.startswith("# Dondurma\n\nönceki metin\n")


def test_birinci_satirda_hata_ikinci_satir_calismaz(ortam):
    p, ikinci = Puanlayici(), []
    _olc(ortam, {"K": _satir(2, OlcumGecersiz("bellek eşiği")), "K+Bilge": lambda k: ikinci.append(1)}, p)
    assert ikinci == [] and p.cagri == 0


def test_baska_hatanin_iletisi_yazilmaz(ortam):
    _olc(ortam, {"K": _satir(1, KeyError("Hastanın yaş ortalaması")), "K+Bilge": _satir()}, Puanlayici())
    metin = ortam["raporlar"][0] + ortam["dondurma"].read_text(encoding="utf-8")
    assert "KeyError" in metin and "Hastanın" not in metin


def test_ctrl_c_gecersiz_sayilir_ve_yukari_iletilir(ortam):
    with pytest.raises(KeyboardInterrupt):
        _olc(ortam, {"K": _satir(2, KeyboardInterrupt()), "K+Bilge": _satir()}, Puanlayici())
    assert "kullanıcı durdurdu" in ortam["dondurma"].read_text(encoding="utf-8")


def test_en_fazla_uc_deneme(ortam):
    for _ in range(3):
        _olc(ortam, {"K": _satir(1, BilgeHatasi("bağlantı")), "K+Bilge": _satir()}, Puanlayici())
    p = Puanlayici()
    with pytest.raises(DenemeSiniri):
        _olc(ortam, {"K": _satir(), "K+Bilge": _satir()}, p)
    assert p.cagri == 0
    metin = ortam["dondurma"].read_text(encoding="utf-8")
    assert metin.count("başladı") == 3 and metin.count("GEÇERSİZ") == 3 and "Deneme 4" not in metin


def test_bitmemis_deneme_de_sayilir(ortam):
    ortam["defter"].baslat()                         # bitiş satırı yok (elektrik kesildi)
    assert ortam["defter"].deneme_sayisi() == 1
    _olc(ortam, {"K": _satir(), "K+Bilge": _satir()}, Puanlayici())
    assert "Deneme 2: bitti" in ortam["dondurma"].read_text(encoding="utf-8")



def test_anlamlandirma_kaydi_ad_ve_sha_icerik_yok(ortam):
    d = ortam["defter"]
    assert d.anlamlandirma_kaydi() is None
    d.anlamlandirma_kaydet(1, {"b.json": "22", "a.json": "11"})
    d.anlamlandirma_kaydet(2, {"a.json": "11"})
    assert d.anlamlandirma_kaydi() == {"a.json": "11"}
    metin = ortam["dondurma"].read_text(encoding="utf-8")
    assert "- Deneme 1: sütun anlamlandırma dosyaları (2): `a.json` 11, `b.json` 22" in metin
    assert d.deneme_sayisi() == 0                       # kayıt deneme sayılmaz
