"""Kilitli küme ölçümünün başlangıç kontrolleri (eval/egitim/kilitli_olcum.py), yalnız uydurma dosyalarla:
kilitli SHA256 (beklenen cevap dosyası kayıtlı olmalı), tablo SHA256, anlamlandırma önbelleği, tablo yolları.
Kontrol tutmazsa ölçüm başlamaz. Hata metinleri dosya, tablo ve komut adı içermez."""
import hashlib

import pytest

from eval.egitim import kilitli_olcum as ko


def _sha(yol):
    return hashlib.sha256(yol.read_bytes()).hexdigest()


@pytest.fixture
def kurulum(tmp_path):
    kilitli = tmp_path / "kilitli"
    kilitli.mkdir()
    for ad, metin in (("kilitli.txt", "x"), ("kilitli_sutunlar.txt", "y"),
                      ("kilitli_beklenen.jsonl", '{"veri": "satis.csv", "komut": "gizli komut", "anlamamali": true}\n')):
        (kilitli / ad).write_text(metin, encoding="utf-8")
    veri = tmp_path / "datasets"
    veri.mkdir()
    for t in ko.TABLOLAR:
        (veri / t).write_text(f"uydurma {t}", encoding="utf-8")
    kayit = {"kilitli": {ko.KILITLI_ONEKI + p.name: _sha(p) for p in kilitli.iterdir()},
             "sistem": {"etiket": "dondurma-4", "dosyalar": {f"eval/datasets/{t}": _sha(veri / t) for t in ko.TABLOLAR}}}
    return kilitli, veri, kayit


@pytest.fixture
def anlam_tam(monkeypatch):
    from eval.egitim import taze4_olcum
    monkeypatch.setattr(taze4_olcum, "anlam_dosyasi_sayisi", lambda tablolar, klasor, profil_al: len(tablolar))


def _metin(hatalar):
    return " ".join(hatalar)


def _gizli_yok(hatalar):
    m = _metin(hatalar)
    assert "gizli komut" not in m and not any(t in m for t in ko.TABLOLAR) and "kilitli.txt" not in m


def test_her_sey_tutuyorsa_hata_yok(kurulum, anlam_tam, tmp_path):
    kilitli, veri, kayit = kurulum
    hatalar, durum = ko.baslangic_kontrolu(kayit, kilitli, veri, tmp_path)
    assert hatalar == []
    assert durum == {"kilitli_sha": "3/3", "tablo_sha": "8/8", "anlamlandirma": "8/8"}


def test_beklenen_dosyasi_kayitsizsa_baslamaz(kurulum, anlam_tam, tmp_path):
    kilitli, veri, kayit = kurulum
    del kayit["kilitli"][ko.KILITLI_ONEKI + ko.KOMUT_DOSYASI]
    hatalar, _ = ko.baslangic_kontrolu(kayit, kilitli, veri, tmp_path)
    assert "kilitli grubunda kayıtlı değil" in _metin(hatalar)


def test_degismis_kilitli_dosya_baslatmaz(kurulum, anlam_tam, tmp_path):
    kilitli, veri, kayit = kurulum
    (kilitli / "kilitli_beklenen.jsonl").write_text("degisti\n", encoding="utf-8")
    hatalar, durum = ko.baslangic_kontrolu(kayit, kilitli, veri, tmp_path)
    assert durum["kilitli_sha"] == "2/3" and "1 farklı, 0 eksik" in _metin(hatalar)
    _gizli_yok(hatalar)


def test_eksik_kilitli_dosya_baslatmaz(kurulum, anlam_tam, tmp_path):
    kilitli, veri, kayit = kurulum
    (kilitli / "kilitli.txt").unlink()
    hatalar, _ = ko.baslangic_kontrolu(kayit, kilitli, veri, tmp_path)
    assert "0 farklı, 1 eksik" in _metin(hatalar)


def test_degismis_tablo_baslatmaz(kurulum, anlam_tam, tmp_path):
    kilitli, veri, kayit = kurulum
    (veri / ko.LORA_DISI[0]).write_text("degisti", encoding="utf-8")
    hatalar, durum = ko.baslangic_kontrolu(kayit, kilitli, veri, tmp_path)
    assert durum["tablo_sha"] == "7/8" and "tablo SHA256" in _metin(hatalar)
    _gizli_yok(hatalar)


def test_tablo_sistem_grubunda_yoksa_baslamaz(kurulum, anlam_tam, tmp_path):
    kilitli, veri, kayit = kurulum
    del kayit["sistem"]["dosyalar"][f"eval/datasets/{ko.DIGER[0]}"]
    hatalar, _ = ko.baslangic_kontrolu(kayit, kilitli, veri, tmp_path)
    assert "1 tablo sistem grubunda kayıtlı değil" in _metin(hatalar)


def test_anlamlandirma_eksikse_baslamaz(kurulum, monkeypatch, tmp_path):
    from eval.egitim import taze4_olcum
    kilitli, veri, kayit = kurulum
    monkeypatch.setattr(taze4_olcum, "anlam_dosyasi_sayisi", lambda tablolar, klasor, profil_al: len(tablolar) - 1)
    hatalar, durum = ko.baslangic_kontrolu(kayit, kilitli, veri, tmp_path)
    assert durum["anlamlandirma"] == "7/8" and "8/8 olmalı" in _metin(hatalar)


def test_tablo_denetimi(tmp_path):
    veri = tmp_path / "datasets"
    coz = lambda v: veri / v       # noqa: E731
    assert ko.tablo_denetimi(["satis.csv", "sentetik_okul.csv"], veri, coz) == []
    hatalar = ko.tablo_denetimi(["satis.csv", "baska_tablo.csv"], veri, coz)
    assert "1/2" in _metin(hatalar) and "baska_tablo" not in _metin(hatalar)


def test_tablo_gruplari():
    assert len(ko.LORA_DISI) == 4 and len(ko.DIGER) == 4 and not set(ko.LORA_DISI) & set(ko.DIGER)


def test_bugun_zorunlu():
    with pytest.raises(SystemExit):
        ko.main([])


def test_bugun_on_kayittaki_tarih_olmali(capsys):
    assert ko.BUGUN.isoformat() == "2026-12-11"
    assert ko.main(["--bugun", "2026-12-12"]) == 2
    assert "2026-12-11" in capsys.readouterr().err
