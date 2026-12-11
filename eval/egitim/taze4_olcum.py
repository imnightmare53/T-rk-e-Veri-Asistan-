"""taze_tur4 ölçümü (ön kayıt: DONDURMA.md, "Seçim sistemi ve taze_tur4 ön kaydı"; dondurma-3'ten sonra BİR KEZ).

Akış canlı provadakiyle aynı (eval/egitim/canli_prova.py): tek sunucu (nlu/model_sunucu.py komutu), iki adaptör, istek
başına ölçek; istekler sırayla (L250, Y; kural, L250 ve Y her parçada anlaşmıyorsa T); seçim P5 (T'li havuz), sonuç
kontrolü açık, tutarlılık kontrolü yok; sanal kullanıcı ve ölçüler eval.egitim.secim_simulasyonu ile aynı; puanlama
geniş (eval/BEKLENEN_BICIM.md). Göreli tarihler için "bugün" kilit günü: 2026-12-11.

Başlangıç kontrolleri (sunucuya istek gitmeden):
  1. SHA256: taze_tur4 klasöründeki 13 dosya ön kayıttaki değerlerle aynı olmalı.
  2. Sütun anlamlandırma önbelleği: eval/anlamlandirma/ altında taze_tur4'ün 9 tablosunun anahtarıyla dosya olmamalı.
Biri tutmazsa ölçüm başlamaz. Yalnız sayılar basılır (dosya adı, komut, sütun adı, içerik basılmaz).

taze_tur4 dosyaları açılmaz: cevaplar (ham metin) ve rapor proje dışına yazılır; rapor yalnız sayıları verir
(toplam, sentetik tablo hariç, tablo tablo).

    python -m eval.egitim.taze4_olcum                 # sunucu 8080'de, nlu.model_sunucu komutuyla açık olmalı
    python -m eval.egitim.taze4_olcum --devam         # yarıda kaldıysa: kayıttaki cevaplar yeniden kullanılır
Sunucuyu açıp kapatan betik: eval/egitim/taze4_olcum.sh.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from datetime import date, datetime
from pathlib import Path

from eval.taze_klasoru import SONUC_KLASORU, TAZE_KLASORU, cikti_denetle

KOMUT_DOSYASI = "taze_tur4_beklenen.jsonl"
SENTETIK = "hourly_transportation_sentetik.csv"
BUGUN = date(2026, 12, 11)                     # kilit günü (göreli tarihler: "bu ay", "geçen yıl"...)
KLASOR = TAZE_KLASORU / "taze_tur4"
CIKTI = SONUC_KLASORU / "taze_tur4_olcum.md"
KAYIT = SONUC_KLASORU / "taze_tur4_cevaplar.jsonl"
ANLAM_KLASORU = Path(__file__).resolve().parents[2] / "eval" / "anlamlandirma"
ADAPTOR_ADLARI = ["adaptor_500_en_iyi.gguf", "adaptor_Y_son.gguf"]

# Ön kayıt (2026-12-11; kullanıcı hesapladı, dosyalar açılmadı)
SHA256 = {
    "Airline_Delay_Cause.csv": "c9cba1bcf17317282c1a1d608455f28c8a2e12cbae4cd4e096f0ca8df335e86e",
    "Spotify-2000.csv": "2bdf5da8da644fbc182b8993a6db81c783242d6bcc0a9545a91aaee36487551b",
    "countries_of_the_world.csv": "a2fa32c0dd5e625762de335601bc620176357ba948fb5d1a32ecf0e19ac02f0c",
    "hourly_transportation_sentetik.csv": "98b455563be807cbc9fe438f1c31b8518ed18a5ba0b447f970f4bbab999869d0",
    "imdb_top_1000.csv": "0875ba237a09b92ef4ea6ad14812e3ff8817887f129030e48f17a757e9cbb077",
    "istanbul-dams-daily-occupancy-rates.xlsx": "627890898cbdf2b0d08847b3a8fe824395a432222d17b5958deadb47dbee317d",
    "taze_tur4_beklenen.jsonl": "b903937ef6e71ade91649e806650dd63f3664ba54a81d284e6063d82c83170a4",
    "taze_tur4_komutlar_v7.md": "5745f32bd370c98d25d8b852326cedf09236ab18c41521c7c1ed4f0d6bbe341a",
    "temizlik_notu.md": "822fc05092e11e0a7d70aa149ca0a1dba8aade118d833214458835955b9b8c4d",
    "toplu_uret.py": "c6d57b8e39271816868397246284814f3c1472578329bdb71aa9624423412890",
    "tsl_dataset.csv": "f6ccb8ab76045fbf3bffde94689dcc194ad050771dfd6fa2a97337471f00dcf0",
    "turkey_car_market.csv": "9dbf3adb1a2495afc6c0d1ff9a19190c007f75641550458f839493a601051947",
    "veriler.csv": "fd7458965b6377222d0ffb52b8dc6d291cd76f56a83d9efa78c86d727032ff03",
}
TABLOLAR_4 = sorted(ad for ad in SHA256 if ad.endswith((".csv", ".xlsx")))      # 9 tablo


# --- başlangıç kontrolleri ----------------------------------------------------------
def sha_denetimi(klasor: Path, beklenen: dict[str, str]) -> dict[str, int]:
    """{tutan, farkli, eksik}: yalnız sayılar."""
    say = {"tutan": 0, "farkli": 0, "eksik": 0}
    for ad, h in beklenen.items():
        yol = klasor / ad
        if not yol.is_file():
            say["eksik"] += 1
            continue
        m = hashlib.sha256()
        with yol.open("rb") as f:
            for parca in iter(lambda: f.read(1 << 20), b""):
                m.update(parca)
        say["tutan" if m.hexdigest() == h else "farkli"] += 1
    return say


def tablo_profili(yol: Path):
    """Ölçümün kullandığı profil (eval.run_experiments.Calistirici ve taze_tur.anlamlandirma_uret ile aynı yol)."""
    from data.loader import yukle
    from data.profiler import profille
    from data.reshape import duzenle
    return profille(duzenle(yukle(yol).df).df)


def anlam_dosyasi_sayisi(tablolar: list[Path], anlam_klasoru: Path, profil_al=tablo_profili) -> int:
    """Tabloların anlamlandırma anahtarlarıyla klasörde var olan dosya sayısı (nlu.anlamlandirma.anahtar)."""
    from nlu.anlamlandirma import anahtar
    return sum((anlam_klasoru / f"{anahtar(profil_al(t))}.json").exists() for t in tablolar)


def baslangic_kontrolu(klasor: Path, beklenen: dict[str, str], tablolar: list[str], anlam_klasoru: Path,
                       anlam_denetle: bool = True, profil_al=tablo_profili) -> tuple[list[str], dict]:
    """(hatalar, durum). Hata varsa ölçüm başlamaz. Metinler yalnız sayı içerir."""
    hatalar = []
    s = sha_denetimi(klasor, beklenen)
    durum = {"sha": f"{s['tutan']}/{len(beklenen)}"}
    if s["tutan"] != len(beklenen):
        hatalar.append(f"SHA256: {s['tutan']}/{len(beklenen)} dosya tutuyor ({s['farkli']} farklı, {s['eksik']} eksik)")
    if anlam_denetle and not hatalar:
        n = anlam_dosyasi_sayisi([klasor / t for t in tablolar], anlam_klasoru, profil_al)
        durum["anlamlandirma_onceden"] = n
        if n:
            hatalar.append(f"anlamlandırma önbelleğinde taze_tur4 tablolarına ait {n} dosya var "
                           f"(ölçümden önce olmamalı)")
    return hatalar, durum


def anlamlandirma_uret(veriler: list[str]) -> str | None:
    """eval.taze_tur.anlamlandirma_uret ile aynı (önbellekte yoksa modelle bir kez), ama sunucu kapalıysa ölçüm
    durur: karşılıksız sürmek sistemi değiştirirdi. Yalnız durum ve sayı basılır."""
    from eval.run_experiments import ANLAMLANDIRMA_KLASORU, VERI_KLASORU
    from eval.taze_klasoru import veri_yolu
    from nlu.anlamlandirma import anlamlandir
    from nlu.yerel_model import YerelModel
    for i, veri in enumerate(veriler, 1):
        s = anlamlandir(tablo_profili(veri_yolu(VERI_KLASORU, veri)), model=YerelModel(zaman_asimi=300),
                        klasor=ANLAMLANDIRMA_KLASORU)
        print(f"sütun anlamlandırma: veri {i}/{len(veriler)}: {s.durum}, {len(s.hatalar)} denetim notu",
              file=sys.stderr, flush=True)
        if s.durum == "sunucu_kapalı":
            return "SUNUCU HATASI (anlamlandırma), ölçüm durdu. Sunucuyu açıp --devam ile sürdürün."
    return None


def tablo_denetimi(veriler: list[str], klasor: Path, tablolar: list[str], coz=None) -> list[str]:
    """Her komutun tablosu taze_tur4 klasöründeki 9 tablodan biri olmalı (veri_yolu önce eval/datasets'e bakar:
    aynı adlı bir proje tablosu taze tablonun yerine geçmesin). Yalnız sayı basılır."""
    if coz is None:
        from eval.run_experiments import VERI_KLASORU
        from eval.taze_klasoru import veri_yolu
        coz = lambda v: veri_yolu(VERI_KLASORU, v)       # noqa: E731
    beklenen = {(klasor / t).resolve() for t in tablolar}
    yollar = [Path(coz(v)).resolve() for v in veriler]
    disarida = sum(y not in beklenen for y in yollar)
    hatalar = []
    if disarida:
        hatalar.append(f"komutların {disarida}/{len(veriler)} tanesinin tablosu taze_tur4 klasöründen çözülmedi")
    elif len(set(yollar)) != len(tablolar):
        hatalar.append(f"komutlar {len(set(yollar))} tablo kullanıyor, ön kayıtta {len(tablolar)}")
    return hatalar


def kaydi_oku(yol: Path) -> tuple[dict | None, dict[int, dict]]:
    """(başlık, sıra -> satır). Yarım kalmış son satır atlanır."""
    baslik, satirlar = None, {}
    for s in yol.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(s)
        except json.JSONDecodeError:
            continue
        if "baslik" in d:
            baslik = d["baslik"]
        else:
            satirlar[d["sira"]] = d
    return baslik, satirlar


def adaptor_denetimi() -> list[str]:
    from eval.egitim.gecikme_olcum import SUNUCU
    try:
        with urllib.request.urlopen(f"{SUNUCU}/lora-adapters", timeout=5) as y:
            adaptorler = json.loads(y.read().decode("utf-8"))
    except (OSError, ValueError) as e:
        return [f"sunucuya ulaşılamadı ({type(e).__name__})"]
    # Yalnız adlar ve sıra (id 0: L250, id 1: Y). Genel ölçek denetlenmez: bu sunucu --lora-init-without-apply ile
    # de 1.0 bildiriyor; bütün istekler ölçeği açıkça verir (canli_prova.sor, nlu.yerel_model.YerelModel.lora_alani).
    adlar = [Path(x["path"]).name for x in adaptorler]
    if adlar != ADAPTOR_ADLARI:
        return [f"sunucudaki adaptörler beklenenden farklı: {adlar}"]
    return []


# --- rapor ----------------------------------------------------------------------------
def referans(ks, aday: str):
    """Tek başına aday (soru yok): ilk planda doğru, uyarısız yanlış, anlamamalı ret, okunamayan, ret nedeni."""
    from eval.sanal_kullanici import DEGERLENDIRICI
    m = {"n": 0, "dogru": 0, "yanlis": 0, "an": 0, "ret": 0, "bozuk": 0, "neden_n": 0, "neden": 0}
    for k in ks:
        okunamadi = aday not in k.c
        p = k.c.get(aday)
        m["bozuk"] += okunamadi
        if k.o.anlamamali:
            m["an"] += 1
            if not okunamadi and p is None:
                m["ret"] += 1
                if k.o.ret_nedenleri:
                    m["neden_n"] += 1
                    m["neden"] += k.neden.get(aday, "") in k.o.ret_nedenleri
            elif p is not None:
                m["yanlis"] += 1
            continue
        m["n"] += 1
        if DEGERLENDIRICI.dogru(k.o, p):
            m["dogru"] += 1
        elif p is not None:
            m["yanlis"] += 1
    return m


def kati_sayisi(ks, cs) -> int:
    from eval.metrics import tam_plan_ayni
    return sum(c.plan is not None and not c.acma and any(tam_plan_ayni(b, c.plan) for b, _ in k.o.beklenenler())
               for k, c in zip(ks, cs) if not k.o.anlamamali)


def rapor(orn, canli, kod: str, durum: dict, sunucu_komutu: str) -> list[str]:
    from eval.egitim.secim_simulasyonu import BASLIK_SECILEN, Komut, alternatifli, kontrollu, olc, politika, satir
    ks = [Komut(o, ad) for o, (ad, _) in zip(orn, canli)]
    hesap = lambda kk: kontrollu(kk, politika("P5", kk), False, True, set())    # noqa: E731
    cs = [alternatifli(hesap, k) for k in ks]
    n_an = sum(o.anlamamali for o in orn)
    t_soruldu = sum("T kurallı" in ad for ad, _ in canli)
    gruplar = [("**toplam**", list(range(len(orn)))),
               ("sentetik tablo hariç", [i for i, o in enumerate(orn) if Path(o.veri).name != SENTETIK])]
    gruplar += [(f"tablo: {t}", [i for i, o in enumerate(orn) if Path(o.veri).name == t]) for t in TABLOLAR_4]

    def alt(idx):
        return [ks[i] for i in idx], [cs[i] for i in idx]

    def etiket(ad, idx):
        a = sum(orn[i].anlamamali for i in idx)
        return f"{ad} ({len(idx)}: {len(idx) - a} cevaplanmalı, {a} anlamamalı)"

    t = ["# taze_tur4 ölçümü (ön kayıtlı, bir kez)", "",
         f"Tarih: {datetime.now():%Y-%m-%d %H:%M}. Kod: commit `{kod}`.", "",
         f"Sunucu: `{sunucu_komutu}`. 4 slot (varsayılan), istem önbelleği kapalı (istek gövdesi). İstekler sırayla "
         "(L250, Y, gerekirse T). Seçim P5 (T'li havuz), sonuç kontrolü açık, tutarlılık kontrolü yok. Puanlama geniş "
         f"(eval/BEKLENEN_BICIM.md). Sayım kuralı açık. Bugün: {BUGUN}.", "",
         f"Başlangıç kontrolleri: SHA256 {durum.get('sha')}; anlamlandırma önbelleğinde ölçümden önce taze_tur4 "
         f"dosyası: {durum.get('anlamlandirma_onceden')}.", "",
         f"Komut: {len(orn)} ({len(orn) - n_an} cevaplanmalı, {n_an} anlamamalı), tablo: {len(TABLOLAR_4)}. "
         f"T sorulan komut: {t_soruldu} (T beklenmedi: {len(orn) - t_soruldu}). Komut başına ortalama süre (kural + "
         f"modeller): {sum(s for _, s in canli) / len(canli):.2f} sn.", ""]

    m_top = olc(*alt(gruplar[0][1]))
    m_sh = olc(*alt(gruplar[1][1]))
    t += ["## Ana ölçüt: en fazla 2 soruyla doğru (cevaplanmalı)", "",
          f"- Toplam: **{m_top['s2']}/{m_top['n']}** (%{100 * m_top['s2'] / max(m_top['n'], 1):.1f})",
          f"- Sentetik tablo hariç: **{m_sh['s2']}/{m_sh['n']}** (%{100 * m_sh['s2'] / max(m_sh['n'], 1):.1f})", "",
          "## P5 + sonuç kontrolü", "", *[x.replace("politika (T'li havuz)", "küme") for x in BASLIK_SECILEN]]
    for ad, idx in gruplar:
        if idx:
            t.append(satir(etiket(ad, idx), olc(*alt(idx))))
    t += ["", "Payda: ≤n soruyla doğru için cevaplanmalı komutlar; soru oranı ve ortalama soru için bütün komutlar "
          "(açma isteği 1 etkileşim).", "",
          "## Yan ölçütler", "",
          "| küme | katı eşleşme (son plan, payda cevaplanmalı) |", "|---|---|"]
    for ad, idx in gruplar[:2]:
        k_, c_ = alt(idx)
        t.append(f"| {ad} | {kati_sayisi(k_, c_)}/{sum(not k.o.anlamamali for k in k_)} |")
    t += ["", "Ret nedeni: P5 ret verirken neden seçmez; ret nedeni doğruluğu aşağıda aday başına verilir (kural "
          "sistemi neden vermez).", "",
          "## Referans satırları (karar için değil): tek başına aday, soru yok", "",
          "| küme | aday | ilk planda doğru (payda cevaplanmalı) | uyarısız yanlış | anlamamalı: ret | okunamayan cevap "
          "(şemaya aykırı ya da kesik) | ret nedeni doğru (payda: nedeni yazılı ve ret verilen) |",
          "|---|---|---|---|---|---|---|"]
    for ad, idx in gruplar[:2]:
        k_, _ = alt(idx)
        for aday in ("kural", "L250", "Y"):
            r = referans(k_, aday)
            neden = "—" if aday == "kural" else f"{r['neden']}/{r['neden_n']}"
            t.append(f"| {ad} | {aday} | {r['dogru']}/{r['n']} | {r['yanlis']} | {r['ret']}/{r['an']} | {r['bozuk']} | "
                     f"{neden} |")
    t += ["", "T tek başına verilmez: T yalnız kural, L250 ve Y anlaşmadığında soruldu.", ""]
    return t


def main(argv: list[str] | None = None) -> int:
    import nlu.yerel_model as ym
    from eval.egitim.canli_prova import SunucuHatasi, canli_adaylar, surum
    from eval.run_experiments import ornekleri_oku
    from eval.sanal_kullanici import DEGERLENDIRICI
    from nlu.model_sunucu import komut as sunucu_komutu

    p = argparse.ArgumentParser(prog="python -m eval.egitim.taze4_olcum")
    p.add_argument("--klasor", type=Path, default=KLASOR)
    p.add_argument("--cikti", type=Path, default=CIKTI)
    p.add_argument("--kayit", type=Path, default=KAYIT)
    p.add_argument("--devam", action="store_true", help="yarıda kalan ölçümü kayıttaki cevaplarla sürdür")
    a = p.parse_args(argv)
    komutlar = a.klasor / KOMUT_DOSYASI
    if (h := cikti_denetle([komutlar], [a.cikti, a.kayit])):
        print(h, file=sys.stderr)
        return 2
    assert ym.SAYIM_KURALI, "sayım kuralı dondurulan yapılandırmada açık olmalı"
    kod = surum()
    if "commitlenmemiş" in kod:
        print("Çalışma kopyasında commitlenmemiş değişiklik var: ölçüm donmuş kodla yapılmalı.", file=sys.stderr)
        return 2

    onceki: dict[int, dict] = {}
    if a.devam:
        if not a.kayit.exists():
            print("--devam: kayıt yok; ölçüm hiç başlamamış.", file=sys.stderr)
            return 2
        baslik, onceki = kaydi_oku(a.kayit)
        if baslik is None:
            print("--devam: kayıtta başlangıç kontrolü yok.", file=sys.stderr)
            return 2
        if baslik["kod"] != kod:
            print("--devam: kod ilk çalıştırmadakinden farklı; sürdürülemez.", file=sys.stderr)
            return 2
        # anlamlandırma dosyaları bu ölçümün ilk çalıştırmasında oluştu: yalnız SHA256 yeniden denetlenir
        hatalar, _ = baslangic_kontrolu(a.klasor, SHA256, TABLOLAR_4, ANLAM_KLASORU, anlam_denetle=False)
        durum = {k: baslik[k] for k in ("sha", "anlamlandirma_onceden")}
    else:
        if a.kayit.exists():
            print("Kayıt zaten var: ölçüm bir kez yapılır. Yarıda kaldıysa --devam.", file=sys.stderr)
            return 2
        hatalar, durum = baslangic_kontrolu(a.klasor, SHA256, TABLOLAR_4, ANLAM_KLASORU)
    print(f"başlangıç kontrolü: SHA256 {durum.get('sha')}, anlamlandırma önbelleğinde önceden "
          f"{durum.get('anlamlandirma_onceden', '?')} dosya", file=sys.stderr, flush=True)
    orn = ornekleri_oku(komutlar) if not hatalar else []
    if orn:
        hatalar += tablo_denetimi([o.veri for o in orn], a.klasor, TABLOLAR_4)
    hatalar += adaptor_denetimi()
    if hatalar:
        print("ÖLÇÜM BAŞLAMADI:\n  " + "\n  ".join(hatalar), file=sys.stderr)
        return 1

    # Kayıt başlığı anlamlandırma üretiminden ÖNCE yazılır: ölçüm orada kesilirse oluşan önbellek dosyaları bu
    # ölçümündür ve --devam onları kabul eder (başlangıç kontrolü başlıkta kayıtlı).
    if a.devam:         # yarım son satırı at: dosyayı tam satırlarla yeniden yaz
        satirlar = [json.dumps({"baslik": baslik}, ensure_ascii=False)]
        satirlar += [json.dumps(onceki[i], ensure_ascii=False) for i in sorted(onceki)]
        a.kayit.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    else:
        baslik = {**durum, "kod": kod, "baslangic": time.strftime("%Y-%m-%d %H:%M")}
        a.kayit.write_text(json.dumps({"baslik": baslik}, ensure_ascii=False) + "\n", encoding="utf-8")

    DEGERLENDIRICI.genis = True
    if (h := anlamlandirma_uret(sorted({o.veri for o in orn}))):
        print(h, file=sys.stderr)
        return 3
    with open(a.kayit, "a", encoding="utf-8") as f:
        try:
            canli = canli_adaylar(orn, BUGUN, f, onceki, sunucu_hatasinda_dur=True)
        except SunucuHatasi as e:
            print(f"SUNUCU HATASI, ölçüm durdu ({e}). Sunucuyu açıp --devam ile sürdürün.", file=sys.stderr)
            return 3
    k = sunucu_komutu()
    gorunur = " ".join(Path(x).name if ("/" in x or "\\" in x) else x for x in k)
    a.cikti.write_text("\n".join(rapor(orn, canli, kod, durum, gorunur)) + "\n", encoding="utf-8")
    print(f"yazıldı: {a.cikti}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
