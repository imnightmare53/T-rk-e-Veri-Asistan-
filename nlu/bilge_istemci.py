"""Bilge vektör sunucusunun istemcisi (proje ortamı; torch gerekmez). Sunucu: nlu/bilge_sunucu.py.

Üç mod (Ayarlar.bilge; tasarım onayı 2026-12-13):

    kapali        varsayılan; Bilge hiç kullanılmaz (bugünkü K). Dondurma-5 karar kuralı sonuçlanana kadar arayüz
                  ve geliştirme ölçümleri bu modda.
    istege_bagli  yalnız K+Bilge ürüne girerse (arayüz). Sunucuya ulaşılamazsa uyarı verilir, kodla() None döner
                  ve bu oturumda K ile devam edilir.
    zorunlu       YALNIZ taze_tur5 ölçümünün K+Bilge satırı. Her hata BilgeHatasi fırlatır; K'ya düşen kod bu
                  modda yoktur (yakalayıp yutan dal yalnız istege_bagli'de).

Zaman sınırı (DONDURMA.md, "Dondurma-5: zaman sınırı ve gönderilemeyen cevaplar"): /kodla için
max(30 sn, metin sayısı × 1 sn); deneyde CPU float32'de metin başına ~140 ms (346 metin 48,39 sn), yani ~7 kat pay.
/saglik için 30 sn. kodla(..., zaman_asimi=...) çağrıya özel sınır verir (yalnız gidiş-dönüş betiğinin 5. adımı).

zorunlu modda geçersizlik nedenleri: bağlantı reddi, zaman aşımı, HTTP 200 dışı, bozuk JSON, vektör sayısı/boyutu/
dtype uyuşmazlığı, NaN/sonsuz değer, istek numarası atlaması (sunucu yeniden başladı ya da başka bir istemci
kullandı), kimliğin ön kayıttan farklı olması (eval/bilge_kimlik.json), bitişte sayaç ya da pid farkı ya da
sunucunun gönderemediği bir cevap (gonderilemeyen_sayisi > 0) ya da istemcinin açtığı bellek penceresinin
değişmiş olması (başka biri yeni pencere açmış).

Gecikme kaydı (2026-12-13; eşiksiz, yalnız rapora): her /kodla için metin sayısı, istemcinin ölçtüğü süre (HTTP
dahil) ve sunucunun bildirdiği süre `gecikmeler` listesine eklenir. Metin kaydedilmez.

Gruplama (ölçüm ile gidiş-dönüş betiği aynı yolu kullanır): tablo yüklenince tablonun bütün sütun metinleri TEK
istekte (tablo_kodla); anlam katmanına giden her ifade tek başına, tek istekte (ifade_kodla).
"""
from __future__ import annotations

import base64
import json
import math
import os
import time
import urllib.error
import urllib.request
from enum import Enum
from pathlib import Path
from typing import Any

import numpy as np

from nlu.bilge_kurallari import istek_denetimi, tablo_kimligi

SUNUCU = os.environ.get("TVA_BILGE_SUNUCU", "http://127.0.0.1:8081")
ZAMAN_ASIMI_SN = 30.0             # /saglik ve /kodla'nın alt sınırı
METIN_BASINA_SN = 1.0             # /kodla: max(ZAMAN_ASIMI_SN, metin sayısı × METIN_BASINA_SN)
BEKLENEN_KIMLIK = Path(__file__).resolve().parents[1] / "eval" / "bilge_kimlik.json"

# /saglik'ta ön kayıtla karşılaştırılan alanlar (sha256 ayrıca, dosya dosya)
KIMLIK_ALANLARI = ("model", "aygit", "dtype", "havuzlama", "normalize", "istem", "toplu", "boyut",
                   "torch_is_parcacigi", "torch_arasi_is_parcacigi")
SURUM_ALANLARI = ("torch", "transformers", "sentence_transformers")


def _duz(m: str) -> str:
    return " ".join(m.split())


class BilgeModu(str, Enum):
    KAPALI = "kapali"
    ISTEGE_BAGLI = "istege_bagli"
    ZORUNLU = "zorunlu"


class BilgeHatasi(BaseException):
    """zorunlu modda her hata: ölçüm durur ve geçersiz sayılır.

    BaseException'dan türer (2026-12-13): planlayıcı (nlu/planner.py, Planlayici.planla) her Exception'ı yakalayıp
    komutu "anlaşılamadı" sayar; RuntimeError olsaydı Bilge hatası orada yutulur, K+Bilge satırı fark edilmeden
    K'ya düşerdi. İstemci ayrıca gördüğü hataları sayar (zorunlu_hatalar), bitiş denetimi bunu da denetler."""


def beklenen_kimlik(yol: Path = BEKLENEN_KIMLIK) -> dict[str, Any]:
    return json.loads(yol.read_text(encoding="utf-8"))


def kimlik_farklari(saglik: dict[str, Any], beklenen: dict[str, Any]) -> list[str]:
    """Sunucunun /saglik kimliği ile ön kayıt arasındaki farklar (boş liste: aynı)."""
    farklar = [f"{a}: {saglik.get(a)!r} (beklenen {beklenen.get(a)!r})"
               for a in KIMLIK_ALANLARI if saglik.get(a) != beklenen.get(a)]
    s_sur, b_sur = saglik.get("surumler") or {}, beklenen.get("surumler") or {}
    farklar += [f"sürüm {a}: {s_sur.get(a)!r} (beklenen {b_sur.get(a)!r})"
                for a in SURUM_ALANLARI if s_sur.get(a) != b_sur.get(a)]
    s_sha, b_sha = saglik.get("sha256") or {}, beklenen.get("sha256") or {}
    if not b_sha:
        farklar.append("ön kayıtta SHA-256 listesi yok")
    farklar += [f"SHA-256 farklı: {d}" for d in sorted(set(s_sha) | set(b_sha)) if s_sha.get(d) != b_sha.get(d)]
    return farklar


def _vektor_coz(b64: str, boyut: int) -> np.ndarray:
    ham = base64.b64decode(b64.encode("ascii"), validate=True)
    if len(ham) != 4 * boyut:
        raise ValueError("vektör uzunluğu")
    return np.frombuffer(ham, dtype="<f4").astype(np.float32)


class BilgeIstemcisi:
    def __init__(self, mod: BilgeModu | str = BilgeModu.KAPALI, adres: str = SUNUCU,
                 zaman_asimi: float = ZAMAN_ASIMI_SN, beklenen: dict[str, Any] | None = None,
                 metin_basina_sn: float = METIN_BASINA_SN):
        self.mod = BilgeModu(mod)
        self.adres = adres.rstrip("/")
        self.zaman_asimi = zaman_asimi
        self.metin_basina_sn = metin_basina_sn
        self.beklenen = beklenen
        if self.mod is BilgeModu.ZORUNLU and beklenen is None:
            raise ValueError("zorunlu mod ön kayıttaki kimlikle çalışır (beklenen=beklenen_kimlik())")
        self.etkin = self.mod is not BilgeModu.KAPALI
        self.istek_sayisi = 0            # bu istemcinin gönderdiği POST /kodla sayısı
        self.gecikmeler: list[dict[str, Any]] = []   # {"metin": n, "istemci_ms", "sunucu_ms"}; başarılı istekler
        self.pencere_no: int | None = None           # bellek_penceresi_baslat()'ın açtığı pencere
        self.zorunlu_hatalar: list[str] = []         # zorunlu modda fırlatılan her hata (yutulsa da kalır)
        self.uyarilar: list[str] = []
        self.ilk: dict[str, Any] | None = None   # baslat(): pid, baslangic, sunucunun o anki istek sayısı
        self.boyut: int | None = None
        self._acici = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # vekil sunucu yok

    # --- iç ----------------------------------------------------------------
    def _hata(self, neden: str) -> None:
        if self.mod is BilgeModu.ZORUNLU:
            self.zorunlu_hatalar.append(neden)
            raise BilgeHatasi(neden)
        if self.etkin:
            self.uyarilar.append(f"Bilge'ye ulaşılamadı ({neden}); bu oturumda K ile devam ediliyor.")
        self.etkin = False
        return None

    def kodla_zaman_siniri(self, metin_sayisi: int) -> float:
        """/kodla isteğinin zaman sınırı (sn): max(alt sınır, metin sayısı × metin başına süre)."""
        return max(self.zaman_asimi, metin_sayisi * self.metin_basina_sn)

    def _istek(self, yol: str, govde: dict | None = None, zaman_asimi: float | None = None) -> dict[str, Any]:
        """Gövdeyi kodlar ve denetler, sonra gönderir. Kodlama hatası (ör. UTF-8'e çevrilemeyen metin) ve /kodla
        kurallarına aykırı istek gönderilmeden _IstekHatasi olur; zorunlu modda BilgeHatasi (dondurma-5c: eskiden
        kodlama try dışındaydı, hata BilgeHatasi olmadan çıkıp planlayıcıda yutulabilirdi)."""
        try:
            veri = None if govde is None else json.dumps(govde, ensure_ascii=False).encode("utf-8")
        except (TypeError, ValueError) as e:            # UnicodeEncodeError ValueError'dur
            raise _IstekHatasi(f"istek gövdesi kodlanamadı ({type(e).__name__})")
        if yol == "/kodla":
            neden = istek_denetimi(govde.get("kimlik"), govde.get("metinler"))
            if neden is not None:
                raise _IstekHatasi(f"istek ön denetimi: {neden} (gönderilmedi)")
        return self._gonder(yol, veri, zaman_asimi)

    def _gonder(self, yol: str, veri: bytes | None, zaman_asimi: float | None) -> dict[str, Any]:
        """Tek ağ çağrısı (çevrimdışı ön denetimin istemcisi yalnız bunu değiştirir)."""
        istek = urllib.request.Request(self.adres + yol, data=veri, method="GET" if veri is None else "POST",
                                       headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with self._acici.open(istek, timeout=self.zaman_asimi if zaman_asimi is None else zaman_asimi) as y:
                return json.loads(y.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                neden = json.loads(e.read().decode("utf-8")).get("hata")
            except Exception:
                neden = None
            raise _IstekHatasi(f"HTTP {e.code}" + (f" ({neden})" if neden else ""))
        except TimeoutError:
            raise _IstekHatasi("zaman aşımı")
        except urllib.error.URLError as e:
            neden = "zaman aşımı" if isinstance(e.reason, TimeoutError) else f"bağlantı: {type(e.reason).__name__}"
            raise _IstekHatasi(neden)
        except (OSError, ValueError) as e:     # bağlantı koptu, bozuk JSON
            raise _IstekHatasi(f"{type(e).__name__}")

    # --- dışa açık ---------------------------------------------------------
    def saglik(self) -> dict[str, Any] | None:
        try:
            return self._istek("/saglik")
        except _IstekHatasi as e:
            return self._hata(f"/saglik: {e}")

    def baslat(self) -> dict[str, Any] | None:
        """Sunucu ayakta mı, kimliği ön kayıtla aynı mı? Sayaçların başlangıcını kaydeder."""
        if not self.etkin:
            return None
        s = self.saglik()
        if s is None:
            return None
        if s.get("durum") != "hazir":
            return self._hata(f"sunucu hazır değil: {s.get('durum')!r}")
        if self.beklenen is not None:
            farklar = kimlik_farklari(s, self.beklenen)
            if farklar:
                return self._hata("kimlik ön kayıttan farklı: " + "; ".join(farklar))
        self.ilk = {"pid": s.get("pid"), "baslangic": s.get("baslangic"), "istek_sayisi": s.get("istek_sayisi")}
        self.boyut = int(s["boyut"])
        return s

    def kodla(self, metinler: list[str], kimlik: str | None = None,
              zaman_asimi: float | None = None) -> np.ndarray | None:
        """(n, boyut) float32; istege_bagli modda hata olursa None. zaman_asimi: bu çağrıya özel sınır (sn);
        verilmezse kodla_zaman_siniri(len(metinler))."""
        if not self.etkin:
            return None
        if self.ilk is None and self.baslat() is None:
            return None
        self.istek_sayisi += 1
        try:
            sinir = self.kodla_zaman_siniri(len(metinler)) if zaman_asimi is None else zaman_asimi
            t0 = time.perf_counter()
            y = self._istek("/kodla", {"kimlik": kimlik, "metinler": list(metinler)}, sinir)
            istemci_ms = 1000 * (time.perf_counter() - t0)
        except _IstekHatasi as e:
            return self._hata(f"/kodla: {e}")
        try:
            if y.get("dtype") != "float32" or y.get("boyut") != self.boyut:
                raise ValueError(f"dtype/boyut {y.get('dtype')}/{y.get('boyut')}")
            if y.get("kimlik") != kimlik:
                raise ValueError("istek kimliği")
            b64 = y.get("vektorler_b64")
            if not isinstance(b64, list) or len(b64) != len(metinler):
                raise ValueError("vektör sayısı")
            v = np.stack([_vektor_coz(x, self.boyut) for x in b64])
            if not np.isfinite(v).all():
                raise ValueError("NaN/sonsuz değer")
        except (ValueError, TypeError, AttributeError) as e:
            return self._hata(f"/kodla yanıtı bozuk: {e}")
        if self.mod is BilgeModu.ZORUNLU:
            beklenen_no = self.ilk["istek_sayisi"] + self.istek_sayisi
            if y.get("istek_no") != beklenen_no:
                self.zorunlu_hatalar.append("istek numarası atladı")
                raise BilgeHatasi(f"istek numarası {y.get('istek_no')} (beklenen {beklenen_no}): sunucu yeniden "
                                  "başlamış ya da başka bir istemci kullanmış")
        self.gecikmeler.append({"metin": len(metinler), "istemci_ms": round(istemci_ms, 2),
                                "sunucu_ms": y.get("sure_ms")})
        return v

    def bellek_penceresi_baslat(self) -> dict[str, Any] | None:
        """Sunucuda yeni bellek penceresi açar (ölçümde K+Bilge'nin ilk komutundan hemen önce); numarasını saklar.
        Bitiş denetimi pencerenin aynı kaldığını denetler."""
        if not self.etkin:
            return None
        if self.ilk is None and self.baslat() is None:
            return None
        try:
            y = self._istek("/bellek_penceresi", {})
        except _IstekHatasi as e:
            return self._hata(f"/bellek_penceresi: {e}")
        p = y.get("bellek_penceresi") if isinstance(y, dict) else None
        if not isinstance(p, dict) or not isinstance(p.get("no"), int):
            return self._hata("/bellek_penceresi yanıtı bozuk")
        self.pencere_no = p["no"]
        return p

    def tablo_kodla(self, sutun_metinleri: list[str], kimlik: str | None = None) -> np.ndarray | None:
        """Bir tablonun bütün sütun metinleri, tek istekte."""
        return self.kodla(sutun_metinleri, kimlik)

    def ifade_kodla(self, ifade: str, kimlik: str | None = None) -> np.ndarray | None:
        """Tek ifade, tek istekte."""
        v = self.kodla([ifade], kimlik)
        return None if v is None else v[0]

    def bitis_denetimi(self) -> dict[str, Any] | None:
        """Ölçüm sonunda: sunucu aynı süreç mi, sunucunun saydığı istekler bu istemcininkiyle aynı mı, sunucunun
        gönderemediği cevap var mı (gonderilemeyen_sayisi 0 olmalı)?"""
        if not self.etkin or self.ilk is None:
            return None
        s = self.saglik()
        if s is None:
            return None
        sorunlar = []
        if self.zorunlu_hatalar:
            sorunlar.append(f"ölçüm sırasında {len(self.zorunlu_hatalar)} Bilge hatası görüldü (ilki: "
                            f"{self.zorunlu_hatalar[0]})")
        if (s.get("pid"), s.get("baslangic")) != (self.ilk["pid"], self.ilk["baslangic"]):
            sorunlar.append("sunucu süreci değişmiş (yeniden başlamış)")
        artis = (s.get("istek_sayisi") or 0) - (self.ilk["istek_sayisi"] or 0)
        if artis != self.istek_sayisi:
            sorunlar.append(f"sunucu {artis} istek saydı, istemci {self.istek_sayisi} gönderdi")
        gonderilemeyen = s.get("gonderilemeyen_sayisi")
        pencere = s.get("bellek_penceresi")
        if self.pencere_no is not None and (pencere or {}).get("no") != self.pencere_no:
            sorunlar.append(f"bellek penceresi değişmiş ({(pencere or {}).get('no')}, açılan {self.pencere_no})")
        if gonderilemeyen != 0:
            sorunlar.append(f"sunucu {gonderilemeyen} cevabı gönderemedi" if isinstance(gonderilemeyen, int)
                            else "sunucu gonderilemeyen_sayisi bildirmiyor")
        if sorunlar:
            return self._hata("bitiş denetimi: " + "; ".join(sorunlar))
        return {"istek_sayisi": self.istek_sayisi, "pid": s.get("pid"), "hata_sayisi": s.get("hata_sayisi"),
                "gonderilemeyen_sayisi": gonderilemeyen, "bellek_mb": s.get("bellek_mb"), "bellek_penceresi": pencere}


class GrupluBilgeModeli:
    """Anlam katmanının Bilge modeli, ölçümdeki gruplamayla: etkin tablonun sütun metinleri ilk ihtiyaçta tek istekte; diğer her metin (ifade) tek
    başına tek istekte. Sütun vektörleri tabloya göre ayrı tutulur (aynı metin iki tabloda olabilir)."""

    def __init__(self, istemci: BilgeIstemcisi, sutunlar: dict[str, list[str]]):
        """sutunlar: tablo -> sütun metinleri (sütun eşleştiricinin modele verdiği temsil, sırasıyla)."""
        self.istemci, self.sutunlar = istemci, {t: [_duz(m) for m in l] for t, l in sutunlar.items()}
        self.etkin_tablo: str | None = None
        self._tablo: dict[str, dict[str, np.ndarray]] = {}
        self._ifade: dict[str, np.ndarray] = {}

    def vektor(self, metin: str) -> np.ndarray:
        m = _duz(metin)
        sutunlar = self.sutunlar.get(self.etkin_tablo, [])
        if m in sutunlar:
            if self.etkin_tablo not in self._tablo:
                sira = list(self.sutunlar).index(self.etkin_tablo) + 1     # dondurma-5c: ad kimliğe girmez
                v = self.istemci.tablo_kodla(sutunlar, kimlik=tablo_kimligi(sira, self.etkin_tablo))
                self._tablo[self.etkin_tablo] = dict(zip(sutunlar, v))
            return self._tablo[self.etkin_tablo][m]
        if m not in self._ifade:
            self._ifade[m] = self.istemci.ifade_kodla(m)
        return self._ifade[m]

    def benzerlik(self, a: str, b: str) -> float:
        return float(self.vektor(a) @ self.vektor(b))


class _IstekHatasi(Exception):
    pass


def kosinus(a: np.ndarray, b: np.ndarray) -> float:
    """Vektörler L2 normalleştirilmiş geldiği için iç çarpım (deneydeki benzerlik)."""
    r = float(a.astype(np.float32) @ b.astype(np.float32))
    return r if math.isfinite(r) else float("nan")
