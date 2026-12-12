"""Arayüzün arayüz dışı yardımcıları: Türkçe sayı/tarih biçimi, rol kararlarının saklanması, rol_uzerine_yaz."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.planner import Planlayici
from nlu.roles import Rol
from nlu.secim import Secici, kullanici_rolleri
from ui import bicim
from ui import sutunlar as S

KOK = Path(__file__).resolve().parents[1]
SATIS = KOK / "eval" / "datasets" / "satis.csv"
KENAR = KOK / "eval" / "rol_deneme" / "veri" / "rol_kenar_durumlari.csv"


@pytest.fixture(autouse=True)
def uygulama_klasoru(tmp_path, monkeypatch):
    monkeypatch.setenv("TVA_UYGULAMA_KLASORU", str(tmp_path / "tva"))
    return tmp_path / "tva"


def _planlayici(yol: Path) -> Planlayici:
    return Planlayici(profille(duzenle(yukle(yol).df).df))


# --- Türkçe sayı ve tarih ----------------------------------------------------------------------------------
@pytest.mark.parametrize("x, basamak, birim, beklenen", [
    (1269024.42, 0, "TL", "1.269.024 TL"),
    (5513.76, 2, "", "5.513,76"),
    (5513.7, 2, "", "5.513,70"),
    (1269024, 2, "", "1.269.024"),
    (-1234567.5, 1, "", "-1.234.567,5"),
    (0.5, 2, "", "0,50"),
    (999.999, 2, "", "1.000"),
    (float("nan"), 2, "", "–"),
    (None, 2, "", "–"),
])
def test_sayi(x, basamak, birim, beklenen):
    assert bicim.sayi(x, basamak, birim) == beklenen


def test_tarih_ve_donem():
    assert bicim.tarih(pd.Timestamp("2024-03-05")) == "05.03.2024"
    assert bicim.tarih(pd.Timestamp("2024-03-05 18:30")) == "05.03.2024 18:30"
    assert bicim.donem("2023-01-04", "2024-12-28") == "Oca 2023 – Ara 2024"
    assert bicim.donem("2024-08-01", "2024-08-30") == "Ağu 2024"


# --- rol kararlarının saklanması ---------------------------------------------------------------------------
def test_kararlar_yazilir_ve_geri_okunur(uygulama_klasoru):
    k = {"Kod": {"rol": "olcu", "kaynak": "soru"}, "Bölge": {"rol": "kimlik", "kaynak": "kullanici"}}
    S.kararlari_yaz("a" * 64, k)
    S.kararlari_yaz("b" * 64, {"X": {"rol": "zaman", "kaynak": "soru"}})
    assert S.kararlar_yolu() == uygulama_klasoru / "rol_kararlari.json"
    assert S.kararlari_oku("a" * 64) == k
    assert S.kararlari_oku("b" * 64) == {"X": {"rol": "zaman", "kaynak": "soru"}}
    assert S.kararlari_oku("c" * 64) == {}
    S.kararlari_yaz("a" * 64, {})                       # üzerine yazılır, ötekine dokunulmaz
    assert S.kararlari_oku("a" * 64) == {}
    assert S.kararlari_oku("b" * 64) != {}


def test_bozuk_karar_dosyasi_bos_sayilir(uygulama_klasoru):
    uygulama_klasoru.mkdir(parents=True)
    (uygulama_klasoru / "rol_kararlari.json").write_text("{bozuk", encoding="utf-8")
    assert S.kararlari_oku("a" * 64) == {}


def test_yuklenen_dosyanin_kopyasi_kalmaz(uygulama_klasoru, tmp_path, monkeypatch):
    import tempfile
    gecici = tmp_path / "gecici"
    gecici.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(gecici))
    icerik = SATIS.read_bytes()
    t = S.tablo_yukle("satis.csv", icerik)
    assert not uygulama_klasoru.exists() or not any(uygulama_klasoru.rglob("*"))
    assert not any(gecici.iterdir())                       # geçici kopya okunduktan sonra silindi
    assert len(t.df) == 300
    assert t.sha256 == S.ozet_sha256(icerik) and len(t.sha256) == 64
    assert S.tablo_ozeti(t) == {"ad": "satis.csv", "satir": 300, "sutun": 7,
                                "tarih_araligi": S.tablo_ozeti(t)["tarih_araligi"], "donem": S.tablo_ozeti(t)["donem"]}
    assert " – " in S.tablo_ozeti(t)["tarih_araligi"]


def test_belirsiz_sutunlar_ve_alternatifler():
    t = S.tablo_yukle(KENAR.name, KENAR.read_bytes())
    assert set(t.belirsizler) == {"total_customer_id", "hour_id", "Kod", "Ders Saati", "Ürün Adı"}
    alt = {ad: S.alternatif_rol(t.profil.sutunlar[ad], t.roller[ad]) for ad in t.belirsizler}
    assert alt == {"total_customer_id": "olcu", "hour_id": "kategori", "Kod": "olcu", "Ders Saati": "kategori",
                   "Ürün Adı": "kimlik"}
    assert "0 ile 23 arasında" in S.deger_araligi(t.profil.sutunlar["hour_id"], t.df)


def test_rol_uzerine_yaz_yalniz_farklari_tasir():
    t = S.tablo_yukle(KENAR.name, KENAR.read_bytes())
    kararlar = {"Kod": {"rol": "kimlik", "kaynak": "soru"},            # önerilen rol: P5'e gitmez
                "total_customer_id": {"rol": "olcu", "kaynak": "soru"}}
    assert S.rol_uzerine_yaz(t, kararlar) == {"total_customer_id": "olcu"}


def test_rol_hatasi():
    t = S.tablo_yukle(SATIS.name, SATIS.read_bytes())
    sp = t.profil.sutunlar
    assert S.rol_hatasi(sp["Bölge"], t.roller["Bölge"], "zaman")
    assert S.rol_hatasi(sp["Bölge"], t.roller["Bölge"], "olcu")
    assert S.rol_hatasi(sp["Tarih"], t.roller["Tarih"], "zaman") is None
    assert S.rol_hatasi(sp["Satış Adedi"], t.roller["Satış Adedi"], "kategori") is None


# --- rol_uzerine_yaz: P5 giriş noktası ---------------------------------------------------------------------
def test_kullanici_rolleri_verilmezse_ayni_planlayici():
    pl = _planlayici(KENAR)
    assert kullanici_rolleri(pl) is pl
    assert kullanici_rolleri(pl, {}) is pl
    assert kullanici_rolleri(pl, {"Kod": "kimlik", "Ürün Adı": "kategori"}) is pl     # hiçbir rol değişmiyor


def test_kullanici_rolleri_degisince_kopya_ve_plan_degisir():
    pl = _planlayici(KENAR)
    y = kullanici_rolleri(pl, {"total_customer_id": "olcu"})
    assert y is not pl
    assert pl.roller["total_customer_id"].ana is Rol.KIMLIK                 # asıl planlayıcı değişmez
    assert y.roller["total_customer_id"].ana is Rol.OLCU and "total_customer_id" in y.olculer
    assert y.planla("toplam total customer id").plan.olcu == "total_customer_id"
    with pytest.raises(ValueError):
        kullanici_rolleri(pl, {"Ürün Adı": "zaman"})


@pytest.mark.parametrize("komut", ["aylara göre toplam satış tutarı", "bölgelere göre ortalama satış adedi",
                                   "2024'te Ankara'daki satış sayısı"])
def test_kopya_asil_planlayiciya_sizmaz(komut):
    pl = _planlayici(SATIS)
    once = (dict(pl.roller), set(pl.olculer), list(pl.tarih_sutunlari), dict(pl.deger_kumeleri),
            list(pl.yer_sutunlari), dict(pl.yon_sutunlari))
    temiz = pl.planla(komut).plan.to_dict()
    uzerine = {"Tarih": "kategori", "Satış Adedi": "kategori", "Müşteri No": "olcu"}
    y = kullanici_rolleri(pl, uzerine)
    assert y.tarih_sutunlari == [] and "Satış Adedi" not in y.olculer and "Müşteri No" in y.olculer
    y.planla(komut)                                                    # kopya kullanılır
    Secici(pl, hamlar=_hamlar(pl), rol_uzerine_yaz=uzerine).anla(komut)
    sonra = (dict(pl.roller), set(pl.olculer), list(pl.tarih_sutunlari), dict(pl.deger_kumeleri),
             list(pl.yer_sutunlari), dict(pl.yon_sutunlari))
    assert sonra == once
    assert pl.planla(komut).plan.to_dict() == temiz                     # rol_uzerine_yaz olmadan: değişmemiş hâli
    assert Secici(pl, hamlar=_hamlar(pl)).anla(komut).plan.to_dict() == \
        Secici(_planlayici(SATIS), hamlar=_hamlar(_planlayici(SATIS))).anla(komut).plan.to_dict()


def _hamlar(pl):
    """Model cevabı yerine kural planı (sunucusuz, belirlenimli)."""
    def h(komut, model):
        p = pl.planla(komut).plan
        if p is None:
            return json.dumps({"ret": "anlamsız"}), "stop"
        d = {a: v for a, v in p.to_dict().items() if a not in ("grafik", "guven", "uyarilar")}
        return json.dumps(d, ensure_ascii=False), "stop"
    return h


@pytest.mark.parametrize("komut", ["bölgelere göre toplam satış tutarı", "Ankara'daki satış sayısı",
                                   "aylara göre ortalama satış adedi", "en çok satış yapılan 5 şehir",
                                   "hava durumu nasıl"])
def test_secici_rol_uzerine_yaz_verilmeyince_sonuc_degismez(komut):
    pl = _planlayici(SATIS)
    kararlar = []
    for ek in ({}, {"rol_uzerine_yaz": None}, {"rol_uzerine_yaz": {}}, {"rol_uzerine_yaz": {"Bölge": "kategori"}}):
        s = Secici(pl, hamlar=_hamlar(pl), **ek)
        assert s.pl is pl
        k = s.anla(komut)
        kararlar.append((k.tur, k.plan.to_dict() if k.plan else None, k.sorulan, k.uyari))
    assert all(x == kararlar[0] for x in kararlar)


# --- tema ve tablo biçimi ----------------------------------------------------------------------------------
def test_tema_cssinde_acili_ayrac_yok():
    """Streamlit'in temizleyicisi (DOMPurify, SAFE_FOR_XML) içinde "<" ile başlayan etiket benzeri metin geçen
    <style> öğesini bütünüyle siler: tek bir yorum bütün temayı düşürür (2026-12-12)."""
    from ui.tema import tema_css
    css = tema_css()
    assert "<" not in css and "</" not in css


def test_tablo_bicimi_turkce_ve_degerler_sayi_kalir():
    df = pd.DataFrame({"Bölge": ["Akdeniz", "Ege"], "Toplam": [1117892.44, 892649.1], "Adet": [3165, 12],
                       "Tarih": pd.to_datetime(["2024-03-05", "2024-12-31"])})
    st_ = bicim.tablo(df)
    html = st_.to_html()
    for metin in ("1.117.892,44", "892.649,10", "3.165", "05.03.2024", "31.12.2024"):
        assert metin in html
    assert st_.data["Toplam"].dtype.kind == "f"                    # sıralama sayıya göre


def test_kisa_sayi():
    from ui.bicim import kisa_sayi
    assert kisa_sayi(54847324636.2) == "54,85 milyar"
    assert kisa_sayi(5329196.36) == "5.329.196"
    assert kisa_sayi(1.2e12) == "1,20 trilyon"
    assert kisa_sayi(3165) == "3.165"


def test_ornek_degerler_kimlik_ve_evet_hayir():
    import pandas as pd
    from ui.sutunlar import ornek_degerler
    df = pd.DataFrame({"No": [202400001, 202400002], "SGK": [True, False], "Tutar": [1500.5, 2000.0]})
    assert ornek_degerler(df, "No", duz=True) == "202400001, 202400002"
    assert ornek_degerler(df, "No") == "202.400.001, 202.400.002"
    assert ornek_degerler(df, "SGK") == "evet, hayır"
    assert ornek_degerler(df, "Tutar") == "1.500,50, 2.000"


def test_adim_gostergesi_ilk_adim():
    from ui.tema import adim_gostergesi
    assert "Dosya yükle<" in adim_gostergesi(1) and "Dosya yüklendi" not in adim_gostergesi(1)
    assert "Dosya yüklendi" in adim_gostergesi(2)
