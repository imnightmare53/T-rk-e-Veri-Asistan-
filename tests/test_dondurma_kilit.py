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


def test_taze_klasoru_ad_ile_bulunur(tmp_path, monkeypatch):
    """Taze dosyalar proje dışındadır (karar 2026-12-09): kayıt adı ~/taze_testler/<ad>, veri adıyla bulunur."""
    from eval import taze_klasoru as tk
    (tmp_path / "alt").mkdir()
    veri = tmp_path / "alt" / "x_taze_veri.csv"
    veri.write_text("a\n1\n", encoding="utf-8")
    komut = tmp_path / "taze_tur9.jsonl"
    komut.write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr(tk, "TAZE_KLASORU", tmp_path)
    assert tk.taze_dosyalari() == {"~/taze_testler/taze_tur9.jsonl": komut,
                                   "~/taze_testler/x_taze_veri.csv": veri}
    assert tk.veri_yolu(tmp_path / "yok", "taze/x_taze_veri.csv") == veri
    monkeypatch.setattr(dd, "_klasordeki_taze", tk.taze_dosyalari)
    assert dd.yol_coz("~/taze_testler/x_taze_veri.csv") == veri


def test_taze_klasoru_ad_ile_bulunur(tmp_path, monkeypatch):
    """Taze dosyalar proje dışındadır (karar 2026-12-09): kayıt adı ~/taze_testler/<ad>, veri adıyla bulunur."""
    from eval import taze_klasoru as tk
    (tmp_path / "alt").mkdir()
    veri = tmp_path / "alt" / "x_taze_veri.csv"
    veri.write_text("a\n1\n", encoding="utf-8")
    komut = tmp_path / "taze_tur9.jsonl"
    komut.write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr(tk, "TAZE_KLASORU", tmp_path)
    assert tk.taze_dosyalari() == {"~/taze_testler/taze_tur9.jsonl": komut,
                                   "~/taze_testler/x_taze_veri.csv": veri}
    assert tk.veri_yolu(tmp_path / "yok", "taze/x_taze_veri.csv") == veri
    monkeypatch.setattr(dd, "_klasordeki_taze", tk.taze_dosyalari)
    assert dd.yol_coz("~/taze_testler/x_taze_veri.csv") == veri


def test_taze_ciktisi_proje_icine_yazilmaz(tmp_path):
    """Karar 2026-12-09: taze / kilitli girdinin ayrıntılı çıktısı (komut başına sonuç, model kaydı) proje dışına."""
    from eval import taze_klasoru as tk
    from eval.taze_tur import main as taze
    d = tmp_path / "taze_tur9.jsonl"
    d.write_text("", encoding="utf-8")
    assert tk.cikti_denetle([d], [tk.KOK / "eval" / "results" / "x"]) is not None
    assert tk.cikti_denetle([d], [tmp_path / "sonuc"]) is None
    assert tk.cikti_denetle([tk.KOK / "eval" / "commands" / "gelistirme_elle.jsonl"],
                            [tk.KOK / "eval" / "results" / "x"]) is None
    assert taze([str(d), "--taze-tur", "--klasor", str(tk.KOK / "eval" / "results" / "yasak")]) == 2
    assert not (tk.KOK / "eval" / "results" / "yasak").exists()


def test_kilitli_ve_sonuc_klasoru_proje_disindan(tmp_path, monkeypatch):
    import json
    from eval import taze_klasoru as tk
    from pathlib import Path
    from eval.taze_tur import taban_karsilastir
    monkeypatch.setattr(tk, "TAZE_KLASORU", tmp_path)
    monkeypatch.setattr(tk, "KILITLI_KLASORU", tmp_path / "kilitli")
    monkeypatch.setattr(tk, "SONUC_KLASORU", tmp_path / "sonuclar")
    (tmp_path / "kilitli").mkdir()
    (tmp_path / "kilitli" / "ornek_kume.jsonl").write_text("", encoding="utf-8")
    assert tk.komut_yolu(Path("eval/commands/ornek_kume.jsonl")) == tmp_path / "kilitli" / "ornek_kume.jsonl"
    eski = tmp_path / "sonuclar" / "2026-01-01_taban"
    eski.mkdir(parents=True)
    satir = lambda i, d: {"veri": "v.csv", "satir": i, "anlamamali": False,
                          "**kademeli (ana)**": {"ilk": d, "ilk2": d}}
    (eski / "komutlar.jsonl").write_text("\n".join(json.dumps(satir(i, i < 2)) for i in range(4)), encoding="utf-8")
    assert tk.sonuc_yolu(Path("2026-01-01_taban")) == eski
    metin = taban_karsilastir(eski / "komutlar.jsonl", [satir(i, i < 3) for i in range(4)])
    assert "ortak 4 komut" in metin and "ilk: yalnız yeni doğru 1, yalnız eski doğru 0" in metin


def test_kilitli_grup_ayri_ve_plan_bekler(tmp_path, monkeypatch):
    from eval import dondurma_dogrula as dd
    k = tmp_path / "kilitli"
    k.mkdir()
    for ad in ("kilitli.txt", "kilitli_sutunlar.txt", "kilitli_plan.csv"):
        (k / ad).write_text("x", encoding="utf-8")
    monkeypatch.setattr(dd, "KILITLI_KLASORU", k)
    monkeypatch.setattr(dd, "taze_dosyalari", lambda: {})
    monkeypatch.setattr(dd, "sistem_dosyalari", lambda: {})
    ekli = dd.kilitli_dosyalari()
    assert sorted(p.name for p in ekli.values()) == ["kilitli.txt", "kilitli_sutunlar.txt"]   # plan henüz değil
    kayit = {"taze": {}, "kilitli": {ad: dd.ozet(y) for ad, y in ekli.items()}, "sistem": {}}
    hata, rapor = dd.dogrula(kayit)
    assert hata == 0 and any(r.startswith("[kilitli] 2 dosya") for r in rapor)
    assert any("bekliyor kilitli_beklenen.jsonl" in r for r in rapor)
    (k / "kilitli.txt").write_text("y", encoding="utf-8")
    assert dd.dogrula(kayit)[0] == 1


def test_kilitli_beklenen_dosyasi_eklenir(tmp_path, monkeypatch):
    from eval import dondurma_dogrula as dd
    k = tmp_path / "kilitli"
    k.mkdir()
    for ad in ("kilitli.txt", "kilitli_sutunlar.txt", "kilitli_beklenen.jsonl"):
        (k / ad).write_text("x", encoding="utf-8")
    monkeypatch.setattr(dd, "KILITLI_KLASORU", k)
    monkeypatch.setattr(dd, "taze_dosyalari", lambda: {})
    monkeypatch.setattr(dd, "sistem_dosyalari", lambda: {})
    ekli = dd.kilitli_dosyalari()
    assert sorted(p.name for p in ekli.values()) == ["kilitli.txt", "kilitli_beklenen.jsonl", "kilitli_sutunlar.txt"]
    kayit = {"taze": {}, "kilitli": {ad: dd.ozet(y) for ad, y in ekli.items()}, "sistem": {}}
    hata, rapor = dd.dogrula(kayit)
    assert hata == 0 and not any("bekliyor" in r for r in rapor)
