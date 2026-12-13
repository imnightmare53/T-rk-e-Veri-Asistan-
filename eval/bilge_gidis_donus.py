"""Bilge sunucusunun ilk gidiş-dönüş doğrulaması ve açılış ölçümleri (dondurma-5'ten önce, bir kez).

Önkoşul (DONDURMA.md, "Dondurma-5: ölçüm günü prosedürü" ile aynı koşul): yeniden başlatılmış, prosedürün 2-4.
adımlarındaki uygulamalar kapalı; sunucular açılmadan `python -m eval.bellek_kapilari --e5` (E5 kaydı); Gemma
sunucusu açık (python -m nlu.model_sunucu), ardından Bilge sunucusu açık (eval\\egitim\\bilge_sunucu.bat). Betik
başlangıçta kapatılması gereken uygulamalardan açık olanı uyarır (eval/temiz_ortam.py; uyarı adımları kaldırmaz,
rapora yazılır) ve E5 kaydını okur (aynı açılış, en çok 30 dk önce). Sonra proje ortamında:

    .venv\\Scripts\\python -m eval.bilge_gidis_donus

İstemci ölçümdekiyle aynıdır: zorunlu mod, ön kayıttaki kimlik (eval/bilge_kimlik.json). Yalnız geliştirme
verisi kullanılır (deneyin sınama metinleri ve 8 tablosu); taze dosya okunmaz.

Adımlar (hepsi geçmeli; biri kalırsa çıkış kodu 1):
  1. Kimlik: /saglik = ön kayıt (sürümler, SHA-256, aygıt, dtype, istem, toplu, boyut, iş parçacığı).
  0. Ortam: açık uygulamalar, Edge WebView bilgisi, E5 kaydı (boş sanal >= 17,5 GB, sunucular açılmadan).
  2. Açılış ölçümleri: Bilge (SHA ve yükleme süresi, bellek), Gemma (llama-server sürecinin belleği), bu süreç,
     sistemin boş belleği. E4 (Bilge çalışma kümesi >= 5500 MB) ve E6 (boş sanal >= 2 GB) (eval/bellek_kapilari.py).
  3. Isınma: 5 ısınma + 20 tek ifade (HTTP dahil). E3 2026-12-13'ten beri kapı değil, bilgi (eval/olcum_kaydi.py).
     Ardından sunucuda yeni bellek penceresi açılır (ölçümde K+Bilge'nin ilk komutundan hemen önceki yer).
  4. Kart örneği: deneydeki gibi çiftler halinde; 4 hanede 0,8556 ve 0,2099; kart değerlerine uzaklık <= 0,02.
  5. Vektörler, DENEY gruplaması (346 metin, tek istek, sıralı liste): bilge_sinama_cpu_float32.npz ile en büyük
     mutlak fark <= 1e-5. Bu isteğin zaman sınırı max(300 sn, ölçüm formülü) (çağrıya özel; 346 metinde 346 sn;
     deneyde 48,39 sn); diğer istekler ölçümdeki sınırla (max(30 sn, metin sayısı × 1 sn)).
  6. Tahminler: 116 sınama örneği, τ 0,75, kök biçim. (a) deney gruplamasının vektörleriyle, (b) ÖLÇÜM gruplamasıyla
     (tablo başına sütunlar tek istekte, her ifade tek başına). İkisinde de ilk tahminler deneydeki CPU float32
     tahminleriyle 116/116 aynı.
  7. Kararlılık: aynı ifade iki kez, bit düzeyinde aynı vektör.
  8. Son kontroller: E3-son (3. adımın aynı 20 ifadesi; bilgi); bitiş denetimi (sunucunun saydığı istek =
     istemcinin gönderdiği; pid aynı; gönderilemeyen cevap 0; bellek penceresi aynı); E4-boyunca (4.–8. adımlar
     boyunca en düşük Bilge çalışma kümesi >= 5500 MB); E4-son (Bilge çalışma kümesi >= 5500 MB). Eşiksiz kayıtlar:
     /kodla gecikmeleri, ısı/işlemci performansı (evre başına), 0. Ortam'da güç durumu.

2026-12-13 (3. gidiş-dönüşten sonra) değişti: E3 ve E3-son kapı olmaktan çıktı, E4-boyunca ve eşiksiz kayıtlar
geldi (DONDURMA.md, "E3 kapı olmaktan çıktı; E4-boyunca"). Betik bu değişiklikten sonra yeniden çalıştırılmadı.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np

from nlu.bilge_istemci import (SUNUCU, BilgeHatasi, BilgeIstemcisi, BilgeModu, GrupluBilgeModeli,
                                beklenen_kimlik, kimlik_farklari)
from nlu.bilge_sunucu import sistem_bellegi, surec_bellegi
from eval import bellek_kapilari as kapi
from eval import olcum_kaydi as kayit
from eval.temiz_ortam import ortam

KOK = Path(__file__).resolve().parents[1]
ONBELLEK = KOK / "models" / "embedding"
ESIK_TAU, KOK_BICIM = 0.75, True
ISINMA, OLCULEN = 5, 20
KART = (("Yarınki toplantı iptal edildi.", "Yarın planlanan görüşme yapılmayacak.", 0.8548, 0.8556),
        ("Yarınki toplantı iptal edildi.", "Borsa endeksi yüzde iki yükseldi.", 0.2082, 0.2099))
VEKTOR_TOLERANS = 1e-5
DENEY_GRUPLAMASI_SINIR_SN = 300.0    # 5. adımın alt sınırı: max(bu, ölçüm formülü); deneyde 48,39 sn
DENEY_GRUPLAMASI_SN = 48.39          # models/embedding/bilge_sinama_cpu_float32.json


def _duz(m: str) -> str:
    return " ".join(m.split())


class VektorTablosu:
    """Metin -> vektör (deneydeki OnbellekModeli gibi; listede olmayan metin hata verir)."""

    def __init__(self, metinler, vektorler):
        self.tablo = {_duz(str(m)): np.asarray(v, dtype=np.float32) for m, v in zip(metinler, vektorler)}

    def vektor(self, ifade: str) -> np.ndarray:
        return self.tablo[_duz(ifade)]

    def benzerlik(self, a: str, b: str) -> float:
        return float(self.vektor(a) @ self.vektor(b))


def gemma_pid() -> int | None:
    try:
        cikti = subprocess.run(["tasklist", "/FI", "IMAGENAME eq llama-server.exe", "/FO", "CSV", "/NH"],
                               capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    satirlar = [r for r in csv.reader(io.StringIO(cikti)) if len(r) > 1 and r[0].lower() == "llama-server.exe"]
    return int(satirlar[0][1]) if len(satirlar) == 1 else None


def isinma(istemci, ifadeler: list[str], etiket: str, on_isinma: int) -> list[float]:
    """Tek ifadeler (HTTP dahil); ilk on_isinma tanesi sayılmaz. Süreler ms."""
    sureler = []
    for i, m in enumerate(ifadeler):
        t0 = time.perf_counter()
        istemci.ifade_kodla(m, kimlik=f"{etiket}:{i}")
        if i >= on_isinma:
            sureler.append(1000 * (time.perf_counter() - t0))
    return sureler


def tahminler(model, ornekler, veriler, etkin=False) -> list[dict]:
    from eval.sutun_deneyi import Sistem, degerlendir
    sistem = Sistem("K+Bilge", model=model, kok=KOK_BICIM)
    sonuc = []
    for o in ornekler:
        if etkin:
            model.etkin_tablo = o.veri
        sonuc.append(degerlendir(sistem, [o], veriler, ESIK_TAU)[0])
    return sonuc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--adres", default=SUNUCU)
    ap.add_argument("--cikti", type=Path, default=KOK / "eval" / "results" / f"{date.today()}_bilge_gidis_donus.md")
    a = ap.parse_args(argv)
    rapor, gecti = [f"# Bilge gidiş-dönüş doğrulaması ({time.strftime('%Y-%m-%d %H:%M')})", ""], {}

    def yaz(s: str = "") -> None:
        print(s, flush=True)
        rapor.append(s)

    yaz("## 0. Ortam")
    for satir in ortam()["satirlar"] + kayit.guc_satirlari(kayit.guc_durumu()):
        yaz(satir)
    e5_kayit, e5_neden = kapi.e5_oku()
    gecti["0 E5"], e5_satirlar = kapi.e5_rapor_satirlari(e5_kayit, e5_neden)
    for satir in e5_satirlar:
        yaz(satir)
    yaz()

    istemci = BilgeIstemcisi(BilgeModu.ZORUNLU, a.adres, beklenen=beklenen_kimlik())
    isi = kayit.IsiKaydedici().baslat()
    try:
        # 1. Kimlik
        s = istemci.saglik()
        farklar = kimlik_farklari(s, istemci.beklenen)
        gecti["1 kimlik"] = not farklar
        yaz("## 1. Kimlik")
        yaz(f"sürümler {s['surumler']}; iş parçacığı {s['torch_is_parcacigi']}/{s['torch_arasi_is_parcacigi']}; "
            f"{len(s['sha256'])} dosyanın SHA-256'sı; aygıt {s['aygit']}, dtype {s['dtype']}")
        for f in farklar:
            yaz(f"- FARK: {f}")
        if farklar:
            raise BilgeHatasi("kimlik farklı")
        istemci.baslat()

        # 2. Açılış ölçümleri
        from eval.sutun_deneyi import ornekleri_oku, veri_hazirla
        ornekler = [o for o in ornekleri_oku() if o.kume == "sinama"]
        veriler = {d: veri_hazirla(d) for d in sorted({o.veri for o in ornekler})}
        pid = gemma_pid()
        gemma = surec_bellegi(pid) if pid else None
        surec, sistem, bilge_simdi = surec_bellegi(), sistem_bellegi(), s["bellek_mb"]
        bilge_yukleme = s["yukleme_sonu_bellek_mb"]
        yaz("\n## 2. Açılış ölçümleri (MB)")
        yaz(f"- Bilge: SHA {s['sha_sn']} sn, yükleme {s['yukleme_sn']} sn; yükleme sonu {bilge_yukleme}; şimdi "
            f"{bilge_simdi}")
        yaz(f"- Gemma (llama-server pid {pid}): {gemma}")
        yaz(f"- bu süreç (8 tablo yüklü): {surec}")
        yaz(f"- sistem (iki sunucu yüklü): {sistem}")
        gecti["2 Gemma açık"] = gemma is not None
        yaz(f"- sunucu açılış bekleme sınırı: {max(120, math.ceil(3 * (s['sha_sn'] + s['yukleme_sn'])))} sn")
        if gemma and surec and bilge_simdi:
            yaz(f"- E5 formülü bu sayılarla (bilgi; eşik sabit {kapi.E5_GB} GB): "
                f"{kapi.e5_formulu(bilge_simdi['tepe_ozel'], gemma['ozel'], surec['ozel'])} GB")
        for k in (kapi.e4((bilge_simdi or {}).get("calisma_kumesi"), "ilk komuttan önce"), kapi.e6(sistem)):
            yaz(f"- {k['satir']}")
            gecti[f"2 {k['ad']}"] = k["gecti"]

        # 3. Isınma (E3 bilgi), sonra bellek penceresi
        isi.isaret("3. ısınma")
        ayar = json.loads((ONBELLEK / "metinler_ayar.json").read_text(encoding="utf-8"))["ifadeler"]["yuzey"]
        sureler = isinma(istemci, ayar[:ISINMA + OLCULEN], "isinma", ISINMA)
        yaz("\n## 3. Isınma")
        yaz(kayit.isinma_bilgisi(sureler, "E3", "ilk komuttan önce") + " (deneyde HTTP'siz 244,5 ms)")
        pencere = istemci.bellek_penceresi_baslat()
        yaz(f"bellek penceresi açıldı: no {pencere['no']}, {pencere['baslangic']}")
        isi.isaret("4.–7. adımlar")

        # 4. Kart örneği (deneydeki gibi çiftler)
        yaz("\n## 4. Kart örneği")
        kart_tamam = True
        for x, y, kart, deney in KART:
            v = istemci.kodla([x, y], kimlik="kart")
            b = float(v[0] @ v[1])
            tamam = round(b, 4) == deney and abs(b - kart) <= 0.02
            kart_tamam &= tamam
            yaz(f"- {b:.4f} (deneyde {deney}, kart {kart}): {'tamam' if tamam else 'FARKLI'}")
        gecti["4 kart"] = kart_tamam

        # 5. Vektörler, deney gruplaması
        sinama = json.loads((ONBELLEK / "metinler_sinama.json").read_text(encoding="utf-8"))
        hepsi = sorted({m for l in sinama["ifadeler"].values() for m in l} | {m for l in sinama["sutunlar"].values()
                                                                             for m in l})
        sinir_sn = max(DENEY_GRUPLAMASI_SINIR_SN, istemci.kodla_zaman_siniri(len(hepsi)))
        t0 = time.perf_counter()
        v = istemci.kodla(hepsi, kimlik="deney_gruplamasi", zaman_asimi=sinir_sn)
        sure_sn = time.perf_counter() - t0
        ref = np.load(ONBELLEK / "bilge_sinama_cpu_float32.npz", allow_pickle=False)
        ref_tablo = VektorTablosu(ref["metinler"], ref["vektorler"])
        farklar = np.array([np.abs(v[i] - ref_tablo.vektor(m)).max() for i, m in enumerate(hepsi)])
        gecti["5 vektörler"] = float(farklar.max()) <= VEKTOR_TOLERANS
        yaz("\n## 5. Vektörler (deney gruplaması)")
        yaz(f"{len(hepsi)} metin: en büyük mutlak fark {farklar.max():.2e}, bit düzeyinde aynı "
            f"{int((farklar == 0).sum())}/{len(hepsi)}")
        yaz(f"süre (HTTP dahil) {sure_sn:.1f} sn (deneyde HTTP'siz {DENEY_GRUPLAMASI_SN} sn; sınır "
            f"{sinir_sn:.0f} sn = max({DENEY_GRUPLAMASI_SINIR_SN:.0f}, ölçüm formülü))")

        # 6. Tahminler
        beklenen = tahminler(ref_tablo, ornekler, veriler)
        deney_g = tahminler(VektorTablosu(hepsi, v), ornekler, veriler)
        olcum_g = tahminler(GrupluBilgeModeli(istemci, sinama["sutunlar"]), ornekler, veriler, etkin=True)
        yaz("\n## 6. Tahminler (116 sınama örneği, τ 0,75, kök)")
        for ad, kay in (("a. deney gruplaması", deney_g), ("b. ölçüm gruplaması", olcum_g)):
            ayni = sum(x["tahmin"] == y["tahmin"] for x, y in zip(beklenen, kay))
            sira = sum(x["sira"] == y["sira"] for x, y in zip(beklenen, kay))
            gecti[f"6{ad[0]} tahminler"] = ayni == len(beklenen)
            yaz(f"- {ad}: ilk tahmin aynı {ayni}/{len(beklenen)}, ilk 3 sıralaması aynı {sira}/{len(beklenen)}; "
                f"doğru {sum(k['dogru'] for k in kay)} (deneydeki CPU float32 ile {sum(k['dogru'] for k in beklenen)})")

        # 7. Kararlılık
        m = ayar[0]
        v1, v2 = istemci.ifade_kodla(m, kimlik="kararlilik:1"), istemci.ifade_kodla(m, kimlik="kararlilik:2")
        gecti["7 kararlılık"] = v1.tobytes() == v2.tobytes()
        yaz("\n## 7. Kararlılık")
        yaz(f"aynı ifade iki kez: {'bit düzeyinde aynı' if gecti['7 kararlılık'] else 'FARKLI'}")

        # 8. Son kontroller: E3-son (aynı 20 ifade, ön ısınma yok; bilgi), bitiş denetimi, E4-boyunca, E4-son
        isi.isaret("8. son kontroller")
        yaz("\n## 8. Son kontroller")
        son_sureler = isinma(istemci, ayar[ISINMA:ISINMA + OLCULEN], "isinma_son", 0)
        yaz(kayit.isinma_bilgisi(son_sureler, "E3-son", "ölçüm sonunda"))
        son = istemci.bitis_denetimi()
        gecti["8 bitiş denetimi"] = son is not None
        yaz(f"bitiş denetimi: {son}")
        for k in (kapi.e4_boyunca((son or {}).get("bellek_penceresi"), "4.–8. adımlar boyunca"),
                  kapi.e4(((son or {}).get("bellek_mb") or {}).get("calisma_kumesi"), "ölçüm sonunda")):
            gecti[f"8 {'E4-son' if k['ad'] == 'E4' else k['ad']}"] = k["gecti"]
            yaz(k["satir"])
    except BilgeHatasi as e:
        yaz(f"\nDURDU: BilgeHatasi: {e}")
        gecti["sunucu hatasız"] = False
    finally:
        isi.durdur()

    yaz("\n## Eşiksiz kayıtlar (bilgi, kapı değil)")
    yaz("/kodla gecikmeleri:")
    for satir in kayit.gecikme_ozeti(istemci.gecikmeler):
        yaz(f"- {satir}")
    for satir in isi.ozet_satirlari():
        yaz(satir)

    yaz("\n## Sonuç")
    for ad, ok in gecti.items():
        yaz(f"- {ad}: {'GEÇTİ' if ok else 'KALDI'}")
    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    a.cikti.write_text("\n".join(rapor) + "\n", encoding="utf-8")
    print(f"\nRapor: {a.cikti}")
    return 0 if gecti and all(gecti.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
