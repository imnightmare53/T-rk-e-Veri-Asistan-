"""İnce ayar sırasında doğrulama: modelin ham çıktısı -> plan -> tabloda çalıştırma -> beklenenle karşılaştırma.

Torch gerektirmez (yalnız proje kodu + pandas): yerelde test edilir, Colab'da lora_egit.py --dogrulama ile çağrılır.
Doğrulama satırları lora_veri.py --dogrulama ile üretilir (beklenen plan, anılma sırası, tarih sütunları, küme adı).

Ölçüler (küme başına ayrı):
  json     : çıktı kendi başına geçerli JSON (eğitimde şema zorlaması yok; sunucuda var: bu oran bilgi içindir)
  tam      : biçim düzelticiden sonra plan beklenenle alan alan aynı (eval.metrics.tam_plan_ayni)
  yurutme  : plan tabloda çalışınca sonuç tablosu beklenen planınkiyle aynı (eval.metrics.tablolar_ayni)
  dogru    : yürütme doğru; ret beklenen örnekte ret nedeni de aynı (yeniden eğitim ön kaydı, 2026-12-10)
Ara kayıt seçimi (lora_egit.py --secim): kume_ort = kümelerin yürütme oranlarının ortalaması ("puan"; Karar 3a,
2026-12-08); tum = bütün örneklerde "dogru" oranı ("secim_puani"; yeniden eğitim deneyi, DONDURMA.md).
Parçalar: tum, ayrik (yeni_kalip: eğitimde görülmeyen kalıplar), kalan; ayrı raporlanır, seçimde ağırlıkları yok.
"""
from __future__ import annotations

import json
from pathlib import Path

from data.executor import calistir
from data.loader import yukle
from data.reshape import duzenle
from eval.metrics import tablolar_ayni, tam_plan_ayni
from nlu.schema import AnalizPlani
from nlu.yerel_model import bicim_duzelt


def tablo_yukle(yol: Path):
    """Deneylerdeki yükleme ile aynı (eval.run_experiments.Calistirici)."""
    return duzenle(yukle(yol).df).df


def json_ayikla(ham: str) -> tuple[object | None, bool]:
    """(nesne, kendi başına geçerli mi). Kod çiti ya da sonda fazladan metin varsa ilk JSON nesnesi alınır."""
    try:
        return json.loads(ham), True
    except ValueError:
        pass
    bas = ham.find("{")
    if bas < 0:
        return None, False
    try:
        return json.JSONDecoder().raw_decode(ham[bas:])[0], False
    except ValueError:
        return None, False


def degerlendir(ham: str, satir: dict, df) -> dict:
    nesne, gecerli = json_ayikla(ham)
    sonuc = {"kume": satir.get("kume", ""), "kaynak": satir.get("kaynak", ""), "json": gecerli,
             "tam": False, "yurutme": False, "dogru": False, "yeni_kalip": bool(satir.get("yeni_kalip")), "hata": ""}
    if satir.get("beklenen_ret"):                     # kapsam dışı örnek: doğru cevap ret (nedeni ayrıca bilgi)
        ret = nesne.get("ret") if isinstance(nesne, dict) else None
        sonuc["tam"] = sonuc["yurutme"] = ret is not None
        sonuc["ret_nedeni_ayni"] = ret == satir["beklenen_ret"]
        sonuc["dogru"] = sonuc["ret_nedeni_ayni"]
        return sonuc
    if isinstance(nesne, dict) and "ret" in nesne:
        sonuc["hata"] = f"cevaplanabilir komutta ret: {nesne['ret']}"
        return sonuc
    try:
        plan = AnalizPlani.from_dict(nesne) if isinstance(nesne, dict) else None
    except (ValueError, KeyError, TypeError) as e:
        sonuc["hata"] = f"plan kurulamadı: {e}"
        return sonuc
    if plan is None:
        sonuc["hata"] = "JSON yok"
        return sonuc
    plan = bicim_duzelt(plan, satir.get("sira") or {}, satir.get("tarih_sutunlari") or ())
    beklenen = AnalizPlani.from_dict(satir["beklenen"])
    sonuc["tam"] = tam_plan_ayni(beklenen, plan)
    if sonuc["tam"]:
        sonuc["yurutme"] = sonuc["dogru"] = True
        return sonuc
    try:
        sonuc["yurutme"] = tablolar_ayni(calistir(df, beklenen).tablo, calistir(df, plan).tablo)
    except Exception as e:  # yanlış plan yürütücüde hata verebilir: yanlış sayılır
        sonuc["hata"] = f"çalışmadı: {type(e).__name__}: {e}"
    sonuc["dogru"] = sonuc["yurutme"]
    return sonuc


def _parca(sonuclar: list[dict]) -> dict:
    n = len(sonuclar)
    d = {"n": n}
    for alan in ("json", "tam", "yurutme", "dogru"):
        k = sum(bool(s.get(alan)) for s in sonuclar)
        d[alan + "_sayi"], d[alan] = k, round(k / n, 4) if n else 0.0
    return d


def ozetle(sonuclar: list[dict]) -> dict:
    """{küme: {n, json, tam, yurutme (oran)}, "puan": küme yürütme oranlarının ortalaması,
    "parcalar": {tum, ayrik, kalan}, "secim_puani": tum örneklerde dogru oranı}."""
    kumeler: dict[str, dict] = {}
    for s in sonuclar:
        k = kumeler.setdefault(s["kume"], {"n": 0, "json": 0, "tam": 0, "yurutme": 0})
        k["n"] += 1
        for alan in ("json", "tam", "yurutme"):
            k[alan] += bool(s[alan])
    for k in kumeler.values():
        for alan in ("json", "tam", "yurutme"):
            k[alan] = round(k[alan] / k["n"], 4)
    puan = sum(k["yurutme"] for k in kumeler.values()) / len(kumeler) if kumeler else 0.0
    parcalar = {"tum": _parca(sonuclar), "ayrik": _parca([s for s in sonuclar if s.get("yeni_kalip")]),
                "kalan": _parca([s for s in sonuclar if not s.get("yeni_kalip")])}
    return {"kumeler": kumeler, "puan": round(puan, 4), "parcalar": parcalar,
            "secim_puani": parcalar["tum"]["dogru"]}
