"""kullanici_ornekleri.txt (kullanıcının elle yazdığı ham örnekler) -> sutun_eslesme_kullanici.jsonl

Ham dosyaya dokunulmaz. Kullanıcının yazdığı sütun adı (`ham_sutun`) tablodaki gerçek ada çevrilir; yorum
gerektiren her değişiklik aşağıdaki DUZELTMELER tablosunda gerekçesiyle durur ve çıktıda `duzeltme` alanına yazılır.
Böylece raporda kullanıcının yazdığı ile bizim yorumumuz ayrılabilir.

Her örneğe bir tür verilir (TURLER): sonuçlar türlere göre ayrı ayrı raporlanır.

Kullanım:  python eval/commands/kullanici_donustur.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from data.loader import yukle  # noqa: E402
from data.reshape import duzenle  # noqa: E402
from ortak.metin import ascii_katla, tr_kucuk_harf  # noqa: E402

KLASOR = Path(__file__).resolve().parent
VERI = KOK / "eval" / "datasets"

VERI_ADLARI = {  # kullanıcının yazdığı veri adı (katlanmış) -> (dosya, küme)
    "satis": ("satis.csv", "ayar"),
    "hastane": ("sentetik_hastane.csv", "ayar"),
    "dogalgaz musteri": ("ibb_dogalgaz_musteri.csv", "ayar"),
    "dogalgaz": ("ibb_dogalgaz_musteri.csv", "ayar"),        # müşteri bölümünün devamında yazıldı
    "okul": ("sentetik_okul.csv", "sinama"),
    "insan kaynaklari": ("sentetik_ik.xlsx", "sinama"),
    "muze": ("ibb_muze_ziyaretci.xlsx", "sinama"),
    "rayli sistem": ("ibb_rayli_sistem_2023.csv", "sinama"),
    "dogalgaz aylik": ("ibb_dogalgaz_aylik.xlsx", "sinama"),
}

# Tür sözlüğü
#   kontrol      : sütun adındaki kelimenin ekli hâli; bugünkü kurallar bulmalı (yeni sistem bozmamalı)
#   esanlam      : aynı kavram, farklı kelime (bedel ~ maliyet, pozisyon ~ unvan)
#   yakin_kavram : eş anlam değil ama ilişkili (istifa ⊂ ayrılış, borç ~ maliyet, zaman ⊃ tarih)
#   aciklama     : kavram birkaç kelimeyle anlatılıyor ("okula gitmediği gün")
#   kisaltma     : no / numara / id / kod
#   ingilizce    : Türkçe ifade, İngilizce sütun adı
#   tek_olcu     : yalnız "tablodaki tek ölçü" kuralıyla bulunabilir (geniş tablodan gelen Değer)
#   belirsiz     : birden çok sütun doğru kabul edilir
#   tuzak        : sözlükte başka anlamıyla bir sütuna bağlanabilir, ama kastedilen tabloda yok
#   negatif      : tabloda karşılığı yok; doğru cevap "bulunamadı"
TURLER = {
    ("satis", "ürün sınıfı"): "esanlam", ("satis", "satış sayısı"): "esanlam",
    ("satis", "müşteri numarası"): "kisaltma", ("satis", "müşteri ıd"): "kisaltma",
    ("satis", "müşteri kimliği"): "esanlam", ("satis", "ürün cinsi"): "esanlam",
    ("satis", "satış miktarı"): "belirsiz", ("satis", "zaman"): "yakin_kavram",
    ("satis", "bölgesinde"): "kontrol", ("satis", "tarihli"): "kontrol", ("satis", "birim fiyaat"): "negatif",
    ("hastane", "giriş tarihi"): "esanlam", ("hastane", "çıkış tarihi"): "esanlam", ("hastane", "bölüm"): "esanlam",
    ("hastane", "yaşında"): "kontrol", ("hastane", "yaşındaki"): "kontrol", ("hastane", "cinsi"): "esanlam",
    ("hastane", "kaza"): "tuzak", ("hastane", "sigortalı"): "belirsiz",
    ("hastane", "kalış süresi"): "esanlam", ("hastane", "bulunma süresi"): "esanlam",
    ("hastane", "tedavi tutarı"): "esanlam", ("hastane", "tedavi bedeli"): "esanlam",
    ("hastane", "tedavi ücreti"): "esanlam", ("hastane", "borç"): "yakin_kavram",
    ("hastane", "taburcu biçimi"): "esanlam", ("hastane", "ilaç bilgisi"): "negatif",
    ("dogalgaz_musteri", "sene"): "esanlam", ("dogalgaz_musteri", "gaz harcaması"): "esanlam",
    ("dogalgaz_musteri", "ilçe no"): "kisaltma", ("dogalgaz_musteri", "bölge"): "yakin_kavram",
    ("dogalgaz_musteri", "gaz fiyatı"): "negatif",
    ("okul", "arasınav notu"): "esanlam", ("okul", "ders saati"): "yakin_kavram", ("okul", "düzey"): "esanlam",
    ("okul", "okula gitmediği gün"): "aciklama", ("okul", "öğretmen adı"): "negatif",
    ("ik", "bölüm"): "esanlam", ("ik", "pozisyon"): "esanlam", ("ik", "ise başlama tarihi"): "esanlam",
    ("ik", "çalışma türü"): "esanlam", ("ik", "işten ayrılış tarihi"): "kontrol",
    ("ik", "istifa tarihi"): "yakin_kavram", ("ik", "iş bırakış tarihi"): "esanlam", ("ik", "personel adı"): "negatif",
    ("muze", "albeni"): "negatif", ("muze", "gören sayısı"): "tek_olcu", ("muze", "müze ismi"): "esanlam",
    ("rayli", "yolcu sayısı"): "ingilizce", ("rayli", "kullanıcı sayısı"): "ingilizce",
    ("rayli", "durak no"): "ingilizce", ("rayli", "durak ıd"): "ingilizce", ("rayli", "işlem yılı"): "ingilizce",
    ("rayli", "işlem ay"): "ingilizce", ("rayli", "işlem gün"): "ingilizce", ("rayli", "hat"): "ingilizce",
    ("rayli", "istasyon adı"): "ingilizce", ("rayli", "istasyon kodu"): "ingilizce",
    ("rayli", "enlem"): "ingilizce", ("rayli", "boylam"): "ingilizce", ("rayli", "durağa uğrama saati"): "negatif",
    ("dogalgaz_aylik", "doğalgaz harcaması"): "esanlam", ("dogalgaz_aylik", "doğalgaz harcama miktarı"): "esanlam",
}

# Yorum gerektiren düzeltmeler: (veri, ifade) -> (doğru sütunlar, gerekçe)
DUZELTMELER = {
    ("hastane", "kaza"): ([], 'KeNet\'te kaza = ilçe (eski idari birim), ama hastane verisinde "kaza" büyük olasılıkla '
                             "trafik/iş kazası demek: çok anlamlılık tuzağı (kullanıcıyla konuşuldu)"),
    ("hastane", "sigortalı"): (["SGK", "Sigorta Türü"], "kullanıcı iki ayrı cevapla yazdı; ikisi de makul"),
    ("satis", "satış miktarı"): (["Satış Adedi", "Satış Tutarı"], '"miktar" hem adet hem tutar olabilir'),
    ("rayli", "durak no"): (["station_number"], "passage_cnt turnike geçiş sayısıdır; durak numarası station_number"),
    ("rayli", "durak ıd"): (["station_number"], "passage_cnt turnike geçiş sayısıdır; durak numarası station_number"),
    ("muze", "albeni"): ([], '"Değer" sütunu ziyaretçi sayısı; kullanıcı adı "kıymet" anlamında okudu. Bulgu: '
                           '"Değer" adı yanıltıcı'),
}
KAPSAM_DISI = {  # bu deneyin konusu olmayan ham satırlar (başka deneylerde kullanılır)
    ("dogalgaz_aylik", "2020nin sonu"): "zaman ifadesi (Yıl = 2020, Ay No = 12): sütun değil değer; 1c / Faz 2 komut kümesine",
}
KISA = {"satis.csv": "satis", "sentetik_hastane.csv": "hastane", "ibb_dogalgaz_musteri.csv": "dogalgaz_musteri",
        "sentetik_okul.csv": "okul", "sentetik_ik.xlsx": "ik", "ibb_muze_ziyaretci.xlsx": "muze",
        "ibb_rayli_sistem_2023.csv": "rayli", "ibb_dogalgaz_aylik.xlsx": "dogalgaz_aylik"}


def _katla(s: str) -> str:
    return " ".join(ascii_katla(tr_kucuk_harf(s)).replace("_", " ").split())


def _harf_iskeleti(s: str) -> str:
    return "".join(ch for ch in _katla(s) if ch.isalnum())


def _sutun_bul(ham: str, sutunlar: list[str]) -> str:
    """Kullanıcının yazdığı sütun adını (küçük harf, yazım hatalı olabilir) tablodaki ada çevirir."""
    import difflib
    hedef = _harf_iskeleti(ham)
    iskeletler = {_harf_iskeleti(c): c for c in sutunlar}
    if hedef in iskeletler:
        return iskeletler[hedef]
    for isk, c in iskeletler.items():          # "tedavi maliyeti" -> "Tedavi Maliyeti (TL)"
        if isk.startswith(hedef) or hedef.startswith(isk):
            return c
    yakin = difflib.get_close_matches(hedef, list(iskeletler), n=1, cutoff=0.75)   # "taburcu taarihi"
    if not yakin:
        raise ValueError(f"sütun bulunamadı: {ham!r} ({sutunlar})")
    return iskeletler[yakin[0]]


def main() -> None:
    sutun_onbellek: dict[str, list[str]] = {}
    cikti, kapsam_disi, gorulen = [], [], set()
    for satir in (KLASOR / "kullanici_ornekleri.txt").read_text(encoding="utf-8").splitlines():
        if not satir.strip() or satir.startswith("#"):
            continue
        veri_ham, ifade, sutun_ham = (p.strip() for p in satir.split("|"))
        dosya, kume = VERI_ADLARI[_katla(veri_ham)]
        kisa = KISA[dosya]
        ifade = tr_kucuk_harf(ifade)
        anahtar = (kisa, ifade)
        if anahtar in KAPSAM_DISI:
            kapsam_disi.append(f"{kisa} | {ifade} -> {KAPSAM_DISI[anahtar]}")
            continue
        if anahtar in gorulen:          # aynı ifade iki kez yazılmış ("sigortalı": iki cevap tek örnekte birleşir)
            continue
        gorulen.add(anahtar)
        if dosya not in sutun_onbellek:
            sutun_onbellek[dosya] = list(duzenle(yukle(VERI / dosya).df).df.columns)
        if anahtar in DUZELTMELER:
            beklenen, duzeltme = DUZELTMELER[anahtar]
        elif sutun_ham.strip("*-") == "":
            beklenen, duzeltme = [], None
        else:
            beklenen, duzeltme = [_sutun_bul(sutun_ham, sutun_onbellek[dosya])], None
        kayit = {"veri": dosya, "ifade": ifade, "beklenen": beklenen, "tur": TURLER[anahtar], "kume": kume,
                 "kaynak": "kullanici", "ham_sutun": sutun_ham}
        if duzeltme:
            kayit["duzeltme"] = duzeltme
        cikti.append(kayit)

    yol = KLASOR / "sutun_eslesme_kullanici.jsonl"
    yol.write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in cikti), encoding="utf-8")
    print(f"{len(cikti)} örnek -> {yol.name}")
    for s in kapsam_disi:
        print("kapsam dışı:", s)


if __name__ == "__main__":
    main()
