"""Kavram üreteci (eval/egitim/kavram_uretec.py): sözlük yapısı, yasak konular, küçük üretim."""
import json
import shutil

from eval.egitim.kavram_uretec import VERI, sozluk_oku, uret

BIRIM = {"tekil", "tekil_ilgi", "tekil_yonelme", "cogul", "cogul_ilgi", "cogul_belirtme", "cogul_iyelik_ilgi",
         "cogul_iyelik_belirtme"}
# Test kümelerine ayrılan konular (kullanıcı kararı 2026-12-10) + kilitli küme ihtiyatı
YASAK = ("uyku", "ogrenci", "telefon", "futbol", "ucus", "otomobil_ilan", "film", "sarki", "ulke", "hava_kalitesi",
         "baraj", "toplu_tasima", "deprem", "insan_kaynak", "okul")


def test_sozluk_yapisi():
    s = sozluk_oku()
    assert 12 <= len(s) <= 15
    for alan, a in s.items():
        assert not any(y in alan for y in YASAK), alan
        assert set(a["birim"]) == BIRIM, alan
        assert 10 <= len(a["kavramlar"]) <= 15, alan
        for k, kv in a["kavramlar"].items():
            assert set(kv["ad"]) == {"tr", "en", "kisa", "ascii"}, k
            if kv["rol"] in ("olcu", "olcek"):
                gerek = {"yalin", "iyelik", "belirtme", "ilgi"} | ({"gore"} if kv["rol"] == "olcek" else set())
                assert all(gerek <= set(f) for f in kv["ifade"]) and "aralik" in kv, k
            if kv["rol"] == "kategori":
                assert all({"yalin", "gore", "cogul_ilgi"} <= set(f) for f in kv["ifade"]), k
                assert len(kv["degerler"]) >= 3 and all(d[3] in ("sifat", "isim") for d in kv["degerler"]), k


def test_kucuk_uretim_gecerli():
    try:
        ornekler, atilan, rol_farki, tablolar = uret(3, 6, "egitim2/_test", 7, 0.34)
        assert len(ornekler) == 18 and not rol_farki
        for o in ornekler:
            if o["bolum"] == "egitim":
                hedef = json.loads(o["messages"][-1]["content"])
                assert "ret" in hedef or set(hedef) >= {"islem", "olcu", "filtreler"}
            assert o["messages"][0]["role"] == "system" and "Komut: " in o["messages"][1]["content"]
    finally:
        shutil.rmtree(VERI / "egitim2" / "_test", ignore_errors=True)
