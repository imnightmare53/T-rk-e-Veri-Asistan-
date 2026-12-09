"""Kilit doğrulayıcı (karar 2026-12-09): taze dosya farkı hatadır, sistem dosyası farkı yalnız bilgidir."""
import pytest

from eval import dondurma_dogrula as dd


@pytest.fixture
def dosyalar(tmp_path, monkeypatch):
    taze = tmp_path / "taze_tur9.jsonl"
    taze.write_text("a\n", encoding="utf-8")
    sistem = tmp_path / "sozluk.json"
    sistem.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(dd, "taze_dosyalari", lambda: {"eval/commands/taze_tur9.jsonl": taze})
    monkeypatch.setattr(dd, "sistem_dosyalari", lambda: {"resources/sozluk.json": sistem})
    kayit = {"taze": {"eval/commands/taze_tur9.jsonl": dd.ozet(taze)},
             "sistem": {"etiket": "dondurma-x", "dosyalar": {"resources/sozluk.json": dd.ozet(sistem)}}}
    return taze, sistem, kayit


def test_hepsi_ayni(dosyalar):
    _, _, kayit = dosyalar
    hata, rapor = dd.dogrula(kayit)
    assert hata == 0 and any("taze dosyalar kilitli" in s for s in rapor)


def test_sistem_farki_yalniz_bilgi(dosyalar):
    _, sistem, kayit = dosyalar
    sistem.write_text('{"yeni": 1}', encoding="utf-8")
    hata, rapor = dd.dogrula(kayit)
    assert hata == 0
    assert any(s.strip().startswith("bilgi") and "resources/sozluk.json" in s for s in rapor)


def test_taze_farki_hata(dosyalar):
    taze, _, kayit = dosyalar
    taze.write_text("b\n", encoding="utf-8")
    hata, rapor = dd.dogrula(kayit)
    assert hata == 1 and any("HATA" in s and "FARKLI" in s for s in rapor)


def test_taze_eksikse_hata(dosyalar, monkeypatch):
    taze, _, kayit = dosyalar
    taze.unlink()
    monkeypatch.setattr(dd, "taze_dosyalari", lambda: {})
    hata, rapor = dd.dogrula(kayit)
    assert hata == 1 and any("EKSİK" in s for s in rapor)


def test_kilitsiz_taze_uyari_hata_degil(dosyalar, tmp_path, monkeypatch):
    taze, _, kayit = dosyalar
    yeni = tmp_path / "taze_tur10.jsonl"
    yeni.write_text("c\n", encoding="utf-8")
    monkeypatch.setattr(dd, "taze_dosyalari", lambda: {"eval/commands/taze_tur9.jsonl": taze,
                                                        "eval/commands/taze_tur10.jsonl": yeni})
    hata, rapor = dd.dogrula(kayit)
    assert hata == 0 and any("KİLİTSİZ" in s and "taze_tur10" in s for s in rapor)


def test_adaptor_kayit_adi(tmp_path, monkeypatch):
    monkeypatch.setattr(dd, "YEREL", tmp_path)
    adaptor = tmp_path / "egitim" / "tam" / "adaptor.gguf"
    adaptor.parent.mkdir(parents=True)
    adaptor.write_bytes(b"x")
    ad = dd.kayit_adi(adaptor)
    assert ad == "~/yerel_modeller/egitim/tam/adaptor.gguf" and dd.yol_coz(ad) == adaptor
