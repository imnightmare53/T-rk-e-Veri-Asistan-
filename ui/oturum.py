"""Arayüzün P5 oturumu: planlayıcıyı ölçümdeki gibi kurar, sunucuyu denetler, soru kartı için taban plan ve
"Sistem nasıl karar verdi?" izini çıkarır. Karar mantığı nlu/secim.py'dedir; burada yalnız okunur.

Planlayıcı ölçümdeki gibi kurulur (eval/run_experiments.py Calistirici.planlayici): varsayılan Ayarlar, anlam modeli
yok, sütun anlamlandırması önbellekten (önce eval/anlamlandirma, geliştirme tabloları; yoksa uygulama klasöründeki
önbellek, o da yoksa sunucudaki modelle üretilir). "Bugün" uygulamada gerçek tarihtir (ölçümde kilit günüydü).
"""
from __future__ import annotations

import html
import time
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from nlu.planner import Ayarlar, Planlayici
from nlu.schema import AnalizPlani
from nlu.secim import (PARCALAR, RP, Karar, Secici, birlestir, parca_anahtari, parca_etiketi, secenekler)
from ui.sutunlar import YuklenenTablo

KOK = Path(__file__).resolve().parents[1]
GELISTIRME_ANLAMLANDIRMA = KOK / "eval" / "anlamlandirma"
SUNUCU_KOMUTU = r".venv\Scripts\python -m nlu.model_sunucu"
ADAY_ADI = {"kural": "Kurallar", "L250": "Model L250", "Y": "Model Y", "T kurallı": "Model T"}


# --- sunucu ------------------------------------------------------------------------------------------------
def sunucu_durumu() -> str:
    """"hazir" | "kapali" | "ayar" (açık ama dondurma-4'ün iki adaptörüyle başlatılmamış)."""
    from nlu.yerel_model import YerelModel
    m = YerelModel(zaman_asimi=5)
    if not m.hazir_mi():
        return "kapali"
    return "hazir" if m.ikili_sunucu() else "ayar"


SUNUCU_MESAJI = {
    "kapali": ("Yerel dil modeli sunucusu kapalı. Komutları anlamak için açık olması gerekiyor.",
               "Uygulamayı kapatıp proje klasöründeki **Baslat.bat** ile yeniden açın (sunucuyu kendisi başlatır). "
               f"Geliştiriciler: ayrı bir PowerShell penceresinde şunu çalıştırın, “listening” yazısını görünce "
               f"komutunuzu yeniden gönderin:\n\n```\n{SUNUCU_KOMUTU}\n```"),
    "ayar": ("Model sunucusu açık ama ölçülen ayarla (iki LoRA adaptörü) başlatılmamış.",
             f"Sunucuyu kapatıp şu komutla yeniden başlatın:\n\n```\n{SUNUCU_KOMUTU}\n```"),
}


# Açılıştaki şerit: her etkileşimde (Streamlit yeniden çalıştırması) sunucuya sorulmasın diye kısa süre saklanır.
# Kapalı bir porta bağlanmak Windows'ta ~2 sn sürebilir. Komut gönderilirken durum yine taze denetlenir.
SERIT_SURESI = 10.0
_serit_onbellegi: dict[str, object] = {"zaman": -SERIT_SURESI, "durum": None}


def sunucu_durumu_onbellekli(simdi: float | None = None, denetle=None) -> str:
    simdi = time.monotonic() if simdi is None else simdi
    if _serit_onbellegi["durum"] is None or simdi - float(_serit_onbellegi["zaman"]) >= SERIT_SURESI:
        _serit_onbellegi.update(zaman=simdi, durum=(denetle or sunucu_durumu)())
    return str(_serit_onbellegi["durum"])


def sunucu_serit_html(durum: str) -> str:
    """Sunucu hazır değilse sayfanın üstünde sürekli görünen uyarı (RISKLER 13: sessizce zayıflamasın)."""
    if durum == "hazir":
        return ""
    baslik = SUNUCU_MESAJI[durum][0]
    nasil = ("Uygulamayı kapatıp proje klasöründeki Baslat.bat ile yeniden açın." if durum == "kapali" else
             "Sunucuyu kapatıp Baslat.bat ile yeniden açın.")
    return (f'<div class="tva tva-sunucu-serit" role="alert"><b>{html.escape(baslik)}</b> '
            f"{html.escape(nasil)} Sunucu açılana kadar komutlar cevaplanmaz.</div>")


# --- planlayıcı ve seçici ----------------------------------------------------------------------------------
@dataclass
class Kurulum:
    secici: Secici
    anlamlandirma: str                 # "önbellek" | "model" | "önbellekte yok" | "sunucu_kapalı" | "geçersiz"


def kur(t: YuklenenTablo, rol_uzerine_yaz: dict[str, str] | None = None, bugun: date | None = None) -> Kurulum:
    from nlu.anlamlandirma import anlamlandir
    s = anlamlandir(t.profil, klasor=GELISTIRME_ANLAMLANDIRMA, model_cagir=False)
    if s.anlamlandirma is None:
        s = anlamlandir(t.profil)                     # uygulama önbelleği (~/.turkce_veri_asistani/anlamlandirma)
    pl = Planlayici(t.profil, Ayarlar(), None, bugun or date.today(), s.anlamlandirma)
    return Kurulum(Secici(pl, tablo_adi=t.ad, rol_uzerine_yaz=rol_uzerine_yaz or None), s.durum)


# --- soru kartı --------------------------------------------------------------------------------------------
def _okunan(k: Karar) -> dict[str, AnalizPlani | None]:
    return {m: a.plan for m, a in k.adaylar.items() if not a.bozuk}


def taban_plan(k: Karar, cevaplar: dict | None = None) -> AnalizPlani | None:
    """Soru kartındaki "Anladığım" cümlesi için plan: cevaplanan parçada cevap, diğerlerinde adayların en çok oy
    alan değeri (eşitlikte ilk aday). Hiçbir aday plan kurmadıysa None."""
    c = _okunan(k)
    planli = [p for p in c.values() if p is not None]
    if not planli:
        return None
    cevaplar = {**k.cevaplar, **(cevaplar or {})}
    secim = {}
    for pc in PARCALAR:
        if isinstance(cevaplar.get(pc), AnalizPlani):
            secim[pc] = cevaplar[pc]
            continue
        oy = Counter(parca_anahtari(p, pc) for p in planli)
        secim[pc] = secenekler(c, pc)[oy.most_common(1)[0][0]]
    return birlestir(secim)


def soru_sirasi(k: Karar, parca: str) -> int:
    return k.sorulan.index(parca) + 1 if parca in k.sorulan else 1


# --- "Sistem nasıl karar verdi?" -------------------------------------------------------------------------
@dataclass
class Iz:
    adaylar: list[str]                         # sırayla: Kurallar, Model L250, Model Y, (Model T)
    oylar: dict[str, dict[str, str]]           # parça -> aday -> değer etiketi ("ret", "okunamadı")
    ayrisan: list[str]                         # adayların ayrıştığı parçalar
    sorulan: list[str]
    t_soruldu: bool


def karar_izi(k: Karar) -> Iz:
    adlar = list(k.adaylar)
    oylar: dict[str, dict[str, str]] = {}
    for pc in (RP, *PARCALAR):
        satir = {}
        for m, a in k.adaylar.items():
            if a.bozuk:
                satir[ADAY_ADI.get(m, m)] = "okunamadı"
            elif a.plan is None:
                satir[ADAY_ADI.get(m, m)] = "ret"
            else:
                satir[ADAY_ADI.get(m, m)] = "plan" if pc == RP else parca_etiketi(pc, a.plan)
        oylar[pc] = satir
    ayrisan = [pc for pc, s in oylar.items() if len({v for v in s.values() if v != "okunamadı"}) > 1]
    return Iz([ADAY_ADI.get(m, m) for m in adlar], oylar, ayrisan, list(k.sorulan), "T kurallı" in k.adaylar)
