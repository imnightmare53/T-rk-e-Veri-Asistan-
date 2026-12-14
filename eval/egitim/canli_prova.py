"""Canlı prova (kullanıcı kararı 2026-12-11; taze_tur4'ten önce bütün akış baştan sona).

Dondurulacak ayarla, geliştirme kümesinin 116 komutu (tur1 + taze_tur3) bir kez canlı: tek sunucu, iki adaptör
(--lora-init-without-apply, istek başına ölçek), istekler sırayla (önce L250 ve Y; kural, L250 ve Y her parçada
anlaşmıyorsa T), seçim P5 (T'li havuz), sonuç kontrolü açık, tutarlılık kontrolü yok. Sanal kullanıcı ve ölçüler
eval.egitim.secim_simulasyonu ile aynı. Simülasyon (2026-12-11 oturumunun kayıtlı cevapları) yan yana verilir; iki
puanlamayla (eski ve geniş; eval/BEKLENEN_BICIM.md).
taze_tur3 komutları açılmaz: canlı cevaplar proje dışına yazılır, rapor yalnız sayıları verir.

    python -m eval.egitim.canli_prova --cikti <proje dışı>/prova.md --kayit <proje dışı>/prova_cevaplar.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from eval.egitim.gecikme_olcum import OLCEK, SUNUCU
from eval.egitim.secim_simulasyonu import (BASLIK_SECILEN, HAVUZLAR, Komut, alternatifli, kontrollu, olc,
                                           politika, satir, t_beklenmez)
from eval.egitim.tavan_analizi import GEL, GEL_DOSYALARI, OTURUM, TABLOLAR, Aday, adaylari_topla
from eval.run_experiments import ornekleri_oku
from eval.sanal_kullanici import DEGERLENDIRICI
from eval.taze_klasoru import SONUC_KLASORU, cikti_denetle, komut_yolu
from eval.taze_tur import Olcum, _sonuc, hata_turu, model_plani
from nlu.yerel_model import (BAGLAM_TASMASI, CEVAP_JETON, baglam_tasmasi_mi, cevap_coz, cevap_semasi, kisa_girdi,
                             plan_istek_govdesi, zengin_girdi)


class Cevap:
    """ModelCevabi'nın ölçüm için gereken kısmı (model_plani ile aynı yol)."""

    def __init__(self, plan, hata: str, ret: str) -> None:
        self.plan, self.hata, self.ret = plan, hata, ret


TASMA_HATASI = "bağlam taşması: istem modelin bağlamını aştı (aday sayılmaz)"   # eval.taze_tur.hata_turu: "tasma"


class SunucuHatasi(RuntimeError):
    """Sunucuya ulaşılamadı: ölçüm durur (kayıttaki cevaplarla --devam edilebilir)."""


def cevabi_coz(ham: str, bitis: str) -> Cevap:
    """Ham cevap -> Cevap (canlı ve kayıttan sürdürmede aynı yol). bitis BAGLAM_TASMASI: istem bağlamı aştı
    (dondurma-5b), aday cevap veremedi (bozuk; ürünün nlu.secim.model_adayi ile aynı)."""
    if bitis == BAGLAM_TASMASI:
        return Cevap(None, TASMA_HATASI, "")
    plan, hata, ret, _ = cevap_coz(ham)
    if plan is None and not ret and bitis == "length":
        hata = f"cevap {CEVAP_JETON} jetonda kesildi ({hata})"
    return Cevap(plan, hata, ret)


def sor(mesajlar: list[dict], sema: dict, model: str) -> tuple[Cevap, str, float, str]:
    """nlu.yerel_model.YerelModel.plan_uret ile aynı çözüm; yalnız adaptör ölçeği istekte.
    Dönüş: (cevap, ham metin, süre, finish_reason)."""
    g = {**plan_istek_govdesi(mesajlar, sema),
         "lora": [{"id": 0, "scale": OLCEK[model][0]}, {"id": 1, "scale": OLCEK[model][1]}]}
    istek = urllib.request.Request(f"{SUNUCU}/v1/chat/completions", json.dumps(g).encode("utf-8"),
                                   {"Content-Type": "application/json"})
    bas = time.perf_counter()
    try:
        with urllib.request.urlopen(istek, timeout=300) as y:
            c = json.loads(y.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        if baglam_tasmasi_mi(e):                 # dondurma-5b: yalnız HTTP 400 + exceed_context_size_error
            return cevabi_coz("", BAGLAM_TASMASI), "", time.perf_counter() - bas, BAGLAM_TASMASI
        return Cevap(None, f"sunucu: {type(e).__name__}", ""), "", time.perf_counter() - bas, ""
    sure = time.perf_counter() - bas
    ham = c["choices"][0]["message"].get("content") or ""
    bitis = c["choices"][0].get("finish_reason") or ""
    return cevabi_coz(ham, bitis), ham, sure, bitis


def canli_adaylar(orn, bugun: date, kayit_dosyasi, onceki: dict[int, dict] | None = None,
                  sunucu_hatasinda_dur: bool = False, calistirici=None, her_komut=None, ilerleme: bool = True):
    """Komut başına ({aday: Aday}, süre). onceki: sıra -> kayıt satırı (kaldığı yerden sürdürme): o komutların
    ham cevapları yeniden çözülür, sunucuya sorulmaz, kayda yeniden yazılmaz. sunucu_hatasinda_dur: sunucu
    hatası aday "okunamadı" sayılmaz, SunucuHatasi atılır. Bağlam taşması (dondurma-5b) sunucu hatası değildir:
    o aday bozuk sayılır, komut sürer (üründeki gibi).

    taze_tur5 (2026-12-13; davranış yukarıdakiyle aynı, yalnız eklendi): kayit_dosyasi None ise diske hiçbir şey
    yazılmaz (mühür: cevaplar yalnız bellekte); calistirici: hazır planlayıcılar (K+Bilge satırında anlam modeli
    bağlı); her_komut(sira, (adaylar, süre), hamlar, bitisler): her komuttan sonra çağrılır (sıra 0'dan);
    ilerleme False ise ekrana komut numarası basılmaz."""
    onceki = onceki or {}
    c = calistirici if calistirici is not None else Olcum(orn, None, bugun).calistirici()
    for o in orn:
        TABLOLAR.setdefault(o.veri, c.planlayici(o.veri).profil.df)
    DEGERLENDIRICI.tablo_al = TABLOLAR.__getitem__
    sonuc = []
    for o in orn:
        pl = c.planlayici(o.veri)
        bas = time.perf_counter()
        eski = onceki.get(len(sonuc))
        k = _sonuc(pl.planla(o.komut))
        ad = {"kural": Aday("kural", k.plan)}
        sema = cevap_semasi(pl)
        hamlar, bitisler = {}, {}
        for m, mes in (("L250", kisa_girdi), ("Y", kisa_girdi), ("T", zengin_girdi)):
            if m == "T" and t_beklenmez(Komut(o, ad)):
                break
            if eski is not None:
                if m not in eski["hamlar"]:
                    raise ValueError(f"kayıtta {len(sonuc)}. komutun {m} cevabı yok (kayıt bu akışla yazılmamış)")
                ham, bitis = eski["hamlar"][m], eski.get("bitis", {}).get(m, "")
                cv = cevabi_coz(ham, bitis)
            else:
                cv, ham, _, bitis = sor(mes(pl, o.komut, o.veri), sema, m)
                if sunucu_hatasinda_dur and hata_turu(cv.hata) == "sunucu":
                    raise SunucuHatasi(f"{len(sonuc) + 1}. komut, {m}: {cv.hata}")
            hamlar[m], bitisler[m] = ham, bitis
            bozuk = hata_turu(cv.hata) not in ("", "ret")
            ad["T kurallı" if m == "T" else m] = Aday(m, model_plani(pl, o.komut, cv) if cv.plan else None, bozuk,
                                                       cv.ret if cv.plan is None and not bozuk else "")
        if eski is not None:
            if set(eski["hamlar"]) != set(hamlar):
                raise ValueError(f"kayıtta {len(sonuc)}. komutun sorulan modelleri farklı")
            sure = eski["sure"]
        else:
            sure = time.perf_counter() - bas
            if kayit_dosyasi is not None:
                kayit_dosyasi.write(json.dumps({"sira": len(sonuc), "hamlar": hamlar, "bitis": bitisler,
                                                "sure": sure}, ensure_ascii=False) + "\n")
                kayit_dosyasi.flush()
                os.fsync(kayit_dosyasi.fileno())
        if her_komut is not None:
            her_komut(len(sonuc), (ad, sure), hamlar, bitisler)
        sonuc.append((ad, sure))
        if ilerleme:
            print(f"{len(sonuc)}", file=sys.stderr, flush=True)
    return sonuc


def surum() -> str:
    """Çalışan kodun commit kimliği; izlenen dosyalarda commitlenmemiş değişiklik varsa belirtilir."""
    import subprocess
    kok = Path(__file__).resolve().parents[2]
    try:
        kimlik = subprocess.run(["git", "rev-parse", "HEAD"], cwd=kok, capture_output=True, text=True,
                                check=True).stdout.strip()
        kirli = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=kok,
                               capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "bilinmiyor (git çalışmadı)"
    return kimlik + (" (**commitlenmemiş değişiklik var**)" if kirli else "")


def main(argv: list[str] | None = None) -> int:
    import nlu.yerel_model as ym
    p = argparse.ArgumentParser(prog="python -m eval.egitim.canli_prova")
    p.add_argument("--cikti", type=Path, default=SONUC_KLASORU / "2026-12-11_prova.md")
    p.add_argument("--kayit", type=Path, default=SONUC_KLASORU / "2026-12-11_prova_cevaplar.jsonl")
    a = p.parse_args(argv)
    taze = komut_yolu(Path("taze_tur3.jsonl"))
    if (h := cikti_denetle(GEL_DOSYALARI + [taze], [a.cikti, a.kayit])):
        print(h, file=sys.stderr)
        return 2
    assert ym.SAYIM_KURALI, "sayım kuralı dondurulan yapılandırmada açık olmalı"
    kod = surum()       # başta alınır: çalışma sırasında dosya değişse de çalışan kodun kimliği
    t1, t3 = ornekleri_oku(GEL_DOSYALARI[3]), ornekleri_oku(taze)
    orn = t1 + t3
    with open(a.kayit, "w", encoding="utf-8") as f:
        canli = canli_adaylar(t1, date(2026, 12, 6), f) + canli_adaylar(t3, date(2026, 12, 10), f)
    # simülasyon: aynı komutlar, 2026-12-11 oturumunun kayıtlı cevapları
    s1 = adaylari_topla(t1, date(2026, 12, 6), {m: GEL / f"2026-12-11_oturum_gel_{m}" for m in OTURUM})
    s3 = adaylari_topla(t3, date(2026, 12, 10), {m: SONUC_KLASORU / f"2026-12-11_oturum_taze3_{m}" for m in OTURUM})
    sim = [{m: s[m][i] for m in HAVUZLAR["T'li"]} for s, n in ((s1, len(t1)), (s3, len(t3))) for i in range(n)]
    hesap = lambda kk: kontrollu(kk, politika("P5", kk), False, True, set())    # noqa: E731
    t = ["# Canlı prova: P5 + sonuç kontrolü, T'li havuz (2026-12-11)", "",
         f"Kod: commit `{kod}` (betik `eval/egitim/prova.sh`).", "",
         "Sunucu: tek llama-server, iki adaptör (--lora-init-without-apply, istek başına ölçek), -ngl 99 -c 4096, "
         "4 slot, --jinja --reasoning off; istekler sırayla (L250, Y, gerekirse T). Sayım kuralı AÇIK. Tutarlılık "
         "kontrolü yok. Simülasyon satırı: aynı komutlar, 2026-12-11 oturumunun kayıtlı cevapları (T her komutta "
         "vardı; T'yi beklememe sonucu değiştirmiyor, denetlendi).", "",
         f"Komut: {len(orn)} (tur1 {len(t1)} + taze_tur3 {len(t3)}). Canlıda T sorulan komut: "
         f"{sum('T kurallı' in ad for ad, _ in canli)}; komut başına ortalama süre (kural + modeller): "
         f"{sum(s for _, s in canli) / len(canli):.2f} sn.", ""]
    for genis in (False, True):
        DEGERLENDIRICI.genis = genis
        t += [f"## Puanlama: {'geniş (2026-12-11 ön kaydı)' if genis else 'eski (yalnız beklenen_plan)'}", "",
              *BASLIK_SECILEN]
        for ad, kaynak in (("simülasyon (kayıtlı cevaplar)", sim), ("**canlı prova**", [x for x, _ in canli])):
            ks = [Komut(o, c) for o, c in zip(orn, kaynak)]
            t.append(satir(ad, olc(ks, [alternatifli(hesap, k) for k in ks])))
        t.append("")
    farkli = sum(not _ayni(c, s) for (c, _), s in zip(canli, sim))
    t += [f"Canlı adayların planı (sonuç olarak) simülasyondakinden farklı olan komut: {farkli}/{len(orn)} "
          "(T sorulmayan komutta T karşılaştırılmaz).", ""]
    a.cikti.write_text("\n".join(t) + "\n", encoding="utf-8")
    print(f"yazıldı: {a.cikti}")
    return 0


def _ayni(canli: dict, sim: dict) -> bool:
    from eval.metrics import tam_plan_ayni
    for m, x in canli.items():
        y = sim.get(m)
        if y is None or x.bozuk != y.bozuk or (x.plan is None) != (y.plan is None):
            return False
        if x.plan is not None and not tam_plan_ayni(x.plan, y.plan):
            return False
    return True


if __name__ == "__main__":
    raise SystemExit(main())
