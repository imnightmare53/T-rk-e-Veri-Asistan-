"""ui/temizlik.py: kayıtlı verinin özeti ve silinmesi (anlamlandırma önbelleği kalır)."""
from ui import sutunlar as S
from ui import temizlik as TZ


def _kur(k):
    (k / "dosyalar").mkdir(parents=True)
    (k / "dosyalar" / "a.csv").write_bytes(b"x" * 1500)
    (k / "dosyalar" / "b.xlsx").write_bytes(b"y" * 600)
    S.kararlari_yaz("sha1", {"Yıl": {"rol": "zaman", "kaynak": "soru"}}, k / "rol_kararlari.json")
    S.kararlari_yaz("sha2", {"Kod": {"rol": "kimlik", "kaynak": "kullanici"}}, k / "rol_kararlari.json")
    (k / "anlamlandirma").mkdir()
    (k / "anlamlandirma" / "abc.json").write_text("{}", encoding="utf-8")


def test_bos_klasor(tmp_path):
    o = TZ.kayit_ozeti(tmp_path / "yok")
    assert o.bos_mu()
    assert TZ.ozet_satirlari(o) == ["Kayıtlı dosya ya da rol kararı yok."]


def test_ozet(tmp_path):
    _kur(tmp_path)
    o = TZ.kayit_ozeti(tmp_path)
    assert (o.dosya_sayisi, o.bayt, o.karar_tablo_sayisi) == (2, 2100, 2)
    assert TZ.ozet_satirlari(o) == ["Rol kararları: 2 tablo için",
                                    "Eski sürümden kalan tablo kopyaları: 2 dosya, 2,1 KB"]


def test_sil_anlamlandirmayi_birakir(tmp_path):
    _kur(tmp_path)
    TZ.kayitlari_sil(tmp_path)
    assert not (tmp_path / "dosyalar").exists()
    assert not (tmp_path / "rol_kararlari.json").exists()
    assert (tmp_path / "anlamlandirma" / "abc.json").exists()
    assert TZ.kayit_ozeti(tmp_path).bos_mu()
    TZ.kayitlari_sil(tmp_path)            # ikinci kez: hata yok


def test_varsayilan_klasor_ortam_degiskeninden(tmp_path, monkeypatch):
    monkeypatch.setenv("TVA_UYGULAMA_KLASORU", str(tmp_path))
    _kur(tmp_path)
    assert TZ.kayit_ozeti().dosya_sayisi == 2
    TZ.kayitlari_sil()
    assert TZ.kayit_ozeti().bos_mu()


def test_boyut():
    assert TZ.boyut(512) == "512 bayt"
    assert TZ.boyut(1024) == "1 KB"
    assert TZ.boyut(3482) == "3,4 KB"
    assert TZ.boyut(int(1.2 * 1024 * 1024)) == "1,2 MB"
    assert TZ.boyut(10 * 1024 * 1024) == "10 MB"
