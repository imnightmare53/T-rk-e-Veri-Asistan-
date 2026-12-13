"""Dondurma-5 bellek kapıları (DONDURMA.md, "bellek kapıları yeniden tasarlandı" ve "E3 kapı olmaktan çıktı;
E4-boyunca"; 2026-12-13).

Eski E1/E2 (boş FİZİKSEL bellek) bu makinede ulaşılamaz olduğu için kaldırıldı; yerine:

    E4  Bilge çalışma kümesi >= 5500 MB    K+Bilge'nin ilk komutundan önce ve ölçüm sonunda
        (model tensörleri 1.268.058.112 × 4 bayt = 4837 MB + sentence-transformers sonrası kütüphane çalışma
        kümesi 759 MB = 5596 MB, aşağı yuvarlandı)
    E5  boş sanal bellek >= 17,5 GB         sunucular başlamadan önce (eski E1'in sanal yarısı, formül aynen)
    E6  boş sanal bellek >= 2,0 GB          iki sunucu yüklü, K+Bilge'nin ilk komutundan önce
    E4-boyunca  Bilge çalışma kümesi K+Bilge satırı boyunca hiçbir anda < 5500 MB değil (sunucunun bellek
        penceresi: en düşük değer; örnek yoksa ya da okunamayan örnek varsa KALDI)

E3 ve E3-son (20 tek ifadenin gecikmesi) 3. gidiş-dönüşten sonra kapı olmaktan çıktı: gecikme bu makinede ısıdan da
etkileniyor (187,3 -> 266,7 ms, E4-son 5801 MB). Eşiksiz kayıt olarak eval/olcum_kaydi.py'de.

E5 sunucular açılmadan ayrı bir komutla ölçülür ve dosyaya yazılır; gidiş-dönüş (ve ölçüm) betiği bu dosyayı okur
(aynı açılış, en çok E5_GECERLILIK_DK dakika önce):

    .venv\\Scripts\\python -m eval.bellek_kapilari --e5

Yalnız standart kütüphane ve nlu.bilge_sunucu'nun bellek yardımcıları (torch'suz).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import socket
import sys
import time
from pathlib import Path

from nlu.bilge_sunucu import PORT as BILGE_PORT, sistem_bellegi
from eval.temiz_ortam import ortam

KOK = Path(__file__).resolve().parents[1]
E5_DOSYA = KOK / "eval" / "results" / "e5_son.json"

PARAMETRE = 1_268_058_112                       # Bilge-embedding-1B (eval/bilge_kimlik.json, deneyin kaydı)
TENSOR_MB = PARAMETRE * 4 / 2 ** 20             # float32: 4837,26 MB (bf16 raporunun tensör sayımı: 4837,3)
KUTUPHANE_CK_MB = 759                           # bf16 raporu: sentence-transformers içe aktarıldıktan sonra
E4_MB = 5500                                    # 4837 + 759 = 5596, aşağı yuvarlandı
E5_GB = 17.5                                    # e5_formulu(8842, 4356, 570) (2. gidiş-dönüşün açılış ölçümleri)
E6_GB = 2.0
E5_GECERLILIK_DK = 30
ACILIS_TOLERANS_SN = 60                         # açılış zamanı iki ölçümde saat kaymasıyla biraz oynar
SANAL_PAY_MB = 4096


def e5_formulu(bilge_tepe_ozel: float, gemma_ozel: float, surec_ozel: float) -> float:
    """Ön kayıttaki eski E1 sanal formülü (aynen): toplam + 4 GB, yarım GB'ye yukarı."""
    return math.ceil((bilge_tepe_ozel + gemma_ozel + surec_ozel + SANAL_PAY_MB) / 512) * 0.5


def _kapi(ad: str, gecti: bool, deger: str, esik: str, ne_zaman: str = "", isaret: str = ">=") -> dict:
    yer = f" ({ne_zaman})" if ne_zaman else ""
    return {"ad": ad, "gecti": bool(gecti),
            "satir": f"{ad}{yer}: {deger} {isaret} {esik}: {'GEÇTİ' if gecti else 'KALDI'}"}


def e4(calisma_kumesi_mb: float | None, ne_zaman: str) -> dict:
    """Bilge sürecinin çalışma kümesi (sunucunun /saglik bellek_mb'si)."""
    if calisma_kumesi_mb is None:
        return {"ad": "E4", "gecti": False, "satir": f"E4 ({ne_zaman}): Bilge çalışma kümesi okunamadı: KALDI"}
    return _kapi("E4", calisma_kumesi_mb >= E4_MB, f"Bilge çalışma kümesi {calisma_kumesi_mb:.0f} MB", f"{E4_MB} MB",
                 ne_zaman)


def _sanal(ad: str, esik_gb: float, sistem: dict | None, ne_zaman: str) -> dict:
    if not sistem:
        return {"ad": ad, "gecti": False, "satir": f"{ad} ({ne_zaman}): sistem belleği okunamadı: KALDI"}
    bos = sistem["sanal_bos"]
    return _kapi(ad, bos >= esik_gb * 1024, f"boş sanal {bos} MB ({bos / 1024:.1f} GB)".replace(".", ","),
                 f"{esik_gb:.1f} GB".replace(".", ","), ne_zaman)


def e5(sistem: dict | None) -> dict:
    return _sanal("E5", E5_GB, sistem, "sunucular başlamadan önce")


def e6(sistem: dict | None) -> dict:
    return _sanal("E6", E6_GB, sistem, "iki sunucu yüklü, ilk komuttan önce")


def e4_boyunca(pencere: dict | None, ne_zaman: str = "K+Bilge satırı boyunca") -> dict:
    """Sunucunun bellek penceresi (/saglik bellek_penceresi; nlu.bilge_sunucu.BellekPenceresi): pencere boyunca en
    düşük Bilge çalışma kümesi >= E4_MB. Örnek yoksa ya da bir örnek okunamadıysa "hiçbir anda" gösterilemez: KALDI."""
    ad = "E4-boyunca"
    if not isinstance(pencere, dict):
        return {"ad": ad, "gecti": False, "satir": f"{ad} ({ne_zaman}): bellek penceresi okunamadı: KALDI"}
    en_dusuk, n, okunamayan = (pencere.get("en_dusuk_calisma_kumesi"), pencere.get("ornek_sayisi") or 0,
                               pencere.get("okunamayan") or 0)
    bilgi = (f"pencere {pencere.get('no')}, {pencere.get('baslangic')}'dan beri {n} örnek, okunamayan {okunamayan}, "
             f"en uzun aralık {pencere.get('en_uzun_aralik_sn')} sn")
    if en_dusuk is None or n == 0:
        return {"ad": ad, "gecti": False, "satir": f"{ad} ({ne_zaman}): örnek yok ({bilgi}): KALDI"}
    if okunamayan:
        return {"ad": ad, "gecti": False,
                "satir": f"{ad} ({ne_zaman}): {okunamayan} örnek okunamadı, en düşük gösterilemez ({bilgi}): KALDI"}
    return _kapi(ad, en_dusuk >= E4_MB,
                 f"en düşük Bilge çalışma kümesi {en_dusuk:.0f} MB ({pencere.get('en_dusuk_zaman')}; {bilgi})",
                 f"{E4_MB} MB", ne_zaman)


# ---------------------------------------------------------------------------
# E5 kaydı (sunucular açılmadan) ve okunması
# ---------------------------------------------------------------------------
def acilis_zamani() -> float | None:
    """Bilgisayarın açılış zamanı (epoch sn; Windows GetTickCount64); başka sistemde None."""
    if os.name != "nt":
        return None
    import ctypes
    f = ctypes.windll.kernel32.GetTickCount64
    f.restype = ctypes.c_ulonglong
    return time.time() - f() / 1000


def _surec_var(liste: list[tuple[str, int]] | None, ad: str) -> bool:
    return bool(liste) and any(a.lower() == ad for a, _ in liste)


def port_acik(port: int = BILGE_PORT) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def e5_kaydi() -> dict:
    """Sunucular kapalıyken: ortam denetimi + E5. Sunuculardan biri açıksa kayıt geçersizdir (E5 KALDI)."""
    from eval.temiz_ortam import surecler
    o, liste = ortam(), surecler()
    sistem = sistem_bellegi()
    kapi = e5(sistem)
    acik_sunucular = (["Gemma (llama-server)"] if _surec_var(liste, "llama-server.exe") else []) + \
                     ([f"Bilge (port {BILGE_PORT})"] if port_acik() else [])
    if acik_sunucular:
        kapi = {"ad": "E5", "gecti": False,
                "satir": f"E5: sunucular başlamadan önce ölçülmeli, açık: {', '.join(acik_sunucular)}: KALDI"}
    return {"zaman": time.time(), "zaman_metin": time.strftime("%Y-%m-%d %H:%M:%S"), "acilis": acilis_zamani(),
            "sistem_mb": sistem, "acik_sunucular": acik_sunucular, "ortam_acik": o["acik"], "ortam_bilgi": o["bilgi"],
            "ortam_satirlari": o["satirlar"], "kapi": kapi}


def e5_oku(yol: Path = E5_DOSYA, simdi: float | None = None, acilis: float | None = None) -> tuple[dict | None, str]:
    """Kayıt ve durum: (kayıt, "") geçerliyse; (kayıt ya da None, neden) değilse."""
    if not yol.exists():
        return None, f"E5 kaydı yok ({yol.name}; sunucular açılmadan `python -m eval.bellek_kapilari --e5`)"
    try:
        k = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "E5 kaydı okunamadı"
    simdi = time.time() if simdi is None else simdi
    acilis = acilis_zamani() if acilis is None else acilis
    if acilis is None or k.get("acilis") is None or abs(k["acilis"] - acilis) > ACILIS_TOLERANS_SN:
        return k, f"E5 kaydı bu açılışa ait değil ({k.get('zaman_metin')})"
    yas_dk = (simdi - k["zaman"]) / 60
    if not 0 <= yas_dk <= E5_GECERLILIK_DK:
        return k, f"E5 kaydı {yas_dk:.0f} dk önce alınmış (en çok {E5_GECERLILIK_DK} dk)"
    return k, ""


def e5_rapor_satirlari(kayit: dict | None, neden: str, simdi: float | None = None) -> tuple[bool, list[str]]:
    """Gidiş-dönüş/ölçüm raporunun "0. Ortam" bölümü için: (E5 geçti mi, satırlar)."""
    if neden:
        return False, [f"E5: {neden}: KALDI"]
    simdi = time.time() if simdi is None else simdi
    yas = (simdi - kayit["zaman"]) / 60
    satirlar = [f"E5 kaydı {kayit['zaman_metin']} ({yas:.0f} dk önce, aynı açılış); o andaki ortam:"]
    satirlar += [f"  {s}" for s in kayit.get("ortam_satirlari", [])]
    satirlar.append(f"  sistem: {kayit.get('sistem_mb')}")
    satirlar.append(kayit["kapi"]["satir"])
    return bool(kayit["kapi"]["gecti"]), satirlar


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--e5", action="store_true", help="sunucular açılmadan: ortam denetimi + E5, dosyaya yaz")
    ap.add_argument("--cikti", type=Path, default=E5_DOSYA)
    a = ap.parse_args(argv)
    if not a.e5:
        ap.print_help()
        return 2
    k = e5_kaydi()
    for s in k["ortam_satirlari"]:
        print(s)
    print(f"sistem: {k['sistem_mb']}")
    print(k["kapi"]["satir"])
    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    a.cikti.write_text(json.dumps(k, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Kayıt: {a.cikti}")
    return 0 if k["kapi"]["gecti"] else 1


if __name__ == "__main__":
    sys.exit(main())
