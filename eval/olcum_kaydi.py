"""Dondurma-5 ölçümünün eşiksiz kayıtları (DONDURMA.md, "E3 kapı olmaktan çıktı; E4-boyunca"; 2026-12-13).

Bunlar KAPI DEĞİLDİR: hiçbiri ölçümü geçersiz kılmaz, yalnız rapora yazılır.

- isinma_bilgisi: E3 ve E3-son'un 20 tek ifadesi (HTTP dahil) için ortanca ve en çok, ms.
- gecikme_ozeti: istemcinin ölçüm boyunca kaydettiği /kodla gecikmeleri (nlu.bilge_istemci.BilgeIstemcisi.gecikmeler):
  tek ifadeli ve çok metinli (tablo) istekler ayrı.
- guc_durumu: şarja takılı mı, güç planı, güç modu (Windows 11: En iyi güç verimliliği / Dengeli / En iyi
  performans). Prosedür "şarja takılı, En iyi performans" ister; uymuyorsa rapora UYARI yazılır (kapı değil).
- IsiKaydedici: arka planda ISI_ARALIGI_SN'de bir işlemci performansı (% taban hız), frekans (MHz), ısıl bölge
  sıcaklığı (°C), pasif kısma sınırı (%) ve kısma nedeni; Windows PDH sayaçları, yönetici yetkisi gerekmez, İngilizce
  sayaç adlarıyla (PdhAddEnglishCounterW; Türkçe Windows'ta da çalışır). Isıl bölge ACPI bölgesidir (çekirdek
  sıcaklığı değil). Evreler isaret() ile işaretlenir; özet evre başına. Her evrenin duvar saati süresi de yazılır
  (isaretten sonrakine kadar; 2026-12-14, geliştirme denemesinden sonra): örnek almadan biten kısa evreler de
  görünür ve bir evrenin içindeki bekleme (örn. ısınmanın ölçülen 38,9 sn'si ile evrenin 46 dk'sı) rapordan okunur.
- HizliDuzenleme: ölçüm boyunca konsolun Hızlı Düzenleme'si (QuickEdit) kapalı, bitince eski hâline döner
  (SetConsoleMode; kullanıcı kararı 2026-12-14). Gerekçe: geliştirme denemesinde ısınma satırı konsola yazılırken
  yaklaşık 45 dk beklendi; pencerede seçim yapılınca Windows konsolu yazmayı durdurur. Kapı değil; durum rapora yazılır.
- SOGUMA_SN: K ile K+Bilge satırı arasındaki sabit soğuma beklemesi (300 sn).

Yalnız standart kütüphane.
"""
from __future__ import annotations

import ctypes
import math
import os
import statistics
import threading
import time
import uuid
from typing import Any, Callable

SOGUMA_SN = 300
ISI_ARALIGI_SN = 5.0

GUC_PLANLARI = {
    "381b4222-f694-41f0-9685-ff5bb260df2e": "Dengeli",
    "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "Yüksek performans",
    "a1841308-3541-4fab-bc81-f71556f20b4a": "Güç tasarrufu",
    "e9a42b02-d5df-448d-aa00-03f14749eb61": "Nihai performans",
}
GUC_MODLARI = {                                    # Windows güç modu (overlay) GUID'leri
    "961cc777-2547-4f9d-8174-7d86181b8a7a": "En iyi güç verimliliği",
    "00000000-0000-0000-0000-000000000000": "Dengeli",
    "3af9b8d9-7c97-431d-ad78-34a8bfea439f": "Daha iyi performans",
    "ded574b5-45a0-4f42-8737-46345c09c238": "En iyi performans",
}
ISTENEN_GUC_MODU = "En iyi performans"


# ---------------------------------------------------------------------------
# Gecikme
# ---------------------------------------------------------------------------
def isinma_bilgisi(sureler_ms: list[float], ad: str, ne_zaman: str) -> str:
    """E3 / E3-son satırı (bilgi, kapı değil)."""
    if not sureler_ms:
        return f"{ad} ({ne_zaman}; bilgi, kapı değil): ölçülmedi"
    return (f"{ad} ({ne_zaman}; bilgi, kapı değil): {len(sureler_ms)} tek ifade (HTTP dahil) ortanca "
            f"{statistics.median(sureler_ms):.1f} ms, en çok {max(sureler_ms):.1f} ms")


def _yuzdelik(degerler: list[float], p: float) -> float:
    """En yakın sıra yöntemi (p 0-100)."""
    d = sorted(degerler)
    return d[max(0, min(len(d) - 1, math.ceil(len(d) * p / 100) - 1))] if d else float("nan")


def gecikme_ozeti(gecikmeler: list[dict[str, Any]]) -> list[str]:
    """İstemcinin gecikme kaydının özeti: tek ifadeli ve çok metinli istekler ayrı (bilgi)."""
    satirlar = []
    for ad, secim in (("tek ifade", lambda g: g.get("metin") == 1), ("çok metinli", lambda g: (g.get("metin") or 0) > 1)):
        g = [x for x in gecikmeler if secim(x)]
        if not g:
            satirlar.append(f"{ad}: istek yok")
            continue
        ist = [x["istemci_ms"] for x in g]
        sun = [x["sunucu_ms"] for x in g if isinstance(x.get("sunucu_ms"), (int, float))]
        satir = (f"{ad}: {len(g)} istek, {sum(x['metin'] for x in g)} metin; istemci (HTTP dahil) ortanca "
                 f"{statistics.median(ist):.1f} ms, p90 {_yuzdelik(ist, 90):.1f}, en çok {max(ist):.1f}")
        if sun:
            satir += f"; sunucu ortanca {statistics.median(sun):.1f} ms"
        satirlar.append(satir)
    return satirlar


# ---------------------------------------------------------------------------
# Konsol: Hızlı Düzenleme
# ---------------------------------------------------------------------------
ENABLE_QUICK_EDIT_MODE = 0x0040
ENABLE_EXTENDED_FLAGS = 0x0080                     # Hızlı Düzenleme bitini değiştirmek için gerekli


class _KonsolApi:
    """Konsolun giriş arabelleği (CONIN$: stdin yönlendirilmiş olsa da pencerenin kendisi)."""

    def ac(self):
        if os.name != "nt":
            return None
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = ctypes.c_void_p
        h = k.CreateFileW("CONIN$", 0xC0000000, 0x3, None, 3, 0, None)   # okuma+yazma, paylaşımlı, OPEN_EXISTING
        return None if h in (None, ctypes.c_void_p(-1).value) else h

    def oku(self, h) -> int | None:
        m = ctypes.c_ulong()
        return m.value if ctypes.windll.kernel32.GetConsoleMode(ctypes.c_void_p(h), ctypes.byref(m)) else None

    def yaz(self, h, mod: int) -> bool:
        return bool(ctypes.windll.kernel32.SetConsoleMode(ctypes.c_void_p(h), ctypes.c_ulong(mod)))

    def kapat(self, h) -> None:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(h))


class HizliDuzenleme:
    """kapat(): Hızlı Düzenleme'yi kapatır, rapor satırı döner. geri_al(): eski modu yazar, satır döner (bir kez)."""

    def __init__(self, api=None):
        self.api = api or _KonsolApi()
        self._h = None
        self._eski: int | None = None

    def kapat(self) -> str:
        bas = "Konsol Hızlı Düzenleme (bilgi, kapı değil)"
        try:
            h = self.api.ac()
        except OSError as e:
            return f"{bas}: konsol açılamadı ({e}); ölçüm sürer, pencereye tıklamayın"
        if h is None:
            return f"{bas}: konsol yok, uygulanmadı"
        eski = self.api.oku(h)
        if eski is None:
            self.api.kapat(h)
            return f"{bas}: konsol modu okunamadı, uygulanmadı; pencereye tıklamayın"
        if not eski & ENABLE_QUICK_EDIT_MODE and eski & ENABLE_EXTENDED_FLAGS:
            self.api.kapat(h)
            return f"{bas}: zaten kapalıydı (mod 0x{eski:04x})"
        yeni = (eski | ENABLE_EXTENDED_FLAGS) & ~ENABLE_QUICK_EDIT_MODE
        if not self.api.yaz(h, yeni) or (okunan := self.api.oku(h)) is None or okunan & ENABLE_QUICK_EDIT_MODE:
            self.api.kapat(h)
            return f"{bas}: KAPATILAMADI (mod 0x{eski:04x}); ölçüm sürer, pencereye tıklamayın"
        self._h, self._eski = h, eski
        return (f"{bas}: ölçüm boyunca kapalı (mod 0x{eski:04x} -> 0x{okunan:04x}, geri okundu); "
                "bitince eski hâline döner")

    def geri_al(self) -> str | None:
        if self._h is None:
            return None
        h, eski, self._h = self._h, self._eski, None
        tamam = self.api.yaz(h, eski) and self.api.oku(h) == eski
        self.api.kapat(h)
        return (f"Konsol Hızlı Düzenleme: eski hâline döndü (mod 0x{eski:04x})" if tamam else
                f"Konsol Hızlı Düzenleme: eski hâline DÖNDÜRÜLEMEDİ (mod 0x{eski:04x}); pencere özelliklerinden açın")


# ---------------------------------------------------------------------------
# Güç
# ---------------------------------------------------------------------------
class _GucDurumu(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]


def guc_durumu() -> dict[str, Any] | None:
    """{"sarjda": True/False/None, "pil_yuzde", "guc_plani", "guc_plani_guid", "guc_modu", "guc_modu_guid"};
    Windows dışında None. Okunamayan alan None."""
    if os.name != "nt":
        return None
    d: dict[str, Any] = {"sarjda": None, "pil_yuzde": None, "guc_plani": None, "guc_plani_guid": None,
                         "guc_modu": None, "guc_modu_guid": None}
    s = _GucDurumu()
    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
        d["sarjda"] = {0: False, 1: True}.get(s.ACLineStatus)
        d["pil_yuzde"] = None if s.BatteryLifePercent == 255 else s.BatteryLifePercent
    try:
        pp = ctypes.WinDLL("powrprof")
        p = ctypes.c_void_p()
        if pp.PowerGetActiveScheme(None, ctypes.byref(p)) == 0 and p.value:
            g = str(uuid.UUID(bytes_le=ctypes.string_at(p, 16)))
            ctypes.windll.kernel32.LocalFree(p)
            d["guc_plani_guid"], d["guc_plani"] = g, GUC_PLANLARI.get(g, "tanınmadı")
        b = (ctypes.c_byte * 16)()
        if pp.PowerGetEffectiveOverlayScheme(ctypes.byref(b)) == 0:
            g = str(uuid.UUID(bytes_le=bytes(b)))
            d["guc_modu_guid"], d["guc_modu"] = g, GUC_MODLARI.get(g, "tanınmadı")
    except (OSError, AttributeError):
        pass
    return d


def guc_satirlari(d: dict[str, Any] | None) -> list[str]:
    """Rapor satırları; prosedüre ("şarja takılı, En iyi performans") uymuyorsa UYARI (kapı değil)."""
    if d is None:
        return ["Güç: okunamadı (Windows değil)"]
    sarj = {True: "şarja takılı", False: "PİLDE", None: "şarj durumu okunamadı"}[d.get("sarjda")]
    satirlar = [f"Güç: {sarj} (pil %{d.get('pil_yuzde')}); güç planı {d.get('guc_plani')} "
                f"({d.get('guc_plani_guid')}); güç modu {d.get('guc_modu')} ({d.get('guc_modu_guid')})"]
    eksik = ([] if d.get("sarjda") is True else ["şarja takılı değil"]) + \
            ([] if d.get("guc_modu") == ISTENEN_GUC_MODU else [f"güç modu {ISTENEN_GUC_MODU} değil"])
    if eksik:
        satirlar.append(f"UYARI (kapı değil): prosedür \"şarja takılı, {ISTENEN_GUC_MODU}\" ister: "
                        + "; ".join(eksik))
    return satirlar


# ---------------------------------------------------------------------------
# Isı ve işlemci performansı (PDH)
# ---------------------------------------------------------------------------
PDH_SAYACLARI = {
    "performans_yuzde": r"\Processor Information(_Total)\% Processor Performance",
    "frekans_mhz": r"\Processor Information(_Total)\Processor Frequency",
    "sicaklik_k": r"\Thermal Zone Information(*)\Temperature",
    "pasif_sinir_yuzde": r"\Thermal Zone Information(*)\% Passive Limit",
    "kisma_nedeni": r"\Thermal Zone Information(*)\Throttle Reasons",
}
# birden çok ısıl bölge varsa: sıcaklıkta en yükseği, pasif sınırda en düşüğü, kısma nedeninde en büyüğü
_BIRLESTIR = {"performans_yuzde": max, "frekans_mhz": max, "sicaklik_k": max, "pasif_sinir_yuzde": min,
              "kisma_nedeni": max}


class _PdhDeger(ctypes.Structure):
    _fields_ = [("CStatus", ctypes.c_ulong), ("_dolgu", ctypes.c_ulong), ("doubleValue", ctypes.c_double)]


class _PdhOge(ctypes.Structure):
    _fields_ = [("szName", ctypes.c_wchar_p), ("FmtValue", _PdhDeger)]


class PdhOkuyucu:
    """oku() -> {"performans_yuzde", "frekans_mhz", "sicaklik_c", "pasif_sinir_yuzde", "kisma_nedeni"} (okunamayan
    alan None). Oran sayaçları iki toplama ister: ilk okumada performans None olabilir."""

    def __init__(self):
        if os.name != "nt":
            raise OSError("PDH yalnız Windows'ta")
        self.pdh = ctypes.WinDLL("pdh")
        self.sorgu = ctypes.c_void_p()
        if self.pdh.PdhOpenQueryW(None, None, ctypes.byref(self.sorgu)) != 0:
            raise OSError("PdhOpenQueryW")
        self.tutamaclar = {}
        for ad, yol in PDH_SAYACLARI.items():
            h = ctypes.c_void_p()
            if self.pdh.PdhAddEnglishCounterW(self.sorgu, yol, None, ctypes.byref(h)) == 0:
                self.tutamaclar[ad] = h
        self.pdh.PdhCollectQueryData(self.sorgu)

    def _dizi(self, h) -> list[float]:
        n, sayi = ctypes.c_ulong(0), ctypes.c_ulong(0)
        self.pdh.PdhGetFormattedCounterArrayW(h, 0x200, ctypes.byref(n), ctypes.byref(sayi), None)   # PDH_FMT_DOUBLE
        if not n.value:
            return []
        tampon = ctypes.create_string_buffer(n.value)
        if self.pdh.PdhGetFormattedCounterArrayW(h, 0x200, ctypes.byref(n), ctypes.byref(sayi), tampon) != 0:
            return []
        dizi = ctypes.cast(tampon, ctypes.POINTER(_PdhOge))
        return [dizi[i].FmtValue.doubleValue for i in range(sayi.value) if dizi[i].FmtValue.CStatus in (0, 1)]

    def oku(self) -> dict[str, float | None]:
        self.pdh.PdhCollectQueryData(self.sorgu)
        d: dict[str, float | None] = {}
        for ad in PDH_SAYACLARI:
            degerler = self._dizi(self.tutamaclar[ad]) if ad in self.tutamaclar else []
            d[ad] = _BIRLESTIR[ad](degerler) if degerler else None
        k = d.pop("sicaklik_k")
        d["sicaklik_c"] = None if k is None else round(k - 273.15, 1)
        return d

    def kapat(self) -> None:
        self.pdh.PdhCloseQuery(self.sorgu)


class IsiKaydedici:
    """Arka planda aralik_sn'de bir okuyucu()'yu kaydeder; isaret(evre) sonraki örneklerin evresini belirler.
    okuyucu verilmezse PdhOkuyucu; açılamazsa kayıt boş kalır ve özet bunu yazar (ölçüm sürer)."""

    def __init__(self, okuyucu: Callable[[], dict | None] | None = None, aralik_sn: float = ISI_ARALIGI_SN,
                 saat: Callable[[], float] = time.monotonic):
        self.aralik_sn = aralik_sn
        self.saat = saat
        self.hata: str | None = None
        self._pdh = None
        if okuyucu is None:
            try:
                self._pdh = PdhOkuyucu()
                okuyucu = self._pdh.oku
            except OSError as e:
                self.hata = str(e)
        self.okuyucu = okuyucu
        self.evre = "başlangıç"
        self.ornekler: list[tuple[str, dict]] = []
        self._evreler: list[str] = []
        self._sure: dict[str, float] = {}               # evre -> kapanmış dilimlerin toplam süresi (sn)
        self._isaretli: list[str] = []                  # isaret() ile açılan evreler, sırayla
        self._evre_bas = saat()
        self._kilit = threading.Lock()
        self._dur = threading.Event()
        self._is: threading.Thread | None = None

    def isaret(self, evre: str) -> None:
        with self._kilit:
            simdi = self.saat()
            self._sure[self.evre] = self._sure.get(self.evre, 0.0) + simdi - self._evre_bas
            self.evre, self._evre_bas = evre, simdi
            if evre not in self._isaretli:
                self._isaretli.append(evre)

    def evre_sureleri(self) -> dict[str, float]:
        """Evre -> duvar saati süresi (sn); açık evre şu ana kadar sayılır."""
        with self._kilit:
            d = dict(self._sure)
            d[self.evre] = d.get(self.evre, 0.0) + self.saat() - self._evre_bas
        return d

    def ornekle(self) -> None:
        if self.okuyucu is None:
            return
        try:
            d = self.okuyucu()
        except OSError as e:
            self.hata = str(e)
            return
        if d:
            with self._kilit:
                self.ornekler.append((self.evre, d))
                if self.evre not in self._evreler:
                    self._evreler.append(self.evre)

    def baslat(self) -> "IsiKaydedici":
        def dongu():
            while not self._dur.wait(self.aralik_sn):
                self.ornekle()
        self._is = threading.Thread(target=dongu, name="isi_kaydedici", daemon=True)
        self._is.start()
        return self

    def durdur(self) -> None:
        self._dur.set()
        if self._is is not None:
            self._is.join(timeout=self.aralik_sn + 5)
        if self._pdh is not None:
            self._pdh.kapat()
            self._pdh = None

    def ozet_satirlari(self) -> list[str]:
        if self.okuyucu is None:
            return [f"Isı/işlemci kaydı: sayaçlar açılamadı ({self.hata})"]
        sureler = self.evre_sureleri()
        with self._kilit:
            ornekler, ornekli, isaretli = list(self.ornekler), list(self._evreler), list(self._isaretli)
        if not ornekler:
            return [f"Isı/işlemci kaydı: örnek yok{f' ({self.hata})' if self.hata else ''}"]
        evreler = [e for e in ornekli if e not in isaretli] + isaretli       # başlangıç yalnız örnekliyse, önde
        satirlar = [f"Isı/işlemci kaydı ({self.aralik_sn:g} sn'de bir; bilgi, kapı değil; ısıl bölge ACPI bölgesi; "
                    f"süre: evrenin duvar saati süresi):"]
        for evre in evreler:
            d = [x for e, x in ornekler if e == evre]
            sure = f"{evre} (süre {_sure_metni(sureler.get(evre, 0.0))})"
            if not d:
                satirlar.append(f"- {sure}: örnek yok ({self.aralik_sn:g} sn'den kısa)")
                continue

            def sayi(alan):
                return [x[alan] for x in d if isinstance(x.get(alan), (int, float))]

            parca = [f"{len(d)} örnek"]
            if p := sayi("performans_yuzde"):
                parca.append(f"işlemci performansı ortanca %{statistics.median(p):.0f} (en düşük %{min(p):.0f})")
            if f := sayi("frekans_mhz"):
                parca.append(f"frekans ortanca {statistics.median(f):.0f} MHz")
            if t := sayi("sicaklik_c"):
                parca.append(f"sıcaklık ortanca {statistics.median(t):.1f} °C, en çok {max(t):.1f} °C")
            if s := sayi("pasif_sinir_yuzde"):
                parca.append(f"pasif sınır en düşük %{min(s):.0f}")
            if k := sayi("kisma_nedeni"):
                parca.append(f"kısma nedeni olan örnek {sum(1 for x in k if x)}")
            satirlar.append(f"- {sure}: " + "; ".join(parca))
        return satirlar


def _sure_metni(sn: float) -> str:
    return f"{sn:.1f} sn" if sn < 120 else f"{sn / 60:.1f} dk"


def soguma_bekle(sure_sn: float = SOGUMA_SN, yaz: Callable[[str], None] = print,
                 uyku: Callable[[float], None] = time.sleep, adim_sn: float = 60) -> None:
    """Sabit soğuma beklemesi (K ile K+Bilge arasında); adim_sn'de bir kalan süreyi yazar."""
    kalan = float(sure_sn)
    yaz(f"Soğuma beklemesi: {sure_sn:g} sn")
    while kalan > 0:
        adim = min(adim_sn, kalan)
        uyku(adim)
        kalan -= adim
        if kalan > 0:
            yaz(f"  kalan {kalan:g} sn")
