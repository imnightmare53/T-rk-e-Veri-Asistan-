"""İki istek koruması (karar 2026-12-09): bölme yok; ikinci istek ilk plana karışmaz, uyarıyla bildirilir."""
from pathlib import Path

import pytest

from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from nlu.kademeli import KademeliPlanlayici
from nlu.planner import Ayarlar, Planlayici
from nlu.schema import AnalizPlani
from nlu.yerel_model import ModelCevabi

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def satis():
    return Planlayici(profille(duzenle(yukle(KOK / "eval" / "datasets" / "satis.csv").df).df), Ayarlar(anlam=False))


@pytest.mark.parametrize("komut,ilk,ikinci", [
    ("bölgelere göre toplam satış tutarını göster ve en çok satan 5 şehri listele",          # işaret 1
     "bölgelere göre toplam satış tutarını göster", "en çok satan 5 şehri listele"),
    ("Ege'deki toplam satış tutarını göster ve Marmara'daki satış sayısını bul",              # işaret 1
     "Ege'deki toplam satış tutarını göster", "Marmara'daki satış sayısını bul"),
    ("şehirlere göre ortalama satış adedini ve aylara göre toplam satış tutarını göster",     # işaret 2
     "şehirlere göre ortalama satış adedini", "aylara göre toplam satış tutarını göster"),
])
def test_iki_istek_ikincisi_plana_karismaz(satis, komut, ilk, ikinci):
    s = satis.planla(komut)
    assert s.adimlar["ilk_istek"] == ilk and s.adimlar["ikinci_istek"] == ikinci
    assert s.plan.siralama is None and s.plan.zaman is None
    assert f"Bu ayrı bir istek, uygulamadım: '{ikinci}'. Ayrıca sorabilirsin." in s.plan.uyarilar
    assert s.plan.to_dict() | {"uyarilar": []} == satis.planla(ilk).plan.to_dict() | {"uyarilar": []}


@pytest.mark.parametrize("komut", [
    "Ankara ve İzmir'deki toplam satış tutarı",                          # değer listesi
    "ocak ve şubat aylarında toplam satış adedi",
    "bölgelere göre toplam satış tutarını hesapla ve grafikte göster",   # yalnız biçim
    "şehirlere göre toplam satış tutarını göster ve büyükten küçüğe sırala",
    "bölgelere göre toplam satış adedini ve satış tutarını göster",      # tek gruplama, iki ölçü
    "şehirlere göre toplam satış tutarını hesapla ve en yüksek olanı göster",   # geri gönderme
    "Ege ve Akdeniz bölgelerinde aylara göre toplam satış tutarı",
])
def test_tek_istek_bolunmez(satis, komut):
    assert "ikinci_istek" not in satis.planla(komut).adimlar


def test_degerin_icindeki_ve_sinir_degil():
    import pandas as pd
    df = pd.DataFrame({"Klinik": ["Kadın Hastalıkları ve Doğum", "Kardiyoloji"] * 3, "Süre": [1, 2, 3, 4, 5, 6]})
    pl = Planlayici(profille(df), Ayarlar(anlam=False))
    assert "ikinci_istek" not in pl.planla("Kadın Hastalıkları ve Doğum kliniğinde ortalama süre").adimlar


class _Model:
    def __init__(self):
        self.istemler = []

    def plan_uret(self, mesajlar, sema):
        self.istemler.append(str(mesajlar))
        return ModelCevabi(AnalizPlani.from_dict({"islem": "toplam", "olcu": "Satış Tutarı", "olcu2": None,
                                                  "boyut": "Bölge", "zaman": None, "filtreler": [],
                                                  "siralama": None}), "", 1.0, "")


def test_modele_yalniz_ilk_istek_gider(satis):
    m = _Model()
    komut = "bölgelere göre toplam fiyatı göster ve en çok satan 5 şehri listele"   # 'fiyat' bilinmeyen: modele
    s = KademeliPlanlayici(satis, m).planla(komut)
    assert "ikinci_istek" in s.adimlar
    assert m.istemler and all("şehri listele" not in i for i in m.istemler)


def test_uzun_deger_tek_kelimeye_yenilmez():
    """'Kadın Hastalıkları ve Doğum' tek değer; 'kadın' -> Cinsiyet eşleşmesi onu bölmez (karar 2026-12-09)."""
    import pandas as pd
    df = pd.DataFrame({"Klinik": ["Kadın Hastalıkları ve Doğum", "Çocuk Sağlığı ve Hastalıkları", "Kardiyoloji"] * 2,
                       "Cinsiyet": ["Kadın", "Erkek"] * 3, "Süre": [1, 2, 3, 4, 5, 6]})
    pl = Planlayici(profille(df), Ayarlar(anlam=False))
    for deger in ("Kadın Hastalıkları ve Doğum", "Çocuk Sağlığı ve Hastalıkları"):
        p = pl.planla(f"{deger} kliniğinde ortalama süre").plan
        assert [(f.sutun, f.deger) for f in p.filtreler] == [("Klinik", deger)]
    assert [(f.sutun, f.deger) for f in pl.planla("kadın hastaların ortalama süresi").plan.filtreler] == \
        [("Cinsiyet", "Kadın")]
