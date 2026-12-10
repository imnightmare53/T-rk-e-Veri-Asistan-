"""Kademeli planlama: önce kurallar, gerekince yerel model (K3b, karar 2026-12-07).

    Kurallar planı kurar. Planın açıklayamadığı kelime varsa model çağrılır; model zengin girdiyi (kuralların
    çözümlemesi) görür. Kuralların planı ilk plan olarak kalır; modelin planı farklıysa ve aşağıdaki denetimlerden
    geçerse SEÇENEK olarak eklenir (kullanıcıya soru). Kurallar hiç plan bulamadıysa ("merhaba", "asdfgh") model
    çağrılmaz (karar 2026-12-07): şemaya bağlı model her girdiye bir plan uydurur; 381 komutta bu yolla sunulan
    7 seçeneğin hepsi anlamamalı komutlardaydı, yararlı 6 seçeneğin hepsinde kural planı vardı.

Modelin planı seçenek olarak sunulmaz:
    ayni_plan        kuralların planıyla aynı
    tablo_ayni       kuralların planıyla aynı sonuç tablosunu veriyor (soru gereksiz)
    gecerlilik       geçerlilik denetimi planı değiştiriyor ya da plan çalışmıyor
    toplanabilirlik  toplanabilir bir ölçünün ortalaması, ama komutta "ortalama" yok
    hal_eki_zaman    zaman ifadesi bulunma ekli / filtre ("mart ayında"), gruplama işareti yok, model gruplamış
    hal_eki_esik     "-den sonra / önce" eşiği var, model eşitlik filtresi yazmış ("2020 yılı")

Ortak sıralama (karar 2026-12-10, E): denetimlerden geçen model planı, (tür ihlali az, yerleşmeyen parça az, kapsam
çok: tanınan sütun / değer bağları + komuttaki sayılar) sırasıyla kuralınkinden kesin üstünse ilk olur; eşitlikte
kuralın planı ilk kalır.

Sunucu yanıt vermezse (kapalı, hata, zaman aşımı) yalnız kuralların sonucu döner.
Denetimler KademeAyarlari ile tek tek kapatılabilir (taze turda açık / kapalı karşılaştırması).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from nlu.explain import acikla
from nlu.planner import PlanSonucu, Secenek
from nlu.schema import AnalizPlani, Islem
from nlu.validator import denetle
from nlu.yerlesme import bilinmeyen_uyarisi, yerlesmeyenler
from ortak.metin import ascii_katla, tr_kucuk_harf

if TYPE_CHECKING:
    from nlu.planner import Planlayici
    from nlu.yerel_model import ModelCevabi, YerelModel

# Komutta ortalama istendi mi: açık kelime listesi (karar 2026-12-09). Önek ("ort...") Ortahisar, Ortaköy,
# ortaokul, ortak, ortanca'yı da ortalama sayıyordu. "ort." noktası _kelimeler'de düşer: "ort" ile aynıdır.
ORTALAMA_KELIMELERI = frozenset({
    "ort", "ortalama", "ortalamasi", "ortalamada", "ortalamasini", "ortalamasina", "ortalamasinin",
    "ortalamalari", "ortalamalarini", "ortalamalarina", "ortalamalarinin", "ortalamaya", "ortalamayi"})
ESIK_OPLARI = {">", ">=", "<", "<=", "arasi", "son_n_gun", "son_n_ay"}
ESITLIK_OPLARI = {"==", "yil==", "ay==", "yil_in", "ay_in", "in"}
MODEL_ETIKETI = "dil modelinin önerisi"
KURAL_ETIKETI = "kuralların planı (bir kısmı uygulanmadan)"


@dataclass
class KademeAyarlari:
    model: bool = True
    tablo_ayni: bool = True
    gecerlilik: bool = True
    toplanabilirlik: bool = True
    hal_eki: bool = True
    ortak_siralama: bool = True            # E (karar 2026-12-10): tür ihlali, sonra kapsam; eşitlikte kural


@dataclass
class Kademe:
    """Kademeli kararın kaydı (PlanSonucu.adimlar["kademe"])."""
    yol: str                               # yalniz_kural | model_ayni | model_secenek | model_ilk | model_elendi |
                                           # model_yok
    neden: str = ""
    model: ModelCevabi | None = None
    elenme: list[str] = field(default_factory=list)


def _kelimeler(komut: str) -> list[str]:
    return [ascii_katla(k) for k in re.findall(r"\w+", tr_kucuk_harf(komut))]


def ortalama_istendi(komut: str) -> bool:
    """Komutta ortalama kelimesi var mı (açık liste; "Ortahisar", "ortaokul", "ortanca" sayılmaz)."""
    return not ORTALAMA_KELIMELERI.isdisjoint(_kelimeler(komut))


def _tablo(pl: Planlayici, plan: AnalizPlani):
    from data.executor import calistir
    try:
        return calistir(pl.profil.df, plan).tablo
    except Exception:                       # noqa: BLE001 - çalışmayan plan seçenek olamaz
        return None


def elenme_nedenleri(pl: Planlayici, kural: PlanSonucu, model: AnalizPlani, komut: str,
                     ayar: KademeAyarlari | None = None) -> list[str]:
    """Modelin planı neden seçenek olarak sunulmamalı (boş liste: sunulur)."""
    from eval.metrics import tablolar_ayni, tam_plan_ayni
    ayar = ayar or KademeAyarlari()
    K = kural.plan
    if K is not None and tam_plan_ayni(K, model):
        return ["ayni_plan"]
    neden = []
    tm = _tablo(pl, model)
    if ayar.tablo_ayni and K is not None and tm is not None:
        tk = _tablo(pl, K)
        if tk is not None and tablolar_ayni(tk, tm):
            neden.append("tablo_ayni")
    if ayar.gecerlilik and (tm is None or not tam_plan_ayni(model, denetle(model, pl.roller, pl.profil))):
        neden.append("gecerlilik")
    if (ayar.toplanabilirlik and model.islem is Islem.ORTALAMA and model.olcu in pl.roller
            and not pl.roller[model.olcu].yogun
            and not ortalama_istendi(komut)):
        neden.append("toplanabilirlik")
    if ayar.hal_eki:
        ipuclari = kural.adimlar.get("rol_ipuclari", [])
        filtre = [r for r in ipuclari if r.rol == "zaman_filtresi"]
        gruplama = any(r.rol == "periyot" for r in ipuclari) or any(
            r.rol == "boyut" and r.sutun in pl.tarih_sutunlari for r in ipuclari)
        if model.zaman is not None and filtre and not gruplama:
            neden.append("hal_eki_zaman")
        if any(r.zaman is not None and r.zaman.tur == "sinir" for r in filtre):
            tarih_oplari = {f.op for f in model.filtreler if f.sutun in pl.tarih_sutunlari}
            if not (tarih_oplari & ESIK_OPLARI) and (tarih_oplari & ESITLIK_OPLARI):
                neden.append("hal_eki_esik")
    return neden


def tur_ihlali(pl: Planlayici, plan: AnalizPlani) -> int:
    """Planın sütunları rollerine aykırı kaç yerde kullanılıyor: ölçü olamayan sütun ölçü (sayım/liste dışında),
    grup olamayan ya da kimlik sütunu grup."""
    from nlu.roles import Rol
    r, n = pl.roller, 0
    if plan.islem not in (Islem.SAYIM, Islem.LISTE):
        n += sum(1 for s in (plan.olcu, plan.olcu2, *plan.ek_olculer) if s in r and not r[s].olabilir(Rol.OLCU))
    if plan.boyut in r and (r[plan.boyut].ana is Rol.KIMLIK or not r[plan.boyut].olabilir(Rol.BOYUT)):
        n += 1
    return n


def _plan_sayilari(plan: AnalizPlani) -> set[float]:
    s: set[float] = set()
    for f in plan.filtreler + (plan.pay.kosul if plan.pay is not None else []):
        for d in (f.deger if isinstance(f.deger, list) else [f.deger]):
            if isinstance(d, (int, float)) and not isinstance(d, bool):
                s.add(float(d))
    if plan.siralama is not None and plan.siralama.n:
        s.add(float(plan.siralama.n))
    return s


def kapsam(adimlar: dict, plan: AnalizPlani) -> int:
    """Kuralların tanıdığı sütun / değer bağlarından kaçı planda (adayların biri plan sütunuysa sayılır) + komuttaki
    (zaman ifadesi dışı) sayılardan kaçı planda geçiyor ("7 saatten fazla": filtre değeri)."""
    from nlu.yerlesme import plan_sutunlari
    zamanda = {i for z in adimlar.get("zamanlar", ()) or () for i in range(z.bas, z.bit)}
    sayilar = {float(x.deger) for i, x in enumerate(adimlar.get("tokenler", ()) or ())
               if x.deger is not None and i not in zamanda}
    n = len(sayilar & _plan_sayilari(plan))
    if plan.islem is Islem.LISTE:                         # liste satırları bütün sütunları gösterir
        return n + len(adimlar.get("eslesmeler", ()) or ())
    sutunlar = plan_sutunlari(plan)
    return n + sum(1 for e in adimlar.get("eslesmeler", ()) or ()
               if ({e.sutun} | {a.sutun for a in e.alternatifler}) & sutunlar)


def model_one_gecer(pl: Planlayici, kural: PlanSonucu, model: AnalizPlani) -> bool:
    """Ortak sıralama (E): (tür ihlali az, yerleşmeyen parça az, kapsam çok) sırasıyla modelin planı kesin
    üstünse öne geçer; eşitlikte kuralın planı ilk kalır."""
    a = kural.adimlar
    kimlik, zaman, tarih = pl._kimlik_sutunlari(), pl._zaman_sutunlari(), bool(pl.tarih_sutunlari)

    def anahtar(plan):
        return (tur_ihlali(pl, plan), len(yerlesmeyenler(a["tokenler"], a, plan, kimlik, zaman, tarih)),
                -kapsam(a, plan))
    return anahtar(model) < anahtar(kural.plan)


def modele_gider(kural: PlanSonucu) -> bool:
    """Kapsam reddi (veri değiştirme, tahmin, şemanın ifade edemediği yapı) modele gitmez: model de bir plan
    uydurur ("satışları sil" -> toplam satış)."""
    if "kapsam" in kural.adimlar or kural.plan is None:   # plan yok: anlaşılmadı / kısmen anlaşıldı
        return False
    return bool(kural.aciklanamayan)


class KademeliPlanlayici:
    """Planlayici ile aynı arayüz: planla(komut) -> PlanSonucu."""

    def __init__(self, pl: Planlayici, model: YerelModel | None = None, ayar: KademeAyarlari | None = None,
                 tablo_adi: str = "") -> None:
        self.pl, self.model, self.ayar, self.tablo_adi = pl, model, ayar or KademeAyarlari(), tablo_adi
        self._sema = None

    def __getattr__(self, ad):                 # profil, sozluk, roller...: kuralların planlayıcısından
        if ad == "pl":
            raise AttributeError(ad)
        return getattr(self.pl, ad)

    def planla(self, komut: str) -> PlanSonucu:
        """Kurallar, gerekirse model; en sonda uygulanamayan parça eşiği (Planlayici.son_karar)."""
        return self.pl.son_karar(self._planla(komut))

    def _planla(self, komut: str) -> PlanSonucu:
        kural = self.pl.planla(komut, son_karar=False)
        if not (self.ayar.model and self.model is not None and modele_gider(kural)):
            kural.adimlar["kademe"] = Kademe("yalniz_kural")
            return kural
        from nlu.yerel_model import anilma_sirasi, bicim_duzelt, cevap_semasi, istem_sec
        if self._sema is None:
            self._sema = cevap_semasi(self.pl)
        girdi = istem_sec(self.model)              # LoRA yüklüyse kısa istem, değilse uzun (zengin)
        komut = kural.adimlar.get("ilk_istek", komut)   # iki istekte modele de yalnız ilk istek gider
        cevap = self.model.plan_uret(girdi(self.pl, komut, self.tablo_adi), self._sema)
        if cevap.plan is None:              # sunucu yok / hata: yalnız kurallar
            kural.adimlar["kademe"] = Kademe("model_ret" if getattr(cevap, "ret", "") else "model_yok", cevap.hata, cevap)
            return kural
        plan = bicim_duzelt(cevap.plan, anilma_sirasi(self.pl, komut), self.pl.tarih_sutunlari)
        plan = self.pl._bitir(plan, None)
        elenme = elenme_nedenleri(self.pl, kural, plan, komut, self.ayar)
        bilinmeyen = bilinmeyen_uyarisi(kural.adimlar.get("bilinmeyen", []))
        if bilinmeyen and kural.plan is not None and ({"ayni_plan", "tablo_ayni"} & set(elenme)):
            # Model eşdeğer planı (aynı plan ya da aynı sonuç tablosu) bulduysa bilinmeyen kelime planı
            # etkilememiştir: uyarı değil, sonucun altında not olur (karar 2026-12-09, seçenek b; bilgi
            # kaybolmaz). Farklıysa ya da model yoksa uyarı kalır.
            kural.plan.uyarilar = [u for u in kural.plan.uyarilar if u != bilinmeyen]
            kural.notlar.append(bilinmeyen)
        elif bilinmeyen and bilinmeyen not in plan.uyarilar:
            plan.uyarilar.append(bilinmeyen)          # model planı ilk ya da seçenek olursa uyarıyı o da taşır
        if kural.adimlar.get("esik_asildi") and not elenme:
            # D (karar 2026-12-10): kuralların çoğunu bağlayamadığı komutta denetimlerden geçen model planı ilk
            # (bilinmeyen kelime uyarısıyla), kuralların planı seçenek
            kural.adimlar["kademe"] = Kademe("model_ilk", "esik", cevap)
            eksik = Secenek(KURAL_ETIKETI, kural.plan, acikla(kural.plan))
            return replace(kural, plan=plan, aciklama=acikla(plan), alternatifler=[eksik] + kural.alternatifler)
        if elenme:
            kural.adimlar["kademe"] = Kademe("model_ayni" if elenme == ["ayni_plan"] else "model_elendi",
                                             ", ".join(elenme), cevap, elenme)
            return kural
        if kural.adimlar.get("yerlesmeyen") and not yerlesmeyenler(
                kural.adimlar["tokenler"], kural.adimlar, plan, self.pl._kimlik_sutunlari(),
                self.pl._zaman_sutunlari(), bool(self.pl.tarih_sutunlari)):
            # Kurallar tanıdığı bir parçayı plana koyamadı, model koydu (karar 2026-12-09): modelin planı ilk,
            # kuralların eksik planı (uyarısıyla) seçenek
            kural.adimlar["kademe"] = Kademe("model_ilk", "", cevap)
            eksik = Secenek(KURAL_ETIKETI, kural.plan, acikla(kural.plan))
            return replace(kural, plan=plan, aciklama=acikla(plan), alternatifler=[eksik] + kural.alternatifler)
        if self.ayar.ortak_siralama and model_one_gecer(self.pl, kural, plan):
            kural.adimlar["kademe"] = Kademe("model_ilk", "ortak_siralama", cevap)
            eksik = Secenek(KURAL_ETIKETI, kural.plan, acikla(kural.plan))
            return replace(kural, plan=plan, aciklama=acikla(plan), alternatifler=[eksik] + kural.alternatifler)
        secenek = Secenek(MODEL_ETIKETI, plan, acikla(plan))
        kural.adimlar["kademe"] = Kademe("model_secenek", "", cevap)
        return replace(kural, alternatifler=[secenek] + kural.alternatifler)
