"""Donan sürümün varsayılanları (DONDURMA.md, karar 2026-12-07) ve sanal kullanıcı akışı (sunucu gerekmez)."""
from datetime import date

from eval.metrics import Ornek
from eval.run_experiments import Calistirici
from eval.sanal_kullanici import KayitliModel, adim, calistir, istem_ozeti, ozet
from nlu.planner import RED_ESIGI, Ayarlar
from nlu.schema import AnalizPlani


def test_varsayilanlar():
    a = Ayarlar()
    assert a.anlam is False and a.red_esigi == RED_ESIGI == 3     # ölçülen ve sunulan sistem aynı


def _o(veri, komut, plan, **k):
    return Ornek(veri, komut, AnalizPlani.from_dict(plan) if plan else None, **k)


def test_ilk_plan_dogru_sifir_tik_engelleyicide_bir():
    c = Calistirici(Ayarlar(), None, date(2026, 12, 6))
    o = _o("sentetik_hastane.csv", "Aylık toplam yatış süresi",
           {"islem": "toplam", "olcu": "Yatış Süresi (Gün)", "zaman": {"sutun": "Yatış Tarihi", "periyot": "ay"}})
    pl = c.planlayici("sentetik_hastane.csv")
    s = pl.planla(o.komut)
    assert s.alternatifler                                         # tarih sütunu sorusu var
    o.beklenen = s.plan                                            # ilk plan doğru kabul
    assert adim(o, pl, pl, 2, engelleyici=False).tik == 0
    assert adim(o, pl, pl, 2, engelleyici=True).tik == 1


def test_secim_hatirlanir_sonraki_komutta_soru_yok():
    c = Calistirici(Ayarlar(), None, date(2026, 12, 6))
    pl = c.planlayici("sentetik_hastane.csv")
    taburcu = next(a.plan for a in pl.planla("Aylık toplam yatış süresi").alternatifler
                   if a.etiket == "tarih sütunu: Taburcu Tarihi")
    ikinci = pl.planla("Aylık toplam tedavi maliyeti")
    ikinci_taburcu = next(a.plan for a in ikinci.alternatifler if a.etiket == "tarih sütunu: Taburcu Tarihi")
    ornekler = [Ornek("sentetik_hastane.csv", "Aylık toplam yatış süresi", taburcu),
                Ornek("sentetik_hastane.csv", "Aylık toplam tedavi maliyeti", ikinci_taburcu)]
    adimlar = calistir(ornekler, c, None, "a", False)
    assert [x.sonuc for x in adimlar] == ["dogru_1", "dogru_0"]   # ilkinde seçti, ikincide hafıza
    assert adimlar[1].hafiza and ozet(adimlar)["tik"] == 1


def test_anlamamali_red_ve_kayitli_model():
    c = Calistirici(Ayarlar(), None, date(2026, 12, 6))
    adimlar = calistir([Ornek("satis.csv", "merhaba", None, anlamamali=True)], c, None, "a", False)
    assert adimlar[0].sonuc == "red_dogru"
    m = KayitliModel(None, {istem_ozeti([{"role": "user", "content": "x"}]): {
        "plan": {"islem": "sayim"}, "ham": "{}", "sure_ms": 1.0, "hata": "", "istem_jeton": 5, "uyari": ""}})
    assert m.plan_uret([{"role": "user", "content": "x"}], {}).plan.islem.value == "sayim"
    assert m.plan_uret([{"role": "user", "content": "y"}], {}).hata == "kayıtta yok"


def test_taze_tur_dosyasi_korunur(tmp_path):
    """Adında 'taze' geçen dosya bayraksız ölçülmez; komut listesi hiç yazılmaz (ROADMAP 'Taze tur dosyası')."""
    from eval.run_experiments import main as olc
    from eval.sanal_kullanici import main as sanal
    d = tmp_path / "taze_tur_deneme.jsonl"
    d.write_text('{"veri": "satis.csv", "komut": "toplam satış tutarı", "beklenen_plan": '
                 '{"islem": "toplam", "olcu": "Satış Tutarı"}}\n', encoding="utf-8")
    assert olc([str(d)]) == 2 and olc([str(d), "--taze-tur", "--hatalar"]) == 2
    assert olc([str(d), "--taze-tur", "--bugun", "2026-12-06"]) == 0
    assert sanal([str(d)]) == 2 and sanal([str(d), "--taze-tur"]) == 0
