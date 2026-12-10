"""Sanal kullanıcı akışı (karar 2026-12-07; donan sürümün parçası, DONDURMA.md).

Komut başına ölçüm ("ilk 2'de doğru") kullanıcının doğru seçeneği seçtiğini varsayar ve seçimin sonraki
komutlara etkisini görmez. Sanal kullanıcı bir oturumu taklit eder:

    Oturum      her veri dosyası bir oturum; komutlar dosyadaki sırayla verilir. Seçimler sisteme bildirilir
                (Planlayici.secenek_secildi): tarih sütunu seçimi aynı tablodaki sonraki komutlarda soruyu kaldırır.
    Gösterim    soru ENGELLEYİCİ DEĞİL: sistem ilk planı çalıştırıp sonucu gösterir, seçenekleri (soru, model
                önerisi) ve görünümleri ("Satır sayısına göre gör") altına koyar (nlu/__main__.py _isle). Plan
                yoksa (anlaşılmadı) yalnız seçenekler gösterilir: cevap için seçim gerekir.
    Tık         ilk plan doğruysa 0 tık. Doğru olan bir seçenekse 1 tık (seçilir, sisteme bildirilir).
                --engelleyici: arayüz soruyu cevaptan önce sorarsa, seçenek sunulan her komutta ilk plan doğru
                olsa da 1 tık sayılır (kullanıcı "ilk plan" seçeneğine tıklar).
    Politika    a (gerçekçi, ANA SAYI): kullanıcı yalnız ilk 2 öğeye bakar: ana plan + ilk seçenek/görünüm
                (plan yoksa ilk 2 seçenek). Doğru olan orada değilse vazgeçer.
                b (bilge, ÜST SINIR): bütün listeye bakar, doğru olan neredeyse seçer.
    Vazgeçme    anlaşılmayan / kısmen anlaşılan komut yeniden yazılmaz, kısmi sonuç istenmez: cevaplanmadı.
                Doğru olan gösterilmediyse ilk plan (varsa) kullanıcıda kalır: yanlış cevap.
    Anlamamalı  plan da seçenek de yoksa doğru red (kısmi teklif red sayılır, karar 1a).
    Doğru       eval.metrics.Degerlendirici (karar 2026-12-10): beklenen planla aynı plan, ilişkide sütun sırası
                önemsiz, ya da aynı sonuç tablosu; belirsiz komutlarda da yalnız beklenen plan (komut başına
                ölçümle aynı).

İki politika ayrı oturumlarda çalışır (seçimler farklı olabilir, hafıza da). Model cevapları istemin özetiyle
saklanır: ikinci politika ve --kayittan yeniden çalıştırma sunucusuz aynı cevapları kullanır. Ham kayıt
(--ham) komut başına ilk planı, seçenekleri, seçimi ve modelin ham çıktısını içerir; sayılar bu kayıttan
yeniden hesaplanabilir.

    python -m eval.sanal_kullanici eval/commands/gelistirme_elle.jsonl ... --model --ham <dosya.jsonl>
    python -m eval.sanal_kullanici ... --kayittan <dosya.jsonl>          # sunucusuz, kayıtlı model cevaplarıyla
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from eval.metrics import Degerlendirici, Ornek
from eval.run_experiments import Calistirici, ornekleri_oku
from eval.taze_klasoru import cikti_denetle
from nlu.planner import Ayarlar, Planlayici, Secenek
from nlu.schema import AnalizPlani

POLITIKALAR = {"a": 2, "b": None}      # bakılan öğe sayısı (ana plan dahil); None: hepsi


# --- model cevaplarının kaydı ------------------------------------------------
def istem_ozeti(mesajlar: list[dict]) -> str:
    return hashlib.sha256(json.dumps(mesajlar, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


class KayitliModel:
    """Modeli sarar: aynı istem bir kez sorulur. ic None ise yalnız kayıttan cevap verir."""

    def __init__(self, ic=None, kayit: dict[str, dict] | None = None, lora: bool | None = None) -> None:
        self.ic, self.kayit, self.lora = ic, dict(kayit or {}), lora

    def lora_yuklu(self) -> bool:
        """istem_sec() için: verilmişse kaydın istem türü (kayıttan okurken), yoksa iç modelin cevabı."""
        if self.lora is not None:
            return self.lora
        f = getattr(self.ic, "lora_yuklu", None)
        return bool(f()) if f else False

    def plan_uret(self, mesajlar: list[dict], sema: dict):
        from nlu.yerel_model import ModelCevabi
        k = istem_ozeti(mesajlar)
        if k not in self.kayit:
            if self.ic is None:
                return ModelCevabi(None, "", 0.0, "kayıtta yok")
            c = self.ic.plan_uret(mesajlar, sema)
            self.kayit[k] = {"plan": c.plan.to_dict() if c.plan else None, "ham": c.ham, "sure_ms": c.sure_ms,
                             "hata": c.hata, "istem_jeton": c.istem_jeton, "uyari": c.uyari}
        d = self.kayit[k]
        if d["plan"] is None and d["ham"] and d["hata"].startswith("plan kurulamadı"):
            # Plan kurulamamış cevabın ham metni canlıdaki yoldan yeniden çözülür (cevap_coz): sonradan eklenen
            # onarım kayıttan hesaplamada da canlıdaki gibi işler
            from nlu.yerel_model import cevap_coz
            plan, hata, ret, onarim = cevap_coz(d["ham"])
            return ModelCevabi(plan, d["ham"], d["sure_ms"], hata, d["istem_jeton"], d["uyari"], ret, onarim)
        try:
            plan, hata = (AnalizPlani.from_dict(d["plan"]) if d["plan"] else None), d["hata"]
        except (ValueError, KeyError, TypeError) as e:     # kayıttan sonra sıkılaşan şema denetimi: canlıdaki gibi
            plan, hata = None, f"plan kurulamadı: {e}"
        return ModelCevabi(plan, d["ham"], d["sure_ms"], hata, d["istem_jeton"], d["uyari"],
                           str(d["hata"])[5:] if str(d["hata"]).startswith("ret: ") else "")


# --- akış ----------------------------------------------------------------------
@dataclass
class Adim:
    ornek: Ornek
    sonuc: str                 # dogru_0 | dogru_1 | yanlis | cevapsiz | red_dogru | red_yanlis
    tik: int
    secilen: str = ""
    hafiza: bool = False       # tarih sorusu hafıza sayesinde sorulmadı
    kayit: dict = field(default_factory=dict)


DEGERLENDIRICI = Degerlendirici()        # ölçümün tabloları calistir()'da bağlanır (taze_tur da bunu kullanır)


def _dogru(o: Ornek, p: AnalizPlani | None) -> bool:
    return DEGERLENDIRICI.dogru(o, p)


def _tarih_sorusu(s) -> bool:
    return any(a.etiket.startswith("tarih sütunu") for a in s.alternatifler)


def adim(o: Ornek, pl, taze: Planlayici, bakilan: int | None, engelleyici: bool) -> Adim:
    """Bir komut: sistem cevap verir, sanal kullanıcı bakar, gerekirse seçer (pl'ye bildirilir)."""
    hafiza = pl.tarih_tercihi is not None and _tarih_sorusu(taze.planla(o.komut))
    s = pl.planla(o.komut)
    k = s.adimlar.get("kademe")
    secenekler: list[Secenek] = s.alternatifler + s.gorunumler
    gosterilen = ([None] if s.plan is not None else []) + secenekler     # None: ana plan
    if bakilan is not None:
        gosterilen = gosterilen[:bakilan]
    kayit = {"plan": s.plan.to_dict() if s.plan else None, "secenekler": [x.etiket for x in s.alternatifler],
             "gorunumler": [x.etiket for x in s.gorunumler], "kismi": s.kismi_plan is not None,
             "kademe": k.yol if k else None, "elenme": k.elenme if k else [],
             "model_ham": (k.model.ham if k and k.model else None),
             "model_plan": (k.model.plan.to_dict() if k and k.model and k.model.plan else None)}
    if o.anlamamali:
        if s.plan is None and not s.alternatifler:
            return Adim(o, "red_dogru", 0, hafiza=hafiza, kayit=kayit)
        return Adim(o, "red_yanlis", 0, hafiza=hafiza, kayit=kayit)
    if _dogru(o, s.plan):
        tik = 1 if (engelleyici and s.alternatifler) else 0
        return Adim(o, "dogru_0" if tik == 0 else "dogru_1", tik, hafiza=hafiza, kayit=kayit)
    for x in gosterilen:
        if x is not None and _dogru(o, x.plan):
            pl.secenek_secildi(x)
            return Adim(o, "dogru_1", 1, secilen=x.etiket, hafiza=hafiza, kayit=kayit)
    return Adim(o, "yanlis" if s.plan is not None else "cevapsiz", 0, hafiza=hafiza, kayit=kayit)


def oturumlar(ornekler: list[Ornek]) -> dict[str, list[Ornek]]:
    sonuc: dict[str, list[Ornek]] = {}
    for o in ornekler:
        sonuc.setdefault(o.veri, []).append(o)
    return sonuc


def calistir(ornekler: list[Ornek], c: Calistirici, model, politika: str, engelleyici: bool) -> list[Adim]:
    from nlu.kademeli import KademeliPlanlayici
    DEGERLENDIRICI.tablo_al = lambda v: c.planlayici(v).profil.df
    adimlar = []
    for veri, liste in oturumlar(ornekler).items():
        taze = c.planlayici(veri)                                  # hafızasız: sorulacak soruyu görmek için
        oturum = Planlayici(taze.profil, c.ayarlar, c.anlam, c.bugun, taze.anlamlandirma)   # bu oturumun hafızası
        pl = KademeliPlanlayici(oturum, model, tablo_adi=veri) if model is not None else oturum
        for o in liste:
            adimlar.append(adim(o, pl, taze, POLITIKALAR[politika], engelleyici))
    return adimlar


def ozet(adimlar: list[Adim]) -> dict:
    cevaplanmali = [a for a in adimlar if not a.ornek.anlamamali]
    an = [a for a in adimlar if a.ornek.anlamamali]
    say = lambda t: sum(a.sonuc == t for a in adimlar)                            # noqa: E731
    return {"komut": len(adimlar), "cevaplanmali": len(cevaplanmali), "dogru_0": say("dogru_0"),
            "dogru_1": say("dogru_1"), "dogru": say("dogru_0") + say("dogru_1"), "yanlis": say("yanlis"),
            "cevapsiz": say("cevapsiz"), "anlamamali": len(an), "red_dogru": say("red_dogru"),
            "tik": sum(a.tik for a in cevaplanmali), "hafiza": sum(a.hafiza for a in adimlar)}


def tablo(ozetler: dict[str, dict]) -> str:
    satirlar = ["| politika | doğru (0 tık) | doğru (1 tık) | doğru toplam | yanlış cevap | cevapsız | "
                "anlamamalı doğru red | toplam tık | hafızanın kaldırdığı tarih sorusu |",
                "|---|---|---|---|---|---|---|---|---|"]
    for ad, o in ozetler.items():
        n = o["cevaplanmali"]
        satirlar.append(f"| {ad} | {o['dogru_0']} | {o['dogru_1']} | {o['dogru']}/{n} (%{100 * o['dogru'] / max(n, 1):.1f})"
                        f" | {o['yanlis']} | {o['cevapsiz']} | {o['red_dogru']}/{o['anlamamali']} | {o['tik']} |"
                        f" {o['hafiza']} |")
    return "\n".join(satirlar)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m eval.sanal_kullanici")
    p.add_argument("dosyalar", nargs="+", type=Path)
    p.add_argument("--model", action="store_true", help="kademeli: yerel modeli de kullan (sunucu açık olmalı)")
    p.add_argument("--kayittan", type=Path, help="model cevaplarını bu ham kayıttan al (sunucusuz)")
    p.add_argument("--ham", type=Path, help="komut başına ham kayıt (JSONL) ve model cevapları")
    p.add_argument("--engelleyici", action="store_true", help="soru cevaptan önce sorulur: ilk plan doğruyken de 1 tık")
    p.add_argument("--bugun", type=date.fromisoformat, default=date(2026, 12, 6))
    p.add_argument("--kilitli-olcum", action="store_true", help="kilitli küme (dönem sonunda BİR KEZ)")
    p.add_argument("--taze-tur", action="store_true",
                   help="taze tur dosyası (adında 'taze'): ekrana yalnız özet; ham kayıt dosyaya")
    a = p.parse_args(argv)
    if any("kilitli" in d.name.lower() for d in a.dosyalar) and not a.kilitli_olcum:
        print("Kilitli küme yalnız --kilitli-olcum ile (dönem sonunda bir kez).", file=sys.stderr)
        return 2
    if any("taze" in d.name.lower() for d in a.dosyalar) and not a.taze_tur:
        print("Taze tur dosyası yalnız --taze-tur ile (ROADMAP 'Taze tur dosyası').", file=sys.stderr)
        return 2
    if (hata := cikti_denetle(a.dosyalar, [a.ham])):
        print(hata, file=sys.stderr)
        return 2

    model = None
    if a.kayittan:
        kayit = {}
        for satir in a.kayittan.read_text(encoding="utf-8").splitlines():
            d = json.loads(satir)
            if d.get("tur") == "model":
                kayit[d["istem"]] = d["cevap"]
        model = KayitliModel(None, kayit)
    elif a.model:
        from nlu.yerel_model import YerelModel
        model = KayitliModel(YerelModel(zaman_asimi=120))

    ornekler = [o for d in a.dosyalar for o in ornekleri_oku(d)]
    c = Calistirici(Ayarlar(), None, a.bugun)
    sonuclar = {pol: calistir(ornekler, c, model, pol, a.engelleyici) for pol in POLITIKALAR}
    ozetler = {f"{pol} ({'gerçekçi, ana sayı' if pol == 'a' else 'bilge, üst sınır'})": ozet(s)
               for pol, s in sonuclar.items()}
    print(f"Sanal kullanıcı · {len(ornekler)} komut · {len(oturumlar(ornekler))} oturum · "
          f"{'kademeli' if model else 'yalnız kurallar'} · soru {'engelleyici' if a.engelleyici else 'engelleyici değil'}")
    print(tablo(ozetler))
    if a.ham:
        with a.ham.open("w", encoding="utf-8") as f:
            for pol, adimlar in sonuclar.items():
                for x in adimlar:
                    f.write(json.dumps({"tur": "adim", "politika": pol, "veri": x.ornek.veri, "satir": x.ornek.satir,
                                        "komut": x.ornek.komut, "sonuc": x.sonuc, "tik": x.tik, "secilen": x.secilen,
                                        "hafiza": x.hafiza, **x.kayit}, ensure_ascii=False) + "\n")
            if model is not None:
                for k, v in model.kayit.items():
                    f.write(json.dumps({"tur": "model", "istem": k, "cevap": v}, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
