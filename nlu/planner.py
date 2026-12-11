"""Komut anlama hattını birleştirir: komut + veri profili -> AnalizPlani (Faz 1f).

    normalize (1a) -> sütun eşleştirme (1b) -> zaman ifadeleri -> hâl eki rolleri (1c) -> işlem (1e)
    -> plan kurma (burada) -> geçerlilik denetimi (validator) -> grafik seçimi (viz) -> açıklama (explain)

Plan kurma: her rol için en yüksek puanlı ipucu seçilir (eşitlikte komutta önce geçen). Seçilmeyen ama
anlamlı yorumlar "Bunu mu demek istediniz?" seçenekleri olarak döner (İG-12).

Kararlar (Faz 1f):
    1a  birden çok tarih sütunu: komutta adı geçen; geçmiyorsa ilki, diğerleri seçenek
    2a  mantıksız plan otomatik düzeltilir + uyarı (nlu/validator.py)
    3a  komut anlaşılmazsa plan yok: "Komutu anlayamadım" + veriye göre örnek komutlar
    4a  tarih sütunu yoksa "yıllık / yıllara göre": sayısal Yıl sütunu boyut olur (grafik çizgi)

Her bileşen ablasyon için ayrı ayrı kapatılabilir (Ayarlar).
"""
from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from datetime import date
from typing import TYPE_CHECKING, Any

from nlu.aciklama import aciklanamayan
from nlu.iki_istek import UYARI as IKI_ISTEK_UYARISI
from nlu.iki_istek import metni_bol as iki_istek_bol
from nlu.iki_istek import sinir as iki_istek_siniri
from nlu.yerlesme import (bilinmeyen_uyarisi, kapsananlar, kismi_uyari_mi, yerlesmeyen_uyarisi,
                          yerlesmeyenler)
from nlu.case_roles import (
    BOYUT, DEGER_FILTRESI, KARSILASTIRMA, OLCU, PERIYOT_ROLU, ZAMAN_FILTRESI, RolIpucu,
    olcu_sutunlari, rolleri_cikar,
)
from nlu.column_matcher import Aday, Eslesme, Kanit, eslestir, komsu_ile_coz
from nlu.deger_parcalari import EN_UZUN_DIZI, DegerDizini
from nlu.explain import acikla
from nlu.icerme import icermeleri_bul
from nlu.icerme import kapsanan as icerme_kapsanan
from nlu.intent import Niyet, niyet_bul, sayim_kelimesi_mi
from nlu.kapsam import kapsam_disi, kismen_desteksiz, ozel_adlar
from nlu.normalizer import normalize
from nlu.roles import Rol, SutunRolu, rolleri_belirle
from nlu.schema import AnalizPlani, Filtre, Grafik, Islem, Periyot, Siralama, Zaman
from nlu.sozluk import KAYNAKLAR, veri_sozlugu
from nlu.stemmer import BULUNMA, CIKMA, ILGI, YONELME
from nlu.validator import OLCU_GEREKEN, denetle
from nlu.zaman import zaman_ifadeleri
from ortak.metin import ascii_katla, tr_kucuk_harf
from viz.chart_selector import grafik_sec

if TYPE_CHECKING:
    from data.profiler import VeriProfili
    from nlu.anlam import AnlamModeli
    from nlu.anlamlandirma import Anlamlandirma

@lru_cache(maxsize=1)
def yon_kelimeleri() -> dict[str, list[str]]:
    """Grup 3: kaynak / hedef sütun adı parçaları ve "her iki yön" ifadeleri (resources/yon.json)."""
    return json.loads((KAYNAKLAR / "yon.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def olaylar() -> dict[str, dict[str, tuple[str, ...]]]:
    """resources/olaylar.json: olay -> {komut kalıpları, tarih sütunu ad parçaları} (D9)."""
    veri = json.loads((KAYNAKLAR / "olaylar.json").read_text(encoding="utf-8"))
    olaylar_ = {o: {k: tuple(v) for k, v in d.items()} for o, d in veri["olaylar"].items()}
    olaylar_["_yonelmeli"] = {"komut": tuple(veri.get("yonelmeli_baska_anlam", ())), "sutun": ()}
    return olaylar_


P_OLUMSUZ_FIIL = 0.7
P_YER_KURUM = 0.6
P_DEGER_PARCASI = 0.85             # Grup 2: değerin bir kısmı ("doğalgaz" -> "Doğalgaz (Kombi)"); tam değer 1.0
# KeNet'te işletmenin BİRİMİ olarak geçen, yer sütunu adlarında sık kelimeler (veri kümesine özgü değil)
BIRIM_KELIMELERI = frozenset({"sube", "ofis", "depo", "birim", "merkez", "bayi", "magaza", "nokta"})


@lru_cache(maxsize=1)
def yer_kurum_adlari() -> frozenset[str]:
    """resources/yer_kurum.txt (KeNet'ten üretildi: python -m eval.anlam.yer_kurum_uret)."""
    satirlar = (KAYNAKLAR / "yer_kurum.txt").read_text(encoding="utf-8").splitlines()
    return frozenset(s.strip() for s in satirlar if s.strip() and not s.startswith("#"))
GRUPLAMA_KANITLARI = {"yönelme eki + göre", "göre (yönelme eki yok)", "bazında"}   # nlu/case_roles.py
DEGER_KUMESI_SINIRI = 50          # "10. sınıflar": sayısal boyut sütununun en çok bu kadar değeri tutulur (D7)
# olumsuz sıfat-fiil: edilmeyen, edilmemiş, gelmeyen, ulaştırılamamış, satılmadı (yazılış, ascii)
OLUMSUZ_FIIL = re.compile(r"(m[ae](y[ae]n|mis|dik|di|z)|[ae]m[ae](y[ae]n|mis|di|dik))(l[ae]r)?([ia]n|[ui]n|i|ı)?$")
_PERIYOT_ADI = {"gun": "günlük", "hafta": "haftalık", "ay": "aylık", "ceyrek": "çeyreklik", "yil": "yıllık"}


RED_ESIGI = 3   # karar 2026-12-07: maliyet ölçütü (yanlış 2, gereksiz red 1), kademeli sistem, elle + kullanıcı.
                # Geliştirme kümesinde neredeyse etkisiz: eşiksiz maliyet 34, ≤3 33 (fark tek komut)


@dataclass
class Ayarlar:
    normalizasyon: bool = True        # (ablasyonu Faz 2'de: ek ayırmasız eşleştirme = B2)
    hal_eki_rolleri: bool = True      # Katkı 1 (nlu/case_roles.py)
    rol_tespiti: bool = True          # Faz 1d ad ipuçları (nlu/roles.py)
    gecerlilik_denetimi: bool = True  # nlu/validator.py
    anlam: bool = False               # anlam modeli (nlu/anlam.py). Kapalı (karar 2026-12-07): eşik ve ölçümler
                                      # böyle yapıldı, ölçülen ve sunulan sistem aynı; açık hâli taze turda
                                      # önceden ilan edilmiş ablasyon (DONDURMA.md)
    ingilizce_sozluk: bool = True     # resources/ingilizce.json: İngilizce sütun adlarının Türkçesi (D4)
    sutun_anlamlandirma: bool = True  # Ö1 (nlu/anlamlandirma.py): modelin verdiği Türkçe karşılıklar (verilirse)
    iki_istek_korumasi: bool = True   # nlu/iki_istek.py: "… göster ve … listele" ikinci istek ilk plana karışmaz
    kapsam_denetimi: bool = True      # nlu/kapsam.py: veri değiştirme ve tahmin istekleri; bilinmeyen özel ad (D6)
    siniflandirici: bool = True       # nlu/siniflandirici.py: kural işlem bulamazsa öğrenilmiş tahmin (melez yol)
    yalniz_siniflandirici: bool = False  # B3: işlemi her zaman sınıflandırıcı belirler
    red_esigi: int | None = RED_ESIGI  # Grup 5 katman 1: açıklanamayan kelime bu sayıyı geçerse kısmen anlaşıldı
                                      # (None: kapalı, eşik eğrisi için). Sabit 3: maliyet ölçütüyle seçildi,
                                      # dondurmayla sabitlendi (ROADMAP, DONDURMA.md)


TARIH_ETIKETI = "tarih sütunu: "
GORUNUM_SAYIM, GORUNUM_TOPLAM = "Satır sayısına göre gör", "Toplamına göre gör"


@dataclass
class Secenek:
    etiket: str                       # "ortalama", "ölçü: Satış Adedi", "tarih sütunu: Taburcu Tarihi"
    plan: AnalizPlani
    aciklama: str


@dataclass
class PlanSonucu:
    plan: AnalizPlani | None          # anlaşılmadıysa None (Karar 3a)
    aciklama: str = ""
    alternatifler: list[Secenek] = field(default_factory=list)
    anlasilmadi: bool = False
    mesaj: str = ""                   # anlaşılmadıysa kullanıcıya gösterilecek metin
    kismi_plan: AnalizPlani | None = None   # kısmen anlaşıldıysa anlaşılan kısmın planı (Grup 5): kendiliğinden
                                            # çalıştırılmaz; istenirse "sorunun tamamı değil" uyarısıyla gösterilir
    anlasilmayan_kisim: str = ""            # "aynı yaştaki"
    gorunumler: list[Secenek] = field(default_factory=list)   # sonucun altında tek tıklık başka görünüm; soru
                                            # değildir ("Satır sayısına göre gör"; karar 2026-12-07, Karar 1b)
    adimlar: dict[str, Any] = field(default_factory=dict)   # ara sonuçlar (CLI ve hata analizi)
    notlar: list[str] = field(default_factory=list)   # sonucun altında küçük not; uyarı değildir, ölçümde uyarı
                                                      # sayılmaz (ör. model aynı planı bulunca "Tanımadığım kelime")

    @property
    def aciklanamayan(self) -> list[str]:
        """Kuralların açıklayamadığı kelimeler (nlu/aciklama.py): soru / model / reddetme kararının girdisi."""
        return self.adimlar.get("aciklanamayan", [])


class Planlayici:
    """Bir veri kümesi için bir kez kurulur (sözlük, sütun rolleri), her komut için planla() çağrılır."""

    def __init__(self, profil: VeriProfili, ayarlar: Ayarlar | None = None, anlam: AnlamModeli | None = None,
                 bugun: date | None = None, anlamlandirma: Anlamlandirma | None = None) -> None:
        self.profil = profil
        self._metinler: dict[str, list[tuple[str, str]]] | None = None
        self.ayarlar = ayarlar or Ayarlar()
        self.anlam = anlam if self.ayarlar.anlam else None
        self.bugun = bugun
        self.anlamlandirma = anlamlandirma if self.ayarlar.sutun_anlamlandirma else None
        self.sozluk = veri_sozlugu(profil, ingilizce=self.ayarlar.ingilizce_sozluk, karsiliklar=self.anlamlandirma)
        self.roller: dict[str, SutunRolu] = rolleri_belirle(profil.sutunlar, self.ayarlar.rol_tespiti)
        self.olculer = olcu_sutunlari(self.roller)
        self.tarih_sutunlari = [ad for ad, r in self.roller.items()
                                if r.ana is Rol.ZAMAN and profil.sutunlar[ad].tip == "tarih"]
        self.deger_kumeleri = self._deger_kumeleri()
        self.yer_sutunlari = self._yer_sutunlari()
        self.yon_sutunlari = self._yon_sutunlari()      # Grup 3: {sütun: ("kaynak"|"hedef", eş sütun)}
        self.tarih_tercihi: str | None = None           # kullanıcının bu tabloda seçtiği tarih sütunu (2026-12-07)
        self._deger_dizini: DegerDizini | None = None
        self._icerme: dict[str, list[str]] | None = None

    # ------------------------------------------------------------------
    def secenek_secildi(self, secenek: Secenek) -> None:
        """Kullanıcı bir seçeneği seçti. Tarih sütunu seçimi bu tablo için hatırlanır: aynı soru bir daha
        sorulmaz (karar 2026-12-07). Planlayıcı tabloya bağlıdır; başka tabloda tercih yoktur."""
        if secenek.etiket.startswith(TARIH_ETIKETI):
            self.tarih_sutunu_sec(secenek.etiket[len(TARIH_ETIKETI):])

    def tarih_sutunu_sec(self, sutun: str | None) -> None:
        if sutun is not None and sutun not in self.tarih_sutunlari:
            raise ValueError(f"{sutun} bu tablonun bir tarih sütunu değil")
        self.tarih_tercihi = sutun

    def planla(self, komut: str, son_karar: bool = True) -> PlanSonucu:
        """Hiçbir komutta çökmez (D11): beklenmeyen bir hata 'anlaşılamadı' olarak döner, adimlar['hata']'da
        saklanır (hata analizi için). son_karar=False: kademeli yol, eşik kararı modelden sonra verilir."""
        try:
            sonuc = self._planla(komut, esik_ertele=not son_karar)
            return self.son_karar(sonuc) if son_karar else sonuc
        except Exception as hata:                           # noqa: BLE001 - kullanıcıya çökme gösterilmez
            return PlanSonucu(None, anlasilmadi=True, mesaj=self._anlasilmadi_mesaji(),
                              adimlar={"hata": f"{type(hata).__name__}: {hata}"})

    def _planla(self, komut: str, esik_ertele: bool = False) -> PlanSonucu:
        """esik_ertele (kademeli yol, karar 2026-12-10 D): bilinmeyen kelime eşiği aşılsa da komutta tabloya
        bağlanan bir şey varsa plan döner (adimlar["esik_asildi"]); model sorulur, karar son_karar'da."""
        self._esik_ertele = esik_ertele
        t = normalize(komut, self.sozluk).tokenler
        es = komsu_ile_coz(eslestir(t, self.sozluk, self.anlam))
        es = [e for e in es if not sayim_kelimesi_mi(e, t, es)]       # "kayıt sayısı": sütun değil (1e, 3a)
        zs = zaman_ifadeleri(t, self.bugun)
        es, zs = self._deger_parcasi_bagla(t, es, zs)                                # Grup 2
        es = self._yon_bagla(t, es)                                                  # Grup 3
        es = sorted(es + self._yer_kurum_bagla(t, es, zs), key=lambda e: e.bas)     # 1. grup, kural D
        # K5: "adında X geçen", "X içeren": kalıbın kelimeleri değer / sütun / zaman olarak bağlanmaz
        icermeler = icermeleri_bul(t, es, self._icerme_dizini())
        if icermeler:
            kalip = icerme_kapsanan(icermeler)
            es = [e for e in es if kalip.isdisjoint(range(e.bas, e.bit))]
            zs = [z for z in zs if kalip.isdisjoint(range(z.bas, z.bit))]
        # İki ayrı istek (karar 2026-12-09): ilk plan yalnız "ve"den önceki kısımdan, ikincisi uyarıyla bildirilir
        if self.ayarlar.iki_istek_korumasi and (i := iki_istek_siniri(t, es, set(self.olculer))) is not None:
            if (parcalar := iki_istek_bol(komut, t, i)) is not None:
                return self._iki_istek(*parcalar)
        ad_filtreleri: list[Filtre] = []
        ad_uyarilari: list[str] = []
        if self.ayarlar.kapsam_denetimi:                   # D6: veri değiştirme / tahmin yanıtlanmaz
            red = kapsam_disi(t, es)
            if red is not None:
                return PlanSonucu(None, anlasilmadi=True, mesaj=red.mesaj,
                                  adimlar={"eslesmeler": es, "zamanlar": zs, "kapsam": red})
            ad_filtreleri, ad_uyarilari = self._ozel_adlar(komut, t, es, zs, icerme_kapsanan(icermeler))
        ad_filtreleri = [c.filtre for c in icermeler] + ad_filtreleri
        kismi = (kismen_desteksiz(t, es, len(self.tarih_sutunlari),
                                  {a for a, r in self.roller.items() if r.ana in (Rol.BOYUT, Rol.KIMLIK)},
                                  bool(self.yon_sutunlari))
                 if self.ayarlar.kapsam_denetimi else None)
        ip = rolleri_cikar(t, es, zs, self.roller, ekler_kullanilsin=self.ayarlar.hal_eki_rolleri,
                           deger_kumeleri=self.deger_kumeleri)
        n = niyet_bul(t, es, ip, zs, self.olculer, {ad for ad, r in self.roller.items() if r.yogun},
                      sutun_adlari=self.profil.sutunlar)
        adimlar = {"eslesmeler": es, "zamanlar": zs, "rol_ipuclari": ip, "niyet": n, "icermeler": icermeler}
        adimlar["aciklanamayan"] = [k.yuzey for k in aciklanamayan(t, adimlar)]

        if not ip and not ad_filtreleri and n.kaynak == "varsayilan" and n.siralama is None:
            return PlanSonucu(None, anlasilmadi=True, mesaj=self._anlasilmadi_mesaji(), adimlar=adimlar)
        n = self._siniflandir(komut, n)
        adimlar["niyet"] = n
        if n.kaynak == "varsayilan" and n.islem is Islem.SAYIM and len(self.olculer) == 1:
            # İşlem ve ölçü söylenmedi ama tabloda tek ölçü var ("en çok ziyaret edilen 5 müze" -> Değer):
            # Karar 1b gibi seçenekli toplam; ölçü, tek ölçü kuralıyla bağlanır (Karar 4a)
            n = replace(n, islem=Islem.TOPLAM, belirsiz=True, alternatifler=[Islem.ORTALAMA, Islem.SAYIM],
                        kanit="işlem belirtilmedi: tablodaki tek ölçünün toplamı alındı, seçenekler sunuluyor")
            adimlar["niyet"] = n
        elif n.kac_genel_olcu and not any(r.rol == OLCU for r in ip):
            # "2023'te kaç kişi ziyaret etti": satırlar müze-yıl, kişi sayısı Değer sütununda (D5)
            n = replace(n, islem=Islem.TOPLAM, belirsiz=True, alternatifler=[Islem.SAYIM],
                        kanit=f"'kaç' + kişi/adet: tablodaki tek ölçü ({next(iter(self.olculer))}) toplandı")
            adimlar["niyet"] = n

        kurulum = _Kurulum(self, t, es, ip, n, ad_filtreleri, ad_uyarilari)
        plan, secenekler = kurulum.kur()
        sonuc_plan = self._bitir(plan, n.istenen_grafik)
        adimlar["aciklanamayan"] = [k.yuzey for k in aciklanamayan(t, adimlar, sonuc_plan)]
        # Tanınıp plana yerleşmeyen parça açıklanamamış sayılır (karar 2026-12-09): komut modele gider, model de
        # yerleştiremezse plan "şu kısmı uygulayamadım" uyarısıyla kısmi cevaptır. Hiçbir kelime sessizce atlanmaz.
        adimlar["tokenler"] = t
        adimlar["yerlesmeyen"] = yerlesmeyenler(t, adimlar, sonuc_plan, self._kimlik_sutunlari(),
                                                self._zaman_sutunlari(), bool(self.tarih_sutunlari))
        icinde = {id(t[i]) for i in kapsananlar(adimlar["yerlesmeyen"])}
        bilinmeyen = [k.yuzey for k in aciklanamayan(t, adimlar, sonuc_plan) if id(k) not in icinde]
        adimlar["aciklanamayan"] = bilinmeyen + [y.ifade for y in adimlar["yerlesmeyen"]]
        alternatifler = []
        gorulen = {sonuc_plan.to_json()}
        for etiket, p in secenekler:
            p = self._bitir(p, n.istenen_grafik)
            if p.to_json() not in gorulen:
                gorulen.add(p.to_json())
                alternatifler.append(Secenek(etiket, p, acikla(p)))
        gorunumler = []
        for etiket, p in kurulum.gorunumler:
            p = self._bitir(p, n.istenen_grafik)
            if p.to_json() not in gorulen:
                gorulen.add(p.to_json())
                gorunumler.append(Secenek(etiket, p, acikla(p)))
        if kismi is not None:
            adimlar["kapsam"] = kismi
            return self._kismen(sonuc_plan, kismi.kanit, kismi.mesaj, adimlar)
        # Eşik (karar 2026-12-09): "kısmen anlaşıldı"ya yalnız BİLİNMEYEN kelimeler sayılır ("komutun çoğunu
        # anlamıyorum"). Tanınıp yerleşmeyen parçalar yalnız modeli tetikler; model denendikten sonra hâlâ eşikten
        # fazla parça uygulanamıyorsa son_karar "kısmen anlaşıldı" der.
        adimlar["bilinmeyen"] = bilinmeyen
        esik = self.ayarlar.red_esigi
        if esik is not None and len(bilinmeyen) > esik and self._esik_ertele and es:
            adimlar["esik_asildi"] = True                  # D: model denensin ("asdfgh" gibi bağsız komut değil)
        elif esik is not None and len(bilinmeyen) > esik:
            kelimeler = ", ".join(f"'{k}'" for k in bilinmeyen)
            return self._kismen(sonuc_plan, " ".join(bilinmeyen),
                                f"{kelimeler} kelimelerini tabloya bağlayamadım", adimlar)
        for uyari in (yerlesmeyen_uyarisi(adimlar["yerlesmeyen"]), bilinmeyen_uyarisi(bilinmeyen)):
            if uyari:
                sonuc_plan.uyarilar.append(uyari)
        return PlanSonucu(sonuc_plan, acikla(sonuc_plan), alternatifler, adimlar=adimlar, gorunumler=gorunumler)

    def _iki_istek(self, ilk: str, ikinci: str) -> PlanSonucu:
        """İlk istek normal hattan; ikinci isteğin hiçbir parçası plana girmez, uyarıyla bildirilir."""
        sonuc = self._planla(ilk, self._esik_ertele)
        uyari = IKI_ISTEK_UYARISI.format(ikinci)
        sonuc.adimlar["ilk_istek"], sonuc.adimlar["ikinci_istek"] = ilk, ikinci
        if sonuc.plan is not None:
            sonuc.plan.uyarilar.append(uyari)
        else:
            sonuc.mesaj = f"{sonuc.mesaj}\n\n{uyari}" if sonuc.mesaj else uyari
        return sonuc

    def son_karar(self, sonuc: PlanSonucu) -> PlanSonucu:
        """Uygulanamayan parça sayısı eşiği geçerse kısmi cevap yerine "kısmen anlaşıldı" (karar 2026-12-09).
        Kademeli yolda modelden SONRA çağrılır: model parçaları yerleştirdiyse (model_ilk) kalan parça yoktur."""
        esik = self.ayarlar.red_esigi
        a = sonuc.adimlar
        if sonuc.plan is None or esik is None or "yerlesmeyen" not in a:
            return sonuc
        kademe = a.get("kademe")
        kalan = [] if kademe is not None and kademe.yol == "model_ilk" else [y.ifade for y in a["yerlesmeyen"]]
        # D (karar 2026-12-10): eşik aşılmışken model planı ilk koyduysa ya da kuralınkini doğruladıysa (aynı plan
        # / aynı sonuç tablosu) bilinmeyen kelimeler kısmen kararına sayılmaz (uyarı planda kalır)
        onay = kademe is not None and (kademe.yol in ("model_ilk", "model_ayni")
                                       or (kademe.yol == "model_elendi" and "tablo_ayni" in kademe.elenme))
        bilinmeyen = [] if a.get("esik_asildi") and onay else a.get("bilinmeyen", [])
        parcalar = kalan + bilinmeyen
        if len(parcalar) <= esik:
            return sonuc
        kural_plani = sonuc.plan
        kural_plani.uyarilar = [u for u in kural_plani.uyarilar if not kismi_uyari_mi(u)]
        return self._kismen(kural_plani, " ".join(parcalar),
                            ", ".join(f"'{k}'" for k in parcalar) + " kısımlarını uygulayamadım", a)

    def _kismen(self, plan: AnalizPlani, kisim: str, neden: str, adimlar: dict) -> PlanSonucu:
        """Kısmen anlaşıldı (Grup 5, karar 1a): anlaşılan kısmın planı çalıştırılmaz, yalnız istenirse gösterilir.
        Anlaşılan kısım boşsa (filtresiz, sıralamasız satır listesi: bütün tablo) kısmi sonuç sunulmaz,
        "anlayamadım" ve örnek komutlar gösterilir (karar 2026-12-07)."""
        if plan.islem is Islem.LISTE and not plan.filtreler and not plan.siralama:   # listede boyut kullanılmaz
            return PlanSonucu(None, anlasilmadi=True, anlasilmayan_kisim=kisim, adimlar=adimlar,
                              mesaj=f"{neden[0].upper()}{neden[1:]}.\n\n{self._anlasilmadi_mesaji()}")
        mesaj = (f"Şunu anladım: {acikla(plan)}\n\nAma {neden}. Bu yüzden sonucu göstermiyorum; anladığım kısmın "
                 "sonucu sorunuzun tamamı olmaz.")
        return PlanSonucu(None, anlasilmadi=True, mesaj=mesaj, kismi_plan=plan, anlasilmayan_kisim=kisim,
                          adimlar=adimlar)

    # ------------------------------------------------------------------
    def _bitir(self, plan: AnalizPlani, istenen: Grafik | None) -> AnalizPlani:
        """Geçerlilik denetimi + grafik seçimi."""
        if self.ayarlar.gecerlilik_denetimi:
            plan = denetle(plan, self.roller, self.profil)
        kategori = self.profil.sutunlar[plan.boyut].benzersiz_sayi if plan.boyut in self.profil.sutunlar else None
        plan.grafik, uyari = grafik_sec(plan, self.roller, kategori, istenen)
        if uyari:
            plan.uyarilar.append(uyari)
        return plan

    def _kimlik_sutunlari(self) -> set[str]:
        return {a for a, r in self.roller.items() if r.ana is Rol.KIMLIK}

    def _zaman_sutunlari(self) -> set[str]:
        return set(self.tarih_sutunlari) | {a for a, r in self.roller.items()
                                            if r.ana is Rol.ZAMAN or Rol.ZAMAN in r.yanlar}

    # --- 1. grup, kural D: yer / kurum adı -> tablonun yer sütunu ---------
    def _yer_sutunlari(self) -> list[str]:
        """Adı bir yer, kurum ya da işletme birimi olan kategorik sütunlar: şube, mağaza, firma, klinik, bayi."""
        yer = yer_kurum_adlari() | BIRIM_KELIMELERI
        sonuc = []
        for ad, r in self.roller.items():
            if r.ana is not Rol.BOYUT or self.profil.sutunlar[ad].tip != "metin":
                continue
            kelimeler = [k for k in re.split(r"[^a-z]+", ascii_katla(tr_kucuk_harf(ad))) if len(k) >= 2]
            if any(k in yer or any(k.startswith(y) for y in BIRIM_KELIMELERI) for k in kelimeler):
                sonuc.append(ad)
        return sonuc

    def _yon_sutunlari(self) -> dict[str, tuple[str, str]]:
        """Grup 3: değerleri örtüşen iki metin sütunu, adları kaynak / hedef söylüyorsa bir yön çiftidir
        (cikis_sehri / varis_sehri). Yön sütun adından çıkar (resources/yon.json)."""
        yon = yon_kelimeleri()
        metin = [ad for ad, sp in self.profil.sutunlar.items()
                 if sp.tip == "metin" and self.roller[ad].ana is Rol.BOYUT and sp.benzersiz_sayi <= 1000]

        def yonu(ad: str) -> str | None:
            kelimeler = [k for k in re.split(r"[^a-z]+", ascii_katla(tr_kucuk_harf(
                re.sub(r"([a-z])([A-Z])", r"\1 \2", ad)))) if k]
            for tur in ("kaynak", "hedef"):
                if any(k == p or (len(p) >= 4 and k.startswith(p)) for k in kelimeler for p in yon[tur]):
                    return tur
            return None

        degerler = {ad: set(self.profil.df[ad].dropna().astype(str)) for ad in metin}
        sonuc: dict[str, tuple[str, str]] = {}
        for a in metin:
            for b in metin:
                if a >= b or yonu(a) is None or yonu(b) is None or yonu(a) == yonu(b):
                    continue
                ortak = degerler[a] & degerler[b]
                if ortak and len(ortak) >= min(len(degerler[a]), len(degerler[b])) / 2:
                    sonuc[a], sonuc[b] = (yonu(a), b), (yonu(b), a)
        return sonuc

    def _yon_bagla(self, t, es) -> list[Eslesme]:
        """Grup 3, hâl eki: iki yön sütununda da geçen bir değerin sütununu ek seçer. "-dan/-den" kaynak,
        "-a/-e" hedef ("İstanbul'dan Trabzon'a"); "X-Y arası" X kaynak, Y hedef (ters yön seçenek, kur()).
        Bulunma ("Trabzon'daki") ve eksiz değer yön söylemez: bugünkü gibi belirsiz kalır."""
        if not self.yon_sutunlari:
            return es

        def yonlu(e: Eslesme, tur: str) -> Eslesme:
            for a in [e.secilen, *e.alternatifler]:
                if a.deger is not None and self.yon_sutunlari.get(a.sutun, ("",))[0] == tur:
                    digerleri = [x for x in [e.secilen, *e.alternatifler] if x is not a]
                    kanit = Kanit("yon", a.puan, f"{'-dan/-den: kaynak' if tur == 'kaynak' else '-a/-e: hedef'}")
                    return replace(e, secilen=replace(a, kanitlar=(*a.kanitlar, kanit)), alternatifler=digerleri,
                                   belirsiz=False)
            return e

        sonuc = list(es)
        for k, e in enumerate(sonuc):
            if e.deger is None or not any(a.sutun in self.yon_sutunlari for a in [e.secilen, *e.alternatifler]):
                continue
            hal = next((x.tur for x in reversed(e.ekler) if x.tur in (CIKMA, YONELME, BULUNMA, ILGI)), None)
            if hal == CIKMA:
                sonuc[k] = yonlu(e, "kaynak")
            elif hal == YONELME:
                sonuc[k] = yonlu(e, "hedef")
        # "X-Y arası / arasında": X kaynak, Y hedef
        for k in range(len(sonuc) - 1):
            x, y = sonuc[k], sonuc[k + 1]
            if (x.deger is not None and y.deger is not None and y.bas == x.bit + 1 and t[x.bit].tur == "isaret"
                    and y.bit < len(t) and ascii_katla(t[y.bit].kok).startswith("ara")):
                sonuc[k], sonuc[k + 1] = yonlu(x, "kaynak"), yonlu(y, "hedef")
        return sonuc

    def _yer_kurum_bagla(self, t, es, zs) -> list[Eslesme]:
        """Hiçbir sütuna bağlanmamış bir yer/kurum adını ("en ucuz kafe", "en çok satan pastane") tablonun yer
        sütununa bağlar. Kelimenin yer/kurum adı olduğunu KeNet söyler (resources/yer_kurum.txt); hangi sütun
        olduğunu veri: adı yer/kurum olan kategorik sütun. Tahmin değil, belirsiz eşleşmedir: diğer kategorik
        sütunlar seçenek olarak kalır. Yer sütunu yoksa bağlanmaz (kullanıcıya sorulur)."""
        if not self.yer_sutunlari:
            return []
        dolu = {i for x in list(es) + list(zs) for i in range(x.bas, x.bit)}
        if any(e.sutun in self.yer_sutunlari and e.deger is None for e in es):
            return []                                   # yer sütunu zaten anıldı ("şube")
        yer = yer_kurum_adlari()
        digerleri = [ad for ad, r in self.roller.items() if r.ana is Rol.BOYUT
                     and self.profil.sutunlar[ad].tip == "metin" and ad not in self.yer_sutunlari]
        sonuc = []
        for i, k in enumerate(t):
            if i in dolu or k.tur != "kelime" or ascii_katla(k.kok) not in yer:
                continue
            if ILGI in k.ek_turleri:
                continue                                # "okulun öğretmeni": tamlayan, hedef ad değil
            bit = i + 1                                 # "kargo şirketi": art arda yer adları tek ifade
            while (bit < len(t) and bit not in dolu and t[bit].tur == "kelime"
                   and (ascii_katla(t[bit].kok) in yer | BIRIM_KELIMELERI or ascii_katla(t[bit].kok) == "sirket")):
                bit += 1
            ifade = " ".join(x.yuzey for x in t[i:bit])
            kanit = Kanit("yer_kurum", P_YER_KURUM,
                          f"'{ifade}' bir yer/kurum adı (KeNet); tablodaki yer sütunu: {self.yer_sutunlari[0]}")
            adaylar = [Aday(s, None, P_YER_KURUM, (kanit,)) for s in self.yer_sutunlari + digerleri]
            sonuc.append(Eslesme(i, bit, ifade, t[bit - 1].ekler, adaylar[0], adaylar[1:],
                                 belirsiz=len(adaylar) > 1))
            break                                       # komutta tek hedef ad
        return sonuc

    def _deger_parcasi_bagla(self, t, es, zs) -> tuple[list[Eslesme], list]:
        """Grup 2: tabloya bağlanmamış ardışık kelimeler bir değerin parçasıysa değer filtresi olur
        (nlu/deger_parcalari.py). En uzun dizi önce denenir. Hemen önünde ya da ardında aynı sütunun adı varsa
        ("ısınma türü doğalgaz", "Güz döneminde") o da ifadeye katılır (değer + sütun adı: tek filtre).
        Tabloda tarih sütunu yoksa zaman ifadesi uygulanamaz; verideki değer önce gelir ("Güz" mevsim değil,
        "2024-2025 Güz" dönemi). İşlem kelimesinin hemen ardındaki ad ve sayılan varlık adı (kişi, yolcu,
        ziyaretçi; resources/birimler.json) ölçüdür, değer olarak bağlanmaz ("ziyaretçi sayısı" "Ziyaretçi
        Merkezi" değil). "en + sıfat"tan sonraki ad sıralanan hedeftir ("en ucuz kargo şirketi")."""
        from nlu.aciklama import _bilinen
        from nlu.intent import ISLEM_KELIMELERI, _sayim_bilgisi
        sayilan = _sayim_bilgisi()[2]                   # kişi, yolcu, ziyaretçi...: sayılan varlık, ölçüdür
        from nlu import zaman as _zaman
        # tarih sütunu yoksa mevsim / ay adı zaman ifadesi olamaz, verideki değerdir ("Güz" -> "2024-2025 Güz")
        zaman_adlari = set() if self.tarih_sutunlari else {ascii_katla(k) for k in
                                                            [*_zaman.MEVSIMLER, *_zaman.AY_ADLARI]}
        if self._deger_dizini is None:
            self._deger_dizini = DegerDizini({
                ad: [str(d) for d in self.profil.df[ad].dropna().unique()]
                for ad, sp in self.profil.sutunlar.items()
                if sp.tip == "metin" and self.roller[ad].ana is not Rol.OLCU})
        dolu = {i for x in list(es) + (list(zs) if self.tarih_sutunlari else []) for i in range(x.bas, x.bit)}
        yeni: list[Eslesme] = []
        i = 0
        while i < len(t):
            bulundu = None
            if i > 0 and ascii_katla(t[i - 1].kok) in ISLEM_KELIMELERI:
                i += 1
                continue
            if "en" in (ascii_katla(t[j].kok) for j in range(max(0, i - 2), i)):
                i += 1                                  # "en ucuz kargo şirketi": üstünlükten sonraki ad sıralanan
                continue                                # hedeftir, filtre değeri değil (1. grup)
            for uzunluk in range(min(EN_UZUN_DIZI, len(t) - i), 0, -1):
                aralik = range(i, i + uzunluk)
                if any(j in dolu for j in aralik) or t[i].tur == "isaret" or t[i + uzunluk - 1].tur == "isaret":
                    continue
                kelimeler = [t[j] for j in aralik if t[j].tur != "isaret"]
                if any(k.tur not in ("kelime", "sayi") for k in kelimeler):
                    continue
                if len(kelimeler) == 1 and kelimeler[0].tur == "kelime" and (
                        (_bilinen(kelimeler[0]) and ascii_katla(kelimeler[0].kok) not in zaman_adlari)
                        or ascii_katla(kelimeler[0].kok) in sayilan
                        or (i + uzunluk < len(t) and ascii_katla(t[i + uzunluk].kok) in ("sayi", "adet", "miktar")
                            and ascii_katla(kelimeler[0].kok) in yer_kurum_adlari())
                        # "kargo sayısı", "şube sayısı": sayılan kurum / yer türüdür, "Hızlı Kargo" değeri değil;
                        # "kombi sayısı" ise değerdir (Isınma = Doğalgaz (Kombi))
                        or "iyelik" in kelimeler[0].ek_turleri):
                    # iyelik ekli tek ad tamlamanın başıdır, bir tür bildirir ("kargosu", "ziyaretçisi"); değer
                    # adı tamlayan / yalın / bulunma hâlinde gelir ("Ar-Ge departmanının", "Güz döneminde")
                    continue                            # "en", "ve", "göre", "toplam", "sayısı"; "ziyaretçi sayısı"
                dizi = tuple(p for k in kelimeler for p in _parca_kokleri(k))
                uyanlar = self._deger_dizini.ara(dizi)
                if uyanlar:
                    bulundu = (i + uzunluk, uyanlar)
                    break
            if bulundu is None:
                i += 1
                continue
            bit, uyanlar = bulundu
            bas = i
            ilk = uyanlar[0].sutun
            onceki = next((e for e in es if e.bit == bas and e.deger is None and e.sutun == ilk), None)
            sonraki = next((e for e in es if e.bas == bit and e.deger is None and e.sutun == ilk), None)
            for e in (onceki, sonraki):
                if e is not None:
                    es = [x for x in es if x is not e]
                    bas, bit = min(bas, e.bas), max(bit, e.bit)
            ifade = " ".join(x.yuzey for x in t[bas:bit])
            adaylar = [Aday(u.sutun, u.degerler[0], P_DEGER_PARCASI,
                            (Kanit("deger_parcasi", P_DEGER_PARCASI,
                                   f"'{ifade}' {u.sutun} sütununda {len(u.degerler)} değerin parçası"),))
                       for u in uyanlar]
            yeni.append(Eslesme(bas, bit, ifade, t[bit - 1].ekler, adaylar[0], adaylar[1:],
                                belirsiz=len(adaylar) > 1, ek_degerler=tuple(uyanlar[0].degerler[1:])))
            dolu |= set(range(bas, bit))
            zs = [z for z in zs if z.bit <= bas or z.bas >= bit]
            i = bit
        return sorted(es + yeni, key=lambda e: e.bas), zs

    def _deger_kumeleri(self) -> dict[str, set[int]]:
        """Sayısal, gruplanabilir sütunların tam sayı değerleri: '10. sınıflar' sinif'te 10 varsa filtredir (D7)."""
        sonuc = {}
        for ad, sp in self.profil.sutunlar.items():
            if sp.tip == "sayisal" and sp.benzersiz_sayi <= DEGER_KUMESI_SINIRI and self.roller[ad].olabilir(Rol.BOYUT):
                sonuc[ad] = {int(d) for d in self.profil.df[ad].dropna().unique() if float(d).is_integer()}
        return sonuc

    # --- D6: özel adlar (Karar 6b) --------------------------------------
    def _icerme_dizini(self) -> dict[str, list[str]]:
        """K5: metin sütunu -> değerleri (Türkçe karaktersiz, küçük harf); kimlik sütunları hariç."""
        if self._icerme is None:
            self._icerme = {ad: [ascii_katla(tr_kucuk_harf(d)) for d in self.profil.df[ad].dropna().astype(str).unique()]
                            for ad, sp in self.profil.sutunlar.items()
                            if sp.tip == "metin" and self.roller[ad].ana is not Rol.KIMLIK}
        return self._icerme

    def _ozel_adlar(self, komut, t, es, zs, haric: set[int] = frozenset()) -> tuple[list[Filtre], list[str]]:
        """Eşleşmeyen özel adlar metin hücrelerinde aranır: tam olarak bulunursa filtre olur
        ("Ahmet Yılmaz'ın maaşı" -> AdSoyad == 'Ahmet Yılmaz'); bulunamazsa komut durdurulmaz, uyarı verilir."""
        filtreler, uyarilar = [], []
        for ad in ozel_adlar(komut, t, es, zs):
            if not haric.isdisjoint(range(ad.bas, ad.bit)):
                continue                                # K5 kalıbının değeri ("adında Kabataş geçen")
            anahtar = tr_kucuk_harf(ad.ad).strip()
            tam = self._metin_dizini().get(anahtar, [])
            if tam:
                sutun, deger = tam[0]
                filtreler.append(Filtre(sutun, "==", deger))
                continue
            benzer = sorted({d for k, kayitlar in self._metin_dizini().items() if anahtar in k.split()
                             or (" " in anahtar and anahtar in k) for _, d in kayitlar})[:3]
            ek = f" Benzer kayıtlar: {', '.join(benzer)}." if benzer else ""
            uyarilar.append(f"'{ad.ad}' veride bulunamadı; bu kısıt dikkate alınmadı, sonuç bütün kayıtlar için.{ek}")
        return filtreler, uyarilar

    def _metin_dizini(self) -> dict[str, list[tuple[str, str]]]:
        """Metin sütunlarındaki değerler (küçük harf) -> [(sütun, değer)]. İlk özel adda bir kez kurulur."""
        if self._metinler is None:
            self._metinler = {}
            for ad, sp in self.profil.sutunlar.items():
                if sp.tip != "metin":
                    continue
                for deger in self.profil.df[ad].dropna().astype(str).unique():
                    self._metinler.setdefault(tr_kucuk_harf(deger).strip(), []).append((ad, deger))
        return self._metinler

    def _siniflandir(self, metin: str, n: Niyet) -> Niyet:
        """Melez yol: kural işlem kelimesi bulamadıysa (varsayılan) ve sınıflandırıcı yeterince eminse onun
        tahmini kullanılır; kuralın varsayılanı seçeneklerde kalır. B3'te işlem her zaman sınıflandırıcıdan."""
        a = self.ayarlar
        if not (a.yalniz_siniflandirici or (a.siniflandirici and n.kaynak == "varsayilan")):
            return n
        from nlu.siniflandirici import GUVEN_ESIGI, islem_tahmini
        tahmin = islem_tahmini(metin)
        if tahmin is None:
            return n
        islem, guven = tahmin
        if a.yalniz_siniflandirici:
            return replace(n, islem=islem, guven=guven, kaynak="siniflandirici", alternatifler=[],
                           kanit=f"sınıflandırıcı: {islem.value} (güven {guven:.2f})")
        if guven < GUVEN_ESIGI or islem is n.islem:
            return n
        if n.siralama is not None or n.olcu_parcalari:
            # "en çok satılan 3 ürün": "en çok" sıralamadır, maks değil; ölçüyü fiil/üstünlük söylemiştir
            return n
        digerleri = [n.islem] + [x for x in n.alternatifler if x is not islem and x is not n.islem]
        return replace(n, islem=islem, guven=guven, kaynak="siniflandirici", belirsiz=True,
                       alternatifler=digerleri,
                       kanit=f"işlem kelimesi yok; sınıflandırıcı: {islem.value} (güven {guven:.2f})")

    def _anlasilmadi_mesaji(self) -> str:
        """Karar 3a: veriye göre 2-3 örnek komut. Ek uyumu gerektirmeyen kalıplar ("X bazında")."""
        boyut = next((ad for ad, r in self.roller.items() if r.ana is Rol.BOYUT), None)
        olcu = next(iter(sorted(self.olculer, key=list(self.roller).index)), None)
        ornekler = []
        if boyut and olcu:
            ornekler.append(f"{boyut} bazında toplam {olcu}")
        if olcu:
            ornekler.append(f"ortalama {olcu}")
            if self.tarih_sutunlari:
                ornekler.append(f"aylık toplam {olcu}")
        if boyut:
            ornekler.append(f"{boyut} bazında kayıt sayısı")
        satirlar = ["Komutu anlayamadım: veride buna karşılık gelen bir sütun ya da işlem bulamadım."]
        if ornekler:
            satirlar.append("Örnek komutlar: " + " · ".join(f"\"{o}\"" for o in ornekler[:3]))
        return "\n".join(satirlar)


def planla(komut: str, profil: VeriProfili, ayarlar: Ayarlar | None = None,
           anlam: AnlamModeli | None = None) -> PlanSonucu:
    return Planlayici(profil, ayarlar, anlam).planla(komut)


# ---------------------------------------------------------------------------
# Plan kurma
# ---------------------------------------------------------------------------
def _en_iyi(ipuclari: list[RolIpucu]) -> RolIpucu | None:
    return min(ipuclari, key=lambda r: (-r.puan, r.bas), default=None)


def _kok_al(tokenler: list, i: int) -> str:
    return tokenler[i].kok if 0 <= i < len(tokenler) else ""


class _Kurulum:
    def __init__(self, pl: Planlayici, tokenler, eslesmeler, ipuclari: list[RolIpucu], niyet: Niyet,
                 ad_filtreleri: list[Filtre] | None = None, ad_uyarilari: list[str] | None = None) -> None:
        self.pl, self.t, self.es, self.ip, self.n = pl, tokenler, eslesmeler, ipuclari, niyet
        self.ad_filtreleri = ad_filtreleri or []
        self.uyarilar: list[str] = list(ad_uyarilari or [])
        self.olay: tuple[str, str] | None = None                    # D9: (olay, tarih sütunu)
        self.boyut_secenegi: str | None = None                      # D11: iki kategorik sütunda diğeri
        self.iliski_grubu: str | None = None                        # D11: kategorik + sayısal ilişkide grup
        self.secenekler: list[tuple[str, AnalizPlani]] = []
        self.gorunumler: list[tuple[str, AnalizPlani]] = []    # soru değil: sonucun altında başka görünüm
        self.varsayilan_islem = False                          # işlem söylenmedi, Karar 1b ile seçildi
        self.puanlar: list[float] = [niyet.guven]

    def roller(self, *adlar: str) -> list[RolIpucu]:
        return [r for r in self.ip if r.rol in adlar]

    def kur(self) -> tuple[AnalizPlani, list[tuple[str, AnalizPlani]]]:
        islem = self.n.islem
        olcu, olcu2, olcu_secenekleri = self._olcu(islem)
        if islem is Islem.ILISKI and not (olcu and olcu2):              # D11: AnalizPlani kurulamazdı
            islem, olcu, olcu2 = self._iliski_yerine(olcu)
            self.n = replace(self.n, islem=islem, belirsiz=False, alternatifler=[])
        if (self.n.kaynak == "varsayilan" and self.roller(KARSILASTIRMA) and not self.n.siralama
                and not self.roller(BOYUT, PERIYOT_ROLU)):
            # "maaşı 100 binden fazla olan çalışanlar": işlem yok, eşik var, gruplama yok -> koşula uyan satırlar
            islem, olcu, olcu2, olcu_secenekleri = Islem.LISTE, None, None, []
            self.n = replace(self.n, islem=islem, belirsiz=False, alternatifler=[])
        if islem is Islem.TOPLAM and self.n.belirsiz and self.n.kaynak == "varsayilan" and olcu:
            # Karar 1b (değişti 2026-12-07): işlem söylenmemişse soru sorulmaz. Toplanabilir ölçü (ciro, adet)
            # toplanır; yoğun ölçünün (fiyat/puan/yaş/maaş) ortalaması alınır ve uyarılır (dış paket KS 4)
            if self.pl.roller[olcu].yogun:
                islem = Islem.ORTALAMA
                self.uyarilar.append(f"{olcu} toplanacak bir değer değil; işlem belirtilmediği için ortalaması "
                                     "alındı.")
            self.n = replace(self.n, islem=islem, belirsiz=False, alternatifler=[])
            self.varsayilan_islem = True
        boyut, zaman_boyutu = self._boyut(islem, {olcu, olcu2})
        if boyut is None and self.iliski_grubu and not zaman_boyutu:
            boyut = self.iliski_grubu                     # "katılım ile geçme arasında korelasyon" (karar 2026-12-10, C)
        satir_hedefi = self._satir_hedefi()
        tek_satir = None if satir_hedefi else self._tek_satir()
        if tek_satir is not None:
            # C (karar 2026-12-10): "en yüksek olan kişinin mesleği", "en uzun olan öğrenci": tek satır (eşitler
            # dahil, yürütücü _ilk_n_esitlerle); ölçü "en"in solundaki sayısal sütun
            satir_hedefi, olcu, olcu2 = tek_satir[0], tek_satir[1] or olcu, None
            islem, boyut = Islem.LISTE, None
            self.varsayilan_islem = False                 # listede "ortalaması alındı" uyarısı yanlış olur
            self.uyarilar = [u for u in self.uyarilar if "işlem belirtilmediği için" not in u]
            self.n = replace(self.n, islem=islem, belirsiz=False, alternatifler=[])
        ilk_islem = islem
        if satir_hedefi and olcu and tek_satir is None:
            # 1. grup kural B: "tek seferde en çok satılan çay ve hangi şubede": hedef satırın kendisi
            islem, boyut = Islem.LISTE, None
            self.n = replace(self.n, islem=islem, belirsiz=False, alternatifler=[])
            self.uyarilar.append(f"'{satir_hedefi}': tek tek kayıtlar sıralandı (gruplama yok).")
        if islem is Islem.LISTE and boyut and self._gosterilecek_sutun(boyut):
            boyut = None                                   # "evin ilçe ve ısınma türünü listele": gösterilecek sütun
        tarih, tarih_secenekleri = self._tarih_sutunu()
        zaman = None
        if zaman_boyutu:                                   # "tarihe göre": boyut değil, zaman ekseni
            periyot = self._periyot()
            zaman = Zaman(zaman_boyutu, Periyot(periyot) if periyot else self._onerilen_periyot(zaman_boyutu))
            tarih = zaman_boyutu
        periyot_secenegi = None
        if self._periyot() and zaman is None:
            zaman, boyut, periyot_secenegi = self._periyot_gruplamasi(self._periyot(), tarih, boyut)
        if islem is Islem.EGILIM and zaman is None and not self._zaman_boyutu_mu(boyut):
            zaman, boyut = self._egilim_ekseni(tarih, boyut)

        filtreler = (self._zaman_filtreleri(tarih) + self._deger_filtreleri() + self._karsilastirmalar()
                     + self.ad_filtreleri)
        filtreler += self._olay_filtresi(filtreler, zaman)
        if boyut is None and zaman is None and tek_satir is None and self._karsilastirma_istendi():
            # C (karar 2026-12-10): "A ile B'yi karşılaştır / kıyasla": birden çok değerli filtrenin sütunu grup
            boyut = next((f.sutun for f in filtreler if f.op == "in" and isinstance(f.deger, list)
                          and len(f.deger) >= 2 and self.pl.roller[f.sutun].ana is not Rol.KIMLIK), None)
            if boyut and islem is Islem.LISTE:
                islem = Islem.ORTALAMA if olcu else Islem.SAYIM
        siralama = self.n.siralama
        if satir_hedefi and olcu and (siralama is None or siralama.n is None):
            yon = siralama.yon if siralama else ("artan" if ilk_islem is Islem.MIN else "azalan")
            siralama = Siralama(yon, 1)
        if siralama and not boyut and not zaman:
            if siralama.n and olcu and islem in (OLCU_GEREKEN | {Islem.LISTE}):
                islem = Islem.LISTE                        # "satış tutarı en yüksek ilk 10": satırlar
            elif islem is not Islem.LISTE:
                siralama = None                            # tek sayının sıralaması olmaz

        if islem is Islem.DAGILIM and boyut and boyut not in self.pl.olculer:
            olcu = None                                    # "hastaların klinik dağılımı": gruplara göre sayım
        plan = AnalizPlani(islem, olcu, olcu2, boyut, zaman, filtreler, siralama,
                           guven=round(min(self.puanlar), 2), uyarilar=list(self.uyarilar))

        # Karar 1b görünümü (2026-12-07): işlem varsayılanla seçildiyse soru yerine tek tıklık başka görünüm
        if self.varsayilan_islem and plan.islem in (Islem.TOPLAM, Islem.ORTALAMA):
            p = copy.deepcopy(plan)
            if plan.islem is Islem.TOPLAM:
                p.islem, p.olcu, p.uyarilar = Islem.SAYIM, None, []
                self.gorunumler.append((GORUNUM_SAYIM, p))
            else:
                p.islem, p.uyarilar = Islem.TOPLAM, []
                self.gorunumler.append((GORUNUM_TOPLAM, p))

        # Seçenekler (İG-12)
        if self.n.belirsiz:
            for alt in self.n.alternatifler:
                p = copy.deepcopy(plan)
                p.islem = alt
                if alt is Islem.SAYIM:
                    p.olcu = None
                self.secenekler.append((alt.value, p))
        for sutun in olcu_secenekleri:
            p = copy.deepcopy(plan)
            p.olcu = sutun
            self.secenekler.append((f"ölçü: {sutun}", p))
        for sutun in tarih_secenekleri if (plan.zaman or self._tarih_filtresi_var(plan, tarih)) else []:
            p = copy.deepcopy(plan)
            if p.zaman and p.zaman.sutun == tarih:
                p.zaman = Zaman(sutun, p.zaman.periyot)
            p.filtreler = [Filtre(sutun, f.op, f.deger) if f.sutun == tarih else f for f in p.filtreler]
            self.secenekler.append((f"{TARIH_ETIKETI}{sutun}", p))
        if self.boyut_secenegi:                                       # D11: iki kategorik sütun
            p = copy.deepcopy(plan)
            p.boyut = self.boyut_secenegi
            self.secenekler.append((f"gruplama: {self.boyut_secenegi}", p))
        if plan.boyut and (yer := next((e for e in self.es if e.sutun == plan.boyut and e.deger is None
                                         and any(k.tur == "yer_kurum" for k in e.secilen.kanitlar)), None)):
            for a in yer.alternatifler[:3]:             # kural D: "kafe" şube mi? diğer kategorik sütunlar seçenek
                if a.sutun != plan.boyut:
                    p = copy.deepcopy(plan)
                    p.boyut = a.sutun
                    self.secenekler.append((f"'{yer.ifade}' = {a.sutun}", p))
        if periyot_secenegi:
            p = copy.deepcopy(plan)
            p.boyut = periyot_secenegi
            self.secenekler.append((f"gruplama: {periyot_secenegi}", p))
        ters = self._ters_yon(plan)                     # Grup 3: "X-Y arası" -> Y -> X seçenek
        if ters is not None:
            self.secenekler.append(ters)
        for e in self.es:                               # Grup 2: parça birden çok değere uydu, tek değer seçenek
            if not e.ek_degerler:
                continue
            for d in e.degerler[:3]:
                p = copy.deepcopy(plan)
                p.filtreler = [Filtre(f.sutun, "==" if f.op == "in" else "!=", d)
                               if f.sutun == e.sutun and f.op in ("in", "not in") and isinstance(f.deger, list)
                               and d in f.deger else f for f in p.filtreler]
                self.secenekler.append((f"'{e.ifade}' = {d}", p))
        return plan, self.secenekler

    def _ters_yon(self, plan: AnalizPlani):
        """'X-Y arası' kalıbında ters yön (Y -> X) seçenektir (karar 2b: "her iki yön" şemada yok)."""
        if not any(k.tur == "yon" and "kaynak" in k.aciklama for e in self.es for k in e.secilen.kanitlar):
            return None
        if not any(ascii_katla(x.kok).startswith("ara") for x in self.t):
            return None
        yon = self.pl.yon_sutunlari
        esit = {f.sutun: f for f in plan.filtreler if f.op == "==" and f.sutun in yon}
        cift = next(((a, yon[a][1]) for a in esit if yon[a][0] == "kaynak" and yon[a][1] in esit), None)
        if cift is None:
            return None
        a, b = cift
        p = copy.deepcopy(plan)
        p.filtreler = [Filtre(b if f.sutun == a else a, f.op, f.deger) if f.sutun in cift else f for f in p.filtreler]
        return (f"ters yön: {esit[b].deger} -> {esit[a].deger}", p)

    # --- ölçü -----------------------------------------------------------
    def _parca_olcusu(self) -> str | None:
        """Fiilin söylediği ölçü: adında parçalardan biri geçen ilk ölçü sütunu (resources/fiil_olculeri.json)."""
        sirali = sorted(self.pl.olculer, key=list(self.pl.roller).index)
        return next((s for p in self.n.olcu_parcalari for s in sirali if p in ascii_katla(s)), None)

    def _olcu(self, islem: Islem) -> tuple[str | None, str | None, list[str]]:
        olculer = self.pl.olculer
        olcu_ip = self.roller(OLCU)
        if islem is Islem.ILISKI:
            sayisal_tip = {ad for ad, sp in self.pl.profil.sutunlar.items() if sp.tip == "sayisal"}
            sayisal = sorted(olcu_ip + [r for r in self.roller(BOYUT) if r.sutun in olculer | sayisal_tip],
                             key=lambda r: r.bas)
            sutunlar = list(dict.fromkeys(r.sutun for r in sayisal))
            if len(sutunlar) < 2:
                return (sutunlar[0] if sutunlar else None), None, []
            gore = next((r.sutun for r in sayisal if r.rol == BOYUT                # "adedine göre": X ekseni
                         and ascii_katla(_kok_al(self.t, r.bit)) == "gore"), None)
            x = gore or sutunlar[0]
            y = next(s for s in sutunlar if s != x)
            self.puanlar += [r.puan for r in sayisal if r.sutun in (x, y)]
            return y, x, []
        if islem is Islem.SAYIM:
            return None, None, []
        if self.n.olcu_parcalari and not olcu_ip and (sutun := self._parca_olcusu()):   # "satılan" -> adet (D5)
            return sutun, None, []
        en_iyi = _en_iyi(olcu_ip)
        if en_iyi is not None:
            self.puanlar.append(en_iyi.puan)
            secenekler = [r.sutun for r in olcu_ip if r.sutun != en_iyi.sutun]
            eslesme = next((e for e in self.es if (e.bas, e.bit) == (en_iyi.bas, en_iyi.bit)), None)
            if eslesme is not None and eslesme.belirsiz:
                secenekler += [a.sutun for a in eslesme.alternatifler if a.deger is None and a.sutun in olculer]
            return en_iyi.sutun, None, list(dict.fromkeys(s for s in secenekler if s != en_iyi.sutun))
        if islem in OLCU_GEREKEN:
            # "kliniklerin ortalaması": ölçü yerine kategorik sütun; geçerlilik denetimi sayıma çevirir (2a)
            tamlayan = next((r for r in self.roller(BOYUT) if "tamlayan" in r.kanit), None)
            if tamlayan is not None:
                return tamlayan.sutun, None, []
            if len(olculer) == 1:
                tek = next(iter(olculer))
                self.uyarilar.append(f"Ölçü belirtilmedi; tablodaki tek sayısal sütun {tek} kullanıldı.")
                return tek, None, []
            return None, None, sorted(olculer, key=list(self.pl.roller).index)[:4]
        if islem is Islem.DAGILIM and not self.roller(BOYUT) and len(olculer) == 1:
            return next(iter(olculer)), None, []
        return None, None, []

    # --- boyut ----------------------------------------------------------
    def _boyut(self, islem: Islem, kullanilan: set[str | None]) -> tuple[str | None, str | None]:
        """(boyut, zaman_boyutu): boyut bir tarih sütunuysa ("tarihe göre") zaman ekseni olur.
        D5'ten (dış paket KS 5, KS 10): tarih sütununun adı ek ipucu olmadan geçtiyse ("işten ayrılan", "işe giriş
        sayısı") gruplama yapılmaz; "kaç ürün satıldı"da 'ürün' sayılan şeydir; tek değere süzülen sütunla
        ("yemek kartıyla ödenen ... tutarı") gruplamak tek grup verir."""
        kac_sonrasi = {i + 1 for i, x in enumerate(self.t) if ascii_katla(x.kok) == "kac"}
        adaylar = [r for r in self.roller(BOYUT) if r.sutun not in kullanilan
                   and not (r.sutun in self.pl.tarih_sutunlari and r.kanit not in GRUPLAMA_KANITLARI)
                   and not (islem is not Islem.SAYIM and r.bas in kac_sonrasi and r.kanit.startswith("ek ipucu yok"))
                   and not (r.kanit not in GRUPLAMA_KANITLARI and self._tek_degere_suzulen(r.sutun))
                   # Kimlik sütunu açık gruplama ("göre", "bazında", "her X", "X başına") olmadan gruplanmaz.
                   # Her satırda farklı kimlik (student_id; karar 2026-12-10, A): hiç ("öğrencilerin ortalama
                   # devamı", "öğrencileri listele"). Tekrarlı kimlik (yan rolü boyut: "Ayakkabı Numarası"): yalnız
                   # adının bir parçasıyla anıldıysa ("en yüksek maaşlı 5 personel" -> PersonelNo)
                   and not (self.pl.roller[r.sutun].ana is Rol.KIMLIK and not self._acik_gruplama(r)
                            and (not self.pl.roller[r.sutun].olabilir(Rol.BOYUT) or self._yalniz_parca_ile(r)))]
        en_iyi = _en_iyi(adaylar)
        if en_iyi is None:
            return None, None
        self.puanlar.append(en_iyi.puan)
        if en_iyi.sutun in self.pl.tarih_sutunlari:
            return None, en_iyi.sutun
        return en_iyi.sutun, None

    def _karsilastirma_istendi(self) -> bool:
        return any(ascii_katla(t.kok).startswith(("karsilastir", "kiyas")) for t in self.t)

    def _tek_satir(self) -> tuple[str, str | None] | None:
        """"en yüksek / en uzun olan [ad]": ad tekil, hiçbir sütuna ya da kimlik sütununa bağlı (satırın kendisi).
        Ad kategori sütunuysa ("en yüksek olan bölüm") tetiklenmez: o gruplamadır. (ifade, ölçü sütunu)."""
        sutun = {i: e.sutun for e in self.es for i in range(e.bas, e.bit) if e.deger is None}
        degerli = {i for e in self.es if e.deger is not None for i in range(e.bas, e.bit)}
        kimlik = self.pl._kimlik_sutunlari()
        if any(ascii_katla(x.kok) in ("her", "gore", "bazinda") for x in self.t):
            return None                                   # açık gruplama: "her meslek grubunun ... en düşük olanı"
        for j, t in enumerate(self.t):
            if ascii_katla(t.yuzey).lower() != "olan" or j + 1 >= len(self.t):
                continue                                  # eksiz "olan" + ad ("olanı görüntüle" değil)
            en = next((i for i in range(max(0, j - 3), j) if ascii_katla(self.t[i].kok) == "en"), None)
            ad = self.t[j + 1]
            if en is None or ad.tur != "kelime" or "cogul" in ad.ek_turleri or j + 1 in degerli:
                continue
            if j + 1 in sutun and sutun[j + 1] not in kimlik:
                return None
            olcu = next((sutun[i] for i in range(en - 1, max(-1, en - 5), -1) if i in sutun
                         and sutun[i] not in kimlik and self.pl.roller[sutun[i]].olabilir(Rol.OLCU)), None)
            if olcu is None:
                return None
            return " ".join(x.yuzey for x in self.t[en:j + 2]), olcu
        return None

    def _satir_hedefi(self) -> str | None:
        """'tek seferde', 'tek siparişte', 'tek bir': soru tek tek kayıtlarla ilgili (kural B)."""
        for x, y in zip(self.t, self.t[1:]):
            if ascii_katla(x.kok) == "tek" and (BULUNMA in y.ek_turleri or ascii_katla(y.kok) in ("bir", "sefer")):
                return f"{x.yuzey} {y.yuzey}"
        return None

    def _gosterilecek_sutun(self, boyut: str) -> bool:
        """Listede boyut aslında gösterilecek sütundur: önünde satırın kendisini anan ilgi ekli bir ad var
        ("evin ilçe ve ısınma türü", "gönderinin firma ve durumu"). Satırı anan ad: hiçbir sütuna bağlanmamış
        ya da kimlik sütununa bağlanmış ad (gönderi -> gonderi_no). Kural B."""
        r = next((r for r in self.roller(BOYUT) if r.sutun == boyut), None)
        if r is None:
            return False
        sutunu = {i: e.sutun for e in self.es for i in range(e.bas, e.bit)}
        i = r.bas - 1
        while i >= 0 and ((i in sutunu and ILGI not in self.t[i].ek_turleri)
                          or ascii_katla(self.t[i].kok) in ("ve", "ile")):
            i -= 1
        if i < 0 or ILGI not in self.t[i].ek_turleri or self.t[i].tur != "kelime":
            return False
        return i not in sutunu or self.pl.roller[sutunu[i]].ana is Rol.KIMLIK

    def _iliski_yerine(self, olcu: str | None) -> tuple[Islem, str | None, None]:
        """İlişki için iki sayısal sütun yok (D11). Kategorik + sayısal: gruplara göre ortalama; iki kategorik:
        birine göre sayım (diğeri seçenek); tek sayısal: dağılım; hiçbiri: sayım."""
        kategorikler = list(dict.fromkeys(r.sutun for r in sorted(self.roller(BOYUT), key=lambda r: r.bas)
                                          if r.sutun not in self.pl.olculer))
        # C (karar 2026-12-10): rol ipucu almamış ama sütuna bağlanmış kategorik sütun da ("dersi geçme")
        kategorikler += [e.sutun for e in sorted(self.es, key=lambda e: e.bas)
                         if e.deger is None and e.sutun not in self.pl.olculer and e.sutun not in kategorikler
                         and self.pl.roller[e.sutun].ana is not Rol.KIMLIK and self.pl.roller[e.sutun].olabilir(Rol.BOYUT)]
        if olcu and kategorikler:
            self.iliski_grubu = kategorikler[0]
            self.uyarilar.append(f"İlişki için iki sayısal sütun gerekli; {kategorikler[0]} kategorik bir sütun. "
                                 f"{olcu} ortalamasının {kategorikler[0]} gruplarına göre karşılaştırması gösterildi.")
            return Islem.ORTALAMA, olcu, None
        if len(kategorikler) >= 2:
            self.boyut_secenegi = kategorikler[1]
            self.uyarilar.append(f"{kategorikler[0]} ile {kategorikler[1]} kategorik sütunlar; aralarındaki ilişki "
                                 f"(çapraz tablo) henüz desteklenmiyor. {kategorikler[0]} gruplarına göre kayıt "
                                 f"sayıları gösterildi, {kategorikler[1]} için seçeneklere bakın.")
            return Islem.SAYIM, None, None
        if olcu:
            self.uyarilar.append(f"İlişki için iki sayısal sütun gerekli; yalnız {olcu} bulundu, dağılımı gösterildi.")
            return Islem.DAGILIM, olcu, None
        self.uyarilar.append("İlişkisi incelenecek iki sayısal sütun bulunamadı; kayıtlar sayıldı.")
        return Islem.SAYIM, None, None

    def _acik_gruplama(self, r: RolIpucu) -> bool:
        """Açık gruplama: "-e göre", "bazında", "her X", "X başına"."""
        if r.kanit in GRUPLAMA_KANITLARI:
            return True
        onceki = ascii_katla(self.t[r.bas - 1].kok) if r.bas > 0 else ""
        sonraki = ascii_katla(self.t[r.bit].kok) if r.bit < len(self.t) else ""
        return onceki == "her" or sonraki in ("bas", "basina")

    def _yalniz_parca_ile(self, r: RolIpucu) -> bool:
        """Sütun yalnız adının bir parçasıyla anıldı mı ("personel" -> PersonelNo; "ayakkabı numarası" değil)."""
        from nlu.column_matcher import ANLAM, NITELEYICI
        e = next((e for e in self.es if (e.bas, e.bit) == (r.bas, r.bit)), None)
        return e is not None and all(k.tur in (NITELEYICI, ANLAM) for k in e.secilen.kanitlar)

    def _tek_degere_suzulen(self, sutun: str) -> bool:
        degerler = {d for r in self.roller(DEGER_FILTRESI) if r.sutun == sutun and r.op != "!="
                    for d in (r.deger if isinstance(r.deger, list) else [r.deger])}     # Grup 2: liste değer
        return len(degerler) == 1

    def _zaman_boyutu_mu(self, sutun: str | None) -> bool:
        return sutun is not None and self.pl.roller[sutun].ana is Rol.ZAMAN

    # --- zaman ----------------------------------------------------------
    def _periyot(self) -> str | None:
        r = next(iter(self.roller(PERIYOT_ROLU)), None)
        return r.deger if r else None

    def _onerilen_periyot(self, sutun: str) -> Periyot:
        oneri = self.pl.profil.sutunlar[sutun].istatistik.get("onerilen_periyot")
        try:
            return Periyot(oneri)
        except ValueError:
            return Periyot.AY

    def _tarih_sutunu(self) -> tuple[str | None, list[str]]:
        """Karar 1a: komutta adı geçen tarih sütunu; yoksa komuttaki olayın sütunu (D9: "ayrılan" ->
        AyrilisTarihi); o da yoksa ilki. Diğerleri seçenektir."""
        tarihler = self.pl.tarih_sutunlari
        if not tarihler:
            return None, []
        self.olay = self._olay_tarihi()
        adi_gecen = next((a.sutun for e in self.es if e.deger is None                  # "taburcu": Taburcu
                          for a in [e.secilen, *e.alternatifler] if a.sutun in tarihler), None)  # Şekli de olabilir
        if adi_gecen:
            return adi_gecen, []
        tercih = self.pl.tarih_tercihi                  # kullanıcı bu tabloda seçti: bir daha sorulmaz
        if self.olay is not None:                       # olay ("taburcu edilen") yine kendi sütununu seçer
            return self.olay[1], [] if tercih else [s for s in tarihler if s != self.olay[1]]
        if tercih is not None:
            return tercih, []
        return tarihler[0], tarihler[1:]

    def _olay_tarihi(self) -> tuple[str, str] | None:
        """Komuttaki olayın (işe alma, ayrılma, taburcu...) tarih sütunu: resources/olaylar.json."""
        yuzeyler = [ascii_katla(x.yuzey) for x in self.t]
        tarihler = set(self.pl.tarih_sutunlari)          # "taburcu şekline göre": Taburcu Şekli'nin adı, olay değil
        baska_sutunda = {i for e in self.es if e.sutun not in tarihler for i in range(e.bas, e.bit)}
        sozluk = olaylar()
        baska_anlam = sozluk["_yonelmeli"]["komut"]

        def gecti(kalip: str, i: int) -> bool:
            parcalar = kalip.split()
            if i in baska_sutunda:
                return False
            if not all(i + j < len(yuzeyler) and yuzeyler[i + j].startswith(p) for j, p in enumerate(parcalar)):
                return False
            # "pazarlamaya ayrılan bütçe": yönelme ekli tümleçle başka anlam (ayırmak), olay değil
            return not (kalip in baska_anlam and i > 0 and YONELME in self.t[i - 1].ek_turleri)

        for ad, olay in sozluk.items():
            if ad.startswith("_") or not any(gecti(k, i) for k in olay["komut"] for i in range(len(yuzeyler))):
                continue
            sutun = next((s for p in olay["sutun"] for s in self.pl.tarih_sutunlari
                          if p in ascii_katla(tr_kucuk_harf(s))), None)
            if sutun:
                return ad, sutun
        return None

    def _olay_filtresi(self, filtreler: list[Filtre], zaman: Zaman | None) -> list[Filtre]:
        """'işten ayrılan çalışan sayısı': olayın tarihi boş olan satırlar (ayrılmamış çalışanlar) sayılmaz (D9).
        Olayın sütununa zaten bir filtre ya da zaman ekseni uygulanıyorsa boşlar onlarla dışarıda kalır."""
        if self.olay is None and self.pl.tarih_sutunlari:
            self.olay = self._olay_tarihi()
        if self.olay is None:
            return []
        sutun = self.olay[1]
        if (zaman and zaman.sutun == sutun) or any(f.sutun == sutun for f in filtreler) \
                or self.pl.profil.sutunlar[sutun].eksik_sayi == 0:
            return []
        return [Filtre(sutun, "dolu", None)]

    def _sayisal_zaman(self, birim: str) -> str | None:
        return next((ad for ad, r in self.pl.roller.items()
                     if r.ana is Rol.ZAMAN and r.birim == birim and self.pl.profil.sutunlar[ad].tip == "sayisal"), None)

    def _gunun_saati_sutunu(self) -> str | None:
        return next((ad for ad, r in self.pl.roller.items() if r.gunun_saati), None)

    def _saat_bilgili(self, tarih: str) -> bool:
        from data.executor import saat_bilgisi_var
        df = self.pl.profil.df
        return tarih not in df.columns or bool(saat_bilgisi_var(df[tarih]))

    def _periyot_gruplamasi(self, periyot: str, tarih: str | None,
                            boyut: str | None) -> tuple[Zaman | None, str | None, str | None]:
        """(zaman, boyut, seçenek olarak önerilecek boyut). Karar 4a: tarih yoksa sayısal Yıl/Ay sütunu boyut.
        Son kural seti (2026-12-11): "saatlere göre" ve tarih sütununda saat bilgisi yoksa günün saati sütunu
        (0-23, roles.gunun_saati) boyut olur (yıl kuralının saat karşılığı)."""
        saat = self._gunun_saati_sutunu() if periyot == Periyot.SAAT.value else None
        if saat and (tarih is None or not self._saat_bilgili(tarih)):
            if boyut is None or boyut == saat:
                return None, saat, None
            self.uyarilar.append(f"Günün saati gruplaması için {saat} sütunu da seçenek olarak sunuldu.")
            return None, boyut, saat
        if tarih:
            return Zaman(tarih, Periyot(periyot)), boyut, None
        sutun = self._sayisal_zaman(periyot)
        if sutun is None:
            self.uyarilar.append(f"Veride tarih sütunu yok; {_PERIYOT_ADI[periyot]} gruplama yapılamadı.")
            return None, boyut, None
        if boyut is None or boyut == sutun:
            return None, sutun, None
        self.uyarilar.append(f"Tarih sütunu yok; {_PERIYOT_ADI[periyot]} gruplama için {sutun} sütunu da "
                             f"seçenek olarak sunuldu.")
        return None, boyut, sutun

    def _egilim_ekseni(self, tarih: str | None, boyut: str | None) -> tuple[Zaman | None, str | None]:
        if tarih:
            return Zaman(tarih, self._onerilen_periyot(tarih)), boyut
        sutun = self._sayisal_zaman("yil") or self._sayisal_zaman("ay")
        if sutun and boyut is None:
            return None, sutun
        return None, boyut

    def _zaman_filtreleri(self, tarih: str | None) -> list[Filtre]:
        """D8 (dış paket KS 8): aynı komuttaki ay ve yıl koşulları birleşir: "ocak ve şubat aylarında" iki ay== değil ay_in [1, 2],
        "2022 ve 2023'te" yil_in (iki ayrı eşitlik birlikte hiçbir satıra uymazdı)."""
        kosullar: list[tuple[str, object, RolIpucu]] = []
        birlesen: dict[str, tuple[list[int], RolIpucu]] = {}
        for r in self.roller(ZAMAN_FILTRESI):
            self.puanlar.append(r.puan)
            for op, deger in r.zaman.kosullar:
                if op in ("ay==", "ay_in", "yil=="):
                    tur = "yil" if op == "yil==" else "ay"
                    liste, _ = birlesen.setdefault(tur, ([], r))
                    liste += [int(x) for x in (deger if isinstance(deger, list) else [deger]) if int(x) not in liste]
                else:
                    kosullar.append((op, deger, r))
        yillar, aylar = birlesen.get("yil", ([], None))[0], sorted(birlesen.get("ay", ([], None))[0])
        if (tarih in self.pl.tarih_sutunlari and len(yillar) == 1 and len(aylar) > 1
                and aylar == list(range(aylar[0], aylar[-1] + 1))):
            # "2024'ün ilk yarısı", "ocak-mart 2024": tek yılın ardışık ayları bir tarih aralığıdır
            import calendar
            y = int(yillar[0])
            son_gun = calendar.monthrange(y, aylar[-1])[1]
            kosullar.append(("arasi", [f"{y}-{aylar[0]:02d}-01", f"{y}-{aylar[-1]:02d}-{son_gun:02d}"],
                             birlesen["ay"][1]))
            birlesen = {}
        for tur, (liste, r) in birlesen.items():
            if len(liste) == 1:
                kosullar.append((f"{tur}==", liste[0], r))
            else:
                kosullar.append((f"{tur}_in", sorted(liste), r))
        filtreler = []
        for op, deger, r in kosullar:
            f = self._zaman_filtresi(op, deger, tarih)
            if f is None:
                self.uyarilar.append(f"'{r.ifade}' için uygun zaman sütunu bulunamadı; bu filtre uygulanmadı.")
            else:
                filtreler.append(f)
        return filtreler

    def _zaman_filtresi(self, op: str, deger, tarih: str | None) -> Filtre | None:
        if tarih:
            return Filtre(tarih, op, deger)
        yil = self._sayisal_zaman("yil")
        if op == "yil==" and yil:
            return Filtre(yil, "yil==", int(deger))
        if op == "ay==" and (ay := self._sayisal_zaman("ay")):
            return Filtre(ay, "==", int(deger))
        if op == "ay_in" and (ay := self._sayisal_zaman("ay")):          # sayısal Ay sütunu: değer listesi
            return Filtre(ay, "in", sorted(int(a) for a in deger))
        if op == "yil_in" and yil:
            return Filtre(yil, "yil_in", [int(y) for y in deger])
        if yil is None:
            return None
        # Sayısal Yıl sütunu: tarih aralığı/sınırı yıl sayısına çevrilir (ROADMAP 1f)
        if op == "arasi":
            a, b = (date.fromisoformat(str(d)[:10]) for d in deger)
            return Filtre(yil, "arasi", [a.year, b.year])
        if op in (">=", ">", "<", "<="):
            d = date.fromisoformat(str(deger)[:10])
            if op == ">=":
                return Filtre(yil, ">=", d.year if (d.month, d.day) == (1, 1) else d.year + 1)
            if op == "<":
                return Filtre(yil, "<", d.year if (d.month, d.day) == (1, 1) else d.year + 1)
            return Filtre(yil, op, d.year)
        return None

    def _tarih_filtresi_var(self, plan: AnalizPlani, tarih: str | None) -> bool:
        return tarih is not None and any(f.sutun == tarih for f in plan.filtreler)

    # --- değer ve karşılaştırma filtreleri -------------------------------
    def _deger_filtreleri(self) -> list[Filtre]:
        gruplar: dict[str, list] = {}
        haric: list[Filtre] = []
        for r in self.roller(DEGER_FILTRESI):
            self.puanlar.append(r.puan)
            degerler = r.deger if isinstance(r.deger, list) else [r.deger]     # Grup 2: birden çok değer
            if r.op in ("!=", "yil=="):                    # "Elektronik hariç"; "1990 doğumlu" (D7)
                haric += [Filtre(r.sutun, r.op, d) for d in degerler]
            else:
                liste = gruplar.setdefault(r.sutun, [])
                liste += [d for d in degerler if d not in liste]
        esit = [Filtre(s, "==", d[0]) if len(d) == 1 else Filtre(s, "in", d) for s, d in gruplar.items() if d]
        haric_gruplari: dict[str, list] = {}
        digerleri = []
        for f in haric:
            if f.op == "!=":
                haric_gruplari.setdefault(f.sutun, []).append(f.deger)
            else:
                digerleri.append(f)
        haric = digerleri + [Filtre(s, "!=", d[0]) if len(d) == 1 else Filtre(s, "not in", d)   # D10: not in
                             for s, d in haric_gruplari.items()]
        return esit + haric + self._olumsuz_fiil_filtreleri()

    def _olumsuz_fiil_filtreleri(self) -> list[Filtre]:
        """Karar a (D2): olumsuz fiilin önündeki kelime bir metin değerinin başıysa o değer hariç tutulur:
        "teslim edilmeyen" -> durum != 'Teslim Edildi'. Değere benzemeyen fiiller ("ulaştırılamamış") yakalanmaz."""
        filtreler = []
        for i, t in enumerate(self.t[1:], 1):
            yazi = ascii_katla(t.yuzey)
            if not OLUMSUZ_FIIL.search(yazi):
                continue
            onceki = ascii_katla(self.t[i - 1].kok)
            for ad, sp in self.pl.profil.sutunlar.items():
                if sp.tip != "metin" or sp.benzersiz_sayi > 50:
                    continue
                for deger in self.pl.profil.df[ad].dropna().unique():
                    kelimeler = ascii_katla(tr_kucuk_harf(str(deger))).split()
                    if (len(kelimeler) >= 2 and kelimeler[0] == onceki
                            and kelimeler[1][:3] == yazi[:3]):
                        filtreler.append(Filtre(ad, "!=", deger))
                        self.puanlar.append(P_OLUMSUZ_FIIL)
        return filtreler

    def _karsilastirmalar(self) -> list[Filtre]:
        filtreler = []
        for r in self.roller(KARSILASTIRMA):
            if r.sutun is None:
                self.uyarilar.append(f"'{r.ifade}' hangi sütun için anlaşılamadı; bu filtre uygulanmadı.")
                continue
            self.puanlar.append(r.puan)
            deger = int(r.deger) if isinstance(r.deger, float) and r.deger == int(r.deger) else r.deger
            filtreler.append(Filtre(r.sutun, r.op, deger))
        return filtreler


def _parca_kokleri(t) -> list[str]:
    """Komuttaki kelimenin değer parçası karşılığı: kökü, harf-rakam sınırından bölünmüş ("m2" -> m, 2)."""
    from nlu.deger_parcalari import parcalar
    if t.tur == "sayi":
        return [str(t.yuzey)] if str(t.yuzey).isdigit() else ["#"]
    kok = parcalar(t.kok)
    return list(kok) if kok else []
