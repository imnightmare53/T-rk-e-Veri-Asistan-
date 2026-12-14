"""Yerel dil modeli bağlantısı (kademeli melez yol, karar 2026-12-07).

Model bilgisayarda llama.cpp sunucusuyla çalışır (bulut yok). Veri dışarı çıkmaz; modele yalnız şema
(sütun adları, türleri, sınırlı sayıda değer) ve komut gider.

Üç parça:
  plan_semasi()  : veri profilinden ve sütun rollerinden JSON şeması. Ölçü alanına yalnız ölçü sütunları, boyut
                   alanına yalnız gruplanabilir sütunlar, filtre değerine yalnız verideki değerler girebilir.
                   llama.cpp şemayı dilbilgisine (GBNF) çevirir: model şemayı bozan token seçemez. Çıktı yine de
                   geçerlilik denetiminden geçer (şemanın desteklenmeyen kısımları sessizce atlanabilir).
  ham_girdi()    : komut + şema özeti.
  zengin_girdi() : komut + şema özeti + kuralların çözümlemesi (kök, ekler, bağlanan sütun/değer, hâl eki rolü).
                   Hipotez: ek çözümlemesi verilen küçük model, ham komut verilenden daha doğru plan üretir.
  kisa_girdi()   : ince ayarlı (LoRA) model için: şema özeti + çözümleme, 18 kurallık yönerge ve örnekler yok.
                   istem_sec(): yalnız sunucuda LoRA adaptörü yüklüyse kısa, değilse uzun (zengin) istem.

Sunucu: python -m nlu.model_sunucu (ayarlar ve nedenleri orada; adres: TVA_MODEL_SUNUCU). Seçilen model Gemma-4-E4B (2026-12-07). "--reasoning off" şart: Gemma
        chat_template_kwargs enable_thinking=false'a uymuyor, kendiliğinden düşünmeye başlıyor; düşünce şema
        dilbilgisine tabi değil ve 400 jetonu bitirip boş cevap bırakıyordu (151 komutta 21 boş çıktı).
"""
from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nlu.roles import Rol
from nlu.schema import FILTRE_OPLARI, AnalizPlani, Islem, Periyot

if TYPE_CHECKING:
    from nlu.planner import Planlayici

SUNUCU = os.environ.get("TVA_MODEL_SUNUCU", "http://127.0.0.1:8080")
DEGER_SINIRI = 60          # bundan çok farklı değeri olan sütunun değerleri şemaya enum olarak girmez
ORNEK_DEGER = 6            # şema özetinde sütun başına gösterilen örnek değer
CEVAP_JETON = 400          # bir plan ~60-120 jeton; sınır yalnız kaçak üretime karşı
BAGLAM_ESIGI = 0.85        # istem + cevap bağlamın bu oranını geçerse uyarı (sütun sayısı artınca istem büyür)
log = logging.getLogger(__name__)

# Bağlam taşması (dondurma-5b, 2026-12-14): istem bağlamdan uzun olduğu için llama-server isteği reddetti. Bu
# durumda o aday "cevap veremedi" sayılır (bozuk aday), diğer adaylarla devam edilir. Ürün (nlu.secim) ve ölçüm
# (eval.egitim.canli_prova) bunu finish_reason yerine BAGLAM_TASMASI ile taşır; kayıttan yeniden çözüm de aynı yol.
BAGLAM_TASMASI = "baglam_tasmasi"
TASMA_HATA_TURU = "exceed_context_size_error"      # llama.cpp build 13043'ün HTTP 400 gövdesindeki error.type


def baglam_tasmasi_mi(hata: BaseException) -> bool:
    """llama-server isteği bağlam taşması yüzünden mi reddetti? YALNIZ HTTP 400 ve gövdedeki error.type tam olarak
    TASMA_HATA_TURU ise True; başka her hata (başka 400, 5xx, zaman aşımı, bağlantı, okunamayan gövde) False."""
    if not isinstance(hata, urllib.error.HTTPError) or hata.code != 400:
        return False
    try:
        govde = json.loads(hata.read().decode("utf-8"))
    except (OSError, ValueError, AttributeError):
        return False
    h = govde.get("error") if isinstance(govde, dict) else None
    return isinstance(h, dict) and h.get("type") == TASMA_HATA_TURU

METIN_OPLARI = ["==", "!=", "in", "not in", "dolu"]
SAYI_OPLARI = ["==", "!=", ">", ">=", "<", "<=", "arasi", "in", "not in", "dolu"]
TARIH_OPLARI = ["yil==", "ay==", "ay_in", "yil_in", "arasi", "son_n_gun", "son_n_ay", "dolu"]
assert set(METIN_OPLARI + SAYI_OPLARI + TARIH_OPLARI) <= FILTRE_OPLARI


# ---------------------------------------------------------------------------
# Veriden şema
# ---------------------------------------------------------------------------
def _python(d: Any) -> Any:
    return d.item() if hasattr(d, "item") else d


def _degerler(pl: Planlayici, ad: str) -> list[Any] | None:
    sp = pl.profil.sutunlar[ad]
    if sp.benzersiz_sayi > DEGER_SINIRI:
        return None
    return sorted((_python(d) for d in pl.profil.df[ad].dropna().unique()), key=str)


def _bos_olabilir(sema: dict) -> dict:
    return {"anyOf": [sema, {"type": "null"}]}


def _filtre_semasi(pl: Planlayici, ad: str) -> dict:
    tip = pl.profil.sutunlar[ad].tip
    if tip == "tarih":
        oplar, deger = TARIH_OPLARI, {"anyOf": [{"type": "integer"}, {"type": "string"},
                                                {"type": "array", "items": {"type": ["integer", "string"]}},
                                                {"type": "null"}]}
    elif tip == "sayisal":
        oplar, deger = SAYI_OPLARI, {"anyOf": [{"type": "number"}, {"type": "array", "items": {"type": "number"}},
                                               {"type": "null"}]}
    else:
        oplar = METIN_OPLARI
        degerler = _degerler(pl, ad)
        tek = {"enum": degerler} if degerler else {"type": ["string", "boolean"]}
        deger = {"anyOf": [tek, {"type": "array", "items": tek}, {"type": "null"}]}
    return {"type": "object", "properties": {"sutun": {"const": ad}, "op": {"enum": oplar}, "deger": deger},
            "required": ["sutun", "op", "deger"], "additionalProperties": False}


def plan_semasi(pl: Planlayici) -> dict:
    """AnalizPlani'nin bu veri için JSON şeması (grafik, güven ve uyarılar hariç: onları sistem belirler)."""
    olculer = sorted(pl.olculer)
    boyutlar = sorted(ad for ad, r in pl.roller.items() if r.olabilir(Rol.BOYUT))
    olcu = _bos_olabilir({"enum": olculer}) if olculer else {"type": "null"}
    boyut = _bos_olabilir({"enum": boyutlar}) if boyutlar else {"type": "null"}
    zaman = ({"anyOf": [{"type": "object",
                         "properties": {"sutun": {"enum": pl.tarih_sutunlari},
                                        "periyot": {"enum": [p.value for p in Periyot]}},
                         "required": ["sutun", "periyot"], "additionalProperties": False},
                        {"type": "null"}]}
             if pl.tarih_sutunlari else {"type": "null"})
    filtreler = [_filtre_semasi(pl, ad) for ad in pl.profil.sutunlar]
    return {
        "type": "object",
        "properties": {
            "islem": {"enum": [i.value for i in Islem]},
            "olcu": olcu,
            "olcu2": olcu,
            "boyut": boyut,
            "zaman": zaman,
            "filtreler": {"type": "array", "items": {"anyOf": filtreler}},
            "siralama": _bos_olabilir({"type": "object",
                                       "properties": {"yon": {"enum": ["azalan", "artan"]},
                                                      "n": _bos_olabilir({"type": "integer", "minimum": 1})},
                                       "required": ["yon", "n"], "additionalProperties": False}),
            "ek_olculer": {"type": "array", "items": {"enum": olculer}} if olculer else {"type": "array",
                                                                                      "maxItems": 0},
            "pay": _bos_olabilir({"type": "object",
                                  "properties": {"kosul": {"type": "array", "items": {"anyOf": filtreler}}},
                                  "required": ["kosul"], "additionalProperties": False}),
        },
        "required": list(PLAN_ALANLARI),
        "additionalProperties": False,
    }


# Model ret biçimi (karar 2026-12-09): kapsam dışı / cevaplanamaz komutta plan yerine {"ret": neden}. Sistemin
# kendi reddiyle aynı anlam: plan çalıştırılmaz, kullanıcıya "anlayamadım / yapamam" denir (SEMA.md).
RET_NEDENLERI = ("veri_degistirme", "tahmin", "tabloda_yok", "anlamsiz")


def cevap_semasi(pl: Planlayici) -> dict:
    """Sunucuya verilen şema: plan ya da ret."""
    return {"anyOf": [plan_semasi(pl), {"type": "object", "properties": {"ret": {"enum": list(RET_NEDENLERI)}},
                                        "required": ["ret"], "additionalProperties": False}]}


def sema_ozeti(pl: Planlayici) -> str:
    """Modelin göreceği tablo tanımı: her sütun için tür, rol ve birkaç örnek değer."""
    satirlar = []
    for ad, sp in pl.profil.sutunlar.items():
        rol = pl.roller[ad]
        tur = {"sayisal": "sayı", "tarih": "tarih", "mantiksal": "evet/hayır", "metin": "metin"}.get(sp.tip, sp.tip)
        etiket = {Rol.OLCU: "ölçü", Rol.BOYUT: "kategori", Rol.ZAMAN: "zaman", Rol.KIMLIK: "kimlik"}[rol.ana]
        # Ölçek (karar 2026-12-10, B) istemde ayrı yazılmaz: "(sayı, ölçek)" denendi, temel model okul tablosunda
        # sayım planlarına ek ölçü yazdı (35 bozuk cevap), yalnız model 381'de 309 -> 293, tur 1'de 26 -> 13.
        if sp.tip == "sayisal" and sp.istatistik:
            ornek = f"en küçük {sp.istatistik.get('min')}, en büyük {sp.istatistik.get('maks')}"
        elif sp.tip == "tarih" and sp.istatistik:
            ornek = f"{str(sp.istatistik.get('ilk', ''))[:10]} – {str(sp.istatistik.get('son', ''))[:10]}"
        else:
            degerler = _degerler(pl, ad)
            liste = degerler if degerler is not None else [_python(d) for d in sp.ornek_degerler]
            ornek = ", ".join(map(str, liste[:ORNEK_DEGER])) + (" …" if len(liste) > ORNEK_DEGER
                                                                 or degerler is None else "")
            ornek = f"{sp.benzersiz_sayi} farklı değer: {ornek}"
        satirlar.append(f"- {ad} ({tur}, {etiket}): {ornek}")
    return "\n".join(satirlar)


# ---------------------------------------------------------------------------
# Girdi biçimleri
# ---------------------------------------------------------------------------
SISTEM = """Sen bir veri analizi asistanının komut anlama parçasısın. Kullanıcının Türkçe komutunu, verilen tablo için bir analiz planına (JSON) çevirirsin. Yalnız JSON yaz.

Alanlar:
- islem: toplam | ortalama | sayim (kayıt sayısı; olcu null) | min | maks | dagilim | egilim (zaman içindeki değişim) | liste (satırları göster) | iliski (iki sayısal sütun arasındaki ilişki: olcu ve olcu2)
- olcu: hesaplanan sayısal sütun. olcu2 yalnız iliski işleminde.
- boyut: gruplanan sütun ("bölgelere göre", "her şube için", "hangi şube ...").
- zaman: tarih sütununa göre gruplama ve periyot. Takvim serisi: gun|hafta|ay|ceyrek|yil. Döngüsel (yıllar birleşik): ay_adi|haftanin_gunu|saat. Yoksa null.
- filtreler: koşullar, değerler tablodaki yazılışıyla.
- siralama: {"yon": "azalan"|"artan", "n": sayı}.

Kurallar (bu tablonun etiketleme kuralları; uy):
1. Sıralama bir işlem değildir. "en çok / en fazla / en yüksek / en pahalı" azalan, "en az / en düşük / en ucuz" artan.
2. "En ... olan Y", "hangi Y en ...": Y bir grup sütunuysa islem ortalama (ölçü fiyat, yaş, puan, süre, saat gibi toplanması anlamsızsa) ya da toplam (adet, tutar gibi), boyut Y, siralama n = 1 (komutta sayı varsa o sayı). Bu sorularda min/maks KULLANMA.
3. min/maks yalnız değerin kendisi sorulduğunda ve Y yokken: "en yüksek satış tutarı nedir".
4. Y satırın kendisiyse ("en pahalı 5 satış", "tek seferde en çok"): islem liste, olcu sıralanan sütun, boyut null.
5. "kaç", "sayısı": satırlar sayılır (sayim). AMA tabloda "Değer" gibi tek bir genel ölçü sütunu varsa (satırlar önceden özetlenmiş: kişi sayısı, yolcu sayısı orada) o sütunun toplamı alınır. Adında sayı/adet geçen bir sütun anılıyorsa ("abone sayısı") o sütun toplanır.
6. "en çok + sütun olmayan bir ad" ("en çok hasta yatan klinik"): sayim.
7. "satan / satılan" (fiil): adet sütunu; "satış" (isim), "ciro", "gelir": tutar sütunu.
8. İşlem söylenmemişse: fiyat, yaş, puan, maaş, süre gibi ölçülerde ortalama, diğerlerinde toplam.
9. Tarih: "2023'te" tarih sütununda yil== 2023; "mart ayında" ay== 3; birden çok yıl yil_in, birden çok ay ay_in; "ocak-mart 2024" arasi ["2024-01-01","2024-03-31"]; "son 3 ay" son_n_ay 3; "2020'den sonra" >= "2021-01-01".
10. Tarih sütunu yoksa ve sayısal bir yıl sütunu varsa: "yıllara göre" boyut o sütun; yıl filtresi o sütunda yil==, ay filtresi ay sütununda ==.
11. "aylık", "yıllara göre" (tarih sütunu varsa): zaman alanı, boyut değil. "aylara göre", "aylık", "günlük", "haftalık" takvim serisidir (ay, gun, hafta). Döngüsel periyot yalnız açık işaretle: "haftanın günlerine göre", "hangi gün" haftanin_gunu; "saatlere göre", "günün saatleri", "hangi saatte" saat; "hangi ayda", "ay adlarına göre" ay_adi.
12. Eşik: "üzeri / fazla / geçen" >, "ve üzeri / en az" >=, "altında / az" <. İşlem söylenmemiş, gruplama yok ve eşik varsa: islem liste, olcu null.
13. "X dışındaki / hariç": != (birden çoksa not in). "İstanbul ve Ankara'daki": in.
14. Sıralamasız listede olcu null.
15. Kategorik bir sütunun dağılımı: dagilim + boyut (olcu null); sayısal sütunun dağılımı: dagilim + olcu.
16. "zaman içinde nasıl değişti", "trend": egilim, tarih sütunu varsa zaman ay (periyot söylenmişse o).
17. "A ile B arasındaki ilişki": iliski, olcu2 = A, olcu = B.
18. Komutta olmayan alanlar null, filtreler boş liste."""

ORNEKLER = [  # satis.csv şeması üzerinde, geliştirme ve sınav komutlarından farklı, elle yazıldı (denetlendi)
    ("Ege'de kategorilere göre ortalama satış adedi",
     {"islem": "ortalama", "olcu": "Satış Adedi", "olcu2": None, "boyut": "Ürün Kategorisi", "zaman": None,
      "filtreler": [{"sutun": "Bölge", "op": "==", "deger": "Ege"}], "siralama": None}),
    ("2024'te cirosu en yüksek üç şehir",
     {"islem": "toplam", "olcu": "Satış Tutarı", "olcu2": None, "boyut": "Şehir", "zaman": None,
      "filtreler": [{"sutun": "Tarih", "op": "yil==", "deger": 2024}], "siralama": {"yon": "azalan", "n": 3}}),
    ("Giyim dışındaki satışların aylık toplam tutarı",
     {"islem": "toplam", "olcu": "Satış Tutarı", "olcu2": None, "boyut": None,
      "zaman": {"sutun": "Tarih", "periyot": "ay"},
      "filtreler": [{"sutun": "Ürün Kategorisi", "op": "!=", "deger": "Giyim"}], "siralama": None}),
    ("Marmara'da kaç satış yapılmış",
     {"islem": "sayim", "olcu": None, "olcu2": None, "boyut": None, "zaman": None,
      "filtreler": [{"sutun": "Bölge", "op": "==", "deger": "Marmara"}], "siralama": None}),
    ("Satış tutarı 20000'den fazla olan kayıtları listele",
     {"islem": "liste", "olcu": None, "olcu2": None, "boyut": None, "zaman": None,
      "filtreler": [{"sutun": "Satış Tutarı", "op": ">", "deger": 20000}], "siralama": None}),
    ("En yüksek tutarlı 4 satış",
     {"islem": "liste", "olcu": "Satış Tutarı", "olcu2": None, "boyut": None, "zaman": None,
      "filtreler": [], "siralama": {"yon": "azalan", "n": 4}}),
    ("aylık satış tutarı nasıl değişmiş",
     {"islem": "egilim", "olcu": "Satış Tutarı", "olcu2": None, "boyut": None,
      "zaman": {"sutun": "Tarih", "periyot": "ay"}, "filtreler": [], "siralama": None}),
    ("Kayıtların bölgelere dağılımı",
     {"islem": "dagilim", "olcu": None, "olcu2": None, "boyut": "Bölge", "zaman": None,
      "filtreler": [], "siralama": None}),
    ("Adet ile tutar arasında bağ var mı",
     {"islem": "iliski", "olcu": "Satış Tutarı", "olcu2": "Satış Adedi", "boyut": None, "zaman": None,
      "filtreler": [], "siralama": None}),
]


def _ek_metni(ekler) -> str:
    return "+".join(f"{e.tur.lower()}(-{e.yuzey})" for e in ekler)


def cozumleme_metni(pl: Planlayici, komut: str) -> str:
    """Kuralların komut çözümlemesi: kelime kök + ekleri, bağlanan sütun/değer, hâl eki rol ipuçları, zaman."""
    from nlu.normalizer import normalize
    t = normalize(komut, pl.sozluk).tokenler
    sonuc = pl.planla(komut)
    a = sonuc.adimlar
    satirlar = ["Kelimeler (kök + ekler):"]
    satirlar += [f"  {k.yuzey} = {k.kok}" + (f" + {_ek_metni(k.ekler)}" if k.ekler else "") for k in t]
    if a.get("eslesmeler"):
        satirlar.append("Tabloya bağlanan ifadeler:")
        for e in a["eslesmeler"]:
            hedef = f"{e.sutun} = {e.deger}" if e.deger is not None else f"sütun {e.sutun}"
            diger = [f"{x.sutun}" + (f" = {x.deger}" if x.deger is not None else "") for x in e.alternatifler[:2]]
            satirlar.append(f"  '{e.ifade}' -> {hedef}" + (f" (başka olasılık: {'; '.join(diger)})" if diger else ""))
    if a.get("rol_ipuclari"):
        satirlar.append("Hâl eki ve kalıplardan çıkan roller:")
        for r in a["rol_ipuclari"]:
            hedef = r.sutun or "tarih"
            if r.deger is not None:
                hedef += f" {r.op or '=='} {r.deger}"
            satirlar.append(f"  '{r.ifade}' -> {r.rol}: {hedef} ({r.kanit})")
    if a.get("zamanlar"):
        satirlar.append("Zaman ifadeleri:")
        satirlar += [f"  {z.aciklama or z.tur}" for z in a["zamanlar"]]
    bagli = set()
    for x in list(a.get("eslesmeler", [])) + list(a.get("rol_ipuclari", [])) + list(a.get("zamanlar", [])):
        bagli |= set(range(x.bas, x.bit))
    aciksiz = [k.yuzey for i, k in enumerate(t) if i not in bagli and k.tur == "kelime"]
    if aciksiz:
        satirlar.append("Kuralların tabloya bağlayamadığı kelimeler: " + ", ".join(aciksiz))
    return "\n".join(satirlar)


def _ornek_mesajlari() -> list[dict]:
    mesajlar = []
    for komut, plan in ORNEKLER:
        mesajlar.append({"role": "user", "content": f"Tablo: satis.csv\nKomut: {komut}"})
        mesajlar.append({"role": "assistant", "content": json.dumps(plan, ensure_ascii=False)})
    return mesajlar


def ham_girdi(pl: Planlayici, komut: str, tablo_adi: str = "") -> list[dict]:
    return ([{"role": "system", "content": SISTEM + "\n\nÖrnek tablo (satis.csv) sütunları: Tarih, Bölge, Şehir, "
              "Ürün Kategorisi, Satış Adedi, Satış Tutarı, Müşteri No"}]
            + _ornek_mesajlari()
            + [{"role": "user", "content": f"Tablo: {tablo_adi}\nSütunlar:\n{sema_ozeti(pl)}\nKomut: {komut}"}])


def zengin_girdi(pl: Planlayici, komut: str, tablo_adi: str = "") -> list[dict]:
    mesajlar = ham_girdi(pl, komut, tablo_adi)
    mesajlar[-1]["content"] += ("\n\nKuralların çözümlemesi (Türkçe ek bilgisi; doğru olması beklenir ama eksik "
                                "olabilir):\n" + cozumleme_metni(pl, komut))
    return mesajlar


# İnce ayarlı model için (karar 2026-12-08, E1-a): 18 kurallık yönerge ve örnekler yok, model onları eğitim
# verisinden öğrenir; tablo tanımı ve kuralların çözümlemesi kalır. Uzun istem (zengin_girdi) eğitimsiz model için.
KISA_SISTEM = "Türkçe komutu verilen tablo için analiz planına (JSON) çevir. Yalnız JSON yaz."


def kisa_girdi(pl: Planlayici, komut: str, tablo_adi: str = "") -> list[dict]:
    return [{"role": "system", "content": KISA_SISTEM},
            {"role": "user", "content": f"Tablo: {tablo_adi}\nSütunlar:\n{sema_ozeti(pl)}\nKomut: {komut}\n\n"
                                        f"Kuralların çözümlemesi:\n{cozumleme_metni(pl, komut)}"}]


def istem_sec(model):
    """Kısa istem yalnız LoRA adaptörü yüklüyken (ince ayarlı model); adaptör yoksa ya da model bunu bildiremiyorsa
    (kayıttan okuyan ölçüm modelleri) uzun istem (zengin_girdi). Karar 2026-12-08."""
    lora = getattr(model, "lora_yuklu", None)
    return kisa_girdi if lora is not None and lora() else zengin_girdi


PLAN_ALANLARI = ("islem", "olcu", "olcu2", "boyut", "zaman", "filtreler", "siralama", "ek_olculer", "pay")


def hedef_metni(plan: AnalizPlani) -> str:
    """Eğitim hedefi: modelin üreteceği plan JSON'u (şemadaki alanlar, sabit sırayla).

    Biçim, sunucunun json_schema ile ürettiği metnin harfi harfine aynısıdır: 2 boşluk girinti, her alan ayrı satırda
    (json.dumps(indent=2, ensure_ascii=False)). Karar 2026-12-08 (Karar 1a): pilot adaptör tek satırlık hedefle
    eğitilmişti; şemalı çıktıda biçim eğitimdekinden farklı kalınca istenmeyen sıralama ekliyordu."""
    d = plan.to_dict()
    d.setdefault("ek_olculer", [])
    return json.dumps({k: d.get(k) for k in PLAN_ALANLARI}, ensure_ascii=False, indent=2)


def ret_metni(neden: str) -> str:
    """Kapsam dışı / cevaplanamaz komutun eğitim hedefi."""
    assert neden in RET_NEDENLERI
    return json.dumps({"ret": neden}, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# Biçim düzeltici: anlamı değiştirmeyen, kesin yazım kuralları (karar 2026-12-07: kesin kurallar isteme değil
# buraya). Modelin planını kuralların ürettiği biçime getirir; plan bundan sonra yine geçerlilik denetiminden geçer.
# ---------------------------------------------------------------------------
_BIRLESTIR = {"==": "in", "ay==": "ay_in", "yil==": "yil_in"}


def _liste(deger) -> list:
    return list(deger) if isinstance(deger, (list, tuple)) else [deger]


def bicim_duzelt(plan: AnalizPlani, sira: dict[str, int] | None = None, tarih_sutunlari=()) -> AnalizPlani:
    """sira: sütun -> komutta ilk anıldığı kelime sırası (kuralların eşleşmelerinden)."""
    import calendar
    import copy
    from nlu.schema import Filtre
    p = copy.deepcopy(plan)
    # 1. İlişki: komutta önce anılan sütun X ekseni (olcu2) - "A ile B arasındaki ilişki" (etiket kuralı)
    if p.islem is Islem.ILISKI and p.olcu and p.olcu2 and sira:
        a, b = p.olcu2, p.olcu
        if sira.get(b, 10**6) < sira.get(a, 10**6):
            p.olcu, p.olcu2 = a, b
    # 2. Aynı sütuna birden çok eşitlik: aynı anda iki değere eşit olunamaz -> liste ("İstanbul ve Ankara")
    gruplar: dict[tuple[str, str], list] = {}
    digerleri = []
    for f in p.filtreler:
        if f.op in _BIRLESTIR or f.op in _BIRLESTIR.values():
            tek = next((k for k, v in _BIRLESTIR.items() if v == f.op), f.op)
            liste = gruplar.setdefault((f.sutun, tek), [])
            liste += [d for d in _liste(f.deger) if d not in liste]
        else:
            digerleri.append(f)
    yeni = []
    for (sutun, op), degerler in gruplar.items():
        yeni.append(Filtre(sutun, op, degerler[0]) if len(degerler) == 1 else Filtre(sutun, _BIRLESTIR[op], degerler))
    # 3. Tek yıl + ardışık aylar -> tarih aralığı ("ocak-mart 2024"), kuralların biçimi
    for sutun in {f.sutun for f in yeni} & set(tarih_sutunlari):
        yil = next((f for f in yeni if f.sutun == sutun and f.op == "yil=="), None)
        ay = next((f for f in yeni if f.sutun == sutun and f.op == "ay_in"), None)
        if yil and ay:
            aylar = sorted(int(x) for x in ay.deger)
            if aylar == list(range(aylar[0], aylar[-1] + 1)):
                y = int(yil.deger)
                son = calendar.monthrange(y, aylar[-1])[1]
                yeni = [f for f in yeni if f not in (yil, ay)]
                yeni.append(Filtre(sutun, "arasi", [f"{y}-{aylar[0]:02d}-01", f"{y}-{aylar[-1]:02d}-{son:02d}"]))
    p.filtreler = yeni + digerleri
    # 4. Sıralamasız satır listesinde ölçü yazılmaz (etiket kuralı)
    if p.islem is Islem.LISTE and not p.siralama:
        p.olcu = None
    return p


def anilma_sirasi(pl: Planlayici, komut: str) -> dict[str, int]:
    """Sütun -> komutta ilk anıldığı kelime sırası (kuralların eşleşmelerinden)."""
    sira: dict[str, int] = {}
    for e in pl.planla(komut).adimlar.get("eslesmeler", []):
        sira.setdefault(e.sutun, e.bas)
    return sira


# ---------------------------------------------------------------------------
# Sunucu
# ---------------------------------------------------------------------------
@dataclass
class ModelCevabi:
    plan: AnalizPlani | None
    ham: str
    sure_ms: float
    hata: str = ""
    istem_jeton: int = 0          # sunucunun saydığı istem uzunluğu (her istekte kaydedilir)
    uyari: str = ""               # istem bağlam sınırına yaklaştıysa
    ret: str = ""                 # model plan yerine ret verdiyse nedeni (RET_NEDENLERI)
    onarim: str = ""              # cevap_coz'un yaptığı onarım (boşsa yok)


# Onarım (a), karar 2026-12-10: taze tur 3'te temel modelin 74 cevabının 21'i olcu boş, ek_olculer dolu geldi
# (şema reddediyor). olcu boşsa ek_olculer'in ilki olcu olur. BENİMSENMEDİ (varsayılan kapalı): taze tur 3'te
# 21 cevabın 10'u doğru, 11'i uyarısız yanlış oldu; karar kullanıcıda (ROADMAP). TVA_MODEL_ONARIMI=1 açar.
MODEL_ONARIMI = os.environ.get("TVA_MODEL_ONARIMI", "0") == "1"

# Sayım kuralı (karar 2026-12-11; BENİMSENDİ 2026-12-11, donmuş yapılandırmanın parçası, ortam değişkeni yok):
# geliştirme kümesinde (428) kademeli T 391 -> 392 doğru, uyarısız yanlış 0 -> 0 (eval/egitim/sayim_kurali_karar.py;
# yalnız modelde 47 plan kurtuldu: 38 doğru, 9 uyarısız yanlış). Yeni ön kayda sistem değişikliği olarak yazılır;
# 2026-12-11 kararları kuralsız ölçümle verildi, değişmez. İşlem sayım, olcu boş, ek_olculer dolu -> ek_olculer atılır,
# başka alana dokunulmaz. Temel model (uzun istem) "Her bölgede kaç satış var" komutunda ek_olculer'e sayılan
# şeyi yazıyor; şema bunu reddediyordu. Onarım (a)'nın tersi: o ek ölçüyü olcu yapıyordu, yürütücü ölçülü sayımı
# toplama çevirdiği için uyarısız yanlış üretiyordu. Liste/dağılım/eğilim kapsam dışı ("satışları sil" -> liste).
SAYIM_KURALI = True              # analizler kuralsız hâli için yalnız bu adı değiştirir


def cevap_coz(ham: str) -> tuple[AnalizPlani | None, str, str, str]:
    """Modelin ham JSON metni -> (plan, hata, ret nedeni, onarım). Canlı model ve kayıttan okuma aynı yolu izler."""
    try:
        d = json.loads(ham)
        if isinstance(d, dict) and "ret" in d:                         # model reddetti (plan yok)
            return None, f"ret: {d['ret']}", str(d["ret"]), ""
        onarim = ""
        if (MODEL_ONARIMI and isinstance(d, dict) and not d.get("olcu") and isinstance(d.get("ek_olculer"), list)
                and d["ek_olculer"]):
            d = {**d, "olcu": d["ek_olculer"][0], "ek_olculer": d["ek_olculer"][1:]}
            onarim = "ek_olculer_ilki_olcu"
        elif (SAYIM_KURALI and isinstance(d, dict) and d.get("islem") == "sayim" and not d.get("olcu")
                and isinstance(d.get("ek_olculer"), list) and d["ek_olculer"]):
            d = {**d, "ek_olculer": []}
            onarim = "sayim_ek_olculer_atildi"
        return AnalizPlani.from_dict(d), "", "", onarim
    except (ValueError, KeyError, TypeError) as e:
        return None, f"plan kurulamadı: {e}", "", ""


def plan_istek_govdesi(mesajlar: list[dict], sema: dict) -> dict:
    """Plan isteğinin gövdesi (eval/egitim/sablon_karsilastir.py aynı gövdeyi gönderir: karşılaştırma gerçek
    isteğin aynısı üzerinde yapılsın)."""
    return {
        "messages": mesajlar,
        "temperature": 0,
        "max_tokens": CEVAP_JETON,
        "response_format": {"type": "json_schema", "json_schema": {"name": "plan", "schema": sema}},
        "chat_template_kwargs": {"enable_thinking": False},   # Qwen için; Gemma'da sunucu --reasoning off
        # İstem önbelleği kapalı (karar 2026-12-11, dondurulan ayar): açıkken aynı istem farklı cevap verebiliyordu
        # (T'nin 30 isteminde iki çalıştırmada 19 aynı; tek slotla 28). Kapalıyken 30/30 (T, L250, Y).
        "cache_prompt": False,
    }


class YerelModel:
    def __init__(self, adres: str = SUNUCU, zaman_asimi: float = 120.0) -> None:
        self.adres, self.zaman_asimi = adres.rstrip("/"), zaman_asimi
        self._baglam: int | None = None
        self._lora: bool | None = None
        self._adaptor_listesi: list[dict] | None = None

    def _adaptorler(self) -> list[dict] | None:
        """Sunucunun /lora-adapters listesi; ulaşılamazsa None (bir sonraki çağrıda yeniden sorulur)."""
        if self._adaptor_listesi is None:
            try:
                with urllib.request.urlopen(f"{self.adres}/lora-adapters", timeout=3) as y:
                    liste = json.loads(y.read().decode("utf-8"))
            except (urllib.error.URLError, OSError, ValueError):
                return None
            self._adaptor_listesi = [a for a in liste if isinstance(a, dict)] if isinstance(liste, list) else []
        return self._adaptor_listesi

    def ikili_sunucu(self) -> bool:
        """Dondurma-3 sunucusu mu (nlu/model_sunucu.py: iki adaptör, --lora-init-without-apply)? Bu sunucu
        adaptörlerin ölçeğini /lora-adapters'ta 1.0 bildiriyor ve "lora" alanı olmayan isteğe adaptörleri
        uyguluyor (2026-12-11 denemesi). Bu yüzden istekler ölçeği açıkça verir (lora_alani)."""
        from nlu.model_sunucu import ADAPTORLER
        liste = self._adaptorler()
        return bool(liste) and [os.path.basename(str(a.get("path", ""))) for a in liste] == list(ADAPTORLER["gemma"])

    def lora_alani(self) -> list[dict] | None:
        """İsteğin "lora" alanı: dondurma-3 sunucusunda bütün adaptörler ölçek 0 (T, temel model; canlı provadaki
        T isteğiyle aynı); başka sunucuda None (alan gönderilmez, eski davranış)."""
        if not self.ikili_sunucu():
            return None
        return [{"id": int(a.get("id", i)), "scale": 0.0} for i, a in enumerate(self._adaptorler() or [])]

    def baglam(self) -> int:
        """Sunucunun bağlam uzunluğu (n_ctx); öğrenilemezse 0."""
        if self._baglam is None:
            try:
                with urllib.request.urlopen(f"{self.adres}/props", timeout=3) as y:
                    d = json.loads(y.read().decode("utf-8"))
                self._baglam = int(d.get("default_generation_settings", {}).get("n_ctx") or d.get("n_ctx") or 0)
            except (urllib.error.URLError, OSError, ValueError):
                return 0
        return self._baglam

    def lora_yuklu(self) -> bool:
        """Sunucuda etkin (ölçeği 0 olmayan) bir LoRA adaptörü var mı (llama-server /lora-adapters)? Sunucuya
        ulaşılamazsa False (bir sonraki çağrıda yeniden sorulur)."""
        if self._lora is None:
            liste = self._adaptorler()
            if liste is None:
                return False
            # dondurma-3 sunucusunda istekler adaptörleri 0 ölçekle gönderir: model T, istem uzun
            self._lora = not self.ikili_sunucu() and any(float(a.get("scale", 1.0)) != 0 for a in liste)
        return self._lora

    def hazir_mi(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.adres}/health", timeout=3) as y:
                return y.status == 200
        except (urllib.error.URLError, OSError):
            return False

    def json_uret(self, mesajlar: list[dict], sema: dict, en_cok_jeton: int) -> tuple[Any, str, str]:
        """Şemaya bağlı serbest JSON (plan dışı işler, ör. sütun anlamlandırma): (nesne | None, ham, hata)."""
        govde = {"messages": mesajlar, "temperature": 0, "max_tokens": en_cok_jeton,
                 "response_format": {"type": "json_schema", "json_schema": {"name": "cevap", "schema": sema}},
                 "chat_template_kwargs": {"enable_thinking": False}}
        if (lora := self.lora_alani()) is not None:
            govde["lora"] = lora
        istek = urllib.request.Request(f"{self.adres}/v1/chat/completions", json.dumps(govde).encode("utf-8"),
                                       {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(istek, timeout=self.zaman_asimi) as y:
                cevap = json.loads(y.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError) as e:
            return None, "", f"sunucu: {e}"
        ham = cevap["choices"][0]["message"].get("content") or ""
        try:
            return json.loads(ham), ham, ""
        except ValueError as e:
            kesik = cevap["choices"][0].get("finish_reason") == "length"
            return None, ham, f"{'cevap jeton sınırında kesildi; ' if kesik else ''}JSON okunamadı: {e}"

    def model_adi(self) -> str:
        try:
            with urllib.request.urlopen(f"{self.adres}/props", timeout=3) as y:
                d = json.loads(y.read().decode("utf-8"))
            return os.path.basename(str(d.get("model_path") or d.get("model_alias") or ""))
        except (urllib.error.URLError, OSError, ValueError):
            return ""

    def plan_uret(self, mesajlar: list[dict], sema: dict) -> ModelCevabi:
        govde = plan_istek_govdesi(mesajlar, sema)
        if (lora := self.lora_alani()) is not None:
            govde["lora"] = lora
        istek = urllib.request.Request(f"{self.adres}/v1/chat/completions", json.dumps(govde).encode("utf-8"),
                                       {"Content-Type": "application/json"})
        bas = time.perf_counter()
        try:
            with urllib.request.urlopen(istek, timeout=self.zaman_asimi) as y:
                cevap = json.loads(y.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError) as e:
            return ModelCevabi(None, "", (time.perf_counter() - bas) * 1000, f"sunucu: {e}")
        sure = (time.perf_counter() - bas) * 1000
        ham = cevap["choices"][0]["message"].get("content") or ""
        jeton = int(cevap.get("usage", {}).get("prompt_tokens") or 0)
        uyari = ""
        n_ctx = self.baglam()
        if n_ctx and jeton + CEVAP_JETON > BAGLAM_ESIGI * n_ctx:
            uyari = (f"istem {jeton} jeton, bağlam {n_ctx}: sınıra yakın (sütun sayısı çok olabilir; "
                     f"sunucuyu daha büyük -c ile başlatın)")
            log.warning(uyari)
        plan, hata, ret, onarim = cevap_coz(ham)
        if plan is None and not ret and cevap["choices"][0].get("finish_reason") == "length":
            hata = f"cevap {CEVAP_JETON} jetonda kesildi ({hata})"
        return ModelCevabi(plan, ham, sure, hata, istem_jeton=jeton, uyari=uyari, ret=ret, onarim=onarim)
