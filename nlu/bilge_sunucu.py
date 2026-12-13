"""Bilge-embedding-1B vektör sunucusu (dondurma-5, K+Bilge satırı; tasarım onayı 2026-12-13).

Eğitim ortamında çalışır (torch'lu ortam; deneydeki ortamın aynısı, paket değiştirilmez):

    eval\\egitim\\bilge_sunucu.bat
    <egitim>\\venv\\Scripts\\python -X utf8 nlu\\bilge_sunucu.py [--port 8081]

Bu dosya projenin başka modülünü içe aktarmaz. torch yalnız model yüklenirken içe aktarılır: proje ortamı (.venv) bu
dosyadaki HTTP katmanını ve Windows bellek yardımcılarını torch olmadan kullanabilir (testler, eval/bilge_gidis_donus).

Ayarlar deneydekinin aynısıdır (eval/EMBEDDING_DENEYI_KARARLAR.md, eval/embedding_kodla.py):
    CPU, float32, `sts` istemi, ortalama havuzlama + L2 (modelin yapılandırması), sentence-transformers encode,
    batch_size 32; torch iş parçacığı 8 (deneyde ayarlanmamıştı: ortamın varsayılanı 8; burada açıkça ayarlanır).

Açılış: (1) model klasöründeki her dosyanın SHA-256'sı, (2) model yüklenir, (3) port ANCAK ondan sonra dinlenir:
bağlantı kurulabiliyorsa model hazırdır. Yalnız 127.0.0.1. İstekler tek sırayla işlenir.

Uç noktalar:
    GET  /saglik  -> kimlik (sürümler, SHA-256, aygıt, dtype, istem, iş parçacığı), bellek, sayaçlar
    POST /kodla   {"kimlik": "k17-3", "metinler": ["ürün cins", ...]}
               -> {"kimlik", "istek_no", "boyut", "dtype": "float32", "vektorler_b64": [...], "sure_ms"}
       Vektörler float32 (küçük uçlu) baytlarının base64'üdür: JSON'da ondalığa çevirme yuvarlaması olmaz.
Günlüğe METİN YAZILMAZ (ölçümde taze_tur5 ifadeleri bu sunucudan geçer): yalnız yol, durum, metin sayısı, süre.
Süre cevap gönderilmeden önce ölçülür. İstemci beklemeyi bırakıp bağlantıyı kapattıysa (cevap gönderilemedi) satır yine
yazılır, sonuna "GÖNDERİLEMEDİ (hata türü)" eklenir ve gonderilemeyen_sayisi artar (/saglik).
"""
from __future__ import annotations

import argparse
import base64
import ctypes
import hashlib
import json
import os
import platform
import sys
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Protocol

ADRES = "127.0.0.1"
PORT = 8081
STS = "Yönerge: Anlamsal olarak benzer metni getirin\nSorgu: "
MODEL_ADI = "Bilge-embedding-1B"
IS_PARCACIGI = 8           # deneydeki değer (ortam varsayılanı; OMP/MKL_NUM_THREADS tanımlı değildi)
TOPLU = 32                 # sentence-transformers encode batch_size (deneydeki)
EN_COK_METIN = 512
EN_UZUN_METIN = 500
MODEL_DIZIN = Path(os.environ.get("TVA_MODEL_DIZIN", Path.home() / "yerel_modeller")) / MODEL_ADI


# ---------------------------------------------------------------------------
# Windows bellek bilgisi (ek paket yok; başka işletim sisteminde None)
# ---------------------------------------------------------------------------
class _SurecBellegi(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t)]


class _SistemBellegi(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def surec_bellegi(pid: int | None = None) -> dict[str, int] | None:
    """Sürecin belleği, MB: çalışma kümesi, tepe çalışma kümesi, özel (commit), tepe özel. pid None: bu süreç."""
    if os.name != "nt":
        return None
    k32, psapi = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("psapi", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    tutamac = k32.GetCurrentProcess() if pid is None else k32.OpenProcess(0x1000 | 0x0010, False, pid)
    if not tutamac:
        return None
    try:
        b = _SurecBellegi()
        b.cb = ctypes.sizeof(b)
        if not psapi.GetProcessMemoryInfo(tutamac, ctypes.byref(b), b.cb):
            return None
        mb = 2 ** 20
        return {"calisma_kumesi": b.WorkingSetSize // mb, "tepe_calisma_kumesi": b.PeakWorkingSetSize // mb,
                "ozel": b.PrivateUsage // mb, "tepe_ozel": b.PeakPagefileUsage // mb}
    finally:
        if pid is not None:
            k32.CloseHandle(tutamac)


def sistem_bellegi() -> dict[str, int] | None:
    """Sistemin belleği, MB: fiziksel toplam/boş, sanal (commit) sınır/boş."""
    if os.name != "nt":
        return None
    b = _SistemBellegi()
    b.dwLength = ctypes.sizeof(b)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(b)):
        return None
    mb = 2 ** 20
    return {"fiziksel_toplam": b.ullTotalPhys // mb, "fiziksel_bos": b.ullAvailPhys // mb,
            "sanal_sinir": b.ullTotalPageFile // mb, "sanal_bos": b.ullAvailPageFile // mb}


# ---------------------------------------------------------------------------
# Kimlik
# ---------------------------------------------------------------------------
def dosya_sha256(yol: Path, parca: int = 2 ** 22) -> str:
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        while blok := f.read(parca):
            h.update(blok)
    return h.hexdigest()


def klasor_sha256(klasor: Path) -> dict[str, str]:
    """Klasördeki her dosyanın SHA-256'sı; anahtar klasöre göre yol, '/' ile."""
    return {p.relative_to(klasor).as_posix(): dosya_sha256(p)
            for p in sorted(klasor.rglob("*")) if p.is_file()}


# ---------------------------------------------------------------------------
# Kodlayıcı: gerçek model (torch) ya da testlerdeki sahtesi
# ---------------------------------------------------------------------------
class Kodlayici(Protocol):
    boyut: int

    def kodla(self, metinler: list[str]) -> Any: ...        # (n, boyut) float32 numpy dizisi


class BilgeKodlayici:
    """Deneydeki yukle + kodla_liste (eval/embedding_kodla.py), CPU float32."""

    def __init__(self, klasor: Path, is_parcacigi: int = IS_PARCACIGI):
        import torch
        torch.set_num_threads(is_parcacigi)
        torch.set_num_interop_threads(is_parcacigi)
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(str(klasor), device="cpu", trust_remote_code=True,
                                         model_kwargs={"dtype": torch.float32})
        self.boyut = int(self.model.get_sentence_embedding_dimension())

    def kodla(self, metinler: list[str]):
        import numpy as np
        v = self.model.encode(metinler, prompt=STS, batch_size=TOPLU, normalize_embeddings=True,
                              convert_to_numpy=True, show_progress_bar=False)
        return v.astype(np.float32)


def surumler() -> dict[str, str]:
    import numpy
    import sentence_transformers
    import torch
    import transformers
    return {"python": platform.python_version(), "torch": torch.__version__,
            "transformers": transformers.__version__, "sentence_transformers": sentence_transformers.__version__,
            "numpy": numpy.__version__}


def is_parcacigi_bilgisi() -> dict[str, int]:
    import torch
    return {"torch_is_parcacigi": torch.get_num_threads(), "torch_arasi_is_parcacigi": torch.get_num_interop_threads()}


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
class Durum:
    """Sunucunun kimliği ve sayaçları (/saglik)."""

    def __init__(self, kodlayici: Kodlayici, kimlik: dict[str, Any]):
        self.kodlayici = kodlayici
        self.kimlik = kimlik
        self.istek_sayisi = 0          # gelen her POST /kodla (hatalılar dahil)
        self.metin_sayisi = 0
        self.hata_sayisi = 0
        self.gonderilemeyen_sayisi = 0  # cevap hazırlandı ama istemci bağlantıyı kapatmıştı

    def saglik(self) -> dict[str, Any]:
        return {"durum": "hazir", **self.kimlik, "boyut": self.kodlayici.boyut,
                "bellek_mb": surec_bellegi(), "istek_sayisi": self.istek_sayisi,
                "metin_sayisi": self.metin_sayisi, "hata_sayisi": self.hata_sayisi,
                "gonderilemeyen_sayisi": self.gonderilemeyen_sayisi, "pid": os.getpid()}


class _Hata(Exception):
    def __init__(self, kod: int, neden: str):
        super().__init__(neden)
        self.kod, self.neden = kod, neden


def istek_coz(govde: bytes) -> tuple[str | None, list[str]]:
    try:
        veri = json.loads(govde.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise _Hata(400, "json_bozuk")
    if not isinstance(veri, dict):
        raise _Hata(400, "json_nesne_degil")
    kimlik, metinler = veri.get("kimlik"), veri.get("metinler")
    if kimlik is not None and (not isinstance(kimlik, str) or len(kimlik) > 64):
        raise _Hata(400, "kimlik_gecersiz")
    if not isinstance(metinler, list) or not metinler:
        raise _Hata(400, "bos_liste")
    if len(metinler) > EN_COK_METIN:
        raise _Hata(400, "cok_metin")
    if not all(isinstance(m, str) and m.strip() for m in metinler):
        raise _Hata(400, "metin_gecersiz")
    if any(len(m) > EN_UZUN_METIN for m in metinler):
        raise _Hata(400, "metin_uzun")
    return kimlik, metinler


def vektor_b64(v) -> str:
    import numpy as np
    return base64.b64encode(np.ascontiguousarray(v, dtype="<f4").tobytes()).decode("ascii")


def isleyici_sinifi(durum: Durum, gunluk=sys.stderr):
    class Isleyici(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):          # varsayılan günlük kapalı (yalnız aşağıdaki satır)
            pass

        def _yaz(self, kod: int, veri: dict, n: int = 0, t0: float | None = None, sure_ms: float | None = None):
            """Cevabı gönderir ve günlüğe bir satır yazar. Süre gönderimden ÖNCE ölçülür (sure_ms verilmezse t0'dan).
            İstemci bağlantıyı kapatmışsa satır yine yazılır, sonuna GÖNDERİLEMEDİ eklenir."""
            if sure_ms is None and t0 is not None:
                sure_ms = 1000 * (time.perf_counter() - t0)
            govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
            ek = ""
            try:
                self.send_response(kod)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(govde)))
                self.end_headers()
                self.wfile.write(govde)
            except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError) as e:
                durum.gonderilemeyen_sayisi += 1
                self.close_connection = True
                ek = f" GÖNDERİLEMEDİ ({type(e).__name__})"
            sure = f" {sure_ms:.1f} ms" if sure_ms is not None else ""
            print(f"{datetime.now():%H:%M:%S} {self.command} {self.path} {kod} metin={n}{sure}{ek}", file=gunluk,
                  flush=True)

        def do_GET(self):
            if self.path == "/saglik":
                self._yaz(200, durum.saglik())
            else:
                self._yaz(404, {"hata": "yol_yok"})

        def do_POST(self):
            t0 = time.perf_counter()
            if self.path != "/kodla":
                self._yaz(404, {"hata": "yol_yok"})
                return
            durum.istek_sayisi += 1
            no = durum.istek_sayisi
            try:
                uzunluk = int(self.headers.get("Content-Length") or 0)
                kimlik, metinler = istek_coz(self.rfile.read(uzunluk))
                v = durum.kodlayici.kodla(metinler)
                if getattr(v, "shape", None) != (len(metinler), durum.kodlayici.boyut):
                    raise _Hata(500, "boyut_uyusmuyor")
            except _Hata as h:
                durum.hata_sayisi += 1
                self._yaz(h.kod, {"hata": h.neden, "istek_no": no}, t0=t0)
                return
            except Exception as e:                       # model hatası: türü bildirilir, metin bildirilmez
                durum.hata_sayisi += 1
                self._yaz(500, {"hata": "kodlama_hatasi", "tur": type(e).__name__, "istek_no": no}, t0=t0)
                return
            durum.metin_sayisi += len(metinler)
            b64 = [vektor_b64(x) for x in v]
            sure_ms = 1000 * (time.perf_counter() - t0)
            self._yaz(200, {"kimlik": kimlik, "istek_no": no, "boyut": durum.kodlayici.boyut, "dtype": "float32",
                            "vektorler_b64": b64, "sure_ms": round(sure_ms, 2)}, n=len(metinler), sure_ms=sure_ms)

    return Isleyici


def sunucu_kur(kodlayici: Kodlayici, kimlik: dict[str, Any], port: int = PORT, gunluk=sys.stderr) -> HTTPServer:
    """Yalnız 127.0.0.1; tek iş parçacıklı (istekler sırayla). port 0: boş bir port (testler)."""
    durum = Durum(kodlayici, kimlik)
    sunucu = HTTPServer((ADRES, port), isleyici_sinifi(durum, gunluk))
    sunucu.durum = durum
    return sunucu


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--model-dizin", type=Path, default=MODEL_DIZIN)
    a = ap.parse_args(argv)
    os.environ.setdefault("HF_HUB_OFFLINE", "1")             # yalnız yerel dosyalar
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    if not a.model_dizin.is_dir():
        print(f"Model klasörü yok: {a.model_dizin}", file=sys.stderr)
        return 1
    baslangic = datetime.now().isoformat(timespec="seconds")
    print(f"{MODEL_ADI}: SHA-256 hesaplanıyor ({a.model_dizin})", file=sys.stderr, flush=True)
    t0 = time.perf_counter()
    sha = klasor_sha256(a.model_dizin)
    sha_sn = time.perf_counter() - t0
    print("Model yükleniyor (CPU, float32)", file=sys.stderr, flush=True)
    t0 = time.perf_counter()
    kodlayici = BilgeKodlayici(a.model_dizin)
    yukleme_sn = time.perf_counter() - t0
    kimlik = {"model": MODEL_ADI, "aygit": "cpu", "dtype": "float32", "havuzlama": "mean", "normalize": True,
              "istem": STS, "toplu": TOPLU, "surumler": surumler(), **is_parcacigi_bilgisi(), "sha256": sha,
              "sha_sn": round(sha_sn, 1), "yukleme_sn": round(yukleme_sn, 1),
              "yukleme_sonu_bellek_mb": surec_bellegi(), "baslangic": baslangic}
    sunucu = sunucu_kur(kodlayici, kimlik, a.port)
    print(json.dumps({k: v for k, v in kimlik.items() if k != "sha256"}, ensure_ascii=False), file=sys.stderr)
    print(f"Hazır: http://{ADRES}:{a.port} (SHA {sha_sn:.1f} sn, yükleme {yukleme_sn:.1f} sn)", file=sys.stderr,
          flush=True)
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
