"""Kavram üreteci (eval/egitim/kavram_uretec.py): sözlük yapısı, yasak konular, küçük üretim."""
import json
import shutil

import random

from eval.egitim.kavram_uretec import VERI, Baglam, Tablo, sozluk_oku, uret
from eval.egitim.uretec import bozuk_yaz

BIRIM = {"tekil", "tekil_ilgi", "tekil_yonelme", "cogul", "cogul_ilgi", "cogul_belirtme", "cogul_iyelik_ilgi",
         "cogul_iyelik_belirtme"}
# Test kümelerine ayrılan konular (kullanıcı kararı 2026-12-10) + kilitli küme ihtiyatı
YASAK = ("uyku", "ogrenci", "telefon", "futbol", "ucus", "otomobil_ilan", "film", "sarki", "ulke", "hava_kalitesi",
         "baraj", "toplu_tasima", "deprem", "insan_kaynak", "okul", "gunes", "su_aritma")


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
        ornekler, atilan, rol_farki, tablolar, anl = uret(3, 6, "egitim2/_test", 7, 0.34)
        assert len(ornekler) == 18 and not rol_farki
        for o in ornekler:
            if o["bolum"] == "egitim":
                hedef = json.loads(o["messages"][-1]["content"])
                assert "ret" in hedef or set(hedef) >= {"islem", "olcu", "filtreler"}
            assert o["messages"][0]["role"] == "system" and "Komut: " in o["messages"][1]["content"]
    finally:
        shutil.rmtree(VERI / "egitim2" / "_test", ignore_errors=True)


def test_sifat_tamlamasi_ilgiye_baglanmaz():
    """Kullanıcı kuralı 2026-12-10: "-an/-en" sıfatlı adlar iyelik eki almaz; birimin ilgi hâline bağlanmaz."""
    s = sozluk_oku()
    c = Baglam(random.Random(0), s, Tablo("", "yazilim_gorev", "", "", {}, []))
    harcanan = s["yazilim_gorev"]["kavramlar"]["harcanan"]["ifade"][0]
    assert harcanan["sifat_tamlamasi"] and harcanan["ilgi"] == "harcanan sürenin"
    assert c.ait(harcanan, "ortalama ") == "görevlerde ortalama harcanan süre"
    yorum = s["yazilim_gorev"]["kavramlar"]["yorum"]["ifade"][0]
    assert c.ait(yorum, "ortalama ") == "görevlerin ortalama yorum sayısı"
    t = Baglam(random.Random(0), s, Tablo("", "tarim", "", "", {}, []))
    assert t.bulunma(["", "", "buğday", "isim"]) == "buğday tarlalarında"


def test_tek_dolgu_ust_uste_binmez():
    for i in range(300):
        k = bozuk_yaz("ortalama fiyat", random.Random(i), tek_dolgu=True)
        bas = any(k.startswith(o) for o in ("bi ", "acaba ", "şunu bul", "lütfen ", "hocam ", "bakar mısın", "sunu bul"))
        son = any(k.endswith(s) for s in (" lütfen", " ya", " acaba", " bakalım", " lutfen"))
        assert not (bas and son), k
    # varsayılan: eski üretecin çıktısı değişmez
    assert bozuk_yaz("Şehirlere göre ortalama gecelik fiyat", random.Random(5)) == \
        bozuk_yaz("Şehirlere göre ortalama gecelik fiyat", random.Random(5), tek_dolgu=False)


def test_ayrik_kaliplar_egitimde_yok():
    """Karar 2026-12-10: kalıpların ~%15'i yalnız doğrulama tablolarında."""
    s = sozluk_oku()
    t = Tablo("", "kargo", "", "", {}, [])
    kayit = {}
    egitim = Baglam(random.Random(1), s, t, False, kayit)
    secenekler = [f"kalıp {i}" for i in range(40)]
    secilen = {egitim.kalip(secenekler) for _ in range(2000)}
    ayrik = {f"kalıp {k.rsplit(':', 1)[1]}" for k, a in kayit.items() if a}
    assert 2 <= len(ayrik) <= 12 and not (secilen & ayrik) and not egitim.yeni_kalip
    dog = Baglam(random.Random(1), s, t, True, kayit)
    assert {dog.kalip(secenekler) for _ in range(2000)} & ayrik and dog.yeni_kalip
    assert egitim.kalip(["tek"]) == "tek"                      # her listede en az bir ayrık olmayan


def test_ad_secenekleri():
    for a in sozluk_oku().values():
        for kv in a["kavramlar"].values():
            assert isinstance(kv["ad"]["en"], list) and len(kv["ad"]["en"]) == 3
            assert isinstance(kv["ad"]["kisa"], list) and len(kv["ad"]["kisa"]) == 3


def test_turkce_kucuk_harf():
    for i in range(50):
        k = bozuk_yaz("İstanbul'daki ILGIN projeleri", random.Random(i), tr_kucuk=True)
        assert "i̇" not in k


def test_grup_karsilastirma_varsayilan_ortalama():
    """SEMA.md (karar 2026-12-10): karşılaştırmada işlem söylenmezse ölçü yoğun olmasa da ortalama."""
    from eval.egitim.kavram_uretec import k_grup_karsilastir
    s = sozluk_oku()
    rng = random.Random(3)
    import pandas as pd
    t = Tablo("x", "otel_kat_hizmetleri", "tr", "tr", {"oda_tipi": "Oda Tipi", "minibar": "Minibar Harcaması"}, [],
              pd.DataFrame({"Oda Tipi": ["Standart", "Suit", "Aile", "Deluxe"] * 5, "Minibar Harcaması": range(20)}))
    for _ in range(200):
        r = k_grup_karsilastir(Baglam(rng, s, t))
        if r and r[1]["islem"] == "toplam":
            assert "toplam" in r[0], r[0]
