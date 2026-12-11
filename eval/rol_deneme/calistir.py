"""Sütun rolü denemesinin yürütücüsü (üretim kodu değişmez; yeni kural yalnız --yeni verilen süreçte etkin).

    python -m eval.rol_deneme.calistir roller   [--yeni]          # 20 sütunun rolü (JSON)
    python -m eval.rol_deneme.calistir kural    [--yeni]          # 12 komut, yalnız kural + modele giden sütun listesi
    python -m eval.rol_deneme.calistir model    [--yeni]          # 12 komut, kural + L250 + Y (+T) + P5 (sunucu açık)
    python -m eval.rol_deneme.calistir anlam                      # deneme tablolarının sütun anlamlandırması (sunucu)
    python -m eval.rol_deneme.calistir yan      [--yeni]          # eval/datasets'teki bütün tabloların rolleri (JSON)
    python -m eval.rol_deneme.calistir gel      [--yeni]          # geliştirme kümeleri, yalnız kural: doğru/yanlış (JSON)
Çıktılar eval/rol_deneme/sonuc/ altına (JSON); karşılaştırma ve rapor: eval.rol_deneme.rapor.
Anlamlandırma önbelleği bu deneme için ayrı klasörde (eval/rol_deneme/anlamlandirma/), eval/anlamlandirma'ya yazılmaz.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from datetime import date
from pathlib import Path

KOK = Path(__file__).resolve().parent
SONUC = KOK / "sonuc"
ANLAM = KOK / "anlamlandirma"
KOMUTLAR = KOK / "komutlar.jsonl"
BUGUN = date(2026, 12, 11)


SURUM = {1: "eval.rol_deneme.yeni_roller", 2: "eval.rol_deneme.yeni_roller_s2", 3: "eval.rol_deneme.yeni_roller_son"}
_ETKIN: list = []


def _hazirla(surum: int) -> None:
    import importlib
    import eval.run_experiments as rx
    rx.ANLAMLANDIRMA_KLASORU = ANLAM            # deneme tablolarının karşılıkları ayrı klasörde
    if surum:
        m = importlib.import_module(SURUM[surum])
        m.etkinlestir()
        _ETKIN.append(m)


def _profil(veri: str):
    from eval.egitim.taze4_olcum import tablo_profili
    from eval.run_experiments import VERI_KLASORU
    from eval.taze_klasoru import veri_yolu
    return tablo_profili(veri_yolu(VERI_KLASORU, veri))


def _rol(r) -> dict:
    return {"ana": r.ana.value, "yanlar": [y.value for y in r.yanlar], "birim": r.birim, "yogun": r.yogun,
            "olcek": r.olcek, "gerekce": r.gerekce}


def _belirsiz() -> dict:
    return dict(_ETKIN[0].BELIRSIZ) if _ETKIN else {}


DOSYA = KOMUTLAR


def _komutlar():
    from eval.run_experiments import ornekleri_oku
    orn = ornekleri_oku(DOSYA)
    kodlar = [json.loads(s)["kod"] for s in DOSYA.read_text(encoding="utf-8").splitlines()
              if s.strip() and not s.startswith("//")]
    return orn, kodlar


def roller(a) -> dict:
    from nlu import roles as R
    out = {}
    for veri in sorted({o.veri for o in _komutlar()[0]} | {"../rol_deneme/veri/rol_kenar_durumlari.csv"}):
        p = _profil(veri)
        out[Path(veri).name] = {ad: _rol(r) for ad, r in R.rolleri_belirle(p.sutunlar).items()}
    return {"roller": out, "belirsiz": _belirsiz()}


def kural(a) -> dict:
    from eval.egitim.tavan_analizi import TABLOLAR
    from eval.sanal_kullanici import DEGERLENDIRICI
    from eval.taze_tur import Olcum, _sonuc
    from nlu.yerel_model import sema_ozeti
    orn, kodlar = _komutlar()
    c = Olcum(orn, None, BUGUN).calistirici()
    for o in orn:
        TABLOLAR.setdefault(o.veri, c.planlayici(o.veri).profil.df)
    DEGERLENDIRICI.tablo_al, DEGERLENDIRICI.genis = TABLOLAR.__getitem__, True
    komutlar, istemler = [], {}
    for kod, o in zip(kodlar, orn):
        pl = c.planlayici(o.veri)
        istemler.setdefault(Path(o.veri).name, sema_ozeti(pl))
        s = _sonuc(pl.planla(o.komut))
        komutlar.append({"kod": kod, "plan": s.plan.to_dict() if s.plan else None,
                         "dogru": (s.plan is None) if o.anlamamali else DEGERLENDIRICI.dogru(o, s.plan),
                         "uyarili": s.uyarili})
    return {"komutlar": komutlar, "istem_sutunlari": istemler, "belirsiz": _belirsiz()}


def model(a) -> dict:
    from eval.egitim.canli_prova import canli_adaylar
    from eval.egitim.secim_simulasyonu import Komut, alternatifli, kontrollu, politika
    from eval.sanal_kullanici import DEGERLENDIRICI
    orn, kodlar = _komutlar()
    DEGERLENDIRICI.genis = True
    SONUC.mkdir(exist_ok=True)
    with open(SONUC / f"model_ham_{DOSYA.stem}_{('eski', 's1', 's2', 'son')[a.yeni]}.jsonl", "w", encoding="utf-8") as f:
        canli = canli_adaylar(orn, BUGUN, f, sunucu_hatasinda_dur=True)
    hesap = lambda kk: kontrollu(kk, politika("P5", kk), False, True, set())    # noqa: E731
    out = []
    for kod, o, (ad, sure) in zip(kodlar, orn, canli):
        k = Komut(o, ad)
        cik = alternatifli(hesap, k)
        adaylar = {}
        for m, x in ad.items():
            adaylar[m] = {"plan": x.plan.to_dict() if x.plan else None, "bozuk": x.bozuk, "neden": x.neden,
                          "dogru": (x.plan is None and not x.bozuk) if o.anlamamali else DEGERLENDIRICI.dogru(o, x.plan)}
        n_soru = 1 if cik.acma else len(cik.sorulan)
        p5_dogru = (cik.plan is None and not cik.cevapsiz) if o.anlamamali else \
            (not cik.acma and DEGERLENDIRICI.dogru(o, cik.plan))
        out.append({"kod": kod, "adaylar": adaylar, "sure": sure,
                    "p5": {"plan": cik.plan.to_dict() if cik.plan else None, "soru": n_soru, "sorulan": cik.sorulan,
                           "acma": cik.acma, "diger": cik.diger, "uyari": cik.uyari, "dogru": p5_dogru}})
    return {"komutlar": out, "belirsiz": _belirsiz()}


def anlam(a) -> dict:
    from nlu.anlamlandirma import anlamlandir
    from nlu.yerel_model import YerelModel
    out = {}
    for veri in sorted({o.veri for o in _komutlar()[0]}):
        s = anlamlandir(_profil(veri), model=YerelModel(zaman_asimi=300), klasor=ANLAM)
        out[Path(veri).name] = s.durum
    return out


def yan(a) -> dict:
    import subprocess
    from nlu import roles as R
    kok = KOK.parent.parent
    adlar = subprocess.run(["git", "ls-files", "eval/datasets"], cwd=kok, capture_output=True, text=True).stdout.split()
    out = {}
    for ad in adlar:
        if not ad.endswith((".csv", ".xlsx")):
            continue
        try:
            p = _profil(ad.removeprefix("eval/datasets/"))
        except Exception as e:      # noqa: BLE001
            out[ad] = {"_hata": type(e).__name__}
            continue
        out[ad] = {s: _rol(r) for s, r in R.rolleri_belirle(p.sutunlar).items()}
    return {"roller": out, "belirsiz": _belirsiz()}


def gel(a) -> dict:
    """Geliştirme kümeleri, yalnız kural sistemi: komut başına ilk planın doğruluğu (eski puanlama, kademeli değil).
    taze_tur3 komutları açılmaz: yalnız sıra numarası ve doğru/yanlış yazılır."""
    from eval.egitim.tavan_analizi import GEL_DOSYALARI
    from eval.run_experiments import ornekleri_oku
    from eval.sanal_kullanici import DEGERLENDIRICI
    from eval.taze_klasoru import komut_yolu
    from eval.taze_tur import Olcum, _sonuc
    kumeler = [(Path(f).stem, ornekleri_oku(f), date(2026, 12, 6)) for f in GEL_DOSYALARI]
    kumeler.append(("taze_tur3", ornekleri_oku(komut_yolu(Path("taze_tur3.jsonl"))), date(2026, 12, 10)))
    out = {}
    tablolar: dict = {}
    DEGERLENDIRICI.tablo_al, DEGERLENDIRICI.genis = (lambda v: tablolar[v]), False
    for ad, orn, bugun in kumeler:
        c = Olcum(orn, None, bugun).calistirici()
        sonuc = []
        for o in orn:
            pl = c.planlayici(o.veri)
            tablolar.setdefault(o.veri, pl.profil.df)
            s = _sonuc(pl.planla(o.komut))
            sonuc.append(int((s.plan is None) if o.anlamamali else DEGERLENDIRICI.dogru(o, s.plan)))
        out[ad] = sonuc
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m eval.rol_deneme.calistir")
    p.add_argument("is_", choices=["roller", "kural", "model", "anlam", "yan", "gel"])
    p.add_argument("--yeni", action="store_true", help="yeni rol kuralı, sürüm 2 (deneme)")
    p.add_argument("--s1", action="store_true", help="yeni rol kuralı, sürüm 1")
    p.add_argument("--son", action="store_true", help="son kural seti")
    p.add_argument("--yoklama", action="store_true", help="komutlar yerine yoklama.jsonl")
    a = p.parse_args(argv)
    global DOSYA
    if a.yoklama:
        DOSYA = KOK / "yoklama.jsonl"
    a.yeni = 3 if a.son else 1 if a.s1 else (2 if a.yeni else 0)
    _hazirla(a.yeni)
    sonuc = globals()[a.is_](a)
    SONUC.mkdir(exist_ok=True)
    ek = ("_yoklama" if a.yoklama else "") + ("_" + ("eski", "s1", "s2", "son")[a.yeni])
    yol = SONUC / f"{a.is_}{ek}.json" if a.is_ != "anlam" else SONUC / "anlam.json"
    yol.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"yazıldı: {yol}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
