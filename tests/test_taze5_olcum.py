"""taze_tur5 ölçüm betiği (eval/taze5_olcum.py; kullanıcı kararları K1–K8, 2026-12-13). Sahte Gemma ve sahte Bilge
sunucusuyla; taze_tur5 dosyaları açılmaz (yalnız geliştirme komutları)."""
from __future__ import annotations

import hashlib
import io
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from eval import taze5_olcum as t5
from eval.taze5_muhur import DenemeDefteri, OlcumGecersiz, olc
from nlu.bilge_istemci import KIMLIK_ALANLARI, beklenen_kimlik
from nlu.bilge_sunucu import sunucu_kur

KOK = Path(__file__).resolve().parents[1]
BOYUT = int(beklenen_kimlik()["boyut"])


# --- dosyalar ve başlangıç kontrolleri -------------------------------------------------
def test_sha_listesi_bosluklu_adlar():
    sha = t5.sha_listesi()
    assert len(sha) == 7 and "taze_tur5_beklenen .jsonl" in sha and t5.KOMUT_DOSYASI in sha
    assert len(t5.tablo_adlari(sha)) == 5 and all(len(h) == 64 for h in sha.values())


def test_sabitler():
    assert t5.BUGUN.isoformat() == "2026-12-13" and (t5.KOMUT_SAYISI, t5.ANLAMAMALI_SAYISI) == (60, 7)
    assert t5.ACILIS_SINIRI_SN == max(120, -(-3 * (2.6 + 53.0) // 1)) == 167 and t5.ISINMA_KOMUT_SAYISI == 3


@pytest.mark.parametrize("mevcut, onceki, kayit, hata", [
    ({}, 0, None, False), ({"a.json": "1"}, 0, None, True),
    ({"a.json": "1"}, 1, {"a.json": "1"}, False), ({}, 1, {}, False),
    ({"a.json": "2"}, 1, {"a.json": "1"}, True), ({"a.json": "1"}, 1, None, True),
    ({"a.json": "1", "b.json": "2"}, 2, {"a.json": "1"}, True),
])
def test_anlamlandirma_denetimi(mevcut, onceki, kayit, hata):
    assert bool(t5.anlamlandirma_denetimi(mevcut, onceki, kayit)) is hata


def test_komut_denetimi(tmp_path):
    tablolar = [f"t{i}.csv" for i in range(5)]
    orn = [SimpleNamespace(veri=f"t{i % 5}.csv", anlamamali=i < 7) for i in range(60)]
    coz = lambda v: tmp_path / v                                   # noqa: E731
    assert t5.komut_denetimi(orn, tmp_path, tablolar, coz) == []
    assert any("komut sayısı 59" in h for h in t5.komut_denetimi(orn[1:], tmp_path, tablolar, coz))
    assert any("çözülmedi" in h for h in t5.komut_denetimi(orn, tmp_path, tablolar, lambda v: Path("/baska") / v))
    assert any("4 tablo" in h for h in t5.komut_denetimi(
        [SimpleNamespace(veri=f"t{i % 4}.csv", anlamamali=i < 7) for i in range(60)], tmp_path, tablolar, coz))


@pytest.mark.parametrize("liste, hata", [
    ([("llama-server.exe", 1)], 0), ([("llama-server.exe", 1), ("ollama.exe", 1)], 1),
    ([], 1), ([("llama-server.exe", 1)] * 2, 1), (None, 1),
])
def test_surec_denetimi(liste, hata):
    assert len(t5.surec_denetimi(liste)) == hata


# --- karar kuralı ----------------------------------------------------------------------
def _ozet(s2, t=10, sure=10.0, sessiz=3):
    return {"s2": s2, "t_soruldu": t, "sure_ort": sure, "m": {"sessiz": sessiz}}


def test_karar_anlamli_iyi():
    k, kb = _ozet([False] * 10 + [True] * 43), _ozet([True] * 53)
    d = t5.karar_kurali(k, kb)
    assert d["p"] < 0.05 and d["a"] and d["b"] and d["c"] and d["girer"] and d["a_yol"] == "anlamlı biçimde iyi"


def test_karar_fark_yok_ama_t_ve_sure_az():
    s2 = [True] * 40 + [False] * 13
    d = t5.karar_kurali(_ozet(s2, t=20, sure=10.0), _ozet(s2, t=15, sure=9.5))
    assert d["p"] == 1.0 and d["a"] and d["girer"]
    assert not t5.karar_kurali(_ozet(s2, t=20, sure=10.0), _ozet(s2, t=20, sure=9.5))["a"]      # T aynı
    assert not t5.karar_kurali(_ozet(s2, t=20, sure=10.0), _ozet(s2, t=15, sure=10.0))["a"]     # süre aynı


def test_karar_anlamli_kotu_ve_b_c():
    d = t5.karar_kurali(_ozet([True] * 53), _ozet([False] * 10 + [True] * 43, t=1, sure=1.0))
    assert d["p"] < 0.05 and not d["a"] and not d["girer"]
    s2 = [True] * 53
    assert not t5.karar_kurali(_ozet(s2, sessiz=3), _ozet(s2, sessiz=4))["b"]
    assert t5.karar_kurali(_ozet(s2, sure=10.0), _ozet(s2, sure=11.0))["c"]                    # tam 1,0 sn: geçer
    assert not t5.karar_kurali(_ozet(s2, sure=10.0), _ozet(s2, sure=11.01))["c"]


# --- K8: deneme kaydının commit'i ------------------------------------------------------
def test_gitignore_ekle(tmp_path):
    yol = tmp_path / ".gitignore"
    yol.write_text("eski\n", encoding="utf-8")
    assert t5.gitignore_ekle(["a.json", "b.json"], yol)
    assert not t5.gitignore_ekle(["a.json"], yol)
    satirlar = yol.read_text(encoding="utf-8").splitlines()
    assert satirlar[0] == "eski" and t5.GITIGNORE_BASLIK in satirlar
    assert satirlar.count("eval/anlamlandirma/a.json") == 1 and "eval/anlamlandirma/b.json" in satirlar


def test_deneme_commit_yalniz_iki_dosya():
    cagrilar = []

    def calistir(komut, **kw):
        cagrilar.append(komut)
        return SimpleNamespace(returncode=1)              # diff --cached: değişiklik var

    assert "commitlendi" in t5.deneme_commit(2, calistir=calistir)
    add, diff, commit = cagrilar
    assert add[-2:] == commit[-2:] == ["DONDURMA.md", ".gitignore"] and commit[commit.index("--") + 1:] == \
        ["DONDURMA.md", ".gitignore"]
    mesaj = commit[commit.index("-m") + 1]
    assert mesaj == "taze_tur5 deneme 2 kaydı (ölçüm betiği; sonuç içermez)"


def test_deneme_commit_hata_ve_bos():
    assert "değişiklik yok" in t5.deneme_commit(1, calistir=lambda k, **kw: SimpleNamespace(returncode=0))

    def bozuk(komut, **kw):
        raise subprocess.CalledProcessError(1, komut)
    assert t5.deneme_commit(1, calistir=bozuk).startswith("UYARI")


def test_gercek_git_commit_yalniz_iki_dosyayi_alir(tmp_path):
    """Geçici bir depoda: başka değiştirilmiş dosya commit'e girmez."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True, text=True)
    git("init", "-q")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    for ad in ("DONDURMA.md", ".gitignore", "baska.py"):
        (tmp_path / ad).write_text("1\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-qm", "ilk")
    for ad in ("DONDURMA.md", ".gitignore", "baska.py"):
        (tmp_path / ad).write_text("2\n", encoding="utf-8")
    assert "commitlendi" in t5.deneme_commit(1, kok=tmp_path)
    assert set(git("show", "--name-only", "--format=", "HEAD").stdout.split()) == {"DONDURMA.md", ".gitignore"}
    assert "baska.py" in git("status", "--porcelain").stdout


# --- K3: Bilge sunucusunu betik başlatır -------------------------------------------------
def test_bilge_sureci_hazir_olunca_doner(tmp_path):
    hazir = iter([False, False, True])
    s = t5.BilgeSureci(tmp_path / "g.log", sinir_sn=30, port_acik=lambda: next(hazir), uyku=lambda x: None)
    try:
        assert s.baslat([sys.executable, "-c", "import time; time.sleep(30)"]) >= 0
        assert s.surec.poll() is None
    finally:
        s.kapat()
    assert s.surec.poll() is not None


def test_bilge_sureci_erken_kapanirsa_gecersiz(tmp_path):
    s = t5.BilgeSureci(tmp_path / "g.log", sinir_sn=30, port_acik=lambda: False, uyku=lambda x: __import__("time").sleep(0.1))
    with pytest.raises(OlcumGecersiz, match="açılırken kapandı"):
        s.baslat([sys.executable, "-c", "pass"])
    s.kapat()


def test_bilge_sureci_zaman_asimi(tmp_path):
    s = t5.BilgeSureci(tmp_path / "g.log", sinir_sn=0.3, port_acik=lambda: False, uyku=lambda x: __import__("time").sleep(0.05))
    try:
        with pytest.raises(OlcumGecersiz, match="hazır olmadı"):
            s.baslat([sys.executable, "-c", "import time; time.sleep(30)"])
    finally:
        s.kapat()


# --- uçtan uca: sahte Gemma + sahte Bilge, geliştirme komutları ------------------------------
class Kodlayici:
    boyut = BOYUT

    def __init__(self, dusur: dict | None = None):
        self.gelen: list[list[str]] = []
        self.dusur = dusur

    def kodla(self, metinler):
        self.gelen.append(list(metinler))
        if self.dusur is not None and len(metinler) > 1:         # tablo kodlaması (pencere açıldıktan sonra)
            self.dusur["ck"] = 5300
        v = np.stack([np.resize(np.frombuffer(hashlib.sha256(m.encode()).digest(), dtype="<u4").astype(np.float32),
                                BOYUT) for m in metinler])
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def _kimlik() -> dict:
    k = {a: v for a, v in beklenen_kimlik().items() if a in KIMLIK_ALANLARI or a in ("surumler", "sha256")}
    return {**k, "sha_sn": 0.1, "yukleme_sn": 0.1, "yukleme_sonu_bellek_mb": None, "baslangic": "2026-12-13T10:00:00"}


@pytest.fixture
def duzen(monkeypatch, tmp_path):
    """Sahte Gemma (her model ret), sahte Bilge sunucusu, 4 geliştirme komutu, soğuma 0 sn."""
    from eval.egitim import canli_prova
    from eval.olcum_kaydi import IsiKaydedici
    from eval.run_experiments import ornekleri_oku
    from eval.sanal_kullanici import DEGERLENDIRICI
    sorulan = []

    def sahte_sor(mesajlar, sema, model):
        sorulan.append(model)
        return canli_prova.Cevap(None, "ret: sahte", "sahte"), "{}", 0.0, "stop"

    monkeypatch.setattr(canli_prova, "sor", sahte_sor)
    monkeypatch.setattr("nlu.bilge_sunucu.sistem_bellegi", lambda: {"sanal_bos": 9000})
    monkeypatch.setattr(DEGERLENDIRICI, "genis", True)
    acilan = []

    def kur(dusur=False, kisma_hatasi=False):
        durum = {"ck": 5800}
        k = Kodlayici(durum if dusur else None)
        s = sunucu_kur(k, _kimlik(), port=0, gunluk=io.StringIO(),
                       bellek_okuyucu=lambda: {"calisma_kumesi": durum["ck"]}, bellek_araligi_sn=3600)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        acilan.append(s)
        orn = ornekleri_oku(KOK / "eval" / "commands" / "gelistirme_tur1.jsonl")[:4]
        baglam = {"orn": orn, "no": 1, "kod": "test", "tablolar": sorted({Path(o.veri).name for o in orn}),
                  "ortam_satirlari": ["ortam satırı"], "e5_satirlar": ["E5 satırı"], "anlamlandirma_adlari": []}
        o = t5.Taze5Olcum(baglam, IsiKaydedici(okuyucu=lambda: None), uyku=lambda x: None,
                          bilge_sureci=SimpleNamespace(
                              baslat=lambda: 0.1, kapat=lambda: None,
                              kisma_dogrula=lambda pid, ne: (kisma_hatasi and (_ for _ in ()).throw(
                                  OlcumGecersiz("Bilge güç kısması: KAPATILAMADI"))) or
                              f"Bilge güç kısması ({ne}): pid {pid}: kapalı (doğrulandı)"),
                          soguma_sn=0)
        o.adres = f"http://127.0.0.1:{s.server_address[1]}"
        o.anlamlandirma = lambda: None
        return o, k, sorulan

    yield kur
    for s in acilan:
        s.shutdown()
        s.server_close()


def _defter(tmp_path):
    d = tmp_path / "DONDURMA.md"
    d.write_text("# D\n", encoding="utf-8")
    return DenemeDefteri(tmp_path / "defter.jsonl", d)


def test_uctan_uca_tamamlanir_ve_rapor(duzen, tmp_path):
    o, k, sorulan = duzen()
    raporlar, ilerleme = [], io.StringIO()
    sonuc = olc({t5.SATIR_K: o.k_satiri, t5.SATIR_KB: o.kb_satiri}, 4, o.puanla, raporlar.append, _defter(tmp_path),
                o.bicimle, ilerleme)
    assert sonuc is not None and len(raporlar) == 1
    r = raporlar[0]
    for parca in ("# taze_tur5 ölçümü (deneme 1)", "kâhin kullanıcı (oracle, üst sınır)", "## Karar kuralı",
                  "| (b) uyarısız yanlış", "E4-boyunca (K+Bilge satırı boyunca)", "E4 (ölçüm sonunda)",
                  "sütun kodlama (komut süresine katılmaz)", "Gemma ısınması: 3 geliştirme komutu",
                  "sütun anlamlandırma (komut süresine katılmaz): 1 tablo,", "E3 (ilk komuttan önce; bilgi",
                  "E3-son (ölçüm sonunda; bilgi", "bellek penceresi açıldı: no 1", "/kodla gecikmeleri (bilgi):",
                  "Bilge güç kısması (sunucu hazır, ilk komuttan önce)", "Bilge güç kısması (ölçüm sonunda)"):
        assert parca in r, parca
    # Gemma: ısınma 3 komut × 3 model, sonra iki satırda her komutta L250, Y (+T)
    assert sorulan[:9] == ["L250", "Y", "T"] * 3 and sorulan.count("L250") == 3 + 8
    # Bilge: ilk istek değil ama sütunlar tek istekte, komutlardan önce kodlandı
    assert any(len(x) > 1 for x in k.gelen)
    assert set(o.cevaplar) == {t5.SATIR_K, t5.SATIR_KB} and len(o.cevaplar[t5.SATIR_KB]) == 4
    satirlar = ilerleme.getvalue().splitlines()
    assert satirlar[-1] == "[K+Bilge] 4/4" and all(s.startswith("[") for s in satirlar)
    yol = tmp_path / "c.jsonl"
    t5.cevaplari_yaz(yol, o.cevaplar)
    assert len(yol.read_text(encoding="utf-8").splitlines()) == 8


def test_e4_boyunca_kalirsa_gecersiz_ve_puanlama_yok(duzen, tmp_path):
    o, k, _ = duzen(dusur=True)
    raporlar = []
    puanlandi = []
    sonuc = olc({t5.SATIR_K: o.k_satiri, t5.SATIR_KB: o.kb_satiri}, 4, lambda c: puanlandi.append(1),
                raporlar.append, _defter(tmp_path), str, io.StringIO())
    assert sonuc is None and puanlandi == []
    assert "GEÇERSİZ" in raporlar[0] and "E4-boyunca" in raporlar[0] and "5300 MB" in raporlar[0]


def test_bilge_hatasi_planlayicida_yutulmaz_gecersiz(duzen, tmp_path, monkeypatch):
    o, k, _ = duzen()
    orijinal = k.kodla

    def bozuk(metinler):
        """Tablo kodlamasından sonraki ilk ifade isteği (bir K+Bilge komutunun anlam katmanı) çöker."""
        if any(len(x) > 1 for x in k.gelen) and len(metinler) == 1:
            raise RuntimeError("çöktü")
        return orijinal(metinler)

    monkeypatch.setattr(k, "kodla", bozuk)
    raporlar = []
    sonuc = olc({t5.SATIR_K: o.k_satiri, t5.SATIR_KB: o.kb_satiri}, 4, lambda c: 1, raporlar.append,
                _defter(tmp_path), str, io.StringIO())
    assert sonuc is None and "GEÇERSİZ" in raporlar[0] and "BilgeHatasi" in raporlar[0]


def test_kisma_kapatilamazsa_gecersiz(duzen, tmp_path):
    o, _, _ = duzen(kisma_hatasi=True)
    raporlar = []
    sonuc = olc({t5.SATIR_K: o.k_satiri, t5.SATIR_KB: o.kb_satiri}, 4, lambda c: 1, raporlar.append,
                _defter(tmp_path), str, io.StringIO())
    assert sonuc is None and "GEÇERSİZ" in raporlar[0] and "güç kısması" in raporlar[0]


# --- güç kısması (EcoQoS) kapısı ---------------------------------------------------------------
def _d(ok, hata=None):
    return {"pid": 0, "uygulandi": ok, "control": 1 if ok else 0, "state": 0, "dogrulandi": ok, "hata": hata}


def test_bilge_sureci_kisma_acilirken_uygulanamazsa_gecersiz(tmp_path):
    from eval.guc_kismasi import AgacKismasi
    s = t5.BilgeSureci(tmp_path / "g.log", sinir_sn=30, port_acik=lambda: False, uyku=lambda x: None,
                       agac_kismasi=lambda pid: AgacKismasi(pid, kapat=lambda p: _d(False, "SetProcessInformation "
                                                                                 "başarısız (hata 5)"),
                                                            torunlar=lambda p: []))
    try:
        with pytest.raises(OlcumGecersiz, match="KAPATILAMADI"):
            s.baslat([sys.executable, "-c", "import time; time.sleep(30)"])
    finally:
        s.kapat()


def test_bilge_sureci_gercek_agacta_kisma_kapali(tmp_path):
    """Gerçek süreç ağacı (cmd -> python): asıl Python'un kısması kapalı, geri okunarak doğrulanır."""
    if sys.platform != "win32":
        pytest.skip("Windows")
    hazir = iter([False, False, True])
    s = t5.BilgeSureci(tmp_path / "g.log", sinir_sn=30, port_acik=lambda: next(hazir),
                       uyku=lambda x: __import__("time").sleep(0.3))
    try:
        s.baslat(["cmd", "/c", sys.executable, "-c", "import time; time.sleep(30)"])
        torunlar = [p for p in s.agac.sonuclar if p != s.surec.pid]
        assert torunlar and all(s.agac.sonuclar[p]["dogrulandi"] for p in s.agac.sonuclar)
        assert "kapalı (doğrulandı)" in s.kisma_dogrula(torunlar[-1])
        with pytest.raises(OlcumGecersiz, match="ağaçta değil"):
            s.kisma_dogrula(__import__("os").getpid())
    finally:
        s.kapat()


def test_kisma_dogrula_geri_okuma_kapali_degilse_gecersiz(tmp_path):
    from eval.guc_kismasi import AgacKismasi
    s = t5.BilgeSureci(tmp_path / "g.log", agac_kismasi=None,
                       durum_oku=lambda pid: {"pid": pid, "control": 0, "state": 0, "kapali": False, "hata": None})
    s.agac = AgacKismasi(7, kapat=lambda p: _d(True), torunlar=lambda p: [])
    with pytest.raises(OlcumGecersiz, match="KAPATILAMADI"):
        s.kisma_dogrula(7)


def test_kisma_on_denetimi():
    if sys.platform != "win32":
        pytest.skip("Windows")
    from eval.guc_kismasi import AgacKismasi
    ok, satir = t5.kisma_on_denetimi(Path(sys.executable))
    assert ok and "kapalı (doğrulandı)" in satir and "ön denetim" in satir
    ok, satir = t5.kisma_on_denetimi(Path(sys.executable), agac_kur=lambda pid: AgacKismasi(
        pid, kapat=lambda p: _d(False, "SetProcessInformation başarısız (hata 5)")))
    assert not ok and "KAPATILAMADI" in satir


# --- --gelistirme (kullanıcı kararı E3) ------------------------------------------------------------
def test_gelistirme_baslangic_kontrolleri_taze5e_dokunmaz(monkeypatch):
    from eval import bellek_kapilari as kapi
    from eval.egitim import canli_prova, taze4_olcum
    import eval.temiz_ortam as temiz

    def yasak(*a, **k):
        raise AssertionError("taze_tur5'e dokunuldu")

    monkeypatch.setattr(t5, "sha_listesi", yasak)
    monkeypatch.setattr(t5, "_taze5_kontrolleri", yasak)
    monkeypatch.setattr(t5, "mevcut_anlamlandirma", yasak)
    monkeypatch.setattr(canli_prova, "surum", lambda: "abc123")
    monkeypatch.setattr(temiz, "surecler", lambda: [("llama-server.exe", 1)])
    monkeypatch.setattr(temiz, "ortam", lambda: {"satirlar": []})
    monkeypatch.setattr(kapi, "port_acik", lambda: False)
    monkeypatch.setattr(taze4_olcum, "adaptor_denetimi", lambda: [])
    monkeypatch.setattr(kapi, "e5_oku", lambda: ({}, None))
    monkeypatch.setattr(kapi, "e5_rapor_satirlari", lambda k, n: (True, ["E5: GEÇTİ"]))
    monkeypatch.setattr(t5, "kisma_on_denetimi", lambda: (True, "kısma ön denetimi tamam"))
    hatalar, bilgi, b = t5.baslangic_kontrolleri(t5.GelistirmeDefteri(), gelistirme=True)
    assert hatalar == [] and b["no"] == 0 and b["gelistirme"] and b["bugun"] == t5.GELISTIRME_BUGUN
    assert len(b["orn"]) == 47 and len(b["tablolar"]) == 3 and b["anlamlandirma_adlari"] == []
    assert "kısma ön denetimi tamam" in bilgi
    monkeypatch.setattr(kapi, "port_acik", lambda: True)            # kapılar gerçek ölçümle aynı
    assert any("8081" in h for h in t5.baslangic_kontrolleri(t5.GelistirmeDefteri(), gelistirme=True)[0])


def test_gelistirme_defteri_hicbir_sey_yazmaz():
    d = t5.GelistirmeDefteri()
    assert d.deneme_sayisi() == 0 and d.baslat() == 0 and d.bitir(0, True) is None and d.anlamlandirma_kaydi() is None
    assert not hasattr(d, "anlamlandirma_kaydet")


def test_gelistirme_main_rapor_results_commit_yok(duzen, monkeypatch, tmp_path):
    """main --gelistirme: rapor ve cevaplar eval/results'a (burada tmp); defter, deneme commit'i, .gitignore yok."""
    import eval.olcum_kaydi as kayit
    o, _, _ = duzen()
    o.b.update(gelistirme=True, bugun=t5.GELISTIRME_BUGUN, no=0)
    o.bugun = t5.GELISTIRME_BUGUN

    def yasak(*a, **k):
        raise AssertionError("geliştirme denemesinde çağrılmamalı")

    monkeypatch.setattr(t5, "baslangic_kontrolleri", lambda defter, gelistirme=False: (
        [], [], {**o.b, "defter_turu": type(defter).__name__}) if gelistirme else yasak())
    monkeypatch.setattr(t5, "DenemeDefteri", yasak)
    monkeypatch.setattr(t5, "deneme_commit", yasak)
    monkeypatch.setattr(t5, "gitignore_ekle", yasak)
    monkeypatch.setattr(t5, "Taze5Olcum", lambda baglam, isi: o)
    monkeypatch.setattr(kayit, "IsiKaydedici", lambda: SimpleNamespace(baslat=lambda: o.isi))
    geri = []
    monkeypatch.setattr(kayit, "HizliDuzenleme", lambda: SimpleNamespace(
        kapat=lambda: "Konsol Hızlı Düzenleme (bilgi, kapı değil): ölçüm boyunca kapalı (sahte)",
        geri_al=lambda: geri.append(1) or "geri alındı"))
    monkeypatch.setattr(t5, "KOK", tmp_path)
    assert t5.main(["--gelistirme"]) == 0
    assert geri == [1]                               # bitince eski hâline döner
    raporlar = list((tmp_path / "eval" / "results").glob("*_taze5_gelistirme_denemesi.md"))
    cevaplar = list((tmp_path / "eval" / "results").glob("*_taze5_gelistirme_denemesi_cevaplar.jsonl"))
    assert len(raporlar) == 1 and len(cevaplar) == 1
    r = raporlar[0].read_text(encoding="utf-8")
    assert r.startswith(t5.GELISTIRME_BASLIK) and "hiçbir eşik ya da ayar değişmez" in r and "2026-12-06" in r
    assert "Konsol Hızlı Düzenleme (bilgi, kapı değil): ölçüm boyunca kapalı (sahte)" in r


# --- bağlam taşması (dondurma-5b, 2026-12-14) ----------------------------------------------------
def _sor_tasmali(tasan: str, isinmadan_sonra: bool = True, baska_hata_satirda: str | None = None):
    """Sahte Gemma: ısınmanın 9 isteğinden sonra (ya da ısınmada) `tasan` model bağlam taşması verir; isteğe göre
    K+Bilge satırında başka bir sunucu hatası."""
    from eval.egitim import canli_prova
    from nlu.yerel_model import BAGLAM_TASMASI
    sayac = {"n": 0}

    def sor(mesajlar, sema, model):
        sayac["n"] += 1
        satirda = sayac["n"] > 9
        if baska_hata_satirda and model == baska_hata_satirda and sayac["n"] > 9 + 12:
            return canli_prova.Cevap(None, "sunucu: HTTPError", ""), "", 0.0, ""
        if model == tasan and satirda == isinmadan_sonra:
            return canli_prova.cevabi_coz("", BAGLAM_TASMASI), "", 0.0, BAGLAM_TASMASI
        return canli_prova.Cevap(None, "ret: sahte", "sahte"), "{}", 0.0, "stop"
    return sor


def test_tasma_satirlarda_surer_ve_rapora_yazilir(duzen, tmp_path, monkeypatch):
    from eval.egitim import canli_prova
    o, _, _ = duzen()
    monkeypatch.setattr(canli_prova, "sor", _sor_tasmali("L250"))
    raporlar, ilerleme = [], io.StringIO()
    sonuc = olc({t5.SATIR_K: o.k_satiri, t5.SATIR_KB: o.kb_satiri}, 4, o.puanla, raporlar.append, _defter(tmp_path),
                o.bicimle, ilerleme)
    assert sonuc is not None
    assert o.tasma == {t5.SATIR_K: {"L250": 4}, t5.SATIR_KB: {"L250": 4}}
    assert ("bağlam taşması (istem bağlamı aştı; o aday cevap veremedi sayıldı, ölçüm sürdü; dondurma-5b; "
            "bitirilen komutlarda): K: L250 4; K+Bilge: L250 4") in raporlar[0]
    assert all(c["adaylar"]["L250"].bozuk for s in o.cevaplar.values() for c in s)
    assert "taşma" not in ilerleme.getvalue()                    # ekrana yalnız ilerleme


def test_tasma_yoksa_rapor_satiri_sifir(duzen, tmp_path):
    o, _, _ = duzen()
    raporlar = []
    olc({t5.SATIR_K: o.k_satiri, t5.SATIR_KB: o.kb_satiri}, 4, o.puanla, raporlar.append, _defter(tmp_path),
        o.bicimle, io.StringIO())
    assert "bitirilen komutlarda): K: 0; K+Bilge: 0" in raporlar[0]


def test_isinmada_tasma_gecersiz(duzen, tmp_path, monkeypatch):
    from eval.egitim import canli_prova
    o, _, _ = duzen()
    monkeypatch.setattr(canli_prova, "sor", _sor_tasmali("T", isinmadan_sonra=False))
    raporlar = []
    sonuc = olc({t5.SATIR_K: o.k_satiri, t5.SATIR_KB: o.kb_satiri}, 4, lambda c: 1, raporlar.append,
                _defter(tmp_path), str, io.StringIO())
    assert sonuc is None and "GEÇERSİZ" in raporlar[0] and "Gemma ısınması" in raporlar[0]


def test_satirda_baska_hata_gecersiz_rapor_tasma_sayili(duzen, monkeypatch, tmp_path):
    """main (--gelistirme yolu): K'da taşma sürer, K+Bilge'de başka sunucu hatası GEÇERSİZ; GEÇERSİZ raporunda
    taşma satırı var, sonuç yok."""
    import eval.olcum_kaydi as kayit
    from eval.egitim import canli_prova
    o, _, _ = duzen()
    o.b.update(gelistirme=True, bugun=t5.GELISTIRME_BUGUN, no=0)
    o.bugun = t5.GELISTIRME_BUGUN
    monkeypatch.setattr(canli_prova, "sor", _sor_tasmali("L250", baska_hata_satirda="Y"))
    monkeypatch.setattr(t5, "baslangic_kontrolleri", lambda defter, gelistirme=False: ([], [], dict(o.b)))
    monkeypatch.setattr(t5, "Taze5Olcum", lambda baglam, isi: o)
    monkeypatch.setattr(kayit, "IsiKaydedici", lambda: SimpleNamespace(baslat=lambda: o.isi))
    monkeypatch.setattr(kayit, "HizliDuzenleme", lambda: SimpleNamespace(kapat=lambda: "konsol", geri_al=lambda: None))
    monkeypatch.setattr(t5, "KOK", tmp_path)
    assert t5.main(["--gelistirme"]) == 1
    r = next((tmp_path / "eval" / "results").glob("*_taze5_gelistirme_denemesi.md")).read_text(encoding="utf-8")
    assert "GEÇERSİZ" in r and "Gemma sunucusu" in r and "Hiçbir sonuç hesaplanmadı." in r
    # K+Bilge'nin 1. komutunda L250 taştı, sonra Y başka hata verdi: komut bitmedi, sayılmaz
    assert r.rstrip().endswith("bitirilen komutlarda): K: L250 4; K+Bilge: 0")
    assert "## Ana ölçüt" not in r
