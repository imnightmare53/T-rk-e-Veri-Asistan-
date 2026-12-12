"""eval/ablasyon.py: uydurma kayıtla (proje tablosu satis.csv) baştan sona; sunucuya istek gitmez."""
import json
from datetime import date

from eval import ablasyon as A

KOMUTLAR = ["bölgelere göre toplam satış tutarı", "kategorilere göre ortalama satış adedi"]


def _kural_plani(komut):
    from eval.run_experiments import Ayarlar, Calistirici
    pl = Calistirici(Ayarlar(), None, date(2026, 12, 11)).planlayici("satis.csv")
    p = pl.planla(komut).plan
    return {k: v for k, v in p.to_dict().items() if k not in ("grafik", "guven", "uyarilar")}


def _dosyalar(tmp_path):
    beklenen = tmp_path / "beklenen.jsonl"
    kayit = tmp_path / "cevaplar.jsonl"
    planlar = [_kural_plani(k) for k in KOMUTLAR]
    beklenen.write_text("\n".join(json.dumps({"veri": "satis.csv", "komut": k, "beklenen_plan": p}, ensure_ascii=False)
                                  for k, p in zip(KOMUTLAR, planlar)) + "\n", encoding="utf-8")
    j = [json.dumps(p, ensure_ascii=False) for p in planlar]
    satirlar = [{"baslik": {"sha": "13/13", "kod": "x"}},
                {"sira": 0, "hamlar": {"L250": j[0], "Y": j[0]}, "bitis": {"L250": "stop", "Y": "stop"}, "sure": 2.0},
                # L250 okunamadı: kural, L250, Y anlaşmadı sayılır, T soruldu
                {"sira": 1, "hamlar": {"L250": "{bozuk", "Y": j[1], "T": j[1]},
                 "bitis": {"L250": "stop", "Y": "stop", "T": "stop"}, "sure": 6.0}]
    kayit.write_text("\n".join(json.dumps(s, ensure_ascii=False) for s in satirlar) + "\n", encoding="utf-8")
    return beklenen, kayit


def test_bastan_sona(tmp_path, capsys):
    beklenen, kayit = _dosyalar(tmp_path)
    assert A.main(["--kayit", str(kayit), "--beklenen", str(beklenen)]) == 0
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


def test_kayit_eslesmezse_durur(tmp_path, capsys):
    beklenen, kayit = _dosyalar(tmp_path)
    kayit.write_text("\n".join(kayit.read_text(encoding="utf-8").splitlines()[:2]) + "\n", encoding="utf-8")
    assert A.main(["--kayit", str(kayit), "--beklenen", str(beklenen)]) == 2


def test_ikili_tablo_ve_p95():
    b = A.ikili_tablo([(True, True), (False, True), (True, False), (False, False)])
    assert (b["ikisi_dogru"], b["yalniz_l"], b["yalniz_y"], b["ikisi_yanlis"]) == (1, 1, 1, 1)
    assert b["beklenen"] == 1.0
    assert A.p95([float(i) for i in range(1, 21)]) == 19.0
    assert A.p95([3.0]) == 3.0
