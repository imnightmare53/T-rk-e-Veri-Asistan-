"""Komut dosyası denetimi: yalnız satır numarası ve hata türü döner (karar 2026-12-09)."""
import json

from eval.komut_denetimi import satir_hatalari

PLAN = {"islem": "sayim", "olcu": None, "olcu2": None, "boyut": "Bölge", "zaman": None, "filtreler": [],
        "siralama": None}


def test_hata_turleri_icerik_yazmaz(tmp_path):
    gizli = "GIZLI_KOMUT_METNI"
    satirlar = [
        {"veri": "satis.csv", "komut": gizli, "beklenen_plan": PLAN},                       # 1 tamam
        "{bozuk",                                                                            # 2 json
        {"veri": "yok.csv", "komut": gizli, "beklenen_plan": PLAN},                         # 3 veri_yok
        {"veri": "satis.csv", "komut": gizli, "anlamamali": True, "beklenen_plan": PLAN},   # 4 dolu plan
        {"veri": "satis.csv", "komut": gizli, "anlamamali": True, "beklenen_plan": None},   # 5 boş alan
        {"veri": "satis.csv", "komut": gizli, "beklenen_plan": {"islem": "uydurma"}},       # 6 plan_gecersiz
        {"veri": "satis.csv", "komut": gizli, "beklenen_plan": PLAN, "alternatif_planlar": [PLAN]},   # 7
    ]
    d = tmp_path / "x.jsonl"
    d.write_text("\n".join(s if isinstance(s, str) else json.dumps(s, ensure_ascii=False) for s in satirlar),
                 encoding="utf-8")
    h = satir_hatalari(d)
    assert h == [(2, "json"), (3, "veri_yok"), (4, "anlamamali_plani_var"), (5, "anlamamali_plani_bos_alan"),
                 (6, "plan_gecersiz"), (7, "alternatif_belirsiz_degil")]
    assert gizli not in repr(h)
