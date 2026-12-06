"""İşlem sınıflandırıcısının eğitim kümesini üretir (melez yol, karar 2026-12-06).

    python -m eval.egitim.islem_uret            # eval/egitim/islem_egitim.jsonl

Her komut yalnız işlem etiketi taşır (toplam, ortalama, sayim, maks, min, dagilim, egilim, liste, iliski).
Sütun adları geliştirme şablonlarının veri tanımlarından (sablon_uret.VERILER) alınır; işlem söyleyişleri
burada, şablonlardakinden çok daha çeşitli yazılır (sınıflandırıcının işi, kuralların bilmediği söyleyişleri
yakalamaktır). Geliştirme kümelerinde geçen komutlar eğitimden çıkarılır. Kilitli küme açılmadan yazılmıştır.
Üretim belirlidir (sabit tohum).
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from eval.commands.sablon_uret import VERILER
from ortak.metin import tr_kucuk_harf

KOK = Path(__file__).resolve().parent.parent.parent
CIKTI = KOK / "eval" / "egitim" / "islem_egitim.jsonl"
TOHUM = 7071
HER_KALIP = 6          # her (veri, kalıp) için üretilecek örnek

# {o}: ölçü yalın, {oi}: ölçü ilgi ("satış tutarının"), {b}: boyut yönelme ("bölgelere"), {bi}: boyut ilgi,
# {bt}: boyut tekil, {s}: sayım adı ("satış"), {a}/{c}: iki ölçü (ilişki)
KALIPLAR: dict[str, list[str]] = {
    "toplam": [
        "toplam {o}", "{oi} toplamı", "{o} toplamı ne kadar", "toplam {o} ne kadar", "{oi} toplamını hesapla",
        "{oi} toplamını bul", "{b} göre toplam {o}", "{b} göre {o} toplamı", "{oi} {b} göre toplamı",
        "{bi} toplam {o}", "{o} toplamı kaç", "{oi} genel toplamı", "{o} toplamını göster",
        "{b} göre {oi} toplamını çıkar", "toplamda ne kadar {o} var", "{o} toplamda ne kadar",
    ],
    "ortalama": [
        "ortalama {o}", "{oi} ortalaması", "{o} ortalaması nedir", "ortalama {o} ne kadar", "{b} göre ortalama {o}",
        "{oi} ortalamasını hesapla", "{oi} ortalamasını bul", "{bi} ortalama {o}", "{oi} {b} göre ortalaması",
        "ortalamada {o} ne kadar", "{o} ortalama kaç", "{b} göre {o} ortalamaları", "{oi} aritmetik ortalaması",
        "{bt} başına ortalama {o}", "{o} ortalama olarak ne kadar",
    ],
    "maks": [
        "en yüksek {o}", "en fazla {o}", "maksimum {o}", "{oi} en yüksek değeri", "en büyük {o} nedir",
        "{oi} maksimumu", "{o} en çok ne kadar", "{oi} en büyük değeri ne", "en yüksek {o} ne kadar",
        "{oi} tepe değeri", "{o} için maksimum değer", "{oi} en üst değeri", "{o} en fazla kaç olmuş",
    ],
    "min": [
        "en düşük {o}", "en az {o}", "minimum {o}", "{oi} en düşük değeri", "en küçük {o} nedir",
        "{oi} minimumu", "{o} en az ne kadar", "{oi} en küçük değeri ne", "en düşük {o} ne kadar",
        "{o} için minimum değer", "{oi} en alt değeri", "{o} en az kaç olmuş",
    ],
    "sayim": [
        "kaç {s} var", "{s} sayısı", "kaç tane {s} var", "{b} göre {s} sayısı", "kaç kayıt var", "kayıt sayısı",
        "{s} sayısını bul", "{bi} {s} sayısı", "her {bt} için kaç {s} var", "{s} kaç tane",
        "kaç adet {s} kaydı var", "{b} göre kayıt sayısı", "{s} kayıtlarını say", "kayıtları say",
        "{b} göre kaç {s} olmuş", "toplam {s} sayısı",
    ],
    "dagilim": [
        "{oi} dağılımı", "{o} histogramı", "{o} nasıl dağılıyor", "{oi} dağılımını göster", "{o} dağılımı nasıl",
        "{oi} frekans dağılımı", "{o} değerleri nasıl dağılmış", "{oi} histogramını çiz", "{o} dağılım grafiği",
        "{bi} dağılımı", "{oi} aralıklara göre dağılımı",
    ],
    "egilim": [
        "{o} zamanla nasıl değişti", "{oi} trendi", "{oi} zaman içindeki değişimi", "{o} eğilimi",
        "zaman içinde {o}", "{oi} gidişatı", "{o} yıllar içinde nasıl değişti", "{oi} zamana göre değişimi",
        "{o} artıyor mu azalıyor mu", "{oi} seyri", "{o} zaman serisi", "{oi} trendini göster",
    ],
    "liste": [
        "kayıtları listele", "tüm kayıtları göster", "{s} kayıtlarını listele", "{o} {e} fazla olan kayıtları listele",
        "{o} {e} az olan satırları getir", "{s} listesi", "bütün {s} kayıtlarını getir", "kayıtların listesini ver",
        "{o} {e} fazla olanları listele", "tabloyu göster", "{s} satırlarını listele", "verileri listele",
    ],
    "iliski": [
        "{a} ile {c} arasındaki ilişki", "{a} ve {c} ilişkisi", "{a} ile {c} arasında bağlantı var mı",
        "{a} arttıkça {c} artıyor mu", "{a} ile {c} korelasyonu", "{a} {c} ile ilişkili mi",
        "{a} ile {c} arasında ilişki var mı", "{a} ve {c} arasındaki korelasyon", "{a} {c} ilişkisini göster",
        "{a} yükseldikçe {c} nasıl değişiyor",
    ],
}
ONEKLER = ["", "", "", "{d} ", "2024 yılında ", "geçen yıl ", "son 3 ayda "]


def ornekler() -> list[tuple[str, str]]:
    r = random.Random(TOHUM)
    sonuc: list[tuple[str, str]] = []
    for v in VERILER:
        for islem, kaliplar in KALIPLAR.items():
            for kalip in kaliplar:
                for _ in range(HER_KALIP):
                    o, b = r.choice(v.olculer), r.choice(v.boyutlar)
                    a, c = (r.sample(v.olculer, 2) if len(v.olculer) >= 2 else (o, o))
                    d = r.choice(v.degerler).bulunma if v.degerler else ""
                    alanlar = {
                        "o": o.yalin, "oi": o.ilgi, "b": b.yonelme, "bi": b.ilgi or b.yonelme,
                        "bt": b.tekil or b.yonelme, "s": v.sayim_adi or "kayıt", "a": a.yalin, "c": c.yalin,
                        "e": f"{r.choice([10, 50, 100, 1000, 5000])}'den",
                    }
                    onek = r.choice(ONEKLER).format(d=d) if islem not in ("egilim",) else ""
                    sonuc.append((onek + kalip.format(**alanlar), islem))
    return sonuc


def _gelistirme_komutlari() -> set[str]:
    komutlar = set()
    for yol in (KOK / "eval" / "commands").glob("gelistirme_*.jsonl"):
        for satir in yol.read_text(encoding="utf-8").splitlines():
            if satir.strip():
                komutlar.add(tr_kucuk_harf(json.loads(satir)["komut"]).strip(" .?"))
    return komutlar


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    yasak = _gelistirme_komutlari()
    gorulen, satirlar, cikarilan = set(), [], 0
    for komut, islem in ornekler():
        anahtar = tr_kucuk_harf(komut).strip(" .?")
        if anahtar in yasak:
            cikarilan += 1
            continue
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        satirlar.append(json.dumps({"komut": komut, "islem": islem}, ensure_ascii=False))
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    CIKTI.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    print(f"{len(satirlar)} örnek -> {CIKTI.relative_to(KOK)} (geliştirme kümesinde geçtiği için çıkarılan: {cikarilan})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
