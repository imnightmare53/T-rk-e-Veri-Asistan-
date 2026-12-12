"""eval/ablasyon.py: uydurma kayıtla (proje tablosu satis.csv) baştan sona; sunucuya istek gitmez."""
import json
from datetime import date

import pytest

from eval import ablasyon as A

KOMUTLAR = ["bölgelere göre toplam satış tutarı", "kategorilere göre ortalama satış adedi"]


def _kural_plani(komut):
    from eval.run_experiments import Ayarlar, Calistirici
    pl = Calistirici(Ayarlar(), None, date(2026, 12, 11)).planlayici("satis.csv")
    p = pl.planla(komut).plan
    return {k: v for k, v in p.to_dict().items() if k not in ("grafik", "guven", "uyarilar")}


def _dosyalar(tmp_path, t_yok=False):
    beklenen = tmp_path / "beklenen.jsonl"
    kayit = tmp_path / "cevaplar.jsonl"
    planlar = [_kural_plani(k) for k in KOMUTLAR]
    beklenen.write_text("\n".join(json.dumps({"veri": "satis.csv", "komut": k, "beklenen_plan": p}, ensure_ascii=False)
                                  for k, p in zip(KOMUTLAR, planlar)) + "\n", encoding="utf-8")
    j = [json.dumps(p, ensure_ascii=False) for p in planlar]
    satirlar = [{"baslik": {"sha": "13/13", "kod": "x"}},
                {"sira": 0, "hamlar": {"L250": j[0], "Y": j[0]}, "bitis": {"L250": "stop", "Y": "stop"}, "sure": 2.0},
                # L250 okunamadı: kural, L250, Y anlaşmadı sayılır, T soruldu
                {"sira": 1, "hamlar": {"L250": "{bozuk", "Y": j[1], **({} if t_yok else {"T": j[1]})},
                 "bitis": {"L250": "stop", "Y": "stop", "T": "stop"}, "sure": 6.0}]
    kayit.write_text("\n".join(json.dumps(s, ensure_ascii=False) for s in satirlar) + "\n", encoding="utf-8")
    return beklenen, kayit


@pytest.fixture
def kod_ayni(monkeypatch):
    monkeypatch.setattr(A, "kod_farki", lambda kod: [])


def test_bastan_sona(tmp_path, capsys, kod_ayni):
    beklenen, kayit = _dosyalar(tmp_path)
    assert A.main(["--kayit", str(kayit), "--beklenen", str(beklenen), "--dogrulama", "2/2"]) == 0
    cikti = capsys.readouterr().out
    satirlar = [s for s in cikti.splitlines() if s.startswith("|")]
    assert satirlar[0] == "| bölüm | ölçüt | değer | ayrıntı |"
    abl = {s.split(" | ")[1]: s for s in satirlar if s.startswith("| ablasyon |")}
    assert len(abl) == len(A.KOMBINASYONLAR)
    assert "**2/2**" in abl["yalnız kural"]
    assert "**1/2**" in abl["yalnız L250"]                 # okunamayan cevap yanlış
    assert "**1/1**" in abl["yalnız T (yalnız T'nin sorulduğu komutlar)"]
    assert "**2/2**" in abl["tam P5 (kural, L250, Y; anlaşmazlıkta T)"]
    assert "ikisi de yanlış **0**" in cikti and "yalnız L250 yanlış 1" in cikti
    assert "1/2 (%50,0)" in cikti                          # T'nin çağrıldığı komut oranı
    assert "1/5 çağrı (%20,0)" in cikti                    # geçersiz JSON
    assert "4,00 sn" in cikti and "6,00 sn" in cikti       # ortalama ve P95
    assert "kayıtta yok" in cikti
    for k in KOMUTLAR:                                     # komut metni ve sütun adı yazılmaz
        assert k not in cikti
    assert "Bölge" not in cikti and "Satış" not in cikti


def test_kayit_eslesmezse_durur(tmp_path, capsys, kod_ayni):
    beklenen, kayit = _dosyalar(tmp_path)
    kayit.write_text("\n".join(kayit.read_text(encoding="utf-8").splitlines()[:2]) + "\n", encoding="utf-8")
    assert A.main(["--kayit", str(kayit), "--beklenen", str(beklenen)]) == 2


def test_ikili_tablo_ve_p95():
    b = A.ikili_tablo([(True, True), (False, True), (True, False), (False, False)])
    assert (b["ikisi_dogru"], b["yalniz_l"], b["yalniz_y"], b["ikisi_yanlis"]) == (1, 1, 1, 1)
    assert b["beklenen"] == 1.0
    assert A.p95([float(i) for i in range(1, 21)]) == 19.0
    assert A.p95([3.0]) == 3.0


def test_dogrulama_tutmazsa_tablo_yok(tmp_path, capsys, kod_ayni):
    beklenen, kayit = _dosyalar(tmp_path)
    assert A.main(["--kayit", str(kayit), "--beklenen", str(beklenen)]) == 3     # varsayılan 69/89
    c = capsys.readouterr()
    assert "DENETİM 3 TUTMADI" in c.err and "tam P5: 2/2 (ölçümde 69/89)" in c.err
    assert "| ablasyon |" not in c.out


def test_kayitta_t_yoksa_sira_ve_asama_yazilir(tmp_path, capsys, kod_ayni):
    beklenen, kayit = _dosyalar(tmp_path, t_yok=True)
    assert A.main(["--kayit", str(kayit), "--beklenen", str(beklenen), "--dogrulama", "2/2"]) == 3
    c = capsys.readouterr()
    assert "DENETİM 2 TUTMADI" in c.err and "komut sırası 2 (1'den): T gerekli, kayıtta yok" in c.err
    assert "| ablasyon |" not in c.out
    for k in KOMUTLAR:
        assert k not in c.err


def test_kod_farkliysa_durur_ve_yol_gosterir(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(A, "kod_farki", lambda kod: ["nlu/roles.py", "nlu/planner.py"])
    beklenen, kayit = _dosyalar(tmp_path)
    assert A.main(["--kayit", str(kayit), "--beklenen", str(beklenen), "--dogrulama", "2/2"]) == 3
    c = capsys.readouterr()
    assert "DENETİM 1 TUTMADI (kod)" in c.err and "nlu/roles.py, nlu/planner.py" in c.err
    assert "worktree add" in c.err and "tam P5" not in c.err           # aday kurulumuna geçmedi
    # --kod-denetimsiz: teşhise kadar gider, tablo yine yazılmaz
    assert A.main(["--kayit", str(kayit), "--beklenen", str(beklenen), "--dogrulama", "2/2",
                   "--kod-denetimsiz"]) == 3
    c = capsys.readouterr()
    assert "tam P5: 2/2" in c.err and "| ablasyon |" not in c.out
