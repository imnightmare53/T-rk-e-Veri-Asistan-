"""Ablasyon, bağımsızlık ve hız analizi: taze_tur4 ölçümünün kayıtlı aday cevaplarından (model yeniden çalışmaz).

Girdi (komut satırından):
  --kayit     taze_tur4 ölçümünün aday cevap kaydı (eval.egitim.taze4_olcum KAYIT; varsayılan
              ~/taze_testler/sonuclar/taze_tur4_cevaplar.jsonl): komut başına L250, Y ve sorulduysa T'nin ham cevabı,
              finish_reason ve komut süresi (kural + modeller).
  --beklenen  beklenen cevap dosyası (varsayılan ~/taze_testler/taze_tur4/taze_tur4_beklenen.jsonl).
Kural planı kayıtta yoktur; belirlenimci olduğu için aynı yolla yeniden kurulur (eval.egitim.canli_prova.canli_adaylar,
kayıttan sürdürme yolu: sunucuya istek gitmez). Sütun anlamlandırması ölçümde oluşan önbellekten okunur.

Kombinasyonlar: aynı seçim (P5: parça başına eşit çoğunluk, en çok 2 soru, fazlasında açma isteği), aynı sonuç
kontrolü, aynı sanal kullanıcı ve puanlama (geniş; eval/BEKLENEN_BICIM.md), yalnız aday havuzu değişir. Tek adaylı
havuzda soru çıkmaz (aday kendisiyle anlaşır). T yalnız kural, L250 ve Y anlaşmadığında sorulduğu için "yalnız T"
satırı yalnız T'nin sorulduğu komutlarda hesaplanır; "tam P5" ölçümdeki havuzdur (T sorulduysa T'li).

Denetimler (tablo yazılmadan önce; biri tutmazsa betik durur):
  1. Kod: kayıt başlığındaki ölçüm commit'i ile çalışan kod arasında sistem dosyası (nlu/, data/, resources/, ortak/)
     farkı olmamalı. taze_tur4 dondurma-3 koduyla ölçüldü; dondurma-4'te sütun rolü kuralları değişti (nlu/roles.py,
     nlu/planner.py, resources/sutun_rolleri.json), kural planı ve model cevabının plana çevrilmesi farklı çıkar.
     Betik ölçüm commit'inin çalışma ağacında (git worktree) çalıştırılır; komutları betik yazar.
  2. Aday kurulumu: kayıttaki modeller (T soruldu mu) yeniden kurulan adaylarla uyuşmalı. Uyuşmayan komutların
     yalnız sırası ve aşaması yazılır (--kod-denetimsiz ile bu teşhise kadar gidilebilir).
  3. Tam P5 ölçümdeki sonucu (69/89, DONDURMA.md) vermeli.

Çıktı: tek Markdown tablo, yalnız toplu sayılar (komut metni, plan, sütun ya da dosya adı yazılmaz).

    python -m eval.ablasyon
    python -m eval.ablasyon --kayit <yol> --beklenen <yol> [--cikti <proje dışı>/ablasyon.md]
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
SISTEM_KLASORLERI = ("nlu", "data", "resources", "ortak")
OLCUM_P5 = (69, 89)          # taze_tur4, tam P5, ≤2 soruyla doğru / cevaplanmalı (DONDURMA.md)

PARCA_SIRASI = ("işlem", "ölçü", "grup", "filtre")
KAYITTA_YOK = "kayıtta yok"

KOMBINASYONLAR = [
    ("yalnız kural", ("kural",)),
    ("yalnız L250", ("L250",)),
    ("yalnız Y", ("Y",)),
    ("yalnız T (yalnız T'nin sorulduğu komutlar)", ("T kurallı",)),
    ("L250 + Y", ("L250", "Y")),
    ("kural + L250", ("kural", "L250")),
    ("kural + Y", ("kural", "Y")),
    ("kural + L250 + Y (T'siz)", ("kural", "L250", "Y")),
    ("tam P5 (kural, L250, Y; anlaşmazlıkta T)", ("kural", "L250", "Y", "T kurallı")),
]


def yuzde(a: int, b: int) -> str:
    return f"%{100 * a / b:.1f}".replace(".", ",") if b else "—"


def ondalik(x: float, basamak: int = 2) -> str:
    return f"{x:.{basamak}f}".replace(".", ",")


def p95(degerler: list[float]) -> float:
    """En yakın sıra yöntemi (nearest-rank)."""
    s = sorted(degerler)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


# --- ablasyon -------------------------------------------------------------------------
def kombinasyon_olc(orn, adaylar: list[dict], uyeler: tuple[str, ...], yalniz_t_sorulan: bool = False) -> dict:
    from eval.egitim.secim_simulasyonu import Komut, alternatifli, kontrollu, olc, politika
    ks = []
    for o, ad in zip(orn, adaylar):
        if yalniz_t_sorulan and "T kurallı" not in ad:
            continue
        ks.append(Komut(o, {m: a for m, a in ad.items() if m in uyeler}))
    hesap = lambda kk: kontrollu(kk, politika("P5", kk), False, True, set())    # noqa: E731
    return olc(ks, [alternatifli(hesap, k) for k in ks])


def kombinasyon_satiri(ad: str, m: dict) -> list[str]:
    t = m["n"] + m["an"]
    return [f"| ablasyon | {ad} | **{m['s2']}/{m['n']}** ({yuzde(m['s2'], m['n'])}) | sorusuz doğru {m['s0']}/{m['n']}; "
            f"soru sorulan {m['soru']}/{t}; açma isteği {m['acma']}; uyarısız yanlış {m['sessiz']}; anlamamalıda ret "
            f"{m['an_ret']}/{m['an']} |"]


# --- bağımsızlık ----------------------------------------------------------------------
def _dogru_plan(o, p) -> bool:
    from eval.sanal_kullanici import DEGERLENDIRICI
    return p is not None and DEGERLENDIRICI.dogru(o, p)


def _dogru_parca(o, p, pc: str) -> bool:
    from eval.egitim.tavan_analizi import parca_anahtari
    return p is not None and any(parca_anahtari(p, pc) == parca_anahtari(b, pc) for b, _ in o.beklenenler())


def ikili_tablo(ciftler: list[tuple[bool, bool]]) -> dict:
    n = len(ciftler)
    ikisi_dogru = sum(a and b for a, b in ciftler)
    yalniz_l = sum(not a and b for a, b in ciftler)          # yalnız L250 yanlış
    yalniz_y = sum(a and not b for a, b in ciftler)          # yalnız Y yanlış
    ikisi_yanlis = sum(not a and not b for a, b in ciftler)
    l_yanlis, y_yanlis = yalniz_l + ikisi_yanlis, yalniz_y + ikisi_yanlis
    beklenen = l_yanlis * y_yanlis / n if n else 0.0         # bağımsız olsalardı ikisi birden yanlış
    return {"n": n, "ikisi_dogru": ikisi_dogru, "yalniz_l": yalniz_l, "yalniz_y": yalniz_y,
            "ikisi_yanlis": ikisi_yanlis, "beklenen": beklenen}


def bagimsizlik(orn, adaylar: list[dict]) -> list[tuple[str, dict]]:
    """Cevaplanmalı komutlar. Plan: geniş puanlamayla doğru mu; parça: o parçanın değeri beklenen planlardan biriyle
    aynı mı (katı parça eşitliği). Okunamayan cevap ya da ret her ölçütte yanlış sayılır."""
    def plan_(ad, m):
        a = ad.get(m)
        return None if a is None or a.bozuk else a.plan
    cev = [(o, ad) for o, ad in zip(orn, adaylar) if not o.anlamamali]
    sonuc = [("bütün plan", ikili_tablo([(_dogru_plan(o, plan_(ad, "L250")), _dogru_plan(o, plan_(ad, "Y")))
                                         for o, ad in cev]))]
    for pc in PARCA_SIRASI:
        sonuc.append((f"parça: {pc}", ikili_tablo([(_dogru_parca(o, plan_(ad, "L250"), pc),
                                                   _dogru_parca(o, plan_(ad, "Y"), pc)) for o, ad in cev])))
    return sonuc


def bagimsizlik_satiri(ad: str, b: dict) -> str:
    return (f"| bağımsızlık (L250, Y; cevaplanmalı {b['n']}) | {ad} | ikisi de yanlış **{b['ikisi_yanlis']}** | "
            f"yalnız L250 yanlış {b['yalniz_l']}; yalnız Y yanlış {b['yalniz_y']}; ikisi de doğru {b['ikisi_dogru']}; "
            f"bağımsız olsalardı beklenen ikisi de yanlış {ondalik(b['beklenen'], 1)} |")


# --- hız ve maliyet -------------------------------------------------------------------
def hiz(satirlar: dict[int, dict]) -> list[tuple[str, str]]:
    from eval.egitim.canli_prova import cevabi_coz
    from eval.taze_tur import hata_turu
    kayit = [satirlar[i] for i in sorted(satirlar)]
    n = len(kayit)
    sureler = [s["sure"] for s in kayit if isinstance(s.get("sure"), (int, float))]
    cagri = [len(s.get("hamlar", {})) for s in kayit]
    t_var = sum("T" in s.get("hamlar", {}) for s in kayit)
    turler = {"sema": 0, "kesik": 0, "sunucu": 0}
    toplam_cagri = 0
    for s in kayit:
        for m, ham in s.get("hamlar", {}).items():
            toplam_cagri += 1
            tur = hata_turu(cevabi_coz(ham, s.get("bitis", {}).get(m, "")).hata)
            if tur in turler:
                turler[tur] += 1
    m = [("komut sayısı", str(n))]
    if sureler and len(sureler) == n:
        m += [("komut başına ortalama süre (kural + modeller)", f"{ondalik(sum(sureler) / n)} sn"),
              ("komut başına P95 süre", f"{ondalik(p95(sureler))} sn")]
    else:
        m += [("komut başına ortalama süre", KAYITTA_YOK), ("komut başına P95 süre", KAYITTA_YOK)]
    m += [("komut başına ortalama model çağrısı (plan; anlamlandırma hariç)", ondalik(sum(cagri) / n) if n else "—"),
          ("T'nin çağrıldığı komut oranı", f"{t_var}/{n} ({yuzde(t_var, n)})"),
          ("geçersiz JSON ya da şemaya aykırı cevap (plan kurulamadı)",
           f"{turler['sema']}/{toplam_cagri} çağrı ({yuzde(turler['sema'], toplam_cagri)})"),
          ("jeton sınırında kesilen cevap", f"{turler['kesik']}/{toplam_cagri} çağrı"),
          ("model başına süre, kural süresi, jeton sayısı", KAYITTA_YOK)]
    return m


# --- denetimler ------------------------------------------------------------------------
def kod_farki(kod: str) -> list[str] | None:
    """Ölçüm commit'i ile çalışma ağacı arasında değişen sistem dosyaları; git çalışmazsa ya da commit yoksa None."""
    try:
        r = subprocess.run(["git", "diff", "--name-only", kod, "--", *SISTEM_KLASORLERI], cwd=KOK,
                           capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return [x for x in r.stdout.splitlines() if x]


def worktree_komutlari(kod: str, a) -> list[str]:
    hedef = KOK.parent / "tva_olcum"
    py = KOK / ".venv" / "Scripts" / "python.exe"
    return [f"git -C \"{KOK}\" worktree add \"{hedef}\" {kod[:12]}",
            f"Copy-Item \"{KOK / 'eval' / 'ablasyon.py'}\" \"{hedef / 'eval'}\"",
            f"Copy-Item -Recurse -Force \"{KOK / 'eval' / 'anlamlandirma' / '*'}\" \"{hedef / 'eval' / 'anlamlandirma'}\"",
            f"cd \"{hedef}\"; & \"{py}\" -m eval.ablasyon --kayit \"{a.kayit}\" --beklenen \"{a.beklenen}\"",
            f"# bitince: git -C \"{KOK}\" worktree remove --force \"{hedef}\""]


def adaylari_kur(orn, satirlar: dict[int, dict], bugun) -> tuple[list[dict], list[tuple[int, str]]]:
    """eval.egitim.canli_prova.canli_adaylar'ın kayıttan sürdürme yolu, ama uyuşmazlıkta durmaz: (adaylar,
    [(sıra, aşama)]). Aynı fonksiyonlar: kural planı, T'nin gerekip gerekmediği, ham cevabın çözülmesi."""
    from eval.egitim.canli_prova import cevabi_coz
    from eval.egitim.secim_simulasyonu import Komut, t_beklenmez
    from eval.egitim.tavan_analizi import TABLOLAR, Aday
    from eval.sanal_kullanici import DEGERLENDIRICI
    from eval.taze_tur import Olcum, _sonuc, hata_turu, model_plani
    c = Olcum(orn, None, bugun).calistirici()
    for o in orn:
        TABLOLAR.setdefault(o.veri, c.planlayici(o.veri).profil.df)
    DEGERLENDIRICI.tablo_al = TABLOLAR.__getitem__
    adaylar, uyumsuz = [], []
    for i, o in enumerate(orn):
        pl, s = c.planlayici(o.veri), satirlar[i]
        hamlar = s.get("hamlar", {})
        ad = {"kural": Aday("kural", _sonuc(pl.planla(o.komut)).plan)}
        for m in ("L250", "Y", "T"):
            if m == "T":
                gerekmez = t_beklenmez(Komut(o, ad))
                if gerekmez and "T" in hamlar:
                    uyumsuz.append((i, "T kayıtta var, yeniden kurulumda gerekmiyor"))
                elif not gerekmez and "T" not in hamlar:
                    uyumsuz.append((i, "T gerekli, kayıtta yok"))
                if gerekmez or "T" not in hamlar:
                    break
            if m not in hamlar:
                uyumsuz.append((i, f"{m} cevabı kayıtta yok"))
                continue
            cv = cevabi_coz(hamlar[m], s.get("bitis", {}).get(m, ""))
            bozuk = hata_turu(cv.hata) not in ("", "ret")
            ad["T kurallı" if m == "T" else m] = Aday(m, model_plani(pl, o.komut, cv) if cv.plan else None, bozuk,
                                                       cv.ret if cv.plan is None and not bozuk else "")
        adaylar.append(ad)
        print(f"{i + 1}", file=sys.stderr, flush=True)
    return adaylar, uyumsuz


def dogrulama_ayristir(metin: str) -> tuple[int, int]:
    a, b = metin.split("/")
    return int(a), int(b)


# --- ana -------------------------------------------------------------------------------
def anlamlandirma_tam_mi(orn) -> tuple[int, int]:
    """(önbellekte olan, tablo sayısı): ölçümdeki karşılıklar yoksa kural planı ölçümdekinden farklı çıkabilir."""
    from eval.egitim.taze4_olcum import ANLAM_KLASORU, tablo_profili
    from eval.run_experiments import VERI_KLASORU
    from eval.taze_klasoru import veri_yolu
    from nlu.anlamlandirma import anahtar
    veriler = sorted({o.veri for o in orn})
    var = sum((ANLAM_KLASORU / f"{anahtar(tablo_profili(veri_yolu(VERI_KLASORU, v)))}.json").exists() for v in veriler)
    return var, len(veriler)


def tablo(orn, adaylar: list[dict], satirlar: dict[int, dict]) -> list[str]:
    t = ["| bölüm | ölçüt | değer | ayrıntı |", "|---|---|---|---|"]
    for ad, uyeler in KOMBINASYONLAR:
        t += kombinasyon_satiri(ad, kombinasyon_olc(orn, adaylar, uyeler, yalniz_t_sorulan=uyeler == ("T kurallı",)))
    for ad, b in bagimsizlik(orn, adaylar):
        t.append(bagimsizlik_satiri(ad, b))
    for ad, deger in hiz(satirlar):
        t.append(f"| hız ve maliyet | {ad} | {deger} | |")
    return t


def main(argv: list[str] | None = None) -> int:
    from eval.egitim.taze4_olcum import BUGUN, KAYIT, KLASOR, KOMUT_DOSYASI, kaydi_oku
    from eval.run_experiments import ornekleri_oku
    from eval.sanal_kullanici import DEGERLENDIRICI
    from eval.taze_klasoru import cikti_denetle

    p = argparse.ArgumentParser(prog="python -m eval.ablasyon")
    p.add_argument("--kayit", type=Path, default=KAYIT)
    p.add_argument("--beklenen", type=Path, default=KLASOR / KOMUT_DOSYASI)
    p.add_argument("--cikti", type=Path, help="tabloyu ayrıca bu dosyaya yaz (proje dışı)")
    p.add_argument("--dogrulama", default=f"{OLCUM_P5[0]}/{OLCUM_P5[1]}",
                   help="tam P5'in vermesi gereken ≤2 soruyla doğru/cevaplanmalı (varsayılan ölçümdeki 69/89)")
    p.add_argument("--kod-denetimsiz", action="store_true",
                   help="ölçüm commit'i farklı olsa da aday kurulumuna geç (yalnız teşhis; tablo yine yazılmaz)")
    a = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    if a.cikti and (h := cikti_denetle([a.beklenen], [a.cikti])):
        print(h, file=sys.stderr)
        return 2
    for yol, ad in ((a.kayit, "--kayit"), (a.beklenen, "--beklenen")):
        if not yol.is_file():
            print(f"{ad}: dosya yok", file=sys.stderr)
            return 2

    orn = ornekleri_oku(a.beklenen)
    baslik, satirlar = kaydi_oku(a.kayit)
    kod = (baslik or {}).get("kod", "")
    fark = kod_farki(kod) if kod else None
    print(f"ölçüm commit'i: {kod[:12] or 'kayıtta yok'}", file=sys.stderr)
    kod_tutmuyor = fark is None or bool(fark)
    if kod_tutmuyor:
        neden = ("ölçüm commit'i bulunamadı" if fark is None else
                 f"ölçüm commit'inden bu yana değişen sistem dosyaları: {', '.join(fark)}")
        print(f"DENETİM 1 TUTMADI (kod): {neden}. Kural planı ve model cevabının plana çevrilmesi ölçümdekinden "
              "farklı çıkabilir.", file=sys.stderr)
        if kod and fark is not None:
            print("Ölçüm koduyla çalıştırmak için (PowerShell):\n  " + "\n  ".join(worktree_komutlari(kod, a)),
                  file=sys.stderr)
        if not a.kod_denetimsiz:
            return 3
    if sorted(satirlar) != list(range(len(orn))):
        print(f"kayıtta {len(satirlar)} komut var, beklenen dosyasında {len(orn)}: eşleşmiyor", file=sys.stderr)
        return 2
    var, top = anlamlandirma_tam_mi(orn)
    print(f"anlamlandırma önbelleği: {var}/{top} tablo", file=sys.stderr)
    if var != top:
        print("Uyarı: ölçümdeki sütun karşılıkları eksik; kural planı ölçümdekinden farklı çıkabilir.", file=sys.stderr)

    DEGERLENDIRICI.genis = True
    print(f"bugün (göreli tarihler): {BUGUN}", file=sys.stderr)
    adaylar, uyumsuz = adaylari_kur(orn, satirlar, BUGUN)          # sunucuya istek yok
    if uyumsuz:
        print(f"DENETİM 2 TUTMADI (aday kurulumu): {len(uyumsuz)} komut. Aşama: adayların kayıttan kurulması; "
              "bütün kombinasyonlardan önce, tam P5 dahil hepsinde ortak.", file=sys.stderr)
        for i, asama in uyumsuz:
            print(f"  komut sırası {i + 1} (1'den): {asama}", file=sys.stderr)
    beklenen_p5 = dogrulama_ayristir(a.dogrulama)
    tam = kombinasyon_olc(orn, adaylar, KOMBINASYONLAR[-1][1])
    print(f"tam P5: {tam['s2']}/{tam['n']} (ölçümde {beklenen_p5[0]}/{beklenen_p5[1]})", file=sys.stderr)
    if (tam["s2"], tam["n"]) != beklenen_p5:
        print("DENETİM 3 TUTMADI: tam P5 ölçümdeki sonucu vermiyor; tablo yazılmadı.", file=sys.stderr)
    if uyumsuz or kod_tutmuyor or (tam["s2"], tam["n"]) != beklenen_p5:
        return 3

    satir_listesi = tablo(orn, adaylar, satirlar)
    metin = "\n".join(satir_listesi) + "\n"
    sys.stdout.write(metin)
    if a.cikti:
        a.cikti.write_text(metin, encoding="utf-8")
        print(f"yazıldı: {a.cikti}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
