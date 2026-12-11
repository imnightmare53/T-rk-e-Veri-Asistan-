"""Kilitli küme ölçümü (ön kayıt: DONDURMA.md, "Dondurma-4"; son sistemle BİR KEZ).

Ölçtüğü şey "görülmemiş komut, görülmüş tablo": komutlar kullanıcının 2026-12-05'te yazdığı kilitli komutlar, tablolar
eval/datasets'teki 8 geliştirme tablosu. Akış, seçim, sanal kullanıcı, puanlama ve ölçüler taze_tur4 ölçümüyle aynı
(eval/egitim/taze4_olcum.py): tek sunucu (nlu/model_sunucu.py komutu), iki adaptör, istek başına ölçek; P5 (T'li havuz),
sonuç kontrolü açık; puanlama geniş (eval/BEKLENEN_BICIM.md).

Beklenen cevap dosyası: ~/taze_testler/kilitli/kilitli_beklenen.jsonl (BEKLENEN_BICIM; sistemi geliştirmeyen tarafça
dondurma-4'ten sonra yazılır). Ölçümden önce SHA256'sı eval/dondurma.json'un kilitli grubuna girer
(python -m eval.dondurma_dogrula --kilitli-ekle) ve kesin komut sayısıyla DONDURMA.md'ye yazılır.

Başlangıç kontrolleri (sunucuya istek gitmeden; biri tutmazsa ölçüm başlamaz):
  1. SHA256: kilitli gruptaki bütün dosyalar (beklenen cevap dosyası dahil) eval/dondurma.json'daki değerlerle aynı;
     beklenen cevap dosyası kilitli grupta kayıtlı olmalı.
  2. Tablolar: her komutun tablosu eval/datasets'teki 8 kilitli küme tablosundan biri; 8 tablonun SHA256'sı
     eval/dondurma.json sistem grubundakiyle aynı.
  3. Sütun anlamlandırma: 8 tablonun önbellek dosyası eval/anlamlandirma/ altında var (commitli; ölçüm yeni karşılık
     üretmez). Çalışma kopyası temiz olmalı (commitlenmemiş değişiklik varsa ölçüm başlamaz).
Yalnız sayılar basılır (komut, sütun adı, içerik basılmaz). Cevaplar ve rapor proje dışına yazılır.

    python -m eval.egitim.kilitli_olcum --bugun 2026-12-11            # sunucu 8080'de açık olmalı
    python -m eval.egitim.kilitli_olcum --bugun 2026-12-11 --devam    # yarıda kaldıysa
Sunucuyu açıp kapatan betik: eval/egitim/kilitli_olcum.sh. --bugun: göreli tarihler ("bu ay", "geçen yıl") için
bugün; ön kayıtta 2026-12-11 (BUGUN), başka bir tarihle ölçüm başlamaz.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime
from pathlib import Path

from eval.egitim.taze4_olcum import adaptor_denetimi, kaydi_oku, kati_sayisi, referans, sha_denetimi
from eval.taze_klasoru import KILITLI_KLASORU, SONUC_KLASORU, TAZE_ONEKI, cikti_denetle

KOK = Path(__file__).resolve().parents[2]
KOMUT_DOSYASI = "kilitli_beklenen.jsonl"
KILITLI_ONEKI = TAZE_ONEKI + "kilitli/"
DONDURMA = KOK / "eval" / "dondurma.json"
VERI = KOK / "eval" / "datasets"
ANLAM_KLASORU = KOK / "eval" / "anlamlandirma"
CIKTI = SONUC_KLASORU / "kilitli_olcum.md"
KAYIT = SONUC_KLASORU / "kilitli_cevaplar.jsonl"

# LoRA eğitimine ve doğrulamasına girmeyen 4 tablo (DONDURMA.md, "Eğitimden ve doğrulamadan çıkarılan tablolar")
LORA_DISI = ["sentetik_okul.csv", "sentetik_ik.xlsx", "ibb_rayli_sistem_2023.csv", "ibb_dogalgaz_aylik.xlsx"]
# Diğer 4 tablo (ibb_muze_ziyaretci yalnız LoRA doğrulamasından çıkarılmıştı; eğitimde vardı)
DIGER = ["satis.csv", "sentetik_hastane.csv", "ibb_dogalgaz_musteri.csv", "ibb_muze_ziyaretci.xlsx"]
TABLOLAR = LORA_DISI + DIGER
BUGUN = date(2026, 12, 11)      # ön kayıt (DONDURMA.md, dondurma-4): beklenen cevaplar bu tarihe göre yazılır


# --- başlangıç kontrolleri ----------------------------------------------------------
def kilitli_sha(kayit: dict, klasor: Path = KILITLI_KLASORU) -> tuple[list[str], str]:
    """Kilitli gruptaki dosyalar (beklenen cevap dosyası kayıtlı olmalı)."""
    grup = {ad[len(KILITLI_ONEKI):]: h for ad, h in kayit.get("kilitli", {}).items() if ad.startswith(KILITLI_ONEKI)}
    if KOMUT_DOSYASI not in grup:
        return ["beklenen cevap dosyası eval/dondurma.json'un kilitli grubunda kayıtlı değil "
                "(python -m eval.dondurma_dogrula --kilitli-ekle)"], f"0/{len(grup) + 1}"
    s = sha_denetimi(klasor, grup)
    durum = f"{s['tutan']}/{len(grup)}"
    if s["tutan"] != len(grup):
        return [f"kilitli SHA256: {durum} dosya tutuyor ({s['farkli']} farklı, {s['eksik']} eksik)"], durum
    return [], durum


def tablo_sha(kayit: dict, veri: Path = VERI) -> tuple[list[str], str]:
    """8 tablonun SHA256'sı sistem grubundakiyle aynı."""
    grup = kayit.get("sistem", {}).get("dosyalar", kayit.get("sistem", {}))
    beklenen = {t: grup.get(f"eval/datasets/{t}") for t in TABLOLAR}
    if any(h is None for h in beklenen.values()):
        return [f"{sum(h is None for h in beklenen.values())} tablo sistem grubunda kayıtlı değil"], "?"
    s = sha_denetimi(veri, beklenen)
    durum = f"{s['tutan']}/{len(TABLOLAR)}"
    if s["tutan"] != len(TABLOLAR):
        return [f"tablo SHA256: {durum} tutuyor ({s['farkli']} farklı, {s['eksik']} eksik)"], durum
    return [], durum


def anlam_denetimi(veri: Path = VERI, anlam_klasoru: Path = ANLAM_KLASORU, profil_al=None) -> tuple[list[str], str]:
    from eval.egitim.taze4_olcum import anlam_dosyasi_sayisi, tablo_profili
    n = anlam_dosyasi_sayisi([veri / t for t in TABLOLAR], anlam_klasoru, profil_al or tablo_profili)
    durum = f"{n}/{len(TABLOLAR)}"
    if n != len(TABLOLAR):
        return [f"anlamlandırma önbelleğinde {durum} tablo var (8/8 olmalı; ölçüm yeni karşılık üretmez)"], durum
    return [], durum


def tablo_denetimi(veriler: list[str], veri: Path = VERI, coz=None) -> list[str]:
    """Her komutun tablosu eval/datasets'teki 8 tablodan biri. Yalnız sayı basılır."""
    if coz is None:
        from eval.taze_klasoru import veri_yolu
        coz = lambda v: veri_yolu(veri, v)       # noqa: E731
    izinli = {(veri / t).resolve() for t in TABLOLAR}
    disarida = sum(Path(coz(v)).resolve() not in izinli for v in veriler)
    if disarida:
        return [f"komutların {disarida}/{len(veriler)} tanesinin tablosu 8 kilitli küme tablosundan biri değil"]
    return []


def baslangic_kontrolu(kayit: dict, klasor: Path = KILITLI_KLASORU, veri: Path = VERI,
                       anlam_klasoru: Path = ANLAM_KLASORU, profil_al=None) -> tuple[list[str], dict]:
    hatalar, durum = [], {}
    for ad, (h, d) in (("kilitli_sha", kilitli_sha(kayit, klasor)), ("tablo_sha", tablo_sha(kayit, veri)),
                       ("anlamlandirma", anlam_denetimi(veri, anlam_klasoru, profil_al))):
        hatalar += h
        durum[ad] = d
    return hatalar, durum


# --- rapor ----------------------------------------------------------------------------
def rapor(orn, canli, kod: str, durum: dict, sunucu_komutu: str, bugun: date) -> list[str]:
    from eval.egitim.secim_simulasyonu import BASLIK_SECILEN, Komut, alternatifli, kontrollu, olc, politika, satir
    ks = [Komut(o, ad) for o, (ad, _) in zip(orn, canli)]
    hesap = lambda kk: kontrollu(kk, politika("P5", kk), False, True, set())    # noqa: E731
    cs = [alternatifli(hesap, k) for k in ks]
    n_an = sum(o.anlamamali for o in orn)
    t_soruldu = sum("T kurallı" in ad for ad, _ in canli)
    ad_ = lambda o: Path(o.veri).name     # noqa: E731
    gruplar = [("**toplam**", list(range(len(orn)))),
               ("LoRA eğitimine girmeyen 4 tablo", [i for i, o in enumerate(orn) if ad_(o) in LORA_DISI]),
               ("diğer 4 tablo", [i for i, o in enumerate(orn) if ad_(o) in DIGER])]
    gruplar += [(f"tablo: {t}", [i for i, o in enumerate(orn) if ad_(o) == t]) for t in TABLOLAR]

    def alt(idx):
        return [ks[i] for i in idx], [cs[i] for i in idx]

    def etiket(ad, idx):
        a = sum(orn[i].anlamamali for i in idx)
        return f"{ad} ({len(idx)}: {len(idx) - a} cevaplanmalı, {a} anlamamalı)"

    t = ["# Kilitli küme ölçümü (ön kayıtlı, bir kez): görülmemiş komut, görülmüş tablo", "",
         f"Tarih: {datetime.now():%Y-%m-%d %H:%M}. Kod: commit `{kod}`.", "",
         f"Sunucu: `{sunucu_komutu}`. 4 slot (varsayılan), istem önbelleği kapalı (istek gövdesi). İstekler sırayla "
         "(L250, Y, gerekirse T). Seçim P5 (T'li havuz), sonuç kontrolü açık, tutarlılık kontrolü yok. Puanlama geniş "
         f"(eval/BEKLENEN_BICIM.md). Sayım kuralı açık. Bugün: {bugun}.", "",
         f"Başlangıç kontrolleri: kilitli SHA256 {durum.get('kilitli_sha')}; tablo SHA256 {durum.get('tablo_sha')}; "
         f"anlamlandırma önbelleğinde tablo {durum.get('anlamlandirma')}.", "",
         f"Komut: {len(orn)} ({len(orn) - n_an} cevaplanmalı, {n_an} anlamamalı), tablo: {len(TABLOLAR)}. "
         f"T sorulan komut: {t_soruldu} (T beklenmedi: {len(orn) - t_soruldu}). Komut başına ortalama süre (kural + "
         f"modeller): {sum(s for _, s in canli) / max(len(canli), 1):.2f} sn.", ""]
    t += ["## Ana ölçüt: en fazla 2 soruyla doğru (cevaplanmalı)", ""]
    for ad, idx in gruplar[:3]:
        m = olc(*alt(idx))
        t.append(f"- {ad}: **{m['s2']}/{m['n']}** (%{100 * m['s2'] / max(m['n'], 1):.1f})")
    t += ["", "## P5 + sonuç kontrolü", "", *[x.replace("politika (T'li havuz)", "küme") for x in BASLIK_SECILEN]]
    for ad, idx in gruplar:
        if idx:
            t.append(satir(etiket(ad, idx), olc(*alt(idx))))
    t += ["", "Payda: ≤n soruyla doğru için cevaplanmalı komutlar; soru oranı ve ortalama soru için bütün komutlar "
          "(açma isteği 1 etkileşim).", "",
          "## Yan ölçütler", "",
          "| küme | katı eşleşme (son plan, payda cevaplanmalı) |", "|---|---|"]
    for ad, idx in gruplar[:3]:
        k_, c_ = alt(idx)
        t.append(f"| {ad} | {kati_sayisi(k_, c_)}/{sum(not k.o.anlamamali for k in k_)} |")
    t += ["", "Ret nedeni: P5 ret verirken neden seçmez; ret nedeni doğruluğu aşağıda aday başına verilir (kural "
          "sistemi neden vermez).", "",
          "## Referans satırları (karar için değil): tek başına aday, soru yok", "",
          "| küme | aday | ilk planda doğru (payda cevaplanmalı) | uyarısız yanlış | anlamamalı: ret | okunamayan cevap "
          "(şemaya aykırı ya da kesik) | ret nedeni doğru (payda: nedeni yazılı ve ret verilen) |",
          "|---|---|---|---|---|---|---|"]
    for ad, idx in gruplar[:3]:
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

    p = argparse.ArgumentParser(prog="python -m eval.egitim.kilitli_olcum")
    p.add_argument("--bugun", type=date.fromisoformat, required=True,
                   help="göreli tarihler için bugün (beklenen cevap dosyasıyla kayda geçen tarih), YYYY-AA-GG")
    p.add_argument("--cikti", type=Path, default=CIKTI)
    p.add_argument("--kayit", type=Path, default=KAYIT)
    p.add_argument("--devam", action="store_true", help="yarıda kalan ölçümü kayıttaki cevaplarla sürdür")
    a = p.parse_args(argv)
    if a.bugun != BUGUN:
        print(f"--bugun ön kayıttaki tarih olmalı: {BUGUN}.", file=sys.stderr)
        return 2
    komutlar = KILITLI_KLASORU / KOMUT_DOSYASI
    if (h := cikti_denetle([komutlar], [a.cikti, a.kayit])):
        print(h, file=sys.stderr)
        return 2
    assert ym.SAYIM_KURALI, "sayım kuralı dondurulan yapılandırmada açık olmalı"
    kod = surum()
    if "commitlenmemiş" in kod:
        print("Çalışma kopyasında commitlenmemiş değişiklik var: ölçüm donmuş kodla yapılmalı.", file=sys.stderr)
        return 2

    kayit = json.loads(DONDURMA.read_text(encoding="utf-8"))
    onceki: dict[int, dict] = {}
    if a.devam:
        if not a.kayit.exists():
            print("--devam: kayıt yok; ölçüm hiç başlamamış.", file=sys.stderr)
            return 2
        baslik, onceki = kaydi_oku(a.kayit)
        if baslik is None or baslik.get("kod") != kod or baslik.get("bugun") != str(a.bugun):
            print("--devam: kayıt başlığı yok ya da kod / bugün ilk çalıştırmadakinden farklı; sürdürülemez.",
                  file=sys.stderr)
            return 2
    elif a.kayit.exists():
        print("Kayıt zaten var: ölçüm bir kez yapılır. Yarıda kaldıysa --devam.", file=sys.stderr)
        return 2
    hatalar, durum = baslangic_kontrolu(kayit)
    print(f"başlangıç kontrolü: kilitli SHA256 {durum['kilitli_sha']}, tablo SHA256 {durum['tablo_sha']}, "
          f"anlamlandırma {durum['anlamlandirma']}", file=sys.stderr, flush=True)
    orn = ornekleri_oku(komutlar) if not hatalar else []
    if orn:
        hatalar += tablo_denetimi([o.veri for o in orn])
    hatalar += adaptor_denetimi()
    if hatalar:
        print("ÖLÇÜM BAŞLAMADI:\n  " + "\n  ".join(hatalar), file=sys.stderr)
        return 1

    if a.devam:         # yarım son satırı at: dosyayı tam satırlarla yeniden yaz
        satirlar = [json.dumps({"baslik": baslik}, ensure_ascii=False)]
        satirlar += [json.dumps(onceki[i], ensure_ascii=False) for i in sorted(onceki)]
        a.kayit.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    else:
        baslik = {**durum, "kod": kod, "bugun": str(a.bugun), "baslangic": time.strftime("%Y-%m-%d %H:%M")}
        a.kayit.write_text(json.dumps({"baslik": baslik}, ensure_ascii=False) + "\n", encoding="utf-8")

    DEGERLENDIRICI.genis = True
    with open(a.kayit, "a", encoding="utf-8") as f:
        try:
            canli = canli_adaylar(orn, a.bugun, f, onceki, sunucu_hatasinda_dur=True)
        except SunucuHatasi as e:
            print(f"SUNUCU HATASI, ölçüm durdu ({e}). Sunucuyu açıp --devam ile sürdürün.", file=sys.stderr)
            return 3
    k = sunucu_komutu()
    gorunur = " ".join(Path(x).name if ("/" in x or "\\" in x) else x for x in k)
    a.cikti.write_text("\n".join(rapor(orn, canli, kod, durum, gorunur, a.bugun)) + "\n", encoding="utf-8")
    print(f"yazıldı: {a.cikti}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
