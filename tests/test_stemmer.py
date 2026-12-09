"""nlu/stemmer.py testleri."""
import pytest

from nlu import stemmer

from nlu.stemmer import (
    ARAC, BELIRTME, BULUNMA, CIKMA, COGUL, EDILGEN, ILGI, IYELIK, KI, LIK, SIFAT_FIIL_AN, SIFAT_FIIL_DIK,
    SIFAT_FIIL_MIS, YONELME, cozumle, govde,
)

# satis.csv'den çıkacak sözlüğe benzer: sütun kökleri + değerler + birkaç alan kelimesi
SOZLUK = {
    "satış", "tutar", "adet", "bölge", "şehir", "ürün", "kategori", "tarih", "müşteri",
    "rize", "istanbul", "ankara", "ege", "marmara", "kocaeli",
    "ay", "yıl", "kasım", "ekim", "ortalama", "toplam", "ile", "göster", "listele",
}


def coz(kelime, sozluk=SOZLUK):
    c = cozumle(kelime, sozluk)[0]
    return c.kok, c.ek_turleri


# --- temel ekler -------------------------------------------------------------
@pytest.mark.parametrize("kelime, kok, ekler", [
    ("satışların", "satış", (COGUL, ILGI)),
    ("bölgelere", "bölge", (COGUL, YONELME)),
    ("bölgeye", "bölge", (YONELME,)),          # y kaynaştırması
    ("aylık", "ay", (LIK,)),
    ("aylara", "ay", (COGUL, YONELME)),
    ("şehirde", "şehir", (BULUNMA,)),
    ("satışta", "satış", (BULUNMA,)),          # ş sert ünsüz -> ta
    ("bölgeden", "bölge", (CIKMA,)),
    ("adetle", "adet", (ARAC,)),
    ("müşterilerin", "müşteri", (COGUL, ILGI)),
    ("kategorinin", "kategori", (ILGI,)),      # n kaynaştırması (ünlüden sonra)
])
def test_temel_ekler(kelime, kok, ekler):
    assert coz(kelime) == (kok, ekler)


# --- ek zincirleri -----------------------------------------------------------
@pytest.mark.parametrize("kelime, kok, ekler", [
    ("bölgelerdeki", "bölge", (COGUL, BULUNMA, KI)),
    ("bölgedekilerin", "bölge", (BULUNMA, KI, COGUL, ILGI)),
    ("kategorisine", "kategori", (IYELIK, YONELME)),     # s ve n kaynaştırması
    ("kategorisinde", "kategori", (IYELIK, BULUNMA)),
    ("aylıkların", "ay", (LIK, COGUL, ILGI)),
])
def test_ek_zincirleri(kelime, kok, ekler):
    assert coz(kelime) == (kok, ekler)


def test_tutarlarinin():
    # tutar + ları + n + ın: "ları" iyelik (3. çoğul) ya da çoğul + iyelik olabilir; kök ve ilgi kesin
    kok, ekler = coz("tutarlarının")
    assert kok == "tutar" and ekler[-1] == ILGI and IYELIK in ekler


def test_belirsiz_ek_alternatif_olarak_saklanir():
    # "satışları": satış + ları (iyelik) | satış + lar + ı (iyelik ya da belirtme)
    adaylar = {c.ek_turleri for c in cozumle("satışları", SOZLUK) if c.kok == "satış"}
    assert {(IYELIK,), (COGUL, IYELIK), (COGUL, BELIRTME)} <= adaylar


# --- tuzaklar: aşırı kesme ---------------------------------------------------
@pytest.mark.parametrize("kelime", ["rize", "kasım", "ekim", "ile", "ortalama", "kocaeli", "listele"])
def test_sozlukteki_kelime_bolunmez(kelime):
    assert coz(kelime) == (kelime, ())


@pytest.fixture
def genel_liste_yok(monkeypatch):
    monkeypatch.setattr(stemmer, "genel_kelimeler", lambda: frozenset())


def test_sozluk_olmadan_asiri_kesme_olur(genel_liste_yok):
    """Sözlüğün neden gerekli olduğunu belgeler (genel kelime listesi de yokken)."""
    assert govde("rize") == "riz"            # riz + e (yönelme)
    assert govde("ortalama") == "ortalam"    # ortalam + a
    assert govde("ankara") == "ankar"


def test_genel_kelime_listesi_asiri_kesmeyi_onler():
    """resources/genel_kelimeler.txt (KeNet): veri sözlüğünde olmayan gerçek kelimeler bölünmez."""
    assert govde("fatura") == "fatura"       # fatur + a değil
    assert govde("satıcı") == "satıcı"       # satıç + ı değil
    assert govde("ortalama") == "ortalama"
    assert govde("şehre") == "şehir"         # ünlü düşmesi listeyle doğrulanır
    assert govde("kalemlere") == "kalem"     # ekli kelime yine çözülür
    assert govde("adedi") == "adet"          # listede "adedi" de var; ek ayıran önce gelir
    assert cozumle("fatura")[0].kaynak == "genel"


def test_ek_almis_deger():
    assert coz("rize'de") == ("rize", (BULUNMA,))
    assert coz("rizede") == ("rize", (BULUNMA,))
    assert coz("ankara'daki") == ("ankara", (BULUNMA, KI))


# --- tuzaklar: kök değişmesi -------------------------------------------------
@pytest.mark.parametrize("kelime, kok, ekler", [
    ("şehre", "şehir", (YONELME,)),          # ünlü düşmesi
    ("şehri", "şehir", (IYELIK,)),
    ("şehirlere", "şehir", (COGUL, YONELME)),
    ("adedi", "adet", (IYELIK,)),            # ünsüz yumuşaması
    ("adede", "adet", (YONELME,)),
])
def test_kok_degismesi(kelime, kok, ekler):
    assert coz(kelime) == (kok, ekler)


@pytest.mark.parametrize("kelime, kok", [
    ("adedi", "adet"), ("kitabı", "kitap"), ("ağacı", "ağaç"), ("sokağa", "sokak"), ("rengi", "renk"),
])
def test_yumusama_sozluksuz_kuralla(kelime, kok):
    assert govde(kelime) == kok


def test_unlu_dusmesi_yalnizca_sozlukle(genel_liste_yok):
    assert govde("şehre") == "şehr"          # sözlüksüz: geri alınamaz
    assert govde("şehre", {"şehir"}) == "şehir"


# --- sütun adlarının kendisi (sözlük kurulurken sözlüksüz çözümlenir) --------
@pytest.mark.parametrize("kelime, kok", [("tutarı", "tutar"), ("kategorisi", "kategori"), ("adedi", "adet")])
def test_sutun_adi_kelimeleri(kelime, kok):
    assert govde(kelime) == kok


# --- ses kuralları -----------------------------------------------------------
def test_unlu_uyumu_sozluksuz_zorunlu():
    # "kalemlar": -lar kalın, kalem ince -> uyumsuz, bölünmez
    assert cozumle("kalemlar")[0].ekler == ()
    assert coz("kalemler", set()) == ("kalem", (COGUL,))


def test_sozlukteki_kokte_uyum_esnek():
    # Yazım hatası ve alıntı kelimelere tolerans: "satışda" (doğrusu satışta), "saatler" (saat: alıntı)
    c = cozumle("satışda", SOZLUK)[0]
    assert (c.kok, c.ek_turleri, c.uyumlu) == ("satış", (BULUNMA,), False)
    assert govde("saatler", {"saat"}) == "saat"


def test_uyumlu_cozumleme_once_gelir():
    c = cozumle("satışta", SOZLUK)[0]
    assert c.uyumlu and c.kaynak == "sozluk"


def test_n_kaynastirmasi_iyelik_ister():
    # "bölgene" içindeki "ne" (n + yönelme) yalnızca iyelikten sonra gelir; "bölge" + "ne" geçersiz
    assert all(c.ek_turleri != (YONELME,) or c.ekler[0].yuzey != "ne"
               for c in cozumle("bölgene", SOZLUK) if c.kok == "bölge")


def test_ki_bulunma_ya_da_ilgi_ister():
    # "bölgeki": -ki'den önce -de/-in yok -> -ki ayrılmaz
    assert all(KI not in c.ek_turleri for c in cozumle("bölgeki", SOZLUK))


# --- kesme işareti ve sayılar ------------------------------------------------
@pytest.mark.parametrize("kelime, kok, ekler", [
    ("İstanbul'daki", "istanbul", (BULUNMA, KI)),
    ("istanbuldaki", "istanbul", (BULUNMA, KI)),     # kesmesiz yazım: aynı sonuç
    ("İSTANBUL’DA", "istanbul", (BULUNMA,)),          # tipografik kesme, büyük harf
    ("2024'te", "2024", (BULUNMA,)),
    ("2024te", "2024", (BULUNMA,)),
    ("1000'den", "1000", (CIKMA,)),
    ("1.000den", "1.000", (CIKMA,)),
    ("5'ten", "5", (CIKMA,)),
])
def test_kesme_ve_sayilar(kelime, kok, ekler):
    assert coz(kelime) == (kok, ekler)


def test_kesme_sozlukte_olmayan_ozel_ad():
    c = cozumle("Trabzon'daki", SOZLUK)[0]
    assert (c.kok, c.ek_turleri, c.kaynak) == ("trabzon", (BULUNMA, KI), "kesme")


def test_kesmeden_sonra_taninmayan_ek():
    c = cozumle("ankara'xyz", SOZLUK)[0]
    assert (c.kok, c.ek_turleri) == ("ankara", ("bilinmiyor",))


def test_sayi_tek_basina():
    assert coz("2024") == ("2024", ())


# --- kaynak bilgisi ----------------------------------------------------------
def test_kaynak_bilgisi():
    assert cozumle("bölgelere", SOZLUK)[0].kaynak == "sozluk"
    assert cozumle("kalemlere", SOZLUK)[0].kaynak == "genel"
    assert cozumle("xyzlere", SOZLUK)[0].kaynak == "kural"


def test_gercek_komut_kelimeleri():
    """satis.jsonl'deki komutlarda geçen çekimli kelimeler."""
    beklenen = {
        "bölgelere": "bölge", "satışları": "satış", "yılında": "yıl", "şehirde": "şehir",
        "kategorilerinin": "kategori", "tutarlarının": "tutar", "adedine": "adet",
        "tutarını": "tutar", "ayındaki": "ay", "adedi": "adet",
    }
    for kelime, kok in beklenen.items():
        assert govde(kelime, SOZLUK) == kok, kelime


# --- sıfat-fiil ----------------------------------------------------------------
@pytest.mark.parametrize("kelime, kok, ekler", [
    ("yapıldığı", "yap", (EDILGEN, SIFAT_FIIL_DIK, IYELIK)),     # eski hata: "yapıldık + ı"
    ("yapılan", "yap", (EDILGEN, SIFAT_FIIL_AN)),
    ("satılan", "sat", (EDILGEN, SIFAT_FIIL_AN)),
    ("satılmış", "sat", (EDILGEN, SIFAT_FIIL_MIS)),
    ("satılanların", "sat", (EDILGEN, SIFAT_FIIL_AN, COGUL, ILGI)),   # sıfat-fiil ad gibi çekimlenir
    ("sattığı", "sat", (SIFAT_FIIL_DIK, IYELIK)),                # ş/t sert: -tIk
    ("yaptığımız", "yap", (SIFAT_FIIL_DIK, IYELIK)),             # 1. çoğul iyelik
    ("yapıldığında", "yap", (EDILGEN, SIFAT_FIIL_DIK, IYELIK, BULUNMA)),
    ("olduğu", "ol", (SIFAT_FIIL_DIK, IYELIK)),
    ("gerçekleşen", "gerçekleş", (SIFAT_FIIL_AN,)),
    ("ödenen", "öde", (EDILGEN, SIFAT_FIIL_AN)),                 # ünlüden sonra edilgen -n
    ("harcanan", "harca", (EDILGEN, SIFAT_FIIL_AN)),
    ("edilen", "et", (EDILGEN, SIFAT_FIIL_AN)),                  # yumuşama geri alınır: ed -> et
    ("eden", "et", (SIFAT_FIIL_AN,)),
    ("kaydedilen", "kaydet", (EDILGEN, SIFAT_FIIL_AN)),
])
def test_sifat_fiil(kelime, kok, ekler):
    assert coz(kelime) == (kok, ekler)


@pytest.mark.parametrize("kelime", ["satır", "satış", "olay", "kutu", "kazanç", "edirne"])
def test_sifat_fiil_adlari_bolmez(kelime):
    # fiil köküyle başlayan adlar (sat-ır, ol-ay, kazan-ç) sıfat-fiil sanılmaz
    assert coz(kelime, SOZLUK | {kelime}) == (kelime, ())


def test_sifat_fiil_sozlukteki_kelimeyi_bolmez():
    # "Ödemiş" (ilçe) veride değer olarak varsa öde + miş diye bölünmez
    assert coz("ödemiş", SOZLUK | {"ödemiş"}) == ("ödemiş", ())
    assert coz("ödemiş")[0] == "öde"


def test_sifat_fiil_yalnizca_fiil_koklerinde():
    # "kalan" kal + an olabilir ama "kal" fiil kökleri listesinde yok: çözülmez
    assert coz("kalan") == ("kalan", ())


@pytest.mark.parametrize("kelime, kok", [
    ("satışlarımız", "satış"), ("müşterimiz", "müşteri"), ("bölgemizde", "bölge"),
])
def test_birinci_cogul_iyelik(kelime, kok):
    assert coz(kelime)[0] == kok and IYELIK in coz(kelime)[1]


def test_kesin_sinirli_cozumleme_karma_tohumundan_bagimsiz():
    """'70i': belirtme ile iyelik eşit; seçim küme sırasına bırakılmaz (eşitlikte iyelik)."""
    import subprocess
    import sys
    kod = "from nlu.stemmer import cozumle; print(cozumle('70i')[0].ek_turleri)"
    ciktilar = {subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True,
                               env={**__import__("os").environ, "PYTHONHASHSEED": str(t)}).stdout.strip()
                for t in range(8)}
    assert len(ciktilar) == 1, ciktilar
    assert "iyelik" in ciktilar.pop()
