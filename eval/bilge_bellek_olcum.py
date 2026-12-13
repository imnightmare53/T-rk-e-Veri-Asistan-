"""Bilge'nin özel belleği nereye gidiyor? Yalnız ölçüm; sunucuyu ve yükleme yolunu DEĞİŞTİRMEZ (karar 2026-12-13).

Soru: Bilge sunucusu yüklendikten sonra 8,7 GB özel bellek (commit) tutuyor; beklenen ~7 GB (torch'u içe aktarmak
1,86 GB + float32 ağırlıklar 5,07 GB). Model dosyası bfloat16; yüklemedeki bf16 kopyası serbest bırakılmıyor olabilir mi?

Eğitim ortamında, Gemma ve Bilge sunucuları KAPALIYKEN, temiz ortamda (DONDURMA.md, ölçüm günü prosedürü 2-4):

    %USERPROFILE%\\yerel_modeller\\egitim\\venv\\Scripts\\python -X utf8 eval\\bilge_bellek_olcum.py

Model sunucudakiyle AYNI yoldan yüklenir (nlu/bilge_sunucu.py içindeki BilgeKodlayici, dosya yolundan yüklenir).
Ölçülenler:
  1. Aşamalar: başlangıç, torch, sentence-transformers, model yüklendi, gc sonrası, kart çifti, 346 metin (deneydeki
     tek seferlik kodlama, HTTP'siz; süre ve bilge_sinama_cpu_float32.npz'ye en büyük fark): her birinde özel bellek,
     çalışma kümesi, tepe değerleri, sistemin boş belleği.
  2. Tensör sayımı: modelin parametre ve tamponları dtype'a göre; Python'dan erişilebilen bütün CPU tensörlerinin
     depoları (tekil), modele ait olmayanlar dtype'a göre ve en büyükleri. C++ tarafında tutulan bir kopya bu yolla
     görülmez; o durumda yalnız açıklanamayan fark kalır.
  3. Bellek bölgeleri (VirtualQueryEx): özel / eşlenmiş / DLL, eşlenmiş dosyalar (model.safetensors hâlâ eşli mi),
     64 MB'tan büyük özel bölgeler.
Rapor: eval/results/<tarih>_bilge_bellek.md (+ .json). Taze dosya okunmaz; yalnız deneyin sınama metinleri.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import gc
import importlib.util
import itertools
import json
import os
import socket
import sys
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
ONBELLEK = KOK / "models" / "embedding"
MB = 2 ** 20


def _yukle(ad: str, yol: Path):
    spec = importlib.util.spec_from_file_location(ad, yol)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


bs = _yukle("bilge_sunucu", KOK / "nlu" / "bilge_sunucu.py")          # proje paketini içe aktarmadan
to = _yukle("temiz_ortam", KOK / "eval" / "temiz_ortam.py")


# ---------------------------------------------------------------------------
# Bellek bölgeleri (salt okunur)
# ---------------------------------------------------------------------------
class _MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", w.DWORD), ("PartitionId", w.WORD), ("RegionSize", ctypes.c_size_t),
                ("State", w.DWORD), ("Protect", w.DWORD), ("Type", w.DWORD)]


def bolgeler() -> dict:
    """Bu sürecin taahhüt edilmiş bölgeleri, MB: tür/koruma toplamları, eşlenmiş dosyalar, büyük özel bölgeler."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.VirtualQueryEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
    k32.VirtualQueryEx.restype = ctypes.c_size_t
    psapi.GetMappedFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_ulong]
    h = k32.GetCurrentProcess()
    tur_adi = {0x20000: "ozel", 0x40000: "eslenmis", 0x1000000: "dll"}
    koruma_adi = {0x01: "NOACCESS", 0x02: "R", 0x04: "RW", 0x08: "WRITECOPY", 0x20: "RX", 0x40: "RWX",
                  0x80: "RX_WRITECOPY"}
    toplam, eslenmis, buyuk = defaultdict(int), defaultdict(int), []
    adres, m = 0, _MBI()
    while k32.VirtualQueryEx(h, ctypes.c_void_p(adres), ctypes.byref(m), ctypes.sizeof(m)):
        if m.State == 0x1000:                                   # MEM_COMMIT
            tur = tur_adi.get(m.Type, hex(m.Type))
            kor = koruma_adi.get(m.Protect & 0xFF, hex(m.Protect))
            toplam[f"{tur} {kor}"] += m.RegionSize
            if tur == "eslenmis":
                ad = ctypes.create_unicode_buffer(520)
                psapi.GetMappedFileNameW(h, ctypes.c_void_p(adres), ad, 520)
                eslenmis[f"{ad.value.rsplit(chr(92), 1)[-1] or '(sayfa dosyası)'} {kor}"] += m.RegionSize
            if tur == "ozel" and m.RegionSize >= 64 * MB:
                buyuk.append(m.RegionSize)
        adres = (m.BaseAddress or 0) + m.RegionSize
        if adres >= 2 ** 47:
            break
    return {"tur_koruma_mb": {k: round(v / MB) for k, v in sorted(toplam.items(), key=lambda x: -x[1]) if v >= MB},
            "eslenmis_dosyalar_mb": {k: round(v / MB) for k, v in sorted(eslenmis.items(), key=lambda x: -x[1])
                                     if v >= 10 * MB},
            "ozel_64mb_ustu": sorted((round(x / MB) for x in buyuk), reverse=True)}


# ---------------------------------------------------------------------------
# Tensör sayımı
# ---------------------------------------------------------------------------
def tensor_sayimi(model) -> dict:
    import torch
    model_depolari: dict[int, tuple[str, int]] = {}
    model_dtype = defaultdict(int)
    for t in itertools.chain(model.parameters(), model.buffers()):
        st = t.untyped_storage()
        if st.data_ptr() not in model_depolari:
            model_depolari[st.data_ptr()] = (str(t.dtype), st.nbytes())
            model_dtype[str(t.dtype)] += st.nbytes()
    gc.collect()
    diger: dict[int, tuple[str, int, tuple]] = {}
    for o in gc.get_objects():
        if not isinstance(o, torch.Tensor):
            continue
        try:
            if o.device.type != "cpu" or o.is_meta:
                continue
            st = o.untyped_storage()
            ptr, n = st.data_ptr(), st.nbytes()
        except Exception:
            continue
        if n and ptr not in model_depolari and ptr not in diger:
            diger[ptr] = (str(o.dtype), n, tuple(o.shape))
    diger_dtype = defaultdict(int)
    for dt, n, _ in diger.values():
        diger_dtype[dt] += n
    en_buyuk = sorted(diger.values(), key=lambda x: -x[1])[:10]
    return {"model_mb": {k: round(v / MB, 1) for k, v in model_dtype.items()},
            "model_depo_sayisi": len(model_depolari),
            "model_disi_mb": {k: round(v / MB, 1) for k, v in diger_dtype.items()},
            "model_disi_depo_sayisi": len(diger),
            "model_disi_en_buyuk": [{"dtype": d, "mb": round(n / MB, 1), "sekil": list(s)} for d, n, s in en_buyuk]}


# ---------------------------------------------------------------------------
def on_kosullar() -> list[str]:
    """Gemma ve Bilge sunucuları kapalı olmalı. Dönen liste boş değilse ölçüm başlamaz."""
    sorunlar = []
    adlar = to.surec_adlari() or []
    if any(a.lower() == "llama-server.exe" for a in adlar):
        sorunlar.append("llama-server (Gemma) çalışıyor")
    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex((bs.ADRES, bs.PORT)) == 0:
            sorunlar.append(f"{bs.ADRES}:{bs.PORT} açık (Bilge sunucusu çalışıyor)")
    return sorunlar


def main() -> int:
    if os.name != "nt":
        print("Yalnız Windows.", file=sys.stderr)
        return 2
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    sorunlar = on_kosullar()
    if sorunlar:
        print("Ölçüm başlamadı: " + "; ".join(sorunlar), file=sys.stderr)
        return 2
    rapor = [f"# Bilge bellek ölçümü ({time.strftime('%Y-%m-%d %H:%M')})", "",
             "Yalnız ölçüm; sunucu ve yükleme yolu değişmedi. Model sunucudaki BilgeKodlayici ile yüklendi.", ""]
    kayit: dict = {"tarih": time.strftime("%Y-%m-%d %H:%M"), "asamalar": []}

    def yaz(s: str = "") -> None:
        print(s, flush=True)
        rapor.append(s)

    yaz("## Ortam")
    for satir in to.uyari_satirlari(to.acik_uygulamalar()):
        yaz(satir)
    yaz(f"sistem başlangıçta: {bs.sistem_bellegi()}")

    def asama(ad: str, **ek) -> dict:
        a = {"asama": ad, "surec_mb": bs.surec_bellegi(), "sistem_mb": bs.sistem_bellegi(), **ek}
        kayit["asamalar"].append(a)
        print(f"[{ad}] {a['surec_mb']}", flush=True)
        return a

    asama("başlangıç")
    t0 = time.perf_counter()
    import torch  # noqa: E402
    asama("torch içe aktarıldı", sn=round(time.perf_counter() - t0, 1))
    t0 = time.perf_counter()
    import numpy as np  # noqa: E402
    import sentence_transformers  # noqa: E402,F401
    asama("sentence-transformers içe aktarıldı", sn=round(time.perf_counter() - t0, 1))
    t0 = time.perf_counter()
    kod = bs.BilgeKodlayici(bs.MODEL_DIZIN)
    asama("model yüklendi", sn=round(time.perf_counter() - t0, 1))
    gc.collect()
    asama("gc sonrası")
    kayit["bolgeler_yukleme_sonu"] = bolgeler()
    kayit["tensorler"] = tensor_sayimi(kod.model)
    asama("tensör sayımından sonra")

    v = kod.kodla(["Yarınki toplantı iptal edildi.", "Yarın planlanan görüşme yapılmayacak."])
    asama("kart çifti kodlandı", benzerlik=round(float(v[0] @ v[1]), 4))

    sinama = json.loads((ONBELLEK / "metinler_sinama.json").read_text(encoding="utf-8"))
    hepsi = sorted({m for l in sinama["ifadeler"].values() for m in l} | {m for l in sinama["sutunlar"].values()
                                                                         for m in l})
    t0 = time.perf_counter()
    v = kod.kodla(hepsi)
    sure = time.perf_counter() - t0
    ref = np.load(ONBELLEK / "bilge_sinama_cpu_float32.npz", allow_pickle=False)
    ref_v = {" ".join(str(m).split()): x for m, x in zip(ref["metinler"], ref["vektorler"])}
    fark = max(float(np.abs(v[i] - ref_v[" ".join(m.split())]).max()) for i, m in enumerate(hepsi))
    asama(f"{len(hepsi)} metin kodlandı", sn=round(sure, 2), en_buyuk_fark=fark)
    kayit["bolgeler_son"] = bolgeler()
    kayit["surumler"] = bs.surumler()

    # --- rapor ---------------------------------------------------------------
    yaz("\n## Aşamalar (MB)")
    yaz("| Aşama | süre (sn) | özel | tepe özel | çalışma kümesi | tepe çalışma kümesi | boş fiziksel | boş sanal |")
    yaz("|---|---|---|---|---|---|---|---|")
    for a in kayit["asamalar"]:
        s, y = a["surec_mb"], a["sistem_mb"]
        yaz(f"| {a['asama']} | {a.get('sn', '')} | {s['ozel']} | {s['tepe_ozel']} | {s['calisma_kumesi']} | "
            f"{s['tepe_calisma_kumesi']} | {y['fiziksel_bos']} | {y['sanal_bos']} |")
    t = kayit["tensorler"]
    yaz("\n## Tensörler (MB)")
    yaz(f"- modelin parametre ve tamponları: {t['model_mb']} ({t['model_depo_sayisi']} depo)")
    yaz(f"- modele ait olmayan, Python'dan erişilebilen CPU tensörleri: {t['model_disi_mb']} "
        f"({t['model_disi_depo_sayisi']} depo)")
    for x in t["model_disi_en_buyuk"]:
        yaz(f"  - {x['dtype']} {x['mb']} MB, şekil {x['sekil']}")
    for ad in ("bolgeler_yukleme_sonu", "bolgeler_son"):
        b = kayit[ad]
        yaz(f"\n## Bellek bölgeleri: {'yükleme sonu' if ad.endswith('sonu') else '346 metinden sonra'} (MB)")
        yaz(f"- tür/koruma: {b['tur_koruma_mb']}")
        yaz(f"- eşlenmiş dosyalar (≥ 10 MB): {b['eslenmis_dosyalar_mb'] or 'yok'}")
        yaz(f"- 64 MB'tan büyük özel bölgeler: {b['ozel_64mb_ustu']}")

    st = next(a for a in kayit["asamalar"] if a["asama"].startswith("sentence"))["surec_mb"]["ozel"]
    yk = next(a for a in kayit["asamalar"] if a["asama"] == "gc sonrası")["surec_mb"]
    agirlik = sum(t["model_mb"].values())
    bf16_disi = t["model_disi_mb"].get("torch.bfloat16", 0.0)
    yaz("\n## Özet")
    yaz(f"- yükleme sonrası özel bellek {yk['ozel']} MB = kütüphaneler (sentence-transformers'tan sonra) {st} + "
        f"model tensörleri {agirlik:.0f} + açıklanamayan {yk['ozel'] - st - agirlik:.0f}")
    yaz(f"- yüklemede tepe özel − yükleme sonu özel: {yk['tepe_ozel'] - yk['ozel']} MB (geçici kopya izi)")
    yaz(f"- modele ait olmayan bf16 tensörler: {bf16_disi} MB "
        + ("→ Python'dan erişilebilen bir bf16 kopya VAR" if bf16_disi >= 100 else
           "→ Python'dan erişilebilen bf16 kopya YOK (fark varsa tensör dışında ya da C++ tarafında)"))
    yaz(f"- model.safetensors yükleme sonunda eşli mi: "
        f"{any('model.safetensors' in k for k in kayit['bolgeler_yukleme_sonu']['eslenmis_dosyalar_mb'])}")
    yaz(f"- 346 metin (HTTP'siz): {kayit['asamalar'][-1]['sn']} sn (deneyde 48,39 sn); npz'ye en büyük fark "
        f"{kayit['asamalar'][-1]['en_buyuk_fark']:.2e}")

    cikti = KOK / "eval" / "results" / f"{date.today()}_bilge_bellek"
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.with_suffix(".md").write_text("\n".join(rapor) + "\n", encoding="utf-8")
    cikti.with_suffix(".json").write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nRapor: {cikti.with_suffix('.md')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
