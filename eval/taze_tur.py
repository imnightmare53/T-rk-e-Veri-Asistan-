"""Taze tur ölçümü: ROADMAP "Taze tur ölçüm planı"ndaki bütün satırlar tek kayıttan (karar 2026-12-07; donan sürümün
parçası, DONDURMA.md).

İki aşama:
  1. --calistir (sunucu açık): model BÜTÜN komutlarda bir kez çalışır (yalnız model satırı), ayrıca kademeli
     düzenin, anlam ablasyonunun ve sanal kullanıcı oturumlarının sorduğu her istem sorulur. Ham cevaplar istem
     özetiyle <klasör>/model_kaydi.jsonl'e yazılır (yarıda kalırsa kaldığı yerden sürer).
  2. Her çalıştırmada: bütün satırlar yalnız bu kayıttan hesaplanır (sunucu gerekmez, yeniden üretilebilir).
     Kayıtta olmayan istem sayılır ve raporlanır ("kayıtta yok"; 0 olmalı).

Satırlar (ana satır: kademeli, önce kural, denetimler açık, eşik 3, anlam kapalı):
  yalnız kural · yalnız model (zengin girdi: kuralların çözümlemesi istemde; modelin planı tek cevap) ·
  kademeli · kademeli önce model (modelin planı seçenek olarak sunulduğunda ilk sıraya, kuralınki seçeneğe) ·
  kademeli denetimler kapalı / + aynı tablo ve geçerlilik / + toplanabilirlik / + hâl eki (= ana) ·
  anlam modeli açık (önceden ilan edilmiş ablasyon): yalnız kural ve kademeli ·
  eşik eğrisi (yok, ≤0…≤5; ana ≤3) · sanal kullanıcı a (ana), b (üst sınır), a engelleyici.

Ölçütler: ilk planda doğru, ilk 2'de doğru (ana plan + ilk seçenek/görünüm; kullanıcının doğru seçeneği seçtiğini
varsayar), soru (seçenek sunulan komut), kapsama (plan var), cevaplananda doğruluk, anlamamalı doğru red (plan da
seçenek de yok; kısmi teklif red sayılır), maliyet (yanlış cevap 2, cevaplanabilir komutu reddetmek 1,
anlamamalıya cevap 2). McNemar (tam, iki yönlü) önceden belirlenmiş üç karşılaştırmada.

Ekrana ve <klasör>/ozet.md'ye yalnız özet tablolar yazılır. Komut başına sonuç <klasör>/komutlar.jsonl'de:
taze turda tur kapanana kadar açılmaz (ROADMAP "Taze tur dosyası").

    python -m eval.taze_tur eval/commands/taze_tur.jsonl --taze-tur --klasor eval/results/<tarih>_taze_tur --calistir
    python -m eval.taze_tur eval/commands/taze_tur.jsonl --taze-tur --klasor eval/results/<tarih>_taze_tur
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace, dataclass, field
from datetime import date
from pathlib import Path

from eval.metrics import Degerlendirici, Ornek
from eval.run_experiments import Calistirici, ornekleri_oku
from eval.taze_klasoru import komut_yolu, sonuc_yolu, cikti_denetle
from eval.sanal_kullanici import DEGERLENDIRICI, KayitliModel, calistir as sanal_calistir, istem_ozeti, ozet as sanal_ozet
from nlu.kademeli import KademeAyarlari, KademeliPlanlayici
from nlu.planner import RED_ESIGI, Ayarlar, Planlayici, PlanSonucu
from nlu.schema import AnalizPlani

DILLER = Path(__file__).resolve().parent / "taze_diller.json"   # taze veri dosyalarının açık dil etiketi
ESIKLER = [None, 0, 1, 2, 3, 4, 5]
DENETIMLER = {                         # birikimli: kapalı -> hepsi açık
    "denetimler kapalı": KademeAyarlari(tablo_ayni=False, gecerlilik=False, toplanabilirlik=False, hal_eki=False),
    "+ aynı tablo, geçerlilik": KademeAyarlari(toplanabilirlik=False, hal_eki=False),
    "+ toplanabilirlik": KademeAyarlari(hal_eki=False),
    "+ hâl eki (= ana)": KademeAyarlari(),
}
MODEL_CAGRILDI = ("model_ayni", "model_secenek", "model_ilk", "model_elendi")


# --- komut başına sonuç ---------------------------------------------------------
@dataclass
class Sonuc:
    plan: AnalizPlani | None
    ikinci: AnalizPlani | None = None      # ilk seçenek ya da görünüm
    soru: bool = False
    yol: str = ""
    ek: dict = field(default_factory=dict)
    uyarili: bool = False                  # kısmi cevap uyarısı ya da "kısmen anlaşıldı" (sessiz değil)
    notlu: bool = False                    # süzgeçle uyarıdan nota inen "Tanımadığım kelime" (süzgeçsiz sayımda uyarı)
    bozuk: bool = False                    # yalnız model: cevap okunamadı (şemaya aykırı, kesik, sunucu hatası); ret DEĞİL


def _sonuc(s: PlanSonucu) -> Sonuc:
    sec = s.alternatifler + s.gorunumler
    k = s.adimlar.get("kademe")
    return Sonuc(s.plan, sec[0].plan if sec else None, bool(s.alternatifler), k.yol if k else "",
                 uyarili=kismi_cevap(s), notlu=bool(s.notlar))


def kismi_cevap(s: PlanSonucu) -> bool:
    """Kullanıcıya eksik olduğu söylenen cevap: kısmi cevap uyarısı (uygulanamayan parça, tanınmayan kelime, ayrı
    istek) ya da "kısmen anlaşıldı"."""
    from nlu.iki_istek import UYARI as IKI_ISTEK
    from nlu.yerlesme import kismi_uyari_mi
    if s.plan is None:
        return bool(s.anlasilmayan_kisim)
    ayri = IKI_ISTEK.split("'")[0]
    return any(kismi_uyari_mi(u) or u.startswith(ayri) for u in s.plan.uyarilar)


def sinif(o: Ornek, s: Sonuc, suzgecsiz: bool = False, dogru=None) -> str:
    """Ön kayıt (karar 2026-12-09), birincil ölçütün yanında: doğru | uyarılı | sessiz_yanlis.
    Cevaplanabilir: ilk plan doğruysa doğru (birincil ölçütle aynı); değilse kullanıcı bir eksiklik işareti
    görüyorsa (kısmi cevap uyarısı, "kısmen anlaşıldı", "anlayamadım", seçenekli soru) uyarılı; hiçbiri yoksa sessiz
    yanlış. Anlamamalı: ret doğru (birincil ölçütle aynı); cevap verilmiş ama uyarılı ya da soruluysa uyarılı;
    düz cevapsa sessiz yanlış. Süzgeçli (ana): sonucun altındaki not uyarı sayılmaz; süzgeçsiz: sayılır (model
    aynı planı bulmasaydı uyarı olurdu). İkisi de raporlanır (ön kayıt 2026-12-09)."""
    if suzgecsiz and s.notlu:
        s = replace(s, uyarili=True)
    if o.anlamamali:
        if s.plan is None and not s.soru and not s.bozuk:
            return "dogru"
        return "uyarili" if (s.uyarili or s.soru) else "sessiz_yanlis"
    if (dogru or _dogru)(o, s.plan):
        return "dogru"
    return "uyarili" if (s.plan is None or s.uyarili or s.soru) else "sessiz_yanlis"


def _dogru(o: Ornek, p: AnalizPlani | None) -> bool:
    """Ölçüt (karar 2026-12-10): eval.metrics.Degerlendirici (ilişki simetrik + sonuç eşdeğerliği)."""
    return DEGERLENDIRICI.dogru(o, p)


_dogru_kati = Degerlendirici.kati        # eski ölçüt (tam plan aynılığı), yan yana raporlanır


def model_plani(pl: Planlayici, komut: str, cevap) -> AnalizPlani | None:
    """Kademeli düzenin yaptığı gibi: biçim düzeltici + geçerlilik ve grafik (KademeliPlanlayici.planla)."""
    from nlu.yerel_model import anilma_sirasi, bicim_duzelt
    if cevap is None or cevap.plan is None:
        return None
    return pl._bitir(bicim_duzelt(cevap.plan, anilma_sirasi(pl, komut), pl.tarih_sutunlari), None)


# --- satırlar ---------------------------------------------------------------------
class Olcum:
    def __init__(self, ornekler: list[Ornek], model: KayitliModel, bugun: date) -> None:
        self.ornekler, self.model, self.bugun = ornekler, model, bugun
        self._anlam = None
        self._profiller: dict = {}                     # veri -> profil (yükleme bir kez; planlayıcılar ayrı)
        self._calistiricilar: dict = {}

    def anlam(self):
        if self._anlam is None:
            from nlu.anlam import anlam_modeli
            self._anlam = anlam_modeli()
            if self._anlam is None:
                raise SystemExit("anlam modeli yok (models/anlam_tr.npz): ablasyon satırı ölçülemez")
        return self._anlam

    def calistirici(self, red_esigi=RED_ESIGI, anlam=False) -> Calistirici:
        """Ayar başına bir Calistirici; veri profili hepsinde ortak (planlayıcının hafızası yalnız sanal kullanıcı
        oturumlarında kullanılır, onlar kendi planlayıcılarını kurar)."""
        anahtar = (red_esigi, anlam)
        if anahtar not in self._calistiricilar:
            c = Calistirici(Ayarlar(red_esigi=red_esigi, anlam=anlam), self.anlam() if anlam else None, self.bugun)
            for veri in dict.fromkeys(o.veri for o in self.ornekler):
                if veri not in self._profiller:
                    taban = Calistirici(Ayarlar(), None, self.bugun).planlayici(veri)
                    self._profiller[veri] = (taban.profil, taban.anlamlandirma)   # Ö1 karşılıkları da ortak
                profil, karsiliklar = self._profiller[veri]
                c._planlayicilar[veri] = Planlayici(profil, c.ayarlar, c.anlam, self.bugun, karsiliklar)
            self._calistiricilar[anahtar] = c
        return self._calistiricilar[anahtar]

    def kural(self, **k) -> list[Sonuc]:
        c = self.calistirici(**k)
        return [_sonuc(c.planlayici(o.veri).planla(o.komut)) for o in self.ornekler]

    def kademeli(self, ayar: KademeAyarlari | None = None, **k) -> list[Sonuc]:
        c = self.calistirici(**k)
        kp: dict[str, KademeliPlanlayici] = {}
        sonuc = []
        for o in self.ornekler:
            if o.veri not in kp:
                kp[o.veri] = KademeliPlanlayici(c.planlayici(o.veri), self.model, ayar, tablo_adi=o.veri)
            sonuc.append(_sonuc(kp[o.veri].planla(o.komut)))
        return sonuc

    def yalniz_model(self) -> list[Sonuc]:
        from nlu.yerel_model import cevap_semasi, istem_sec
        c = self.calistirici()
        girdi = istem_sec(self.model)        # LoRA'lı kayıtta kısa istem (eğitimdeki gibi), değilse uzun (zengin)
        sonuc = []
        for o in self.ornekler:
            pl = c.planlayici(o.veri)
            cevap = self.model.plan_uret(girdi(pl, o.komut, o.veri), cevap_semasi(pl))
            sonuc.append(Sonuc(model_plani(pl, o.komut, cevap), yol="model", ek={"hata": cevap.hata},
                               bozuk=hata_turu(cevap.hata) not in ("", "ret")))
        return sonuc

    def once_model(self) -> list[Sonuc]:
        """Yalnız sıra farkı: modelin planı denetimlerden geçip seçenek olduğunda (model_secenek) modelin planı ilk,
        kuralların planı ilk seçenek; diğer bütün komutlar kademeliyle aynı (denetimler açık)."""
        c = self.calistirici()
        kp: dict[str, KademeliPlanlayici] = {}
        sonuc = []
        for o in self.ornekler:
            if o.veri not in kp:
                kp[o.veri] = KademeliPlanlayici(c.planlayici(o.veri), self.model, tablo_adi=o.veri)
            s = kp[o.veri].planla(o.komut)
            k = s.adimlar.get("kademe")
            mp = model_plani(c.planlayici(o.veri), o.komut, k.model) if k and k.yol == "model_secenek" else None
            if mp is None:
                sonuc.append(_sonuc(s))
                continue
            ayni = s.plan is not None and mp.to_json() == s.plan.to_json()
            ikinci = None if ayni else s.plan
            if ikinci is None:
                sec = [a for a in s.alternatifler + s.gorunumler if a.plan.to_json() != mp.to_json()]
                ikinci = sec[0].plan if sec else None
            sonuc.append(Sonuc(mp, ikinci, not ayni or bool(s.alternatifler), "once_model"))
        return sonuc


def hata_turu(hata: str) -> str:
    """Yalnız model cevabının hata türü: "" (plan var) | ret | sema (plan kurulamadı: şemaya aykırı alan ya da
    geçersiz JSON; ön kayıttaki "şemaya aykırı cevap") | kesik (CEVAP_JETON'da kesildi) | tasma (istem bağlamı
    aştı, dondurma-5b; aday sayılmaz, ölçüm sürer) | sunucu (bağlantı, zaman aşımı, başka HTTP hataları)."""
    if not hata:
        return ""
    if hata.startswith("bağlam taşması"):
        return "tasma"
    if hata.startswith("ret:"):
        return "ret"
    if hata.startswith("plan kurulamadı"):
        return "sema"
    if hata.startswith("cevap ") and "kesildi" in hata:
        return "kesik"
    return "sunucu"


PUANLAMA_KIPI = ("Puanlama kipi: sonuç eşdeğerliği (eval/metrics.py Degerlendirici, karar 2026-12-10: beklenen planla "
                 "aynı plan, ilişkide sütun sırası önemsiz, ya da aynı boş olmayan sonuç tablosu); eski ölçüt (tam "
                 "plan aynılığı) ayrıca. Model cevabı sunucuda json_schema ile kısıtlı; model onarımı "
                 + ("AÇIK" if __import__("nlu.yerel_model", fromlist=["x"]).MODEL_ONARIMI else "kapalı")
                 + "; sayım kuralı (sayımda olcu boşsa ek_olculer atılır) "
                 + ("AÇIK" if __import__("nlu.yerel_model", fromlist=["x"]).SAYIM_KURALI else "kapalı")
                 + ". Ret: anlamamalı komutta doğru = plan da seçenek de yok; yalnız modelde okunamayan cevap ret "
                 "sayılmaz; ret nedeni sayılmaz (insan yazımı setlerde beklenen neden yok). Cevaplanmalı komutta "
                 "ret yanlıştır.")


def gereksiz_soru(o: Ornek, s: Sonuc, dogru=None) -> bool:
    """Soru sorulan ama ilk planı zaten doğru olan, belirsiz etiketli olmayan komut (Katkı 1: denetimler bunu
    azaltmalı, doğru cevabı kaybetmeden)."""
    return s.soru and not o.anlamamali and not o.belirsiz and (dogru or _dogru)(o, s.plan)


def metrikler(ornekler: list[Ornek], sonuclar: list[Sonuc], dogru=None) -> dict:
    dogru = dogru or _dogru
    m = {"n": 0, "ilk": 0, "ilk2": 0, "soru": 0, "gereksiz": 0, "cevap": 0, "cevap_dogru": 0, "an": 0,
         "an_red": 0, "yanlis": 0, "red": 0, "an_cevap": 0, "dogru": 0, "uyarili": 0, "sessiz_yanlis": 0,
         "suzgecsiz_dogru": 0, "suzgecsiz_uyarili": 0, "suzgecsiz_sessiz_yanlis": 0}
    for o, s in zip(ornekler, sonuclar):
        m[sinif(o, s, dogru=dogru)] += 1
        m["suzgecsiz_" + sinif(o, s, suzgecsiz=True, dogru=dogru)] += 1
        m["soru"] += s.soru
        if o.anlamamali:
            m["an"] += 1
            red = s.plan is None and not s.soru and not s.bozuk   # okunamayan cevap ret sayılmaz (2026-12-11)
            m["an_red"] += red
            m["an_cevap"] += s.plan is not None
            continue
        m["n"] += 1
        m["gereksiz"] += gereksiz_soru(o, s, dogru)
        d = dogru(o, s.plan)
        m["ilk"] += d
        m["ilk2"] += d or dogru(o, s.ikinci)
        if s.plan is None:
            m["red"] += 1
        else:
            m["cevap"] += 1
            m["cevap_dogru"] += d
            m["yanlis"] += not d
    m["maliyet"] = 2 * (m["yanlis"] + m["an_cevap"]) + m["red"]
    return m


def _yuzde(a: int, b: int) -> str:
    return f"{a}/{b} (%{100 * a / b:.1f})" if b else "-"


def satir_tablosu(satirlar: dict[str, dict]) -> str:
    t = ["| satır | ilk planda doğru | ilk 2'de doğru | soru | gereksiz soru | kapsama | cevaplananda doğruluk |"
         " anlamamalı red | maliyet | sessiz yanlış (tüm komutlar) | uyarılı | sessiz yanlış, süzgeçsiz |"
         " uyarılı, süzgeçsiz |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for ad, m in satirlar.items():
        t.append(f"| {ad} | {_yuzde(m['ilk'], m['n'])} | {_yuzde(m['ilk2'], m['n'])} | {m['soru']} | {m['gereksiz']} | "
                 f"{_yuzde(m['cevap'], m['n'])} | {_yuzde(m['cevap_dogru'], m['cevap'])} | "
                 f"{_yuzde(m['an_red'], m['an'])} | {m['maliyet']} | "
                 f"{_yuzde(m['sessiz_yanlis'], m['n'] + m['an'])} | {m['uyarili']} | "
                 f"{_yuzde(m['suzgecsiz_sessiz_yanlis'], m['n'] + m['an'])} | {m['suzgecsiz_uyarili']} |")
    return "\n".join(t)


def wilson(a: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """%95 Wilson güven aralığı (oran, 0-1)."""
    if n == 0:
        return (0.0, 1.0)
    p = a / n
    m = z * z / n
    orta = (p + m / 2) / (1 + m)
    yari = z * ((p * (1 - p) + m / 4) / n) ** 0.5 / (1 + m)
    return max(0.0, orta - yari), min(1.0, orta + yari)


def yalniz_tablo_esitligi(ornekler: list[Ornek], sonuclar: list[Sonuc]) -> int:
    """Cevaplanmalı komutta ilk plan yalnız sonuç tablosu eşitliğiyle doğru (plan eşleşmesi yok, ilişki simetrisi
    de yok): tesadüfi eşdeğerliğin (H2 türü: yalnız bu veride aynı sonuç) üst sınırı."""
    from eval.metrics import iliski_simetrik_ayni
    return sum(1 for o, s in zip(ornekler, sonuclar) if not o.anlamamali and s.plan is not None
               and o.beklenen is not None and _dogru(o, s.plan) and not iliski_simetrik_ayni(o.beklenen, s.plan))


HEDEFLER = (("ilk planda doğru (sonuç eşdeğerliğiyle)", "ilk", "n", ">=", 0.65),
            ("ilk 2'de doğru", "ilk2", "n", ">=", 0.80),
            ("uyarısız yanlış (tüm komutlar)", "sessiz_yanlis", "hepsi", "<=", 0.05),
            ("soru oranı (tüm komutlar)", "soru", "hepsi", "<=", 0.40))


def hedef_tablosu(ornekler: list[Ornek], sonuclar: list[Sonuc]) -> str:
    """Ön kayıtlı hedefler (karar 2026-12-10, DONDURMA.md; taze sonuçtan önce yazıldı), kademeli (ana) satırı."""
    m, mk = metrikler(ornekler, sonuclar), metrikler(ornekler, sonuclar, _dogru_kati)
    hepsi = m["n"] + m["an"]

    def oran(a, n):
        lo, hi = wilson(a, n)
        return f"{a}/{n} (%{100 * a / n:.1f}; %95 GA %{100 * lo:.1f}–%{100 * hi:.1f})" if n else "-"
    t = ["| ölçüt | sonuç | hedef | tuttu mu |", "|---|---|---|---|"]
    for ad, k, payda, yon, h in HEDEFLER:
        n = m["n"] if payda == "n" else hepsi
        deger = m[k] / n if n else 0.0
        tuttu = (deger >= h) if yon == ">=" else (deger <= h)
        t.append(f"| {ad} | {oran(m[k], n)} | {yon.replace('>=', '≥').replace('<=', '≤')} %{100 * h:.0f} | "
                 f"{'evet' if tuttu else 'hayır'} |")
    t += [f"| ilk planda doğru, katı plan eşleşmesi | {oran(mk['ilk'], m['n'])} | yan ölçüt | - |",
          f"| ilk 2'de doğru, katı | {oran(mk['ilk2'], m['n'])} | yan ölçüt | - |",
          f"| anlamamalı komutlarda ret | {oran(m['an_red'], m['an'])} | yan ölçüt | - |",
          f"| gereksiz soru (cevaplanmalı komutlar) | {oran(m['gereksiz'], m['n'])} | yan ölçüt | - |",
          f"| yalnız sonuç tablosu eşitliğiyle doğru (tesadüfi eşdeğerlik üst sınırı) | "
          f"{yalniz_tablo_esitligi(ornekler, sonuclar)} | yan ölçüt | - |"]
    return "\n".join(t)


def mcnemar(ornekler, a: list[Sonuc], b: list[Sonuc], olcut: str) -> tuple[int, int, float]:
    """olcut: "ilk" | "ilk2" | "gereksiz_soru_yok" (komut başına ikili; uyuşmayan çiftlerde tam binom testi)."""
    from scipy.stats import binomtest

    def d(o, s):
        if olcut == "gereksiz_soru_yok":
            return not gereksiz_soru(o, s)
        return _dogru(o, s.plan) or (olcut == "ilk2" and _dogru(o, s.ikinci))
    yalniz_a = sum(d(o, x) and not d(o, y) for o, x, y in zip(ornekler, a, b) if not o.anlamamali)
    yalniz_b = sum(d(o, y) and not d(o, x) for o, x, y in zip(ornekler, a, b) if not o.anlamamali)
    n = yalniz_a + yalniz_b
    return yalniz_a, yalniz_b, (binomtest(yalniz_a, n, 0.5).pvalue if n else 1.0)


# --- kayıt ------------------------------------------------------------------------
def kaydi_oku(yol: Path) -> dict[str, dict]:
    if not yol.exists():
        return {}
    return {d["istem"]: d["cevap"] for d in map(json.loads, yol.read_text(encoding="utf-8").splitlines()) if d}


class KaydedenModel(KayitliModel):
    """Canlı model; her yeni cevabı hemen kayıt dosyasına ekler (yarıda kalırsa sürer)."""

    def __init__(self, ic, kayit: dict, yol: Path, lora: bool | None = None) -> None:
        super().__init__(ic, kayit, lora)
        self.yol, self.yeni = yol, 0

    def plan_uret(self, mesajlar, sema):
        k = istem_ozeti(mesajlar)
        yeni = k not in self.kayit
        c = super().plan_uret(mesajlar, sema)
        if yeni:
            with self.yol.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"istem": k, "cevap": self.kayit[k]}, ensure_ascii=False) + "\n")
            self.yeni += 1
            if self.yeni % 25 == 0:
                print(f"  ... {self.yeni} yeni model cevabı", file=sys.stderr, flush=True)
        return c


class SayanModel(KayitliModel):
    """Yalnız kayıttan; kayıtta olmayan istemleri sayar."""

    def __init__(self, kayit: dict, lora: bool = False) -> None:
        super().__init__(None, kayit, lora)
        self.eksik: set[str] = set()

    def plan_uret(self, mesajlar, sema):
        k = istem_ozeti(mesajlar)
        if k not in self.kayit:
            self.eksik.add(k)
        return super().plan_uret(mesajlar, sema)


def anlamlandirma_uret(veriler: list[str]) -> None:
    """Ö1: önbellekte olmayan verinin sütun karşılıkları modelle bir kez üretilir (arayüzdeki gibi). Ekrana yalnız
    durum yazılır, sütun adları yazılmaz (taze tur dosyaları açılmaz)."""
    from data.loader import yukle
    from data.profiler import profille
    from data.reshape import duzenle
    from eval.run_experiments import ANLAMLANDIRMA_KLASORU, VERI_KLASORU
    from eval.taze_klasoru import veri_yolu
    from nlu.anlamlandirma import anlamlandir
    from nlu.yerel_model import YerelModel
    for i, veri in enumerate(veriler, 1):
        profil = profille(duzenle(yukle(veri_yolu(VERI_KLASORU, veri)).df).df)
        s = anlamlandir(profil, model=YerelModel(zaman_asimi=300), klasor=ANLAMLANDIRMA_KLASORU)
        print(f"0/4 sütun anlamlandırma: veri {i}/{len(veriler)}: {s.durum}, {len(s.hatalar)} denetim notu",
              file=sys.stderr, flush=True)


def veri_dili(profil) -> str:
    """Taze tur 2 raporu (karar 2026-12-08): sütun adlarının çoğu Türkçeyse "Türkçe", değilse
    "İngilizce/kısaltmalı"."""
    from nlu.anlamlandirma import turkce_ad_mi
    adlar = list(profil.sutunlar)
    return "Türkçe sütunlu" if sum(map(turkce_ad_mi, adlar)) * 2 > len(adlar) else "İngilizce/kısaltmalı sütunlu"


def calistir_asamasi(ornekler: list[Ornek], kayit_yolu: Path, bugun: date, lora: bool) -> None:
    from nlu.yerel_model import YerelModel
    m = KaydedenModel(YerelModel(zaman_asimi=120), kaydi_oku(kayit_yolu), kayit_yolu, lora)
    anlamlandirma_uret(sorted({x.veri for x in ornekler}))
    o = Olcum(ornekler, m, bugun)
    print("1/4 yalnız model (bütün komutlar)", file=sys.stderr, flush=True)
    o.yalniz_model()
    print("2/4 kademeli (ana) ve denetim satırları", file=sys.stderr, flush=True)
    for ayar in DENETIMLER.values():
        o.kademeli(ayar)
    for esik in ESIKLER:
        o.kademeli(red_esigi=esik)
    print("3/4 anlam ablasyonu", file=sys.stderr, flush=True)
    o.kademeli(anlam=True)
    print("4/4 sanal kullanıcı oturumları", file=sys.stderr, flush=True)
    c = o.calistirici()
    for pol in ("a", "b"):
        sanal_calistir(ornekler, c, m, pol, False)
    print(f"model: {m.yeni} yeni cevap, kayıtta toplam {len(m.kayit)}", file=sys.stderr)


def kapsam_bolumu(ornekler: list[Ornek], s: dict[str, list[Sonuc]], c, setler: list[str] | None) -> list[str]:
    """Sözlük kapsamına göre (karar 2026-12-10, eval/egitim/kapsam.py): hedef sütunların kavramı kavram üretecinin
    sözlüğünde var mı. Her komut dosyası (set) ayrı verilir; yalnız sayılar yazılır."""
    from eval.egitim.kapsam import kapsam
    k = [kapsam(x.beklenen.to_dict() if x.beklenen else None) for x in ornekler]
    setler = setler or ["tümü"] * len(ornekler)
    satirlar = ["yalnız model (zengin girdi)", "**kademeli (ana)**"]
    cikti = ["## Sözlük kapsamına göre (eval/egitim/kapsam.py; hedef sütunların kavramı eğitim sözlüğünde var mı)", "",
             "Yalnız sütun adı (normalleştirilmiş) sözlükle karşılaştırılır; modelin Türkçe karşılıkları kullanılmaz. "
             "Eşleşme yüzey biçimiyle: aynı kelime farklı konuda da eşleşir (ör. okul tablosundaki \"branch\").", ""]
    for ad in dict.fromkeys(setler):
        for sinif_ in ("var", "kısmen", "yok", "hedef sütun yok"):
            idx = [i for i in range(len(ornekler)) if setler[i] == ad and k[i] == sinif_]
            if not idx:
                continue
            alt = [ornekler[i] for i in idx]
            cikti += [f"### {ad} · {sinif_} ({len(idx)} komut)",
                      satir_tablosu({r: metrikler(alt, [s[r][i] for i in idx]) for r in satirlar}), ""]
    return cikti


def hesapla(ornekler: list[Ornek], kayit: dict, bugun: date,
            diller: dict[str, str] | None = None, lora: bool = False,
            setler: list[str] | None = None) -> tuple[str, list[dict]]:
    m = SayanModel(kayit, lora)
    o = Olcum(ornekler, m, bugun)
    DEGERLENDIRICI.tablo_al = lambda v: o.calistirici().planlayici(v).profil.df
    s = {"yalnız kural": o.kural(), "yalnız model (zengin girdi)": o.yalniz_model()}
    s["**kademeli (ana)**"] = o.kademeli()
    s["kademeli, önce model"] = o.once_model()
    denetim = {ad: o.kademeli(ayar) for ad, ayar in DENETIMLER.items()}
    anlam = {"anlam açık: yalnız kural": o.kural(anlam=True), "anlam açık: kademeli": o.kademeli(anlam=True)}
    esik = {("yok" if t is None else f"≤{t}") + (" (ana)" if t == RED_ESIGI else ""): o.kademeli(red_esigi=t)
            for t in ESIKLER}
    c = o.calistirici()
    sanal = {"a (gerçekçi, ana)": sanal_calistir(ornekler, c, m, "a", False),
             "b (bilge, üst sınır)": sanal_calistir(ornekler, c, m, "b", False),
             "a, soru engelleyici olsaydı": sanal_calistir(ornekler, c, m, "a", True)}

    n_cev = sum(not x.anlamamali for x in ornekler)
    model_cevaplari = s["yalnız model (zengin girdi)"]
    turler = [hata_turu(x.ek.get("hata", "")) for x in model_cevaplari]
    bas = [f"# Taze tur ölçümü · {len(ornekler)} komut (cevaplanmalı {n_cev}, anlamamalı {len(ornekler) - n_cev})"
           f" · {len({x.veri for x in ornekler})} veri dosyası", "", PUANLAMA_KIPI, "",
           f"Model kaydı: {len(kayit)} istem; kayıtta olmayan istem: **{len(m.eksik)}** (0 olmalı); yalnız modelde "
           f"cevapsız/hatalı: {sum(bool(x.ek.get('hata')) and not x.ek['hata'].startswith('ret:') for x in model_cevaplari)}"
           f", modelin reddi: {sum(x.ek.get('hata', '').startswith('ret:') for x in model_cevaplari)}. "
           f"Yalnız model hata türleri (bütün komutlar): şemaya aykırı {turler.count('sema')}, kesik "
           f"{turler.count('kesik')}, sunucu {turler.count('sunucu')}.",
           "Model istemi: " + ("**kısa** (LoRA adaptörü yüklü; eğitimdeki istem)" if lora else "uzun (zengin girdi)")
           + ".",
           "Ana satır: kademeli, önce kural, denetimler açık, eşik ≤3, anlam kapalı. \"İlk 2'de doğru\" kullanıcının "
           "doğru seçeneği seçtiğini varsayar.", "",
           "## Ön kayıtlı hedefler: kademeli (ana) (karar 2026-12-10, DONDURMA.md)",
           hedef_tablosu(ornekler, s["**kademeli (ana)**"]), "",
           "## Ana satırlar", satir_tablosu({k: metrikler(ornekler, v) for k, v in s.items()}), "",
           "Ölçüt (karar 2026-12-10): beklenen planla aynı plan; ilişkide sütun sırası önemsiz; ya da plan farklı "
           "ama aynı (boş olmayan) sonuç tablosu. Eski ölçüt (tam plan aynılığı) aşağıda.", "",
           "## Ana satırlar, eski ölçüt (tam plan aynılığı)",
           satir_tablosu({k: metrikler(ornekler, v, _dogru_kati) for k, v in s.items()}), ""]
    diller = diller or {}
    dil = {v: diller.get(v) or diller.get(Path(v).name) or veri_dili(c.planlayici(v).profil) + " (sezgisel)" for v in {x.veri for x in ornekler}}
    for d in sorted(set(dil.values())):
        idx = [i for i, x in enumerate(ornekler) if dil[x.veri] == d]
        alt = [ornekler[i] for i in idx]
        bas += [f"## Veri diline göre: {d} ({len({x.veri for x in alt})} veri, {len(alt)} komut)",
                satir_tablosu({k: metrikler(alt, [v[i] for i in idx]) for k, v in s.items()}), ""]
    bas += kapsam_bolumu(ornekler, s, c, setler)
    bas += [
           "## Kademeli: denetimler (birikimli)", satir_tablosu({k: metrikler(ornekler, v) for k, v in denetim.items()}),
           "", "## Anlam modeli açık (önceden ilan edilmiş ablasyon)",
           satir_tablosu({k: metrikler(ornekler, v) for k, v in anlam.items()}), "",
           "## Reddetme eşiği eğrisi (kademeli; ana sayı ≤3; geliştirme kümesinde neredeyse etkisizdi)",
           satir_tablosu({k: metrikler(ornekler, v) for k, v in esik.items()}), "",
           "## Sanal kullanıcı (eval/sanal_kullanici.py)",
           __import__("eval.sanal_kullanici", fromlist=["tablo"]).tablo({k: sanal_ozet(v) for k, v in sanal.items()}),
           "", "## McNemar (tam, iki yönlü; yalnız cevaplanmalı komutlar)",
           "Denetim satırı Katkı 1'in kanıtıdır: gereksiz soruyu azaltmalı (gereksiz_soru_yok), ilk 2'de doğruyu "
           "kaybetmeden (ilk2).", "",
           "| karşılaştırma | ölçüt | yalnız A iyi | yalnız B iyi | p |", "|---|---|---|---|---|"]
    for ad, a, b, olcut in [
            ("A kademeli / B yalnız kural", s["**kademeli (ana)**"], s["yalnız kural"], "ilk2"),
            ("A önce kural / B önce model", s["**kademeli (ana)**"], s["kademeli, önce model"], "ilk"),
            ("A denetimler açık / B kapalı", denetim["+ hâl eki (= ana)"], denetim["denetimler kapalı"],
             "gereksiz_soru_yok"),
            ("A denetimler açık / B kapalı", denetim["+ hâl eki (= ana)"], denetim["denetimler kapalı"], "ilk2")]:
        ya, yb, p = mcnemar(ornekler, a, b, olcut)
        bas.append(f"| {ad} | {olcut} | {ya} | {yb} | {p:.3f} |")

    komutlar = []
    hepsi = {**s, **denetim, **anlam, **{f"eşik {k}": v for k, v in esik.items()}}
    for i, x in enumerate(ornekler):
        komutlar.append({"veri": x.veri, "satir": x.satir, "komut": x.komut, "anlamamali": x.anlamamali,
                         "set": (setler or [""] * len(ornekler))[i],
                         **{ad: {"ilk": _dogru(x, v[i].plan), "ilk2": _dogru(x, v[i].plan) or _dogru(x, v[i].ikinci),
                                 "ilk_kati": _dogru_kati(x, v[i].plan),
                                 "ilk2_kati": _dogru_kati(x, v[i].plan) or _dogru_kati(x, v[i].ikinci),
                                 "plan": v[i].plan is not None, "soru": v[i].soru,
                                 "gereksiz": gereksiz_soru(x, v[i]), "yol": v[i].yol, "sinif": sinif(x, v[i]),
                                 "sinif_suzgecsiz": sinif(x, v[i], suzgecsiz=True)}
                            for ad, v in hepsi.items()},
                         "model_hata": hata_turu(model_cevaplari[i].ek.get("hata", "")),
                         "sanal": {ad: v[i].sonuc for ad, v in sanal.items()}})
    return "\n".join(bas), komutlar


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m eval.taze_tur")
    p.add_argument("dosyalar", nargs="+", type=Path)
    p.add_argument("--klasor", type=Path, required=True, help="model kaydı, özet ve komut başına sonuçlar")
    p.add_argument("--calistir", action="store_true", help="1. aşama: modeli çalıştır, kaydı doldur (sunucu açık)")
    p.add_argument("--bugun", type=date.fromisoformat, default=None, help="göreli tarihler için gün")
    p.add_argument("--taze-tur", action="store_true")
    p.add_argument("--kilitli-olcum", action="store_true")
    p.add_argument("--taban", type=Path, default=None,
                   help="eski ölçüm klasörü (adı verilirse taze_testler/sonuclar/ altında aranır): kademeli (ana) "
                        "satırında McNemar; yalnız sayılar yazılır, komut metni yazılmaz")
    a = p.parse_args(argv)
    a.dosyalar = [komut_yolu(d) for d in a.dosyalar]
    if any("taze" in d.name.lower() for d in a.dosyalar) and not a.taze_tur:
        print("Taze tur dosyası yalnız --taze-tur ile.", file=sys.stderr)
        return 2
    if any("kilitli" in d.name.lower() for d in a.dosyalar) and not a.kilitli_olcum:
        print("Kilitli küme yalnız --kilitli-olcum ile (dönem sonunda bir kez).", file=sys.stderr)
        return 2
    if (hata := cikti_denetle(a.dosyalar, [a.klasor])):
        print(hata, file=sys.stderr)
        return 2
    a.klasor.mkdir(parents=True, exist_ok=True)
    kayitli_gun = a.klasor / "bugun.txt"               # yeniden hesaplarken kaydın günü kullanılır
    bugun = a.bugun or (date.fromisoformat(kayitli_gun.read_text().strip()) if kayitli_gun.exists() else date.today())
    kayitli_gun.write_text(bugun.isoformat(), encoding="utf-8")
    ornekler = [o for d in a.dosyalar for o in ornekleri_oku(d)]
    setler = [d.stem for d in a.dosyalar for _ in ornekleri_oku(d)]
    kayit_yolu = a.klasor / "model_kaydi.jsonl"
    istem_dosyasi = a.klasor / "istem.txt"             # kısa (LoRA) | uzun; yoksa uzun (eski kayıtlar)
    kayitli_istem = istem_dosyasi.read_text().strip() if istem_dosyasi.exists() else None
    if a.calistir:
        from nlu.yerel_model import YerelModel
        istem = "kisa" if YerelModel().lora_yuklu() else "uzun"
        if kayit_yolu.exists() and (kayitli_istem or "uzun") != istem:
            print(f"Bu klasörün kaydı '{kayitli_istem or 'uzun'}' istemle; sunucu şimdi '{istem}' istem gerektiriyor. "
                  "Yeni klasör kullanın.", file=sys.stderr)
            return 2
        istem_dosyasi.write_text(istem, encoding="utf-8")
        kayitli_istem = istem
        calistir_asamasi(ornekler, kayit_yolu, bugun, istem == "kisa")
    diller = json.loads(DILLER.read_text(encoding="utf-8"))   # açık dil etiketleri (dosya adı -> etiket)
    dil_yolu = a.dosyalar[0].with_name(a.dosyalar[0].stem + "_dil.json")   # {"veri": "Türkçe sütunlu" | ...}
    if dil_yolu.exists():
        diller |= json.loads(dil_yolu.read_text(encoding="utf-8"))
    metin, komutlar = hesapla(ornekler, kaydi_oku(kayit_yolu), bugun, diller, kayitli_istem == "kisa", setler)
    (a.klasor / "ozet.md").write_text(metin + "\n", encoding="utf-8")
    with (a.klasor / "komutlar.jsonl").open("w", encoding="utf-8") as f:
        for k in komutlar:
            f.write(json.dumps(k, ensure_ascii=False) + "\n")
    if a.taban is not None:
        taban_metni = taban_karsilastir(sonuc_yolu(a.taban) / "komutlar.jsonl", komutlar)
        with (a.klasor / "ozet.md").open("a", encoding="utf-8") as f:
            f.write("\n" + taban_metni + "\n")
        metin += "\n\n" + taban_metni
    print(metin)
    return 0


def taban_karsilastir(eski_yolu: Path, yeni: list[dict], satir: str = "**kademeli (ana)**") -> str:
    """Eski ölçümle McNemar: (veri, satır) eşlenir; yalnız sayılar döner (taze komut metni yazılmaz)."""
    from scipy.stats import binomtest
    eski = {(d["veri"], d["satir"]): d for d in map(json.loads, eski_yolu.read_text(encoding="utf-8").splitlines())
            if d}
    ortak = [(eski[(k["veri"], k["satir"])], k) for k in yeni if (k["veri"], k["satir"]) in eski]
    cikti = [f"## Taban ölçümle karşılaştırma ({satir}; ortak {len(ortak)} komut, yalnız cevaplanmalı)"]
    for olcut in ("ilk", "ilk2"):
        ya = sum(y[satir][olcut] and not e[satir][olcut] for e, y in ortak if not y["anlamamali"])
        ye = sum(e[satir][olcut] and not y[satir][olcut] for e, y in ortak if not y["anlamamali"])
        p = binomtest(ya, ya + ye, 0.5).pvalue if ya + ye else 1.0
        cikti.append(f"- {olcut}: yalnız yeni doğru {ya}, yalnız eski doğru {ye}, p={p:.3f}")
    return "\n".join(cikti)


if __name__ == "__main__":
    sys.exit(main())
