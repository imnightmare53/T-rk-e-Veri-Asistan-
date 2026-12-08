"""Sütun anlamlandırma (Ö1, karar 2026-12-08; taze tur 1 hata analizi).

Sorun: İngilizce ya da kısaltmalı sütunlu veride ("Sleep Duration", "pass_status", "top_tutar") kurallar Türkçe
komuttaki kelimeyi ("uyku süresi", "dersi geçen") sütuna bağlayamıyor; değerler de İngilizceyse ("Doctor") değer
de bağlanmıyor. Taze tur 1'de 38 komutun ~26'sı bu yüzden yanlıştı.

Çözüm (kurallar dilbilgisi, model kelime bilgisi): veri yüklenince yerel model BİR KEZ her sütun için 2-4 Türkçe
karşılık, az çeşitli kategorik sütunların değerleri için de Türkçe karşılık verir. Karşılıklar sözlüğe Türkçe
sütun adı gibi EKLENİR (orijinal adlar silinmez); eşleştirmeyi yine kurallar yapar.

  - Yalnız ≤30 farklı değerli metin sütunlarının değerleri çevrilir; kimlik, kod, tarih, sayı biçimli değerler
    gönderilmez; özel adlar (şehir, kişi, marka) için model boş liste verir (istemde istenir).
  - Çıktı JSON şemasıyla alınır ve denetlenir: her sütun var, uydurma sütun/değer yok, karşılık kısa ve harf.
    Denetimden geçmezse o parça için karşılık yoktur (orijinal adlarla devam).
  - Sonuç veri başına saklanır (anahtar: sütun adları + gönderilen değerler); kullanıcı düzeltirse düzeltilmiş
    hâli saklanır (duzeltildi=True). Sanal kullanıcı düzeltme yapmaz.
  - Sunucu kapalıysa ve sütun adları Türkçe değilse uyarı: "İngilizce sütunlu dosyada sınırlı çalışıyorum".
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from nlu.roles import Rol, rolleri_belirle
from nlu.stemmer import genel_kelimeler
from nlu.sozluk import ALAN, ISLEV, _kelimeler, alan_sozlugu
from ortak.metin import ascii_katla, tr_kucuk_harf

if TYPE_CHECKING:
    from data.profiler import VeriProfili
    from nlu.yerel_model import YerelModel

DEGER_EN_COK = 30          # bundan çok farklı değeri olan sütunun değerleri çevrilmez (karar 2026-12-08)
KARSILIK_EN_COK = 4
DEGER_KARSILIK_EN_COK = 3
KELIME_EN_COK = 3
PARCA = 8                  # bir istekte en çok bu kadar sütun (bağlam 4096)
CEVAP_JETON = 1500
SINIRLI_UYARI = ("İngilizce ya da kısaltmalı sütunlu dosyada sınırlı çalışıyorum: sütun adlarının Türkçesini "
                 "öğrenemedim (yerel model sunucusu kapalı).")
_HARF = re.compile(r"^[a-zçğıöşü]+( [a-zçğıöşü]+)*$")
_SAYI_BICIMI = re.compile(r"^[\d\s.,/:%+\-]+$")


def varsayilan_klasor() -> Path:
    return Path(os.environ.get("TVA_ANLAMLANDIRMA", Path.home() / ".turkce_veri_asistani" / "anlamlandirma"))


@dataclass
class Anlamlandirma:
    """{sütun: [karşılık, ...]} ve {sütun: {değer: [karşılık, ...]}}."""
    sutunlar: dict[str, list[str]] = field(default_factory=dict)
    degerler: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    kaynak: str = ""            # "model" | "önbellek" | "düzeltilmiş" | ""
    duzeltildi: bool = False

    def bos_mu(self) -> bool:
        return not any(self.sutunlar.values()) and not any(any(v.values()) for v in self.degerler.values())

    def to_dict(self) -> dict:
        return {"sutunlar": self.sutunlar, "degerler": self.degerler, "duzeltildi": self.duzeltildi}

    @classmethod
    def from_dict(cls, d: dict, kaynak: str = "") -> Anlamlandirma:
        return cls({k: list(v) for k, v in d.get("sutunlar", {}).items()},
                   {k: {dk: list(dv) for dk, dv in v.items()} for k, v in d.get("degerler", {}).items()},
                   kaynak, bool(d.get("duzeltildi")))

    def tablo(self) -> list[dict]:
        """Arayüzdeki "Sütunları şöyle anladım" tablosu: satır başına sütun, karşılıklar virgülle."""
        satirlar = [{"sütun": ad, "değer": "", "Türkçesi": ", ".join(v)} for ad, v in self.sutunlar.items()]
        for ad, d in self.degerler.items():
            satirlar += [{"sütun": ad, "değer": dk, "Türkçesi": ", ".join(dv)} for dk, dv in d.items() if dv]
        return satirlar

    @classmethod
    def tablodan(cls, satirlar: list[dict], eski: Anlamlandirma) -> Anlamlandirma:
        """Kullanıcının düzelttiği tablodan; geçersiz karşılıklar atılır, bilinmeyen sütun/değer satırları yok sayılır."""
        yeni = cls({k: [] for k in eski.sutunlar}, {k: {dk: [] for dk in v} for k, v in eski.degerler.items()},
                   "düzeltilmiş", True)
        for s in satirlar:
            ad, deger = str(s.get("sütun", "")), str(s.get("değer", "") or "")
            parcalar = [p for p in (_temizle(x) for x in str(s.get("Türkçesi", "")).split(",")) if p]
            if not deger and ad in yeni.sutunlar:
                yeni.sutunlar[ad] = parcalar
            elif deger and deger in yeni.degerler.get(ad, {}):
                yeni.degerler[ad][deger] = parcalar
        return yeni


@dataclass
class Sonuc:
    anlamlandirma: Anlamlandirma | None
    durum: str                  # "önbellek" | "model" | "sunucu_kapalı" | "geçersiz" | "kapalı"
    uyari: str = ""
    hatalar: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Ne gönderilir
# ---------------------------------------------------------------------------
def deger_sutunlari(profil: VeriProfili) -> dict[str, list[str]]:
    """Değerleri çevrilecek sütunlar: metin, 2-30 farklı değer, kimlik/kod/tarih değil; sayı biçimli değerler hariç."""
    from data.profiler import METIN
    roller = rolleri_belirle(profil.sutunlar)
    sonuc = {}
    for ad, sp in profil.sutunlar.items():
        if sp.tip != METIN or not 2 <= sp.benzersiz_sayi <= DEGER_EN_COK or roller[ad].ana is Rol.KIMLIK:
            continue
        if {"kod_olabilir", "tarih_olabilir", "tamamen_bos"} & set(sp.ipuclari):
            continue
        degerler = sorted({str(d) for d in profil.df[ad].dropna().unique()
                           if not _SAYI_BICIMI.match(str(d)) and len(str(d)) <= 40})
        if degerler:
            sonuc[ad] = degerler
    return sonuc


def turkce_ad_mi(ad: str) -> bool:
    """Sütun adının bütün kelimeleri Türkçe mi (alan sözlüğü ya da genel kelime listesi, kök ya da iyelikli)?"""
    alan, genel = alan_sozlugu(), genel_kelimeler()
    from nlu.sozluk import sutun_adi_kelimeleri
    kelimeler = [k for k in sutun_adi_kelimeleri(ad, alan) if not k.isdigit()]
    return bool(kelimeler) and all(k in alan or tr_kucuk_harf(k) in genel or ascii_katla(k) in genel
                                   for k in kelimeler)


def anahtar(profil: VeriProfili) -> str:
    d = {"sutunlar": list(profil.sutunlar), "degerler": deger_sutunlari(profil)}
    return hashlib.sha256(json.dumps(d, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
SISTEM = """Bir veri tablosunun sütun adlarını ve bazı değerlerini, Türkçe konuşan bir kullanıcının soru sorarken kullanacağı kelimelere çeviriyorsun.

Sütunlar: her sütun için 2-4 kısa Türkçe karşılık ver; kullanıcının o sütunu soruda nasıl anacağını düşün. Kısaltmaları ve alt çizgili adları aç. Örnekler: "Sleep Duration" -> "uyku süresi", "uyku"; "pass_status" -> "geçme durumu", "başarı durumu"; "top_tutar" -> "toplam tutar", "tutar"; "Satış Tutarı" -> "satış tutarı", "ciro".
Değerler: her değer için 0-3 Türkçe karşılık ver, yalın ve tekil (ör. "Doctor" -> "doktor", "hekim"; "High School" -> "lise"; "Pass" -> "geçti", "başarılı"). Değer özel ad (şehir, ülke, kişi, marka, uygulama ya da platform adı), kod ya da kısaltmaysa veya zaten Türkçeyse boş liste ver.
Kurallar: karşılıklar küçük harf, yalın hâl, en çok 3 kelime; noktalama ve sayı yok; yalnız verilen sütunlar ve değerler."""


def _istem(profil: VeriProfili, sutunlar: list[str], degerler: dict[str, list[str]]) -> list[dict]:
    satirlar = []
    for ad in sutunlar:
        sp = profil.sutunlar[ad]
        tur = {"sayisal": "sayı", "tarih": "tarih", "mantiksal": "evet/hayır", "metin": "metin"}.get(sp.tip, sp.tip)
        ornek = ", ".join(str(d) for d in list(profil.df[ad].dropna().unique()[:3]))
        satirlar.append(f'- "{ad}" ({tur}; örnek: {ornek})')
        if ad in degerler:
            satirlar.append(f"    çevrilecek değerler: {json.dumps(degerler[ad], ensure_ascii=False)}")
    return [{"role": "system", "content": SISTEM},
            {"role": "user", "content": "Tablonun sütunları:\n" + "\n".join(satirlar)}]


def _sema(sutunlar: list[str], degerler: dict[str, list[str]]) -> dict:
    metin_listesi = lambda en_az, en_cok: {"type": "array", "items": {"type": "string", "maxLength": 40},  # noqa: E731
                                           "minItems": en_az, "maxItems": en_cok}
    ozellik = {}
    for ad in sutunlar:
        o = {"karsiliklar": metin_listesi(1, KARSILIK_EN_COK)}
        if ad in degerler:
            o["degerler"] = {"type": "object",
                             "properties": {d: metin_listesi(0, DEGER_KARSILIK_EN_COK) for d in degerler[ad]},
                             "required": degerler[ad], "additionalProperties": False}
        ozellik[ad] = {"type": "object", "properties": o, "required": list(o), "additionalProperties": False}
    return {"type": "object", "properties": ozellik, "required": sutunlar, "additionalProperties": False}


def _temizle(metin: str) -> str | None:
    """Karşılığı denetler: küçük harf, yalnız harf ve boşluk, en çok 3 kelime. Geçmezse None."""
    m = " ".join(tr_kucuk_harf(str(metin)).split())
    return m if m and _HARF.match(m) and len(m.split()) <= KELIME_EN_COK else None


def _yalniz_islem_kelimesi(karsilik: str) -> bool:
    """'ortalama', 'sayı', 'toplam' gibi yalnız alan/işlev kelimesinden oluşan karşılık sütun olamaz."""
    alan = alan_sozlugu()
    return all(any(k.tur in (ALAN, ISLEV) for k in alan.kayitlar(w)) for w in _kelimeler(karsilik))


def denetle(ham: object, sutunlar: list[str], degerler: dict[str, list[str]]) -> tuple[Anlamlandirma | None, list[str]]:
    """Modelin çıktısını denetler. Yapı bozuksa (sütun eksik/fazla) None; tek tek geçersiz karşılıklar atılır."""
    if not isinstance(ham, dict):
        return None, ["çıktı nesne değil"]
    eksik, fazla = set(sutunlar) - set(ham), set(ham) - set(sutunlar)
    if eksik or fazla:
        return None, [f"eksik sütun: {sorted(eksik)}" if eksik else "", f"uydurma sütun: {sorted(fazla)}" if fazla else ""]
    a, hatalar = Anlamlandirma(), []
    for ad in sutunlar:
        o = ham[ad] if isinstance(ham[ad], dict) else {}
        orijinal = ascii_katla(" ".join(_kelimeler(ad, buyuk_harf_bol=True)))
        temiz = []
        for k in o.get("karsiliklar", [])[:KARSILIK_EN_COK]:
            t = _temizle(k)
            if t is None or _yalniz_islem_kelimesi(t):
                hatalar.append(f"{ad}: '{k}' atıldı")
            elif ascii_katla(t) != orijinal and t not in temiz:
                temiz.append(t)
        a.sutunlar[ad] = temiz
        if ad in degerler:
            dh = o.get("degerler", {}) if isinstance(o.get("degerler"), dict) else {}
            a.degerler[ad] = {}
            for d in degerler[ad]:
                dt = []
                for k in (dh.get(d) or [])[:DEGER_KARSILIK_EN_COK]:
                    t = _temizle(k)
                    if t is not None and ascii_katla(t) != ascii_katla(tr_kucuk_harf(d)) and t not in dt \
                            and not _yalniz_islem_kelimesi(t):
                        dt.append(t)
                a.degerler[ad][d] = dt
    return a, hatalar


def model_ile(profil: VeriProfili, model: YerelModel) -> tuple[Anlamlandirma | None, list[str]]:
    """Sütunları parça parça modele sorar. Bir parça denetimden geçmezse o parçanın karşılığı boş kalır."""
    degerler = deger_sutunlari(profil)
    adlar = list(profil.sutunlar)
    a, hatalar, basarili = Anlamlandirma(kaynak="model"), [], False
    for i in range(0, len(adlar), PARCA):
        parca = adlar[i:i + PARCA]
        pd = {k: v for k, v in degerler.items() if k in parca}
        ham, _, hata = model.json_uret(_istem(profil, parca, pd), _sema(parca, pd), CEVAP_JETON)
        if hata:
            hatalar.append(hata)
            continue
        sonuc, h = denetle(ham, parca, pd)
        hatalar += [x for x in h if x]
        if sonuc is None:
            continue
        basarili = True
        a.sutunlar.update(sonuc.sutunlar)
        a.degerler.update(sonuc.degerler)
    if basarili:
        hatalar += catismalari_ayikla(a, profil)
    return (a if basarili else None), hatalar


def catismalari_ayikla(a: Anlamlandirma, profil: VeriProfili) -> list[str]:
    """Bütün tablo görülünce atılan karşılıklar (genel kurallar, veriye özel kelime yok):
      - aynı karşılık iki ya da daha çok sütuna verilmişse hiçbirinde kalmaz ("enlem" hem longitude hem latitude);
      - sütun karşılığı başka bir sütunun orijinal adıysa atılır ("bölge" İlçe'ye, tabloda Bölge de varsa);
      - sütun karşılığı aynı sütunun bir değeri ya da değer karşılığıysa atılır (Gender: "kadın" bir değerdir)."""
    from nlu.sozluk import sutun_adi_kelimeleri
    alan = alan_sozlugu()
    katla = lambda m: " ".join(ascii_katla(k) for k in _kelimeler(m))   # noqa: E731
    sayac: dict[str, int] = {}
    for liste in a.sutunlar.values():
        for k in set(map(katla, liste)):
            sayac[k] = sayac.get(k, 0) + 1
    adlar = {" ".join(ascii_katla(k) for k in sutun_adi_kelimeleri(ad, alan)): ad for ad in profil.sutunlar}
    adlar.update({katla(ad): ad for ad in profil.sutunlar})
    atilan = []
    for ad, liste in a.sutunlar.items():
        degerler = {katla(str(d)) for d in profil.df[ad].dropna().unique()[:DEGER_EN_COK * 10]}             if profil.sutunlar[ad].benzersiz_sayi <= DEGER_EN_COK else set()
        degerler |= {katla(x) for v in a.degerler.get(ad, {}).values() for x in v}
        kalan = []
        for k in liste:
            kk = katla(k)
            neden = ("birden çok sütunda" if sayac.get(kk, 0) > 1 else
                     "başka sütunun adı" if adlar.get(kk, ad) != ad else
                     "sütunun bir değeri" if kk in degerler else "")
            if neden:
                atilan.append(f"{ad}: '{k}' atıldı ({neden})")
            else:
                kalan.append(k)
        a.sutunlar[ad] = kalan
    return atilan


# ---------------------------------------------------------------------------
# Önbellek + akış
# ---------------------------------------------------------------------------
def _yol(klasor: Path, profil: VeriProfili) -> Path:
    return klasor / f"{anahtar(profil)}.json"


def oku(profil: VeriProfili, klasor: Path | None = None) -> Anlamlandirma | None:
    yol = _yol(klasor or varsayilan_klasor(), profil)
    if not yol.exists():
        return None
    d = json.loads(yol.read_text(encoding="utf-8"))
    return Anlamlandirma.from_dict(d, "düzeltilmiş" if d.get("duzeltildi") else "önbellek")


def kaydet(profil: VeriProfili, a: Anlamlandirma, klasor: Path | None = None, model_adi: str = "") -> Path:
    klasor = klasor or varsayilan_klasor()
    klasor.mkdir(parents=True, exist_ok=True)
    yol = _yol(klasor, profil)
    d = {"anahtar": anahtar(profil), "sutun_adlari": list(profil.sutunlar), "model": model_adi,
         "tarih": date.today().isoformat(), **a.to_dict()}
    yol.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return yol


def anlamlandir(profil: VeriProfili, model: YerelModel | None = None, klasor: Path | None = None,
                yeniden: bool = False, model_cagir: bool = True) -> Sonuc:
    """Önce önbellek; yoksa (ya da yeniden=True) model; sunucu kapalıysa Türkçe olmayan sütun varsa uyarı.
    model_cagir=False: yalnız önbellek (ölçümler sunucusuz yeniden üretilebilsin; üretim ayrı komutla)."""
    if not yeniden and (a := oku(profil, klasor)) is not None:
        return Sonuc(a, "önbellek")
    turkce_degil = [ad for ad in profil.sutunlar if not turkce_ad_mi(ad)]
    if not model_cagir:
        return Sonuc(None, "önbellekte yok", SINIRLI_UYARI if turkce_degil else "")
    if model is None:
        from nlu.yerel_model import YerelModel
        model = YerelModel()
    if not model.hazir_mi():
        return Sonuc(None, "sunucu_kapalı", SINIRLI_UYARI if turkce_degil else "")
    a, hatalar = model_ile(profil, model)
    if a is None:
        return Sonuc(None, "geçersiz", SINIRLI_UYARI if turkce_degil else "", hatalar)
    kaydet(profil, a, klasor, model.model_adi())
    return Sonuc(a, "model", "", hatalar)


def main(argv: list[str] | None = None) -> int:
    """Deney verilerinin karşılıklarını üretir (sunucu açık olmalı): eval/anlamlandirma/<anahtar>.json."""
    import argparse
    import sys
    from data.loader import yukle
    from data.profiler import profille
    from data.reshape import duzenle
    ap = argparse.ArgumentParser(description=main.__doc__)
    ap.add_argument("komut_dosyalari", nargs="+", type=Path)
    ap.add_argument("--yeniden", action="store_true", help="önbellekte olanları da yeniden üret")
    a = ap.parse_args(argv)
    kok = Path(__file__).resolve().parent.parent
    veriler = sorted({json.loads(s)["veri"] for f in a.komut_dosyalari
                      for s in f.read_text(encoding="utf-8").splitlines()
                      if s.strip() and not s.lstrip().startswith("//")})
    for v in veriler:
        p = profille(duzenle(yukle(kok / "eval" / "datasets" / v).df).df)
        s = anlamlandir(p, klasor=kok / "eval" / "anlamlandirma", yeniden=a.yeniden)
        print(f"{v}: {s.durum} {s.uyari}")
        for h in s.hatalar:
            print(f"  {h}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
