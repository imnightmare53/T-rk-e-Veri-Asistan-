"""Kademeli sistemin tamamı 381 geliştirme komutunda (Gemma sunucusu açık). Komut başına bir JSON satırı yazar;
yarıda kesilirse kaldığı yerden sürer. Kullanım: python kademeli381.py <cikti.jsonl>"""
import json
import sys
import time
from datetime import date
from pathlib import Path

from eval.metrics import tam_plan_ayni
from eval.run_experiments import Calistirici, ornekleri_oku
from nlu.kademeli import KademeliPlanlayici
from nlu.planner import Ayarlar
from nlu.yerel_model import YerelModel, anilma_sirasi, bicim_duzelt

sys.stdout.reconfigure(encoding="utf-8")
cikti = Path(sys.argv[1])
yapilan = set()
if cikti.exists():
    yapilan = {json.loads(l)["anahtar"] for l in cikti.read_text(encoding="utf-8").splitlines() if l.strip()}
c = Calistirici(Ayarlar(anlam=False), None, date(2026, 12, 6))
model = YerelModel(zaman_asimi=120)
kademeli = {}


def dogru(o, p):
    return p is not None and not o.anlamamali and tam_plan_ayni(o.beklenen, p)


with cikti.open("a", encoding="utf-8") as f:
    for d in ("sablon", "elle", "kullanici"):
        for o in ornekleri_oku(Path(f"eval/commands/gelistirme_{d}.jsonl")):
            anahtar = f"{d}:{o.satir}:{o.komut}"
            if anahtar in yapilan:
                continue
            if o.veri not in kademeli:
                kademeli[o.veri] = KademeliPlanlayici(c.planlayici(o.veri), model, tablo_adi=o.veri)
            kp = kademeli[o.veri]
            bas = time.perf_counter()
            s = kp.planla(o.komut)
            sure = time.perf_counter() - bas
            k = s.adimlar.get("kademe")
            model_plan = None
            if k is not None and k.model is not None and k.model.plan is not None:
                try:
                    model_plan = kp.pl._bitir(bicim_duzelt(k.model.plan, anilma_sirasi(kp.pl, o.komut),
                                                           kp.pl.tarih_sutunlari), None)
                except Exception as e:      # noqa: BLE001
                    model_plan = None
            ikinci = (s.alternatifler + s.gorunumler)[:1]
            kayit = {
                "anahtar": anahtar, "kume": d, "veri": o.veri, "komut": o.komut,
                "anlamamali": o.anlamamali, "belirsiz": o.belirsiz,
                "yol": k.yol if k else None, "elenme": k.elenme if k else [],
                "hata": (k.neden if k and k.yol == "model_yok" else ""),
                "istem_jeton": getattr(k.model, "istem_jeton", None) if k and k.model else None,
                "sure": round(sure, 2),
                "plan_var": s.plan is not None, "kismi": s.kismi_plan is not None,
                "aciklanamayan": list(s.adimlar.get("aciklanamayan", [])),
                "kapsam": "kapsam" in s.adimlar,
                "ilk": (s.plan is None and s.kismi_plan is None and not s.alternatifler) if o.anlamamali
                else dogru(o, s.plan),
                "ilk2": (s.plan is None and s.kismi_plan is None and not s.alternatifler) if o.anlamamali
                else (dogru(o, s.plan) or any(dogru(o, x.plan) for x in ikinci)),
                "soru": bool(s.alternatifler), "alt": bool(s.gorunumler),
                "model_secenek": bool(s.alternatifler) and s.alternatifler[0].etiket == "dil modelinin önerisi",
                "model_dogru": dogru(o, model_plan) if not o.anlamamali else None,
                "kismi_dogru": dogru(o, s.kismi_plan) if s.kismi_plan is not None else None,
            }
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{len(yapilan) + 1:>3} {kayit['yol']:<14} {sure:5.1f}s {o.komut[:60]}", flush=True)
            yapilan.add(anahtar)
