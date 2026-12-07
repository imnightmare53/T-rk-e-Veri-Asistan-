"""Kapsam denetimi (D6; dış hata analizi paketinden, KS 6, 2026-12-06).

Sistemin yapamayacağı ya da yapmaması gereken komutlar eskiden kelime eşleşmesiyle bir analize çevriliyor,
kullanıcıya yanlış bir sayı dönüyordu:

    satışları sil                  -> toplam satış tutarı          (veri değiştirme: ROADMAP'te "Won't")
    Ahmet Yılmaz'ın maaşı ne kadar -> bütün çalışanların toplam maaşı  (veride olmayan kişi)
    yarın kaç müşteri gelir        -> müşteri numarasına göre sayım   (tahmin: kapsam dışı)

Üç denetim (kurallar resources/kapsam.json'da):
  1. Veriyi değiştiren fiil, istek ya da emir biçiminde: "sil", "silin", "silebilir misin", "siler misin",
     "silmek istiyorum". Yalın emir her yerde, diğer biçimler yalnız yüklemde (son içerik kelimesi) aranır.
     "kaç kayıt silindi", "düzenlenen etkinlik sayısı" analiz sorusudur, durdurulmaz.
  2. Gelecek / tahmin: yarın, haftaya, önümüzdeki, tahmin, öngörü; "gelecek" + dönem (ay, yıl...) ya da cümle
     sonunda; son iki içerik kelimesinde gelecek zaman eki (-ecek/-acak: "olacak"). Sütun ya da değer adının
     parçası olan kelimeler ("İçecek" kategorisi, "Tahmini Teslim Tarihi") sayılmaz.
  3. Özel ad: kesme işaretli ("Yılmaz'ın") ya da büyük harfle yazılmış, sözlükte karşılığı olmayan ve hiçbir
     sütun/değer/zaman ifadesine eşleşmeyen kelime grubu ("Ahmet Yılmaz"). Bu modül adları bulur; planlayıcı
     verinin metin hücrelerinde arar: tam olarak varsa filtre olur (AdSoyad == "Ahmet Yılmaz"). Yoksa
     (Karar 6b) komut durdurulmaz, uyarıyla yanıtlanır: "'Ahmet Yılmaz' veride bulunamadı, dikkate alınmadı".
     Paketteki gibi durdurmak "Türkiye'deki müzeler" gibi zararsız komutları da yanıtsız bırakırdı.

Ablasyon: Ayarlar.kapsam_denetimi=False.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

from nlu.normalizer import KELIME, Token
from nlu.sozluk import KAYNAKLAR
from nlu.stemmer import KESMELER
from ortak.metin import ascii_katla, tr_kucuk_harf

if TYPE_CHECKING:
    from nlu.column_matcher import Eslesme
    from nlu.zaman import ZamanIfadesi

DEGISTIRME, TAHMIN, BILINMEYEN_AD, DESTEKSIZ = "veri_degistirme", "tahmin", "bilinmeyen_ad", "desteksiz"
DESTEKSIZ_KISIM = "desteksiz_kisim"      # komutun bir kısmı şemada ifade edilemiyor (Grup 5): kısmi cevap
OLUMSUZ_VARLIK = ("bulunmayan", "olmayan", "icermeyen", "almayan", "barindirmayan")
TEKRAR_FIILI = ("eden", "edilen", "lanan", "lenen")
_KELIME_RE = re.compile(r"[^\W\d_][\w'’`´]*")


@dataclass
class KapsamSonucu:
    tur: str                       # DEGISTIRME | TAHMIN | BILINMEYEN_AD
    kanit: str                     # komuttaki kelime(ler): "sil", "yarın", "Ahmet Yılmaz"
    mesaj: str                     # kullanıcıya gösterilecek metin


@dataclass
class OzelAd:
    ad: str                        # "Ahmet Yılmaz" (komuttaki yazılışıyla, ek ve kesme olmadan)
    bas: int                       # token aralığı [bas, bit)
    bit: int


@lru_cache(maxsize=1)
def _kurallar() -> dict:
    veri = json.loads((KAYNAKLAR / "kapsam.json").read_text(encoding="utf-8"))
    kokler = "|".join(veri["degistiren_kokler"])
    return {
        "yalin_emir": re.compile(rf"^(?:{kokler})(?:y?(?:in|un|iniz|unuz))?$"),
        "istek": re.compile(rf"^(?:{kokler})(?:{veri['istek_ekleri']})?$"),
        "atlanan": frozenset(veri["atlanan_sonlar"]),
        "gelecek": frozenset(veri["gelecek_kelimeleri"]),
        "gelecek_bas": tuple(veri["gelecek_baslari"]),
        "donem": frozenset(veri["gelecek_donem_kelimeleri"]),
        "gelecek_disi": frozenset(veri["gelecek_zaman_disi"]),
    }


def _y(t: Token | None) -> str:
    """Yazılış, kesmeden önceki kısım, Türkçe karaktersiz."""
    if t is None:
        return ""
    yuzey = t.yuzey
    for k in KESMELER:
        yuzey = yuzey.split(k)[0]
    return ascii_katla(yuzey)


def _kesmeli(t: Token) -> bool:
    return any(k in t.yuzey for k in KESMELER)


def _kapali(eslesmeler: list[Eslesme], zamanlar: list[ZamanIfadesi] = ()) -> set[int]:
    """Bir sütun/değer eşleşmesinin (yakın yazım hariç) ya da zaman ifadesinin parçası olan token'lar."""
    from nlu.column_matcher import BULANIK
    kapali = {i for e in eslesmeler if e.secilen.kanitlar[0].tur != BULANIK for i in range(e.bas, e.bit)}
    return kapali | {i for z in zamanlar for i in range(z.bas, z.bit)}


# ---------------------------------------------------------------------------
def kapsam_disi(tokenler: list[Token], eslesmeler: list[Eslesme]) -> KapsamSonucu | None:
    """Veri değiştirme ya da tahmin isteği (1. ve 2. denetim); plan şemasında olmayan hesap (4. denetim)."""
    return _degistirme(tokenler) or _tahmin(tokenler, eslesmeler) or _desteksiz(tokenler, eslesmeler)


def _desteksiz(tokenler: list[Token], eslesmeler: list[Eslesme]) -> KapsamSonucu | None:
    """Şemada karşılığı olmayan hesaplar (README: desteklenmeyen istek anlamamalıdır): oran/yüzde ("SGK'lı
    hastaların oranı") ve farklı değer sayımı ("kaç farklı müşteri"). Kelime bir sütunun adıysa ("İndirim Oranı")
    durdurulmaz."""
    kapali = _kapali(eslesmeler)
    for i, t in enumerate(tokenler):
        if i in kapali or t.tur != KELIME:
            continue
        y, onceki = _y(t), _y(tokenler[i - 1] if i > 0 else None)
        if y.startswith(("oran", "yuzde")) or (y.startswith(("farkli", "benzersiz")) and onceki == "kac"):
            ne = "oran / yüzde" if y.startswith(("oran", "yuzde")) else "farklı değer sayımı"
            return KapsamSonucu(DESTEKSIZ, t.yuzey,
                                f"'{t.yuzey}': {ne} hesabı henüz desteklenmiyor. Sayıları ayrı ayrı sorabilirsiniz "
                                "(ör. \"sigorta türlerine göre hasta sayısı\").")
    return None


def kismen_desteksiz(tokenler: list[Token], eslesmeler: list[Eslesme], tarih_sayisi: int,
                     grup_sutunlari: set[str] = frozenset(), yon_cifti: bool = False) -> KapsamSonucu | None:
    """Komutun bir kısmı plan şemasında ifade edilemiyor (Grup 5, katman 2; karar 2026-12-07). Komut reddedilmez,
    kısmen anlaşıldı denir: anlaşılan kısmın planı ancak istenirse ve "sorunun tamamı değil" uyarısıyla gösterilir.

        aynı / tekrar eden       "her ilçedeki aynı yaştaki evler"   kayıtları birbiriyle eşleştirme
        grup düzeyinde olumsuz   "tatlı bulunmayan kafeler"          değer + olumsuz varlık fiili + grup adı
                                                                    ("teslim edilmemiş kargolar" satır düzeyinde:
                                                                    olumsuzluk değere bağlı, desteklenir)
        iki tarih arası süre     "en kısa sürede iade edilen"       "süre" bir sütuna bağlanmadı, iki tarih var
    """
    kapali = _kapali(eslesmeler)
    if yon_cifti:                          # Grup 3, karar 2b: iki yön birlikte şemada ifade edilemez
        from nlu.planner import yon_kelimeleri
        metin = " ".join(_y(t) for t in tokenler)
        ifade = next((i for i in yon_kelimeleri()["her_iki_yon"] if i in metin), None)
        if ifade is not None:
            return KapsamSonucu(DESTEKSIZ_KISIM, ifade, f"'{ifade}': iki yönü birlikte sorgulama henüz "
                                                        "desteklenmiyor; iki yönü ayrı ayrı sorabilirsiniz")
    # grup adı: değerin kendi sütunu dışında gruplanabilir bir sütun ("kafeler" -> şube); ölçüye bağlanan ad
    # ("satışlar") satırın kendisidir, olumsuzluk satır düzeyindedir
    grup = {i for e in eslesmeler if e.deger is None and e.sutun in grup_sutunlari for i in range(e.bas, e.bit)}
    for i, t in enumerate(tokenler):
        if i in kapali or t.tur != KELIME:
            continue
        y = _y(t)
        sonraki = tokenler[i + 1] if i + 1 < len(tokenler) else None
        if y.startswith("ayni") and sonraki is not None and sonraki.tur == KELIME:
            ifade = f"{t.yuzey} {sonraki.yuzey}"
            return KapsamSonucu(DESTEKSIZ_KISIM, ifade, f"'{ifade}': kayıtları birbiriyle eşleştirme (aynı değere "
                                                        "sahip olanları bulma) henüz desteklenmiyor")
        if y.startswith("tekrar") and sonraki is not None and _y(sonraki).startswith(TEKRAR_FIILI):
            ifade = f"{t.yuzey} {sonraki.yuzey}"
            return KapsamSonucu(DESTEKSIZ_KISIM, ifade, f"'{ifade}': tekrar eden kayıtları bulma henüz "
                                                        "desteklenmiyor")
        # değer + (satır adı) + olumsuz varlık fiili + hemen ardından grup adı: "tatlı bulunmayan kafeler",
        # "Kayıp gönderisi bulunmayan firmalar"; grup adı değerin kendi sütunu olmamalı
        if y.startswith(OLUMSUZ_VARLIK) and i + 1 in grup:
            d = next((e for e in eslesmeler if e.deger is not None and e.bit in (i, i - 1)
                      and (e.bit == i or tokenler[i - 1].tur == KELIME)), None)
            g = next(e for e in eslesmeler if e.bas <= i + 1 < e.bit)
            if d is not None and g.sutun != d.sutun:
                ifade = " ".join(x.yuzey for x in tokenler[d.bas:i + 1])
                return KapsamSonucu(DESTEKSIZ_KISIM, ifade, f"'{ifade}': hiç böyle satırı olmayan grupları bulma "
                                                            "henüz desteklenmiyor (satır düzeyinde sorulabilir)")
        if y.startswith("sure") and tarih_sayisi >= 2:
            return KapsamSonucu(DESTEKSIZ_KISIM, t.yuzey, f"'{t.yuzey}': iki tarih arasındaki süre hesabı henüz "
                                                          "desteklenmiyor (tabloda süre sütunu yok)")
    return None


def _degistirme(tokenler: list[Token]) -> KapsamSonucu | None:
    k = _kurallar()
    sozcukler = [t for t in tokenler if t.tur != "isaret"]
    bulunan = next((t for t in sozcukler if k["yalin_emir"].match(_y(t))), None)
    if bulunan is None:
        sonlar = [t for t in sozcukler if _y(t) not in k["atlanan"]]
        if sonlar and k["istek"].match(_y(sonlar[-1])):
            bulunan = sonlar[-1]
    if bulunan is None:
        return None
    return KapsamSonucu(DEGISTIRME, bulunan.yuzey,
                        f"'{bulunan.yuzey}': veriyi değiştiren işlemler (silme, güncelleme, düzenleme) yapılmaz. "
                        "Sistem yalnız analiz eder; yüklediğiniz dosya hiçbir zaman değiştirilmez. Bir kısmını "
                        "analiz dışı bırakmak için 'hariç' kullanabilirsiniz (ör. \"İstanbul hariç toplam satış\").")


def _tahmin(tokenler: list[Token], eslesmeler: list[Eslesme]) -> KapsamSonucu | None:
    k = _kurallar()
    kapali = _kapali(eslesmeler)
    icerik = [i for i, t in enumerate(tokenler) if t.tur == KELIME and i not in kapali]
    bulunan = None
    for n, i in enumerate(icerik):
        y, sonraki = _y(tokenler[i]), _y(tokenler[i + 1] if i + 1 < len(tokenler) else None)
        if ((y in k["gelecek"] and sonraki != "gore") or y.startswith(k["gelecek_bas"])
                or (y == "gelecek" and (sonraki in k["donem"] or n == len(icerik) - 1))):
            bulunan = tokenler[i]
            break
    if bulunan is None:
        bulunan = next((tokenler[i] for i in icerik[-2:]
                        if _y(tokenler[i]).endswith(("ecek", "acak", "ecekler", "acaklar"))
                        and _y(tokenler[i]) not in k["gelecek_disi"]), None)
    if bulunan is None:
        return None
    return KapsamSonucu(TAHMIN, bulunan.yuzey,
                        f"'{bulunan.yuzey}': bu bir tahmin sorusu. Veri yalnız geçmiş kayıtları içeriyor; "
                        "ileriye dönük tahmin bu sistemin kapsamında değil. Geçmiş dönemleri sorabilirsiniz "
                        "(ör. \"son 3 ayın aylık toplam satışı\").")


# ---------------------------------------------------------------------------
def ozel_adlar(komut: str, tokenler: list[Token], eslesmeler: list[Eslesme],
               zamanlar: list[ZamanIfadesi]) -> list[OzelAd]:
    """Komuttaki, hiçbir şeye eşleşmeyen özel adlar (3. denetim). Aranması planlayıcıdadır."""
    birim_kelimeleri = _birim_kelimeleri()
    kapali = _kapali(eslesmeler, zamanlar)
    buyuk = _buyuk_harfliler(komut)

    def parca(i: int) -> bool:
        t = tokenler[i]
        return (t.tur == KELIME and i not in kapali and not t.kayitlar and _y(t) not in birim_kelimeleri
                and (_kesmeli(t) or t.kaynak == "kural" or _y(t) in buyuk))

    sonuc, i = [], 0
    while i < len(tokenler):
        if not parca(i):
            i += 1
            continue
        bas = i
        while i < len(tokenler) and parca(i):
            i += 1
            if _kesmeli(tokenler[i - 1]):                 # kesme adın sonudur: "Ahmet Yılmaz'ın"
                break
        grup = tokenler[bas:i]
        kesme = _kesmeli(grup[-1])
        bilinmeyen = kesme or any(t.kaynak == "kural" for t in grup)
        buyuk_harf = sum(_y(t) in buyuk for t in grup)
        if bilinmeyen and (kesme or buyuk_harf >= 1):
            ad = " ".join(_yazilis(komut, t) for t in grup)
            sonuc.append(OzelAd(ad, bas, i))
    return sonuc


@lru_cache(maxsize=1)
def _birim_kelimeleri() -> frozenset[str]:
    """resources/birimler.json: '65 yaş', '100 TL' gibi birim kelimeleri özel ad değildir."""
    veri = json.loads((KAYNAKLAR / "birimler.json").read_text(encoding="utf-8"))["birimler"]
    return frozenset(k for d in veri.values() for k in d["kelimeler"])


def _buyuk_harfliler(komut: str) -> set[str]:
    """Büyük harfle başlayan kelimeler (Türkçe karaktersiz, eksiz). Cümle başındaki kelime yalnız ardından büyük
    harfli başka bir kelime geliyorsa sayılır ("Ahmet Yılmaz..."; "Toplam satış" değil)."""
    kelimeler = [(m.group(), m.start()) for m in _KELIME_RE.finditer(komut)]
    sonuc = set()
    for n, (k, bas) in enumerate(kelimeler):
        if not k[0].isupper():
            continue
        once = komut[:bas].rstrip()
        cumle_basi = not once or once[-1] in ".!?:"
        sonraki_buyuk = n + 1 < len(kelimeler) and kelimeler[n + 1][0][0].isupper()
        if not cumle_basi or sonraki_buyuk:
            sonuc.add(_y(Token(k, k)))
    return sonuc


def _yazilis(komut: str, t: Token) -> str:
    """Token'ın komuttaki büyük/küçük harf yazılışı, kesme ve ekleri olmadan: "Yılmaz'ın" -> "Yılmaz"."""
    hedef = _y(t)
    for m in _KELIME_RE.finditer(komut):
        k = m.group()
        for kesme in KESMELER:
            k = k.split(kesme)[0]
        if ascii_katla(tr_kucuk_harf(k)) == hedef:
            return k
    return hedef
