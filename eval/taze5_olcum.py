"""taze_tur5 ölçümü: K ve K+Bilge satırları, bir kez (dondurma-5; DONDURMA.md, "Dondurma-5: ölçüm günü prosedürü").

Önce (kullanıcı, prosedürün 1–6. adımları): bilgisayarı yeniden başlat, açılış uygulamalarını, Ollama'yı ve
OneDrive'ı kapat; şarja tak, güç modu "En iyi performans"; sunucular kapalıyken
`.venv\\Scripts\\python -m eval.bellek_kapilari --e5`; Gemma sunucusunu aç (`python -m nlu.model_sunucu`). Sonra:

    .venv\\Scripts\\python -m eval.taze5_olcum

Geliştirme denemesi (kullanıcı kararı E3, 2026-12-13; dondurma-5'ten önce bir kez): `--gelistirme` ile aynı akış tur1'in
47 komutunda (bugün 2026-12-06) çalışır; deneme defteri, deneme hakkı, anlamlandırma kaydı ve deneme commit'i yok,
taze_tur5'e dokunulmaz; rapor, ham cevaplar ve Bilge günlüğü eval/results/<tarih_saat>_taze5_gelistirme_denemesi*.
Kapılar, Bilge'yi açma, güç kısması, soğuma, mühür ve puanlama gerçek ölçümle aynı yoldan geçer.

Akış (kullanıcı kararları K1–K8, 2026-12-13):
  Başlangıç kontrolleri (biri tutmazsa ölçüm başlamaz, deneme hakkı harcanmaz): çalışma kopyası temiz; deneme
    hakkı kaldı (en çok 3); 7 dosyanın SHA-256'sı; beklenen cevaplarda hata 0; 60 komut (53 + 7), 5 tablo, hepsi
    taze_tur5 klasöründen; sütun anlamlandırma önbelleği (1. denemede taze_tur5 tablolarına ait dosya yok; sonraki
    denemelerde önceki denemenin kaydıyla aynı); Ollama yok, tek llama-server; Gemma'nın adaptörleri; Bilge portu
    kapalı; E5 kaydı (aynı açılış, en çok 30 dk); Bilge kimlik dosyası ve başlatıcısı; güç kısması ön
    denetimi (örnek süreçte EcoQoS kapatılıp geri okunur; eval/guc_kismasi.py); Bilge istek ön denetimi
    (dondurma-5c: K+Bilge'nin /kodla istekleri sunucunun kurallarıyla, çevrimdışı; eval/bilge_on_denetim.py). Ortam ve güç satırları
    (uyarı, kapı değil).
  Deneme (eval/taze5_muhur.olc: cevaplar yalnız bellekte, ekranda yalnız "[K] 12/60"):
    K satırı: sütun anlamlandırma (önbellekte yoksa Gemma ile bir kez), Gemma ısınması (geliştirme kümesinin ilk 3
      komutu × L250, Y, T; sayılmaz), 60 komut dosyadaki sırayla (Bilge kapalı).
    K+Bilge satırı: Bilge sunucusunu betik başlatır (açılış sınırı 167 sn; güç kısması açıldığı anda kapatılır,
      sunucu hazır olunca ve ölçüm sonunda geri okunur); kimlik; E4; E6; E3 (bilgi); 300 sn
      soğuma; bellek penceresi; 5 tablonun sütunları (süre ayrı); 60 komut aynı sırayla (zorunlu mod, anlam
      katmanında Bilge: nlu/bilge_anlam.py); E3-son (bilgi); bitiş denetimi; E4-boyunca; E4-son.
  Mühür iki satır bitince açılır: puanlama, rapor (~/taze_testler/sonuclar/taze_tur5_olcum_deneme<N>.md), sonra ham
    cevaplar (taze_tur5_cevaplar_deneme<N>.jsonl). Hata olursa rapora yalnız GEÇERSİZ ve neden.
  Bağlam taşması (dondurma-5b, 2026-12-14): bir adayın plan isteği YALNIZ HTTP 400 + exceed_context_size_error ile
    dönerse o aday cevap veremedi (bozuk) sayılır, komut ve ölçüm sürer (ürünle aynı: nlu.secim). Diğer bütün
    Gemma hataları (ısınma ve anlamlandırmadaki taşma dahil) yine GEÇERSİZ. Satır ve model başına taşma sayısı
    rapora (GEÇERSİZ raporu dahil) içeriksiz yazılır; ekrana yazılmaz.
  Her denemenin sonunda betik deneme kaydını kendisi commit eder (K8): yalnız DONDURMA.md'nin deneme bölümü
    (başladı/bitti satırları + anlamlandırma dosyalarının adları ve SHA-256'ları) ve .gitignore (bu dosyaların
    adları). Anlamlandırma dosyalarının İÇERİĞİ commitlenmez (dondurma-3 ön kaydı: taze turların anlamlandırma
    önbelleği commitlenmez, içerik açılmaz). Commit sonuç ya da ara sayı içermez.

Sistem (taze_tur4 ile aynı akış, eval.egitim.canli_prova.canli_adaylar): tek Gemma sunucusu, iki adaptör, istekler
sırayla (L250, Y; kural, L250 ve Y her parçada anlaşmıyorsa T), seçim P5 (T'li havuz), sonuç kontrolü açık, tutarlılık
kontrolü yok, puanlama geniş. "Bugün" kilit günü: 2026-12-13.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable

from eval.taze_klasoru import SONUC_KLASORU, TAZE_KLASORU
from eval.taze5_muhur import DenemeDefteri, OlcumGecersiz, olc

KOK = Path(__file__).resolve().parents[1]
KLASOR = TAZE_KLASORU / "taze_tur5"
SHA_DOSYASI = KOK / "eval" / "taze_tur5_sha256.txt"
KOMUT_DOSYASI = "taze_tur5_beklenen .jsonl"
BUGUN = date(2026, 12, 13)                       # kilit günü (K6)
KOMUT_SAYISI, ANLAMAMALI_SAYISI = 60, 7          # ön kayıt: 60 kayıt (53 cevaplanmalı, 7 anlamamalı)
ACILIS_SINIRI_SN = 167                           # max(120, 3 × (SHA 2,6 + yükleme 53,0 sn)), 3. gidiş-dönüş
ISINMA_DOSYASI = KOK / "eval" / "commands" / "gelistirme_tur1.jsonl"
ISINMA_KOMUT_SAYISI = 3                          # K4
ISINMA_BUGUN = date(2026, 12, 6)                 # tur1'in "bugün"ü (canli_prova ile aynı)
# --gelistirme (kullanıcı kararı E3, 2026-12-13): tur1 ile uçtan uca deneme; defter, deneme hakkı ve deneme commit'i
# yok, taze_tur5'e dokunulmaz, rapor eval/results'a. Kapılar, Bilge'yi açma, EcoQoS, soğuma, mühür, puanlama aynı yol.
GELISTIRME_DOSYASI = ISINMA_DOSYASI
GELISTIRME_KLASORU = KOK / "eval" / "datasets" / "tur1"
GELISTIRME_BUGUN = ISINMA_BUGUN
GELISTIRME_SAYILAR = (47, 8, 3)                  # komut, anlamamalı, tablo
GELISTIRME_BASLIK = "# taze5_olcum geliştirme denemesi (tur1; taze_tur5 ölçümü DEĞİL)"
BILGE_BAT = KOK / "eval" / "egitim" / "bilge_sunucu.bat"
BILGE_PYTHON = Path.home() / "yerel_modeller" / "egitim" / "venv" / "Scripts" / "python.exe"
ANLAM_KLASORU = KOK / "eval" / "anlamlandirma"
GITIGNORE = KOK / ".gitignore"
GITIGNORE_BASLIK = "# taze_tur5'in sütun anlamlandırma önbelleği (ölçüm betiği ekler; commitlenmez, içerik açılmaz)"
VERI_UZANTILARI = (".csv", ".xlsx", ".xls")
SATIR_K, SATIR_KB = "K", "K+Bilge"


def _hata_yaz(s: str) -> None:
    print(s, file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# Dosyalar
# ---------------------------------------------------------------------------
def sha_listesi(yol: Path = SHA_DOSYASI) -> dict[str, str]:
    """eval/taze_tur5_sha256.txt: '<sha> *<ad>' satırları (adlarda boşluk olabilir)."""
    sonuc = {}
    for s in yol.read_text(encoding="utf-8").splitlines():
        if s.strip() and not s.startswith("#"):
            h, ad = s.split(" ", 1)
            sonuc[ad[1:] if ad.startswith("*") else ad] = h
    return sonuc


def tablo_adlari(sha: dict[str, str]) -> list[str]:
    return sorted(ad for ad in sha if ad.lower().endswith(VERI_UZANTILARI))


def dosya_sha(yol: Path) -> str:
    m = hashlib.sha256()
    with yol.open("rb") as f:
        for parca in iter(lambda: f.read(1 << 20), b""):
            m.update(parca)
    return m.hexdigest()


def rapor_yolu(no: int) -> Path:
    return SONUC_KLASORU / f"taze_tur5_olcum_deneme{no}.md"


def cevap_yolu(no: int) -> Path:
    return SONUC_KLASORU / f"taze_tur5_cevaplar_deneme{no}.jsonl"


def bilge_gunluk_yolu(no: int) -> Path:
    return SONUC_KLASORU / f"taze_tur5_bilge_sunucu_deneme{no}.log"


def anlamlandirma_adlari(tablolar: list[Path], profil_al=None) -> list[str]:
    """Tabloların sütun anlamlandırma dosyalarının adları (nlu.anlamlandirma.anahtar; içerik okunmaz)."""
    from nlu.anlamlandirma import anahtar
    if profil_al is None:
        from eval.egitim.taze4_olcum import tablo_profili as profil_al
    return sorted(f"{anahtar(profil_al(t))}.json" for t in tablolar)


def mevcut_anlamlandirma(adlar: list[str], klasor: Path = ANLAM_KLASORU) -> dict[str, str]:
    return {ad: dosya_sha(klasor / ad) for ad in adlar if (klasor / ad).exists()}


# ---------------------------------------------------------------------------
# Başlangıç kontrolleri
# ---------------------------------------------------------------------------
def anlamlandirma_denetimi(mevcut: dict[str, str], onceki_deneme: int, kayit: dict[str, str] | None) -> list[str]:
    """1. denemede taze_tur5 tablolarına ait dosya olmamalı; sonrakilerde var olanlar önceki denemenin kaydıyla
    (ad ve SHA-256) birebir aynı olmalı."""
    if onceki_deneme == 0:
        return [f"sütun anlamlandırma önbelleğinde taze_tur5 tablolarına ait {len(mevcut)} dosya var (1. denemeden "
                "önce olmamalı)"] if mevcut else []
    if kayit is None:
        return ["önceki denemenin anlamlandırma kaydı yok (deneme bitiş kaydı yazılamamış olabilir): elle "
                "incelenmeli"]
    if mevcut != kayit:
        return [f"sütun anlamlandırma dosyaları önceki denemenin kaydından farklı ({len(mevcut)} dosya var, "
                f"kayıtta {len(kayit)})"]
    return []


def komut_denetimi(orn, klasor: Path, tablolar: list[str], coz=None, komut_sayisi: int = KOMUT_SAYISI,
                   anlamamali_sayisi: int = ANLAMAMALI_SAYISI) -> list[str]:
    if coz is None:
        from eval.run_experiments import VERI_KLASORU
        from eval.taze_klasoru import veri_yolu
        coz = lambda v: veri_yolu(VERI_KLASORU, v)       # noqa: E731
    hatalar = []
    n_an = sum(o.anlamamali for o in orn)
    if (len(orn), n_an) != (komut_sayisi, anlamamali_sayisi):
        hatalar.append(f"komut sayısı {len(orn)} ({n_an} anlamamalı); ön kayıtta {komut_sayisi} "
                       f"({anlamamali_sayisi} anlamamalı)")
    beklenen = {(klasor / t).resolve() for t in tablolar}
    yollar = [Path(coz(o.veri)).resolve() for o in orn]
    disarida = sum(y not in beklenen for y in yollar)
    if disarida:
        hatalar.append(f"komutların {disarida}/{len(orn)} tanesinin tablosu taze_tur5 klasöründen çözülmedi")
    elif len(set(yollar)) != len(tablolar):
        hatalar.append(f"komutlar {len(set(yollar))} tablo kullanıyor, ön kayıtta {len(tablolar)}")
    return hatalar


def surec_denetimi(surecler: list[tuple[str, int]] | None) -> list[str]:
    if surecler is None:
        return ["süreç listesi okunamadı"]
    adlar = [a.lower() for a, _ in surecler]
    hatalar = []
    if any("ollama" in a for a in adlar):
        hatalar.append("Ollama açık (prosedür adım 3)")
    n = adlar.count("llama-server.exe")
    if n != 1:
        hatalar.append(f"{n} llama-server süreci var (yalnız Gemma sunucusu, bir tane)")
    return hatalar


def _taze5_kontrolleri(defter, klasor: Path, bilgi: list[str], baglam: dict) -> list[str]:
    """taze_tur5'e özgü başlangıç kontrolleri: deneme hakkı, 7 SHA, beklenen cevaplar, komutlar, anlamlandırma."""
    from eval.beklenen_dogrula import UYARILAR, denetle
    from eval.egitim.taze4_olcum import sha_denetimi
    from eval.run_experiments import ornekleri_oku
    yeni: list[str] = []
    onceki = defter.deneme_sayisi()
    baglam.update(no=onceki + 1, bugun=BUGUN, gelistirme=False)
    if onceki >= defter.en_cok:
        yeni.append(f"{defter.en_cok} deneme hakkı doldu")
    sha = sha_listesi()
    s = sha_denetimi(klasor, sha)
    bilgi.append(f"SHA-256: {s['tutan']}/{len(sha)} dosya tutuyor")
    if s["tutan"] != len(sha):
        yeni.append(f"SHA-256: {s['tutan']}/{len(sha)} ({s['farkli']} farklı, {s['eksik']} eksik)")
        return yeni
    sayilar, bh = denetle(klasor / KOMUT_DOSYASI)
    gercek = [t for _, t in bh if t not in UYARILAR]
    bilgi.append(f"beklenen cevaplar: hata {len(gercek)}, uyarı {len(bh) - len(gercek)}")
    if gercek:
        yeni.append(f"beklenen cevaplarda {len(gercek)} hata")
    tablolar = tablo_adlari(sha)
    orn = ornekleri_oku(klasor / KOMUT_DOSYASI)
    baglam.update(orn=orn, tablolar=tablolar)
    yeni += komut_denetimi(orn, klasor, tablolar)
    adlar = anlamlandirma_adlari([klasor / t for t in tablolar])
    mevcut = mevcut_anlamlandirma(adlar)
    baglam["anlamlandirma_adlari"] = adlar
    bilgi.append(f"sütun anlamlandırma önbelleği: {len(mevcut)}/{len(adlar)} dosya var (deneme {onceki + 1})")
    yeni += anlamlandirma_denetimi(mevcut, onceki, defter.anlamlandirma_kaydi())
    return yeni


class GelistirmeDefteri:
    """--gelistirme: deneme defteri yerine; hiçbir şey yazmaz, deneme hakkı saymaz."""
    en_cok = 0

    def deneme_sayisi(self) -> int:
        return 0

    def baslat(self) -> int:
        return 0

    def bitir(self, no: int, tamamlandi: bool, neden: str | None = None) -> None:
        pass

    def anlamlandirma_kaydi(self):
        return None


def baslangic_kontrolleri(defter, klasor: Path = KLASOR,
                          gelistirme: bool = False) -> tuple[list[str], list[str], dict]:
    """(hatalar, bilgi satırları, bağlam). Metinler yalnız sayı ve dosya adı içerir (komut metni yok).
    gelistirme: tur1 ile (deneme hakkı, taze_tur5 SHA'ları ve anlamlandırma önbelleği denetimi yerine tur1'in
    denetimleri; geri kalanı aynı)."""
    from eval import bellek_kapilari as kapi
    from eval import olcum_kaydi as kayit
    from eval.beklenen_dogrula import UYARILAR, denetle
    from eval.egitim.canli_prova import surum
    from eval.egitim.taze4_olcum import adaptor_denetimi, sha_denetimi
    from eval.run_experiments import ornekleri_oku
    from eval.temiz_ortam import ortam, surecler

    hatalar, bilgi, baglam = [], [], {}
    kod = surum()
    baglam["kod"] = kod
    if "commitlenmemiş" in kod or "bilinmiyor" in kod:
        hatalar.append(f"çalışma kopyası temiz değil ya da git okunamadı ({kod}): ölçüm donmuş kodla yapılır")
    if gelistirme:
        baglam.update(no=0, bugun=GELISTIRME_BUGUN, gelistirme=True, anlamlandirma_adlari=[])
        sayilar, bh = denetle(GELISTIRME_DOSYASI)
        gercek = [t for _, t in bh if t not in UYARILAR]
        bilgi.append(f"GELİŞTİRME DENEMESİ (tur1): beklenen cevaplar hata {len(gercek)}, uyarı {len(bh) - len(gercek)}")
        if gercek:
            hatalar.append(f"beklenen cevaplarda {len(gercek)} hata")
        orn = ornekleri_oku(GELISTIRME_DOSYASI)
        tablolar = sorted({Path(o.veri).name for o in orn})
        baglam.update(orn=orn, tablolar=tablolar)
        n, n_an, n_t = GELISTIRME_SAYILAR
        hatalar += komut_denetimi(orn, GELISTIRME_KLASORU, tablolar, komut_sayisi=n, anlamamali_sayisi=n_an)
        if len(tablolar) != n_t:
            hatalar.append(f"tur1 {len(tablolar)} tablo kullanıyor, beklenen {n_t}")
    else:
        hatalar += _taze5_kontrolleri(defter, klasor, bilgi, baglam)
        if "orn" not in baglam:
            return hatalar, bilgi, baglam
    if not hatalar:                                   # dondurma-5c: komutlar ve anlamlandırma önbelleği doğruysa
        ok, satirlar = bilge_istek_on_denetimi(baglam["orn"], baglam["bugun"])
        bilgi += satirlar
        if not ok:
            hatalar.append(satirlar[-1])
    hatalar += surec_denetimi(surecler())
    if kapi.port_acik():
        hatalar.append("Bilge portu (8081) açık: K satırı Bilge kapalıyken ölçülür, sunucuyu betik başlatır")
    hatalar += adaptor_denetimi()
    e5_kayit, e5_neden = kapi.e5_oku()
    e5_gecti, e5_satirlar = kapi.e5_rapor_satirlari(e5_kayit, e5_neden)
    baglam["e5_satirlar"] = e5_satirlar
    if not e5_gecti:
        hatalar.append(e5_satirlar[-1])
    if BILGE_PYTHON.exists():
        ok, kisma_satiri = kisma_on_denetimi()
        bilgi.append(kisma_satiri)
        if not ok:
            hatalar.append("Bilge sürecinin güç kısması kapatılamıyor ya da doğrulanamıyor: " + kisma_satiri)
    for yol, ad in ((BILGE_BAT, "Bilge başlatıcısı"), (BILGE_PYTHON, "eğitim ortamının Python'u"),
                    (KOK / "eval" / "bilge_kimlik.json", "Bilge kimlik dosyası")):
        if not yol.exists():
            hatalar.append(f"{ad} yok: {yol}")
    baglam["ortam_satirlari"] = ortam()["satirlar"] + kayit.guc_satirlari(kayit.guc_durumu())
    return hatalar, bilgi, baglam


def bilge_istek_on_denetimi(orn, bugun: date) -> tuple[bool, list[str]]:
    """dondurma-5c: K+Bilge satırının /kodla istekleri (5 tablonun sütun istekleri, olası ifade istekleri, E3 ısınma
    ifadeleri) sunucu açılmadan, sunucunun kurallarıyla (nlu.bilge_kurallari.istek_denetimi) çevrimdışı denetlenir;
    Gemma'ya ve Bilge'ye istek gitmez, diske bir şey yazılmaz (eval/bilge_on_denetim.py). Yalnız sayılar."""
    from eval.bilge_gidis_donus import ISINMA, OLCULEN, ONBELLEK
    from eval.bilge_on_denetim import bilge_on_denetimi
    ayar = json.loads((ONBELLEK / "metinler_ayar.json").read_text(encoding="utf-8"))["ifadeler"]["yuzey"]
    return bilge_on_denetimi(orn, bugun, ayar, (("isinma", 0, ISINMA + OLCULEN),
                                                ("isinma_son", ISINMA, ISINMA + OLCULEN)))


# ---------------------------------------------------------------------------
# Bilge sunucusu (K3: betik başlatır)
# ---------------------------------------------------------------------------
class BilgeSureci:
    """Bilge sunucusunu başlatır (K3) ve güç kısmasını (EcoQoS) açıldığı anda, yüklemeden önce kapatır
    (eval/guc_kismasi.py; kullanıcı kararı 2026-12-13): bat -> cmd -> venv python.exe -> asıl Python; ayar ağacın
    bütün süreçlerine, her yoklamada yeni doğanlara da uygulanır. Uygulanamaz ya da doğrulanamazsa OlcumGecersiz."""

    def __init__(self, gunluk: Path, bat: Path = BILGE_BAT, sinir_sn: float = ACILIS_SINIRI_SN,
                 port_acik: Callable[[], bool] | None = None, uyku: Callable[[float], None] = time.sleep,
                 agac_kismasi=None, durum_oku=None):
        from eval import guc_kismasi
        from eval.bellek_kapilari import port_acik as _port
        self.gunluk, self.bat, self.sinir_sn = gunluk, bat, sinir_sn
        self.port_acik, self.uyku = port_acik or _port, uyku
        self._agac_kur = agac_kismasi or guc_kismasi.AgacKismasi
        self._durum_oku = durum_oku or guc_kismasi.durum_oku
        self.agac = None
        self.surec: subprocess.Popen | None = None
        self._dosya = None
        self.acilis_sn: float | None = None

    def _kisma(self) -> None:
        hatali = self.agac.uygula()
        if hatali:
            from eval.guc_kismasi import satir
            raise OlcumGecersiz(satir(hatali[0], "açılırken"))

    def kisma_dogrula(self, pid: int, ne_zaman: str = "sunucu hazır") -> str:
        """Sunucunun bildirdiği pid ağaçta olmalı ve geri okunan durum "kısma kapalı" olmalı; rapor satırı döner."""
        from eval.guc_kismasi import satir
        self._kisma()
        d = self._durum_oku(pid)
        if pid not in (self.agac.sonuclar if self.agac else {}):
            raise OlcumGecersiz(f"Bilge güç kısması: sunucunun süreci ({pid}) başlatılan ağaçta değil")
        if not d.get("kapali"):
            raise OlcumGecersiz(satir(d, ne_zaman))
        return satir(d, ne_zaman)

    def baslat(self, komut: list[str] | None = None) -> float:
        self.gunluk.parent.mkdir(parents=True, exist_ok=True)
        self._dosya = open(self.gunluk, "w", encoding="utf-8")
        komut = komut or ["cmd", "/c", str(self.bat)]
        bayrak = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        t0 = time.perf_counter()
        self.surec = subprocess.Popen(komut, stdout=self._dosya, stderr=subprocess.STDOUT, cwd=str(KOK),
                                      creationflags=bayrak)
        self.agac = self._agac_kur(self.surec.pid)
        while time.perf_counter() - t0 < self.sinir_sn:
            self._kisma()
            if self.port_acik():
                self.acilis_sn = time.perf_counter() - t0
                return self.acilis_sn
            if self.surec.poll() is not None:
                raise OlcumGecersiz(f"Bilge sunucusu açılırken kapandı (çıkış {self.surec.returncode}; günlük "
                                    f"{self.gunluk.name})")
            self.uyku(0.2)
        raise OlcumGecersiz(f"Bilge sunucusu {self.sinir_sn:.0f} sn içinde hazır olmadı (günlük {self.gunluk.name})")

    def kapat(self) -> None:
        if self.surec is not None and self.surec.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(self.surec.pid), "/T", "/F"], capture_output=True)
            else:
                self.surec.terminate()
            try:
                self.surec.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass
        if self._dosya is not None:
            self._dosya.close()
            self._dosya = None


def kisma_on_denetimi(python: Path = BILGE_PYTHON, agac_kur=None, durum_oku=None) -> tuple[bool, str]:
    """Başlangıç kontrolü (deneme hakkı yanmadan): Bilge'nin başlatılacağı yolla (cmd -> eğitim ortamının
    python.exe'si -> asıl Python) kısa bir örnek süreç açılır, kısma kapatılır ve asıl Python'da geri okunur."""
    from eval import guc_kismasi
    agac_kur = agac_kur or guc_kismasi.AgacKismasi
    durum_oku = durum_oku or guc_kismasi.durum_oku
    p = subprocess.Popen(["cmd", "/c", str(python), "-c", "import os, time; print(os.getpid(), flush=True); "
                          "time.sleep(60)"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd=str(KOK))
    try:
        pid = int(p.stdout.readline().strip() or 0)
        agac = agac_kur(p.pid)
        hatali = agac.uygula()
        d = durum_oku(pid)
        ok = not hatali and pid in agac.sonuclar and bool(d.get("kapali"))
        neden = guc_kismasi.satir(hatali[0] if hatali else d, "ön denetim, örnek süreç")
        return ok, neden
    except (OSError, ValueError) as e:
        return False, f"Bilge güç kısması ön denetimi yapılamadı ({type(e).__name__})"
    finally:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)


# ---------------------------------------------------------------------------
# Puanlama ve karar kuralı (mühür açılınca)
# ---------------------------------------------------------------------------
def satir_cikislari(orn, cevaplar: list[dict]):
    from eval.egitim.secim_simulasyonu import Komut, alternatifli, kontrollu, politika
    ks = [Komut(o, c["adaylar"]) for o, c in zip(orn, cevaplar)]
    hesap = lambda kk: kontrollu(kk, politika("P5", kk), False, True, set())    # noqa: E731
    return ks, [alternatifli(hesap, k) for k in ks]


def satir_ozeti(orn, cevaplar: list[dict]) -> dict[str, Any]:
    from eval.egitim.secim_simulasyonu import olc as sim_olc
    ks, cs = satir_cikislari(orn, cevaplar)
    sureler = [c["sure"] for c in cevaplar]
    return {"ks": ks, "cs": cs, "m": sim_olc(ks, cs),
            "s2": [sim_olc([k], [c])["s2"] == 1 for k, c in zip(ks, cs) if not k.o.anlamamali],
            "t_soruldu": sum("T kurallı" in c["adaylar"] for c in cevaplar),
            "sure_ort": statistics.mean(sureler), "sure_ortanca": statistics.median(sureler), "n_komut": len(cevaplar)}


def karar_kurali(k: dict, kb: dict) -> dict[str, Any]:
    """DONDURMA.md, "Bilge'nin ürüne girme kuralı" (2026-12-13): (a), (b), (c) birlikte."""
    from eval.egitim.yeniden_egitim_karar import mcnemar
    yalniz_k, yalniz_kb, p = mcnemar(k["s2"], kb["s2"])
    dk, dkb = sum(k["s2"]), sum(kb["s2"])
    anlamli_iyi = p < 0.05 and dkb > dk
    fark_yok_ama = p >= 0.05 and kb["t_soruldu"] < k["t_soruldu"] and kb["sure_ort"] < k["sure_ort"]
    a = anlamli_iyi or fark_yok_ama
    b = kb["m"]["sessiz"] <= k["m"]["sessiz"]
    c = kb["sure_ort"] - k["sure_ort"] <= 1.0
    return {"yalniz_k": yalniz_k, "yalniz_kb": yalniz_kb, "p": p, "dogru_k": dk, "dogru_kb": dkb,
            "a": a, "a_yol": "anlamlı biçimde iyi" if anlamli_iyi else ("fark yok, T ve süre daha az" if fark_yok_ama
                                                                         else "sağlanmadı"),
            "b": b, "c": c, "girer": a and b and c}


def _gk(x: bool) -> str:
    return "GEÇTİ" if x else "KALDI"


def rapor_metni(orn, ozet: dict[str, dict], karar: dict, tablolar: list[str], bilgi: dict) -> str:
    from eval.egitim.secim_simulasyonu import BASLIK_SECILEN, satir
    from eval.taze_tur import wilson
    k, kb = ozet[SATIR_K], ozet[SATIR_KB]
    n_cev = sum(not o.anlamamali for o in orn)
    n = len(orn)

    def oran(a: int, m: int) -> str:
        lo, hi = wilson(a, m)
        return f"{a}/{m} (%{100 * a / m:.1f}; %95 Wilson %{100 * lo:.1f}–%{100 * hi:.1f})"

    bugun = bilgi.get("bugun", BUGUN)
    baslik = ([GELISTIRME_BASLIK, "",
               "Uçtan uca kod yolu denemesi (kullanıcı kararı E3, 2026-12-13): tur1'in 47 komutu; deneme defteri, deneme "
               "hakkı ve deneme commit'i yok. Gemma ısınması tur1'in ilk 3 komutunu kullanır (ölçülen komutlarla aynı). "
               "Bu denemeden sonra yalnız teknik hatalar düzeltilir; aşağıdaki sayılara göre hiçbir eşik ya da ayar "
               "değişmez (DONDURMA.md, ön kayıt eki)."]
              if bilgi.get("gelistirme") else [f"# taze_tur5 ölçümü (deneme {bilgi['no']})"])
    t = [*baslik, "",
         f"Tarih: {datetime.now():%Y-%m-%d %H:%M}. Kod: commit `{bilgi['kod']}`. Bugün (göreli tarihler): {bugun}.", "",
         "Sistem (iki satırda aynı, yalnız sütun eşleştiricinin anlam modeli farklı): tek Gemma sunucusu, iki adaptör, "
         "istekler sırayla (L250, Y, gerekirse T); seçim P5 (T'li havuz), sonuç kontrolü açık, tutarlılık kontrolü yok; "
         "puanlama geniş. K: anlam modeli yok. K+Bilge: Bilge-embedding-1B, τ 0,75, kök biçim, `sts` istemi, CPU "
         "float32.", "",
         "Sorulara cevap veren sanal kullanıcı: **kâhin kullanıcı (oracle, üst sınır)**. Kodda ve ön kayıtta 'bilge' (b) "
         "adıyla geçer; Bilge modeliyle ilgisi yoktur.", "",
         f"Komut: {n} ({n_cev} cevaplanmalı, {n - n_cev} anlamamalı), tablo: {len(tablolar)}; iki satır aynı komutlarda, "
         "dosyadaki sırayla.", "",
         "## Ana ölçüt: en fazla 2 soruyla doğru (cevaplanmalı)", "",
         f"- K: **{oran(karar['dogru_k'], n_cev)}**",
         f"- K+Bilge: **{oran(karar['dogru_kb'], n_cev)}**",
         f"- Yalnız K'nin doğru bildiği: {karar['yalniz_k']}; yalnız K+Bilge'nin: {karar['yalniz_kb']}; McNemar kesin "
         f"testi p = {karar['p']:.4f}", "",
         "## Karar kuralı (DONDURMA.md, \"Bilge'nin ürüne girme kuralı\")", "",
         "| şart | K | K+Bilge | sonuç |", "|---|---|---|---|",
         f"| (a) birincil ölçüt (p {karar['p']:.4f}; {karar['a_yol']}) | {karar['dogru_k']} | {karar['dogru_kb']} | "
         f"{_gk(karar['a'])} |",
         f"| (a) için: T'nin sorulduğu komut | {k['t_soruldu']}/{n} | {kb['t_soruldu']}/{n} | — |",
         f"| (b) uyarısız yanlış (bütün komutlar) | {k['m']['sessiz']} | {kb['m']['sessiz']} | {_gk(karar['b'])} |",
         f"| (c) komut başına ortalama süre, fark ≤ 1,0 sn | {k['sure_ort']:.2f} sn | {kb['sure_ort']:.2f} sn | "
         f"{_gk(karar['c'])} |", "",
         f"**Sonuç: K+Bilge ürüne {'GİRER' if karar['girer'] else 'GİRMEZ (ölçüldü, alınmadı)'}.**", "",
         "## Komut başına süre (kural + anlam modeli + dil modelleri)", "",
         "| satır | ortalama | ortanca | T'nin sorulduğu komut |", "|---|---|---|---|",
         f"| K | {k['sure_ort']:.2f} sn | {k['sure_ortanca']:.2f} sn | {k['t_soruldu']}/{n} (%{100 * k['t_soruldu'] / n:.1f}) |",
         f"| K+Bilge | {kb['sure_ort']:.2f} sn | {kb['sure_ortanca']:.2f} sn | {kb['t_soruldu']}/{n} "
         f"(%{100 * kb['t_soruldu'] / n:.1f}) |", "",
         "## P5 + sonuç kontrolü (taze_tur4'ün tablosu)", "",
         *[x.replace("politika (T'li havuz)", "satır / küme") for x in BASLIK_SECILEN]]
    gruplar = [("toplam", list(range(n)))] + [(f"tablo: {tb}", [i for i, o in enumerate(orn) if Path(o.veri).name == tb])
                                              for tb in tablolar]
    from eval.egitim.secim_simulasyonu import olc as sim_olc
    for ad, idx in gruplar:
        if not idx:
            continue
        a_ = sum(orn[i].anlamamali for i in idx)
        for s_ad, s in ((SATIR_K, k), (SATIR_KB, kb)):
            m = sim_olc([s["ks"][i] for i in idx], [s["cs"][i] for i in idx])
            t.append(satir(f"{s_ad}, {ad} ({len(idx) - a_} + {a_})", m))
    t += ["", "Payda: ≤n soruyla doğru için cevaplanmalı komutlar; soru oranı ve ortalama soru için bütün komutlar "
          "(açma isteği 1 etkileşim).", "", "## Ortam, kapılar ve eşiksiz kayıtlar", ""]
    t += [f"- {x}" for x in bilgi.get("satirlar", [])]
    return "\n".join(t) + "\n"


def cevaplari_yaz(yol: Path, cevaplar: dict[str, list[dict]]) -> None:
    """K7: mühür açılıp puanlama bittikten sonra ham cevaplar (iki satır)."""
    def aday(a) -> dict:
        return {"plan": None if a.plan is None else a.plan.to_dict(), "bozuk": a.bozuk, "neden": a.neden}
    with open(yol, "w", encoding="utf-8") as f:
        for s_ad, liste in cevaplar.items():
            for i, c in enumerate(liste, 1):
                f.write(json.dumps({"satir": s_ad, "sira": i, "sure": c["sure"],
                                    "adaylar": {m: aday(a) for m, a in c["adaylar"].items()},
                                    "hamlar": c["hamlar"], "bitis": c["bitis"]}, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------------
# Deneme kaydının commit'i (K8)
# ---------------------------------------------------------------------------
def gitignore_ekle(adlar: list[str], yol: Path = GITIGNORE) -> bool:
    """Anlamlandırma dosyalarının adlarını .gitignore'a ekler (yoksa); değişti mi?"""
    metin = yol.read_text(encoding="utf-8") if yol.exists() else ""
    satirlar = set(metin.splitlines())
    eksik = [f"eval/anlamlandirma/{ad}" for ad in adlar if f"eval/anlamlandirma/{ad}" not in satirlar]
    if not eksik:
        return False
    ek = ([] if GITIGNORE_BASLIK in satirlar else ["", GITIGNORE_BASLIK]) + eksik
    yol.write_text(metin.rstrip("\n") + "\n" + "\n".join(ek) + "\n", encoding="utf-8")
    return True


def deneme_commit(no: int, kok: Path = KOK, calistir=subprocess.run) -> str:
    """Yalnız DONDURMA.md ve .gitignore; mesajda sonuç yok. Dönüş: ekrana yazılacak satır."""
    yollar = ["DONDURMA.md", ".gitignore"]
    try:
        calistir(["git", "add", "--", *yollar], cwd=kok, check=True, capture_output=True)
        fark = calistir(["git", "diff", "--cached", "--quiet", "--", *yollar], cwd=kok, capture_output=True)
        if fark.returncode == 0:
            return "deneme kaydı: commitlenecek değişiklik yok"
        calistir(["git", "commit", "-m", f"taze_tur5 deneme {no} kaydı (ölçüm betiği; sonuç içermez)", "--",
                  *yollar], cwd=kok, check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError) as e:
        return (f"UYARI: deneme kaydı commitlenemedi ({type(e).__name__}); DONDURMA.md ve .gitignore'u elle "
                "commitleyin, yoksa sonraki deneme başlamaz")
    return "deneme kaydı commitlendi (DONDURMA.md, .gitignore)"


# ---------------------------------------------------------------------------
# Ölçüm
# ---------------------------------------------------------------------------
class Taze5Olcum:
    def __init__(self, baglam: dict, isi, uyku: Callable[[float], None] = time.sleep,
                 bilge_sureci: BilgeSureci | None = None, soguma_sn: float | None = None):
        from eval.olcum_kaydi import SOGUMA_SN
        self.b = baglam
        self.orn, self.isi, self.uyku = baglam["orn"], isi, uyku
        self.bugun = baglam.get("bugun", BUGUN)
        self.bilge = bilge_sureci or BilgeSureci(baglam.get("bilge_gunluk") or bilge_gunluk_yolu(baglam["no"]))
        self.soguma_sn = SOGUMA_SN if soguma_sn is None else soguma_sn
        self.satirlar: list[str] = list(baglam.get("ortam_satirlari", [])) + list(baglam.get("e5_satirlar", []))
        self.istemci = None
        self.adres: str | None = None                  # Bilge adresi; None: varsayılan (testler sahte sunucu verir)
        self.cevaplar: dict[str, list[dict]] | None = None
        self.tasma: dict[str, dict[str, int]] = {}     # dondurma-5b: satır -> model -> bağlam taşması sayısı

    def tasma_satiri(self) -> str:
        """Rapora (ekrana değil) içeriksiz satır: satır ve model başına bağlam taşması sayısı (dondurma-5b). Sayım
        komut bitince yapılır: GEÇERSİZ denemede yarıda kalan komutun taşması sayılmaz (satırda yazılı)."""
        parcalar = []
        for s_ad in (SATIR_K, SATIR_KB):
            if s_ad not in self.tasma:
                parcalar.append(f"{s_ad}: başlamadı")
                continue
            say = {m: n for m, n in self.tasma[s_ad].items() if n}
            parcalar.append(f"{s_ad}: " + (", ".join(f"{m} {n}" for m, n in say.items()) if say else "0"))
        return ("bağlam taşması (istem bağlamı aştı; o aday cevap veremedi sayıldı, ölçüm sürdü; dondurma-5b; "
                "bitirilen komutlarda): " + "; ".join(parcalar))

    def _yaz(self, s: str) -> None:
        _hata_yaz(s)
        self.satirlar.append(s)

    def _kaydedici(self, kaydet, satir: str):
        from nlu.yerel_model import BAGLAM_TASMASI
        say = self.tasma.setdefault(satir, {})

        def f(sira0, sonuc, hamlar, bitisler):
            for m, b in bitisler.items():
                if b == BAGLAM_TASMASI:
                    say[m] = say.get(m, 0) + 1
            ad, sure = sonuc
            kaydet(sira0 + 1, {"adaylar": ad, "sure": sure, "hamlar": hamlar, "bitis": bitisler})
        return f

    def _canli(self, kaydet, satir: str, calistirici=None) -> None:
        from eval.egitim.canli_prova import SunucuHatasi, canli_adaylar
        try:
            canli_adaylar(self.orn, self.bugun, None, sunucu_hatasinda_dur=True, calistirici=calistirici,
                          her_komut=self._kaydedici(kaydet, satir), ilerleme=False)
        except SunucuHatasi as e:
            raise OlcumGecersiz(f"Gemma sunucusu: {e}") from None

    # --- K ---------------------------------------------------------------
    def anlamlandirma(self) -> None:
        from eval.egitim.taze4_olcum import anlamlandirma_uret
        if anlamlandirma_uret(sorted({o.veri for o in self.orn})):
            raise OlcumGecersiz("sütun anlamlandırma: Gemma sunucusuna ulaşılamadı")

    def gemma_isinma(self) -> None:
        """K4: geliştirme kümesinin ilk 3 komutu × L250, Y, T; cevaplar kullanılmaz, süre sayılmaz."""
        from eval.egitim.canli_prova import sor
        from eval.run_experiments import ornekleri_oku
        from eval.taze_tur import Olcum, hata_turu
        from nlu.yerel_model import cevap_semasi, kisa_girdi, zengin_girdi
        orn = ornekleri_oku(ISINMA_DOSYASI)[:ISINMA_KOMUT_SAYISI]
        c = Olcum(orn, None, ISINMA_BUGUN).calistirici()
        t0 = time.perf_counter()
        for o in orn:
            pl = c.planlayici(o.veri)
            for m, mes in (("L250", kisa_girdi), ("Y", kisa_girdi), ("T", zengin_girdi)):
                cv, _, _, _ = sor(mes(pl, o.komut, o.veri), cevap_semasi(pl), m)
                if hata_turu(cv.hata) in ("sunucu", "tasma"):     # ısınmada taşma da GEÇERSİZ (dondurma-5b)
                    raise OlcumGecersiz(f"Gemma ısınması: sunucu hatası ({cv.hata})")
        self._yaz(f"Gemma ısınması: {len(orn)} geliştirme komutu × 3 model, {time.perf_counter() - t0:.1f} sn "
                  "(sayılmaz)")

    def k_satiri(self, kaydet) -> None:
        self.isi.isaret("sütun anlamlandırma")
        t0 = time.perf_counter()
        self.anlamlandirma()
        self._yaz(f"sütun anlamlandırma (komut süresine katılmaz): {len({o.veri for o in self.orn})} tablo, "
                  f"{time.perf_counter() - t0:.1f} sn (önbellekte olmayan tablo Gemma ile bir kez)")
        self.isi.isaret("Gemma ısınması")
        self.gemma_isinma()
        self.isi.isaret("K satırı")
        self._canli(kaydet, SATIR_K)

    # --- K+Bilge -----------------------------------------------------------
    def _kapi(self, k: dict) -> None:
        self._yaz(k["satir"])
        if not k["gecti"]:
            raise OlcumGecersiz(k["satir"])

    def kb_satiri(self, kaydet) -> None:
        from eval import bellek_kapilari as kapi
        from eval import olcum_kaydi as kayit
        from eval.bilge_gidis_donus import ISINMA, OLCULEN, ONBELLEK, isinma
        from eval.taze_tur import Olcum
        from nlu.bilge_anlam import BilgeAnlam
        from nlu.bilge_istemci import BilgeIstemcisi, BilgeModu, beklenen_kimlik
        from nlu.bilge_sunucu import sistem_bellegi

        self.isi.isaret("Bilge açılışı")
        acilis = self.bilge.baslat()
        ist = self.istemci = BilgeIstemcisi(BilgeModu.ZORUNLU, **({"adres": self.adres} if self.adres else {}),
                                            beklenen=beklenen_kimlik())
        s = ist.baslat()
        self._yaz(f"Bilge sunucusu {acilis:.1f} sn'de hazır (SHA {s.get('sha_sn')} sn, yükleme {s.get('yukleme_sn')} "
                  f"sn); kimlik ön kayıtla aynı")
        self._yaz(self.bilge.kisma_dogrula(s.get("pid"), "sunucu hazır, ilk komuttan önce"))
        self._kapi(kapi.e4((s.get("bellek_mb") or {}).get("calisma_kumesi"), "ilk komuttan önce"))
        self._kapi(kapi.e6(sistem_bellegi()))
        ayar = json.loads((ONBELLEK / "metinler_ayar.json").read_text(encoding="utf-8"))["ifadeler"]["yuzey"]
        self._yaz(kayit.isinma_bilgisi(isinma(ist, ayar[:ISINMA + OLCULEN], "isinma", ISINMA), "E3",
                                       "ilk komuttan önce"))
        self.isi.isaret("soğuma")
        kayit.soguma_bekle(self.soguma_sn, yaz=_hata_yaz, uyku=self.uyku)
        self.satirlar.append(f"Soğuma beklemesi: {self.soguma_sn:g} sn")
        p = ist.bellek_penceresi_baslat()
        self._yaz(f"bellek penceresi açıldı: no {p['no']}, {p['baslangic']}")

        self.isi.isaret("K+Bilge sütun kodlama")
        olcum = Olcum(self.orn, None, self.bugun)
        ortak = BilgeAnlam(ist)
        olcum._anlam = ortak                             # Ayarlar(anlam=True); planlayıcılara tablo görünümü aşağıda
        c = olcum.calistirici(anlam=True)
        for veri in dict.fromkeys(o.veri for o in self.orn):
            pl = c.planlayici(veri)
            pl.anlam = ortak.tablo_icin(veri, list(pl.sozluk.sutun_kelimeleri))
            pl.anlam.hazirla()
        sureler = ortak.hazirlama_sn
        self._yaz(f"sütun kodlama (komut süresine katılmaz): {len(sureler)} tablo, toplam {sum(sureler.values()):.2f} "
                  f"sn; tablo başına " + ", ".join(f"{Path(t).name} {v:.2f} sn" for t, v in sureler.items()))

        self.isi.isaret("K+Bilge satırı")
        self._canli(kaydet, SATIR_KB, calistirici=c)

        self.isi.isaret("son kontroller")
        self._yaz(kayit.isinma_bilgisi(isinma(ist, ayar[ISINMA:ISINMA + OLCULEN], "isinma_son", 0), "E3-son",
                                       "ölçüm sonunda"))
        son = ist.bitis_denetimi()
        self._yaz(f"bitiş denetimi: istek {son['istek_sayisi']}, hata {son['hata_sayisi']}, gönderilemeyen "
                  f"{son['gonderilemeyen_sayisi']}, pid aynı, bellek penceresi aynı")
        self._yaz(self.bilge.kisma_dogrula(son.get("pid"), "ölçüm sonunda"))
        self._kapi(kapi.e4_boyunca(son.get("bellek_penceresi")))
        self._kapi(kapi.e4((son.get("bellek_mb") or {}).get("calisma_kumesi"), "ölçüm sonunda"))
        self.satirlar.append("/kodla gecikmeleri (bilgi):")
        self.satirlar += [f"  {x}" for x in kayit.gecikme_ozeti(ist.gecikmeler)]
        self.isi.isaret("puanlama")

    # --- mühür açılınca ----------------------------------------------------
    def puanla(self, cevaplar: dict[str, list[dict]]) -> dict:
        self.cevaplar = cevaplar
        ozet = {s: satir_ozeti(self.orn, c) for s, c in cevaplar.items()}
        return {"ozet": ozet, "karar": karar_kurali(ozet[SATIR_K], ozet[SATIR_KB])}

    def bicimle(self, sonuc: dict) -> str:
        bilgi = {"no": self.b["no"], "kod": self.b["kod"],
                 "satirlar": self.satirlar + [self.tasma_satiri()] + self.isi.ozet_satirlari(),
                 "bugun": self.bugun, "gelistirme": self.b.get("gelistirme", False)}
        return rapor_metni(self.orn, sonuc["ozet"], sonuc["karar"], self.b["tablolar"], bilgi)


def main(argv: list[str] | None = None) -> int:
    from eval.olcum_kaydi import HizliDuzenleme, IsiKaydedici
    from eval.sanal_kullanici import DEGERLENDIRICI
    import nlu.yerel_model as ym

    p = argparse.ArgumentParser(prog="python -m eval.taze5_olcum", description=__doc__.splitlines()[0])
    p.add_argument("--gelistirme", action="store_true",
                   help="tur1 ile uçtan uca deneme: defter, deneme hakkı ve deneme commit'i yok; taze_tur5'e dokunmaz; "
                        "rapor eval/results'a")
    a = p.parse_args(argv)
    assert ym.SAYIM_KURALI, "sayım kuralı dondurulan yapılandırmada açık olmalı"
    gel = a.gelistirme
    defter = GelistirmeDefteri() if gel else DenemeDefteri()
    hatalar, bilgi, baglam = baslangic_kontrolleri(defter, gelistirme=gel)
    for s in bilgi + baglam.get("ortam_satirlari", []):
        _hata_yaz(s)
    if hatalar:
        _hata_yaz("ÖLÇÜM BAŞLAMADI (deneme hakkı harcanmadı):\n  " + "\n  ".join(hatalar))
        return 1
    no = baglam["no"]
    if gel:
        kok_ad = KOK / "eval" / "results" / f"{datetime.now():%Y-%m-%d_%H%M}_taze5_gelistirme_denemesi"
        r_yol, c_yol = Path(f"{kok_ad}.md"), Path(f"{kok_ad}_cevaplar.jsonl")
        baglam["bilge_gunluk"] = Path(f"{kok_ad}_bilge_sunucu.log")
    else:
        r_yol, c_yol = rapor_yolu(no), cevap_yolu(no)
    for yol in (r_yol, c_yol):
        if yol.exists():
            _hata_yaz(f"ÖLÇÜM BAŞLAMADI: {yol.name} zaten var")
            return 1
    r_yol.parent.mkdir(parents=True, exist_ok=True)

    def rapor_yaz(m: str) -> None:
        if m.startswith("# taze_tur5 ölçümü: GEÇERSİZ"):     # dondurma-5b: taşma sayıları GEÇERSİZ raporda da
            m = m.rstrip("\n") + f"\n\n{o.tasma_satiri()}\n"
        if gel:
            m = m.replace("# taze_tur5 ölçümü: GEÇERSİZ (deneme 0)", GELISTIRME_BASLIK + ": GEÇERSİZ", 1)
        r_yol.write_text(m, encoding="utf-8")

    DEGERLENDIRICI.genis = True
    isi = IsiKaydedici().baslat()
    o = Taze5Olcum(baglam, isi)
    konsol = HizliDuzenleme()                      # 2026-12-14: ölçüm boyunca kapalı, finally'de geri
    konsol_satiri = konsol.kapat()
    _hata_yaz(konsol_satiri)
    o.satirlar.append(konsol_satiri)
    sonuc = None
    try:
        sonuc = olc({SATIR_K: o.k_satiri, SATIR_KB: o.kb_satiri}, len(baglam["orn"]), o.puanla, rapor_yaz,
                    defter, o.bicimle)
        if sonuc is not None and o.cevaplar is not None:
            cevaplari_yaz(c_yol, o.cevaplar)
    finally:
        isi.durdur()
        o.bilge.kapat()
        if (geri := konsol.geri_al()) is not None:
            _hata_yaz(geri)
        if not gel:
            mevcut = mevcut_anlamlandirma(baglam["anlamlandirma_adlari"])
            defter.anlamlandirma_kaydet(no, mevcut)
            gitignore_ekle(sorted(mevcut))
            _hata_yaz(deneme_commit(no))
    _hata_yaz(f"rapor: {r_yol}")
    return 0 if sonuc is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
