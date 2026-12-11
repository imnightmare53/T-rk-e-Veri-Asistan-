"""taze_tur4 ölçümünün başlangıç kontrolleri (eval/egitim/taze4_olcum.py), yalnız uydurma tablolarla:
SHA256, anlamlandırma önbelleği, tablo yolları, kayıt; kontrol tutmazsa ölçüm başlamaz ve kayıt yazılmaz.
Çıktılar yalnız sayı içerir (dosya adı, sütun adı basılmaz)."""
import hashlib
import json

import pytest

from eval.egitim import taze4_olcum as t4

SUTUNLAR = "Gizli_Sutun_Adi,Tutar\n"


def _tablo(klasor, ad="uydurma_tablo.csv"):
    yol = klasor / ad
    yol.write_text(SUTUNLAR + "".join(f"{x},{i}\n" for i, x in enumerate("abcabcabca")), encoding="utf-8")
    return yol


def _sha(yol):
    return hashlib.sha256(yol.read_bytes()).hexdigest()


@pytest.fixture
def kurulum(tmp_path):
    klasor = tmp_path / "taze_tur4"
    klasor.mkdir()
    tablo = _tablo(klasor)
    komut = klasor / "taze_tur4_beklenen.jsonl"
    komut.write_text('{"veri": "uydurma_tablo.csv", "komut": "x", "anlamamali": true}\n', encoding="utf-8")
    beklenen = {tablo.name: _sha(tablo), komut.name: _sha(komut)}
    anlam = tmp_path / "anlamlandirma"
    anlam.mkdir()
    return klasor, tablo, beklenen, anlam


def _metin(hatalar):
    return " ".join(hatalar)


def test_her_sey_tutuyorsa_hata_yok(kurulum):
    klasor, tablo, beklenen, anlam = kurulum
    hatalar, durum = t4.baslangic_kontrolu(klasor, beklenen, [tablo.name], anlam)
    assert hatalar == []
    assert durum == {"sha": "2/2", "anlamlandirma_onceden": 0}


def test_degismis_dosya_olcumu_durdurur(kurulum):
    klasor, tablo, beklenen, anlam = kurulum
    tablo.write_text(SUTUNLAR + "a,999\n", encoding="utf-8")
    hatalar, durum = t4.baslangic_kontrolu(klasor, beklenen, [tablo.name], anlam)
    assert durum["sha"] == "1/2"
    assert "1 farklı, 0 eksik" in _metin(hatalar)
    assert tablo.name not in _metin(hatalar)


def test_eksik_dosya_olcumu_durdurur(kurulum):
    klasor, tablo, beklenen, anlam = kurulum
    tablo.unlink()
    hatalar, _ = t4.baslangic_kontrolu(klasor, beklenen, [tablo.name], anlam)
    assert "0 farklı, 1 eksik" in _metin(hatalar)


def test_onceden_anlamlandirma_dosyasi_olcumu_durdurur(kurulum):
    from nlu.anlamlandirma import anahtar
    klasor, tablo, beklenen, anlam = kurulum
    (anlam / f"{anahtar(t4.tablo_profili(tablo))}.json").write_text("{}", encoding="utf-8")
    hatalar, durum = t4.baslangic_kontrolu(klasor, beklenen, [tablo.name], anlam)
    assert durum["anlamlandirma_onceden"] == 1
    assert "1 dosya var" in _metin(hatalar)
    assert "Gizli_Sutun_Adi" not in _metin(hatalar) and tablo.name not in _metin(hatalar)


def test_baska_tablonun_anlamlandirmasi_engel_degil(kurulum, tmp_path):
    from nlu.anlamlandirma import anahtar
    klasor, tablo, beklenen, anlam = kurulum
    baska = tmp_path / "baska"
    baska.mkdir()
    diger = baska / "diger.csv"
    diger.write_text("Baska,Deger\nx,1\ny,2\n", encoding="utf-8")
    (anlam / f"{anahtar(t4.tablo_profili(diger))}.json").write_text("{}", encoding="utf-8")
    hatalar, _ = t4.baslangic_kontrolu(klasor, beklenen, [tablo.name], anlam)
    assert hatalar == []


def test_devamda_anlamlandirma_denetlenmez_sha_denetlenir(kurulum):
    from nlu.anlamlandirma import anahtar
    klasor, tablo, beklenen, anlam = kurulum
    (anlam / f"{anahtar(t4.tablo_profili(tablo))}.json").write_text("{}", encoding="utf-8")
    assert t4.baslangic_kontrolu(klasor, beklenen, [tablo.name], anlam, anlam_denetle=False)[0] == []
    tablo.write_text(SUTUNLAR + "a,999\n", encoding="utf-8")
    assert t4.baslangic_kontrolu(klasor, beklenen, [tablo.name], anlam, anlam_denetle=False)[0]


def test_tablo_baska_yerden_cozulurse_durur(kurulum, tmp_path):
    klasor, tablo, _, _ = kurulum
    assert t4.tablo_denetimi(["uydurma_tablo.csv"], klasor, [tablo.name], coz=lambda v: klasor / v) == []
    proje_kopyasi = _tablo(tmp_path)               # aynı adlı tablo başka klasörde (ör. eval/datasets)
    h = t4.tablo_denetimi(["uydurma_tablo.csv"], klasor, [tablo.name], coz=lambda v: proje_kopyasi)
    assert h == ["komutların 1/1 tanesinin tablosu taze_tur4 klasöründen çözülmedi"]


def test_kullanilan_tablo_sayisi_on_kayittakiyle_ayni_olmali(kurulum):
    klasor, tablo, _, _ = kurulum
    _tablo(klasor, "ikinci.csv")
    h = t4.tablo_denetimi(["uydurma_tablo.csv"], klasor, [tablo.name, "ikinci.csv"], coz=lambda v: klasor / v)
    assert h == ["komutlar 1 tablo kullanıyor, ön kayıtta 2"]


def test_kayit_yarim_son_satiri_atlar(tmp_path):
    yol = tmp_path / "k.jsonl"
    yol.write_text(json.dumps({"baslik": {"sha": "13/13", "kod": "abc"}}) + "\n"
                   + json.dumps({"sira": 0, "hamlar": {"L250": "{}"}, "sure": 1.0}) + "\n"
                   + '{"sira": 1, "hamlar": {"L25', encoding="utf-8")
    baslik, satirlar = t4.kaydi_oku(yol)
    assert baslik["kod"] == "abc" and list(satirlar) == [0]


def test_on_kayit_sabitleri():
    assert len(t4.SHA256) == 13 and len(t4.TABLOLAR_4) == 9
    assert t4.SENTETIK in t4.TABLOLAR_4 and t4.KOMUT_DOSYASI in t4.SHA256


# --- main: kontrol tutmazsa ölçüm başlamaz, kayıt yazılmaz --------------------------------
@pytest.fixture
def temiz_kod(monkeypatch):
    import eval.egitim.canli_prova as cp
    monkeypatch.setattr(cp, "surum", lambda: "deneme")
    monkeypatch.setattr(t4, "adaptor_denetimi", lambda: [])


def test_sha_tutmazsa_kayit_yazilmaz(kurulum, tmp_path, temiz_kod):
    klasor, *_ = kurulum                            # uydurma klasörde ön kayıttaki 13 dosya yok
    kayit, cikti = tmp_path / "k.jsonl", tmp_path / "r.md"
    assert t4.main(["--klasor", str(klasor), "--kayit", str(kayit), "--cikti", str(cikti)]) == 1
    assert not kayit.exists() and not cikti.exists()


def test_kayit_varsa_yeniden_baslamaz(kurulum, tmp_path, temiz_kod):
    klasor, *_ = kurulum
    kayit = tmp_path / "k.jsonl"
    kayit.write_text("", encoding="utf-8")
    assert t4.main(["--klasor", str(klasor), "--kayit", str(kayit), "--cikti", str(tmp_path / "r.md")]) == 2


def test_devam_baslıksiz_kayitla_reddedilir(kurulum, tmp_path, temiz_kod):
    klasor, *_ = kurulum
    kayit = tmp_path / "k.jsonl"
    kayit.write_text(json.dumps({"sira": 0, "hamlar": {}, "sure": 1}) + "\n", encoding="utf-8")
    assert t4.main(["--klasor", str(klasor), "--kayit", str(kayit), "--cikti", str(tmp_path / "r.md"),
                    "--devam"]) == 2


def test_devam_farkli_kodla_reddedilir(kurulum, tmp_path, temiz_kod):
    klasor, *_ = kurulum
    kayit = tmp_path / "k.jsonl"
    kayit.write_text(json.dumps({"baslik": {"sha": "13/13", "anlamlandirma_onceden": 0, "kod": "eski"}}) + "\n",
                     encoding="utf-8")
    assert t4.main(["--klasor", str(klasor), "--kayit", str(kayit), "--cikti", str(tmp_path / "r.md"),
                    "--devam"]) == 2


def test_commitlenmemis_kodla_baslamaz(kurulum, tmp_path, monkeypatch):
    import eval.egitim.canli_prova as cp
    monkeypatch.setattr(cp, "surum", lambda: "abc (**commitlenmemiş değişiklik var**)")
    klasor, *_ = kurulum
    assert t4.main(["--klasor", str(klasor), "--kayit", str(tmp_path / "k.jsonl"),
                    "--cikti", str(tmp_path / "r.md")]) == 2


# --- rapor: yalnız sayılar ------------------------------------------------------------------
def test_rapor_komut_ve_sutun_adi_basmaz(tmp_path):
    import pandas as pd

    from eval.egitim.tavan_analizi import Aday
    from eval.metrics import Ornek
    from eval.sanal_kullanici import DEGERLENDIRICI
    from nlu.schema import AnalizPlani
    df = pd.DataFrame({"Gizli_Sutun_Adi": list("abcabc"), "Tutar": [1, 2, 3, 4, 5, 6]})
    plan = {"islem": "toplam", "olcu": "Tutar", "boyut": "Gizli_Sutun_Adi"}
    orn = [Ornek.from_dict({"veri": t4.SENTETIK, "komut": "GIZLI KOMUT BIR", "beklenen_plan": plan}, 1),
           Ornek.from_dict({"veri": "veriler.csv", "komut": "GIZLI KOMUT IKI", "anlamamali": True,
                            "ret": "tahmin"}, 2)]
    p = AnalizPlani.from_dict(plan)
    canli = [({"kural": Aday("kural", p), "L250": Aday("L250", p), "Y": Aday("Y", p)}, 2.0),
             ({"kural": Aday("kural", None), "L250": Aday("L250", None, neden="tahmin"),
               "Y": Aday("Y", None, neden="anlamsiz")}, 4.0)]
    eski = DEGERLENDIRICI.tablo_al, DEGERLENDIRICI.genis
    DEGERLENDIRICI.tablo_al, DEGERLENDIRICI.genis = (lambda v: df), True
    try:
        metin = "\n".join(t4.rapor(orn, canli, "abc123", {"sha": "13/13", "anlamlandirma_onceden": 0}, "sunucu"))
    finally:
        DEGERLENDIRICI.tablo_al, DEGERLENDIRICI.genis = eski
    assert "GIZLI KOMUT" not in metin and "Gizli_Sutun_Adi" not in metin and "Tutar" not in metin
    assert "Toplam: **1/1**" in metin and "Sentetik tablo hariç: **0/0**" in metin
    assert "| **toplam** (2: 1 cevaplanmalı, 1 anlamamalı) | 1 | 1 | 1 | 0/2 (%0.0) |" in metin
    assert f"| tablo: {t4.SENTETIK} (1: 1 cevaplanmalı, 0 anlamamalı) |" in metin
    assert "| **toplam** | L250 | 1/1 | 0 | 1/1 | 0 | 1/1 |" in metin       # ret nedeni doğru
    assert "| **toplam** | Y | 1/1 | 0 | 1/1 | 0 | 0/1 |" in metin         # ret nedeni yanlış
    assert "T sorulan komut: 0 (T beklenmedi: 2)" in metin and "3.00 sn" in metin
