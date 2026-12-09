"""Etiketli komut kümesi üzerinde sistemi çalıştırır ve ölçütleri raporlar (Faz 2).

Kullanım:
    python -m eval.run_experiments eval/commands/satis.jsonl
    python -m eval.run_experiments eval/commands/*.jsonl --hatalar          # yanlış komutların listesi
    python -m eval.run_experiments ... --b1                                 # B1 baseline (anahtar kelime)
    python -m eval.run_experiments ... --no-case-roles                    # ablasyon (H2)
    python -m eval.run_experiments ... --bugun 2026-12-06                   # "geçen yıl" gibi ifadeler için sabit gün
    python -m eval.run_experiments ... --cikti eval/results/olcum.md        # raporu dosyaya da yaz

Kilitli küme (adında "kilitli" geçen dosyalar) yalnızca --kilitli-olcum bayrağıyla çalışır: dönem sonunda BİR KEZ.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

from data.executor import PlanHatasi, calistir
from data.loader import yukle
from data.profiler import profille
from data.reshape import duzenle
from eval.metrics import (
    ALANLAR, ILK_K, KomutSonucu, Ornek, Ozet, alanlari_karsilastir, ozetle, tablolar_ayni, tam_plan_ayni,
)
from eval.taze_klasoru import komut_yolu, cikti_denetle, veri_yolu
from nlu.planner import Ayarlar, Planlayici

KOK = Path(__file__).resolve().parent.parent
VERI_KLASORU = KOK / "eval" / "datasets"
ANLAMLANDIRMA_KLASORU = KOK / "eval" / "anlamlandirma"   # Ö1: deney verilerinin sütun karşılıkları (git'te; ölçüm
                                                         # sunucusuz yeniden üretilebilsin)
_ALAN_ADI = {"islem": "işlem", "olcu": "ölçü", "boyut": "boyut", "filtreler": "filtreler", "zaman": "zaman",
             "siralama": "sıralama", "grafik": "grafik türü"}


def ornekleri_oku(yol: Path) -> list[Ornek]:
    ornekler = []
    for i, satir in enumerate(yol.read_text(encoding="utf-8").splitlines(), 1):
        if satir.strip() and not satir.lstrip().startswith("//"):
            ornekler.append(Ornek.from_dict(json.loads(satir), i))
    return ornekler


class Calistirici:
    """Veri kümesi başına bir Planlayici kurar (yükleme + profil bir kez)."""

    def __init__(self, ayarlar: Ayarlar, anlam=None, bugun: date | None = None, b1: bool = False) -> None:
        self.ayarlar, self.anlam, self.bugun, self.b1 = ayarlar, anlam, bugun, b1
        self._planlayicilar: dict[str, Planlayici] = {}

    def planlayici(self, veri: str) -> Planlayici:
        if veri not in self._planlayicilar:
            df = duzenle(yukle(veri_yolu(VERI_KLASORU, veri)).df).df
            if self.b1:  # B1: anahtar kelime baseline'ı, aynı arayüz (.profil, .planla)
                from eval.baselines.b1 import B1Planlayici
                self._planlayicilar[veri] = B1Planlayici(profille(df))
            else:
                profil = profille(df)
                a = None
                if self.ayarlar.sutun_anlamlandirma:
                    from nlu.anlamlandirma import anlamlandir
                    sonuc = anlamlandir(profil, klasor=ANLAMLANDIRMA_KLASORU, model_cagir=False)
                    a = sonuc.anlamlandirma
                    if sonuc.uyari or sonuc.hatalar:
                        print(f"[anlamlandırma] {veri}: {sonuc.durum} {sonuc.uyari} {sonuc.hatalar[:3]}",
                              file=sys.stderr)
                self._planlayicilar[veri] = Planlayici(profil, self.ayarlar, self.anlam, self.bugun, a)
        return self._planlayicilar[veri]

    def degerlendir(self, o: Ornek) -> KomutSonucu:
        pl = self.planlayici(o.veri)
        bas = time.perf_counter()
        try:
            s = pl.planla(o.komut)
        except Exception as e:  # sistem hatası: komut yanlış sayılır, ölçüm sürer
            sonuc = KomutSonucu(o, None, [], False, (time.perf_counter() - bas) * 1000,
                                hata=f"sistem hatası: {type(e).__name__}: {e}")
            if not o.anlamamali:
                sonuc.alanlar = alanlari_karsilastir(o.beklenen, None)
            return sonuc
        sure = (time.perf_counter() - bas) * 1000
        secenekler = [x.plan for x in s.alternatifler + s.gorunumler]   # görünüm soru değil ama ulaşılabilir
        sonuc = KomutSonucu(o, s.plan, secenekler, s.anlasilmadi, sure)
        if o.anlamamali:
            return sonuc
        sonuc.alanlar = alanlari_karsilastir(o.beklenen, s.plan)
        sonuc.tam = tam_plan_ayni(o.beklenen, s.plan)
        adaylar = ([s.plan] if s.plan else []) + secenekler
        sonuc.ilk3 = any(tam_plan_ayni(o.beklenen, p) for p in adaylar[:ILK_K])
        sonuc.yurutme = self._yurutme(pl, o, s.plan, sonuc)
        return sonuc

    @staticmethod
    def _yurutme(pl: Planlayici, o: Ornek, bulunan, sonuc: KomutSonucu) -> bool:
        try:
            beklenen_tablo = calistir(pl.profil.df, o.beklenen).tablo
        except PlanHatasi as e:
            sonuc.hata = f"beklenen plan çalışmıyor: {e}"
            return False
        if bulunan is None:
            return False
        if sonuc.tam:
            return True
        try:
            return tablolar_ayni(beklenen_tablo, calistir(pl.profil.df, bulunan).tablo)
        except PlanHatasi as e:
            sonuc.hata = f"bulunan plan çalışmıyor: {e}"
            return False
        except Exception as e:  # denetimsiz plan yürütücüyü çökertti (B3, --no-validator): H3'ün ölçtüğü durum
            sonuc.hata = f"bulunan plan çalışmıyor (çöktü): {type(e).__name__}: {e}"
            return False


# ---------------------------------------------------------------------------
# Rapor
# ---------------------------------------------------------------------------
def _yuzde(a: int, b: int) -> str:
    return f"{a:>4} / {b:<4} %{100 * a / b:5.1f}" if b else f"{a:>4} / {b:<4}     —"


def rapor(o: Ozet, baslik: str) -> str:
    satirlar = [f"## {baslik}", "", "```", f"{'':<24}doğru / toplam"]
    for a in ALANLAR:
        if a == "grafik":
            satirlar.append(f"{'TAM PLAN (grafik hariç)':<24}{_yuzde(o.tam, o.toplam)}   <- ana ölçü")
        satirlar.append(f"{_ALAN_ADI[a]:<24}{_yuzde(o.alanlar[a], o.toplam)}")
    satirlar += [
        f"{'ilk 3 seçenekte doğru':<24}{_yuzde(o.ilk3, o.toplam)}",
        f"{'yürütme (sonuç aynı)':<24}{_yuzde(o.yurutme, o.toplam)}",
        f"{'belirsiz: tam plan':<24}{_yuzde(o.belirsiz_tam, o.belirsiz_toplam)}",
        f"{'belirsiz: ilk 3':<24}{_yuzde(o.belirsiz_ilk3, o.belirsiz_toplam)}",
        f"{'anlamamalı komutlar':<24}{_yuzde(o.anlamamali_dogru, o.anlamamali_toplam)}",
        f"{'yanlışlıkla anlamadı':<24}{o.yanlis_anlasilmadi:>4}",
        f"{'etiket hatası':<24}{o.etiket_hatasi:>4}   (beklenen plan veride çalışmıyor)",
        f"{'sistem hatası':<24}{o.sistem_hatasi:>4}   (planlayıcı çöktü)",
        f"{'çalışmayan plan':<24}{o.calismayan_plan:>4}   (sistemin planı veride çalışmıyor)",
        f"{'yanıt süresi':<24}ort. {o.ort_sure_ms:.1f} ms · en uzun {o.en_uzun_sure_ms:.1f} ms",
        "```",
    ]
    return "\n".join(satirlar)


def kirilim(sonuclar: list[KomutSonucu]) -> str:
    """Veri kümesine ve olguya göre tam plan doğruluğu."""
    gruplar: dict[str, dict[str, list[bool]]] = {"veri": {}, "olgu": {}}
    for s in sonuclar:
        gruplar["veri"].setdefault(s.ornek.veri, []).append(s.dogru)
        for olgu in s.ornek.olgular or ["—"]:
            gruplar["olgu"].setdefault(olgu, []).append(s.dogru)
    satirlar = []
    for ad, g in gruplar.items():
        if len(g) < 2:
            continue
        satirlar += [f"## {ad.capitalize()} kümesine göre doğru" if ad == "veri" else "## Olguya göre doğru", "", "```"]
        satirlar += [f"{k:<30}{_yuzde(sum(v), len(v))}" for k, v in sorted(g.items())]
        satirlar.append("```")
    return "\n".join(satirlar)


def hata_listesi(sonuclar: list[KomutSonucu]) -> str:
    satirlar = ["## Yanlış komutlar", ""]
    for s in sonuclar:
        if s.dogru:
            continue
        o = s.ornek
        satirlar.append(f"- **{o.komut}** ({o.veri}, satır {o.satir})")
        if o.anlamamali:
            satirlar.append("  - anlamamalıydı ama plan üretti: " + (s.bulunan.to_json() if s.bulunan else "—"))
            continue
        if s.hata.startswith("sistem"):
            pass
        elif s.anlasilmadi:
            satirlar.append("  - sistem 'anlayamadım' dedi")
        else:
            b, x = o.beklenen.to_dict(), s.bulunan.to_dict()
            for a in ALANLAR:
                if not s.alanlar.get(a):
                    if a == "olcu":
                        satirlar.append(f"  - ölçü: beklenen {b['olcu']}/{b['olcu2']} · bulunan {x['olcu']}/{x['olcu2']}")
                    else:
                        satirlar.append(f"  - {_ALAN_ADI[a]}: beklenen {b[a]} · bulunan {x[a]}")
            if s.ilk3:
                satirlar.append("  - (doğru plan seçenekler arasında)")
            if s.yurutme:
                satirlar.append("  - (sonuç tablosu aynı)")
        if s.hata:
            satirlar.append(f"  - {s.hata}")
    return "\n".join(satirlar)


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m eval.run_experiments", description="Komut kümesi üzerinde ölçüm")
    p.add_argument("dosyalar", nargs="+", type=Path, help="JSONL komut dosyaları")
    p.add_argument("--hatalar", action="store_true", help="yanlış komutları listele")
    p.add_argument("--cikti", type=Path, help="raporu Markdown dosyasına da yaz")
    p.add_argument("--bugun", type=date.fromisoformat, help="göreli tarihler için gün (YYYY-AA-GG)")
    p.add_argument("--anlam", action="store_true",
                   help="anlam modelini aç (varsayılan kapalı; taze turda önceden ilan edilmiş ablasyon)")
    p.add_argument("--no-anlam", action="store_true", help=argparse.SUPPRESS)   # eski bayrak: varsayılan zaten
    p.add_argument("--no-case-roles", action="store_true")
    p.add_argument("--no-roles", action="store_true")
    p.add_argument("--no-validator", action="store_true")
    p.add_argument("--no-english", action="store_true")
    p.add_argument("--no-scope", action="store_true")
    p.add_argument("--no-classifier", action="store_true", help="işlem sınıflandırıcısı yedeği kapalı")
    p.add_argument("--b3", action="store_true",
                   help="B3 baseline: işlemi yalnız sınıflandırıcı belirler, geçerlilik denetimi yok")
    p.add_argument("--b1", action="store_true",
                   help="B1 baseline: anahtar kelimeye dayalı basit kural sistemi (nlu/ kullanılmaz)")
    p.add_argument("--taze-tur", action="store_true",
                   help="taze tur dosyası (adında 'taze'): yalnız özet; komut listesi (--hatalar) verilmez")
    p.add_argument("--kilitli-olcum", action="store_true",
                   help="kilitli kümeyi ölç (dönem sonunda BİR KEZ; sonuç değiştirilmeden raporlanır)")
    a = p.parse_args(argv)
    a.anlam = a.anlam and not a.no_anlam

    taze = [d for d in a.dosyalar if "taze" in d.name.lower()]
    if taze and (not a.taze_tur or a.hatalar):
        print("Taze tur dosyası yalnız --taze-tur ile ve --hatalar olmadan ölçülür (komutlar ekrana yazılmaz; "
              "ROADMAP 'Taze tur dosyası').", file=sys.stderr)
        return 2
    a.dosyalar = [komut_yolu(d) for d in a.dosyalar]   # kilitli / taze: proje dışı klasörden adıyla
    kilitli = [d for d in a.dosyalar if "kilitli" in d.name.lower()]
    if kilitli and not a.kilitli_olcum:
        print(f"Kilitli küme ({', '.join(map(str, kilitli))}) yalnız --kilitli-olcum ile ölçülür "
              "(dönem sonunda bir kez).", file=sys.stderr)
        return 2
    if (hata := cikti_denetle(a.dosyalar, [a.cikti])):
        print(hata, file=sys.stderr)
        return 2

    ayarlar = Ayarlar(hal_eki_rolleri=not a.no_case_roles, rol_tespiti=not a.no_roles,
                      gecerlilik_denetimi=not a.no_validator, anlam=a.anlam,
                      ingilizce_sozluk=not a.no_english, kapsam_denetimi=not a.no_scope,
                      siniflandirici=not a.no_classifier, yalniz_siniflandirici=a.b3)
    if a.b3:
        ayarlar.gecerlilik_denetimi = False
    anlam = None
    if a.anlam and not a.b1:
        from nlu.anlam import anlam_modeli
        anlam = anlam_modeli()
        if anlam is None:
            print("[Uyarı] Anlam modeli yok; yalnız kurallarla ölçülüyor.", file=sys.stderr)
    bugun = a.bugun or date.today()
    c = Calistirici(ayarlar, anlam, bugun, b1=a.b1)

    ornekler = [o for d in a.dosyalar for o in ornekleri_oku(d)]
    sonuclar = [c.degerlendir(o) for o in ornekler]
    kapali = [ad for ad, deger in (("--no-case-roles", a.no_case_roles),
                                   ("--no-roles", a.no_roles), ("--no-validator", a.no_validator),
                                   ("--no-english", a.no_english),
                                   ("--no-scope", a.no_scope), ("--no-classifier", a.no_classifier),
                                   ("--b3", a.b3), ("--b1", a.b1)) if deger]
    baslik = (f"Ölçüm: {', '.join(d.name for d in a.dosyalar)} · {len(ornekler)} komut · bugün={bugun}"
              + (f" · kapalı: {' '.join(kapali)}" if kapali else " · tam sistem")
              + (" · anlam modeli AÇIK (ablasyon)" if a.anlam else ""))
    metin = rapor(ozetle(sonuclar), baslik)
    if (k := kirilim(sonuclar)):
        metin += "\n\n" + k
    if a.hatalar:
        metin += "\n\n" + hata_listesi(sonuclar)
    print(metin)
    if a.cikti:
        a.cikti.parent.mkdir(parents=True, exist_ok=True)
        a.cikti.write_text(metin + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
