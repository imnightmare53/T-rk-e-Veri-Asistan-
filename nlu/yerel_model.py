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

Sunucu: llama-server -m <model.gguf> -ngl 99 -c 8192 --port 8080 --jinja   (adres: TVA_MODEL_SUNUCU)
"""
from __future__ import annotations

import json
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
        },
        "required": ["islem", "olcu", "olcu2", "boyut", "zaman", "filtreler", "siralama"],
        "additionalProperties": False,
    }


def sema_ozeti(pl: Planlayici) -> str:
    """Modelin göreceği tablo tanımı: her sütun için tür, rol ve birkaç örnek değer."""
    satirlar = []
    for ad, sp in pl.profil.sutunlar.items():
        rol = pl.roller[ad]
        tur = {"sayisal": "sayı", "tarih": "tarih", "mantiksal": "evet/hayır", "metin": "metin"}.get(sp.tip, sp.tip)
        etiket = {Rol.OLCU: "ölçü", Rol.BOYUT: "kategori", Rol.ZAMAN: "zaman", Rol.KIMLIK: "kimlik"}[rol.ana]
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
- islem: toplam | ortalama | sayim (kayıt sayısı; olcu boş) | min | maks | dagilim (bir ölçünün dağılımı) | egilim (zaman içindeki değişim) | liste (satırları göster) | iliski (iki ölçü arasındaki ilişki: olcu ve olcu2)
- olcu: hesaplanan sayısal sütun. olcu2 yalnız iliski işleminde.
- boyut: gruplanan sütun ("bölgelere göre", "her şube için", "hangi şube ...").
- zaman: tarih sütununa göre gruplama ve periyot ("aylık", "yıllara göre"). Yoksa null.
- filtreler: koşullar. Değerler tablodaki yazılışıyla. Yıl için tarih sütununda "yil==", ay için "ay==" (1-12).
- siralama: {"yon": "azalan"|"artan", "n": sayı}. "en çok / en fazla / en yüksek" azalan, "en az / en düşük / en ucuz" artan; sayı yoksa n = 1.

Kurallar:
- "en çok X olan Y", "hangi Y en çok X": islem toplam (X fiyat, yaş, puan, süre gibi toplanması anlamsız bir ölçüyse ortalama), olcu X, boyut Y, siralama.
- Sıralama bir işlem değildir; her işlemle birlikte siralama alanıyla yazılır.
- "kaç tane", "sayısı": sayim, olcu null.
- Komutta olmayan alanlar null (filtreler boş liste)."""

ORNEKLER = [  # satis.csv şeması üzerinde, geliştirme ve sınav komutlarından farklı, elle yazıldı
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


# ---------------------------------------------------------------------------
# Sunucu
# ---------------------------------------------------------------------------
@dataclass
class ModelCevabi:
    plan: AnalizPlani | None
    ham: str
    sure_ms: float
    hata: str = ""


class YerelModel:
    def __init__(self, adres: str = SUNUCU, zaman_asimi: float = 120.0) -> None:
        self.adres, self.zaman_asimi = adres.rstrip("/"), zaman_asimi

    def hazir_mi(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.adres}/health", timeout=3) as y:
                return y.status == 200
        except (urllib.error.URLError, OSError):
            return False

    def plan_uret(self, mesajlar: list[dict], sema: dict) -> ModelCevabi:
        govde = {
            "messages": mesajlar,
            "temperature": 0,
            "max_tokens": 400,
            "response_format": {"type": "json_schema", "json_schema": {"name": "plan", "schema": sema}},
            "chat_template_kwargs": {"enable_thinking": False},
        }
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
        try:
            return ModelCevabi(AnalizPlani.from_dict(json.loads(ham)), ham, sure)
        except (ValueError, KeyError, TypeError) as e:
            return ModelCevabi(None, ham, sure, f"plan kurulamadı: {e}")
