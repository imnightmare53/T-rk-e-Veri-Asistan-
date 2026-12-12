"""P5 eşdeğerlik denetimi: eski (ölçüm kodu, eval/egitim/secim_simulasyonu.py) ve yeni (nlu/secim.py) P5.

2026-12-11 canlı provasının kayıtlı ham cevapları (116 komut: tur1 47 + taze_tur3 69) iki yola da verilir; kural
planları aynı komutlarla yeniden üretilir. Sanal kullanıcı ikisinde de aynı kurallarla seçer. Her komutta ve her
beklenen alternatifte karar türü, sorulan parçalar, son plan, uyarı ve "Diğer" aynı olmalı. Ekrana yalnız sayılar.

    python -m eval.egitim.p5_esdegerlik
"""
from __future__ import annotations

import io
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from eval.egitim.canli_prova import canli_adaylar
from eval.egitim.secim_simulasyonu import Cikis, Komut, alternatifli, kontrollu, olc, politika
from eval.egitim.tavan_analizi import GEL_DOSYALARI
from eval.run_experiments import ornekleri_oku
from eval.sanal_kullanici import DEGERLENDIRICI
from eval.taze_klasoru import SONUC_KLASORU, komut_yolu
from eval.taze_tur import Olcum
from nlu import secim as S

KAYIT = SONUC_KLASORU / "2026-12-11_prova_cevaplar.jsonl"


def sanal_sec(o, c, pc):
    """eval.egitim.secim_simulasyonu.kullanici_sec ile aynı kural, yeni modülün seçenekleriyle."""
    s = S.secenekler(c, pc)
    a = S.parca_anahtari(o.beklenen, pc)
    if a in s:
        return s[a], False
    if pc == "işlem" and o.n_serbest[:1] == [True] and o.beklenen.siralama is not None:
        b = o.beklenen
        for p in s.values():
            if (p.islem, p.pay, p.siralama and p.siralama.yon) == (b.islem, b.pay, b.siralama.yon):
                return p, False
    return o.beklenen, True


def yeni_cikis(o, c, y) -> Cikis:
    cev, parti, diger = {}, 0, False
    k = S.karar_ver(c, y, cev)
    while k.tur == "soru":
        for soru in k.sorular:
            if soru.parca == S.RP:
                cev[S.RP] = S.RET if o.anlamamali else S.PLAN
            elif parti == 0 and o.anlamamali:
                cev[soru.parca] = next(p for p in c.values() if p is not None)
            else:
                cev[soru.parca], d = sanal_sec(o, c, soru.parca)
                diger |= d
        parti += 1
        k = S.karar_ver(c, y, cev)
    if k.tur == "acma" and parti > 1:
        diger = False                       # ölçüm kodu ikinci partideki açma isteğinde yeni çıkış kurar
    return Cikis(k.plan if k.tur == "plan" else None, list(k.sorulan), k.tur == "acma", diger, bool(k.uyari),
                 k.tur == "cevapsiz")


def farklar(a: Cikis, b: Cikis) -> list[str]:
    tur = lambda c: "acma" if c.acma else "cevapsiz" if c.cevapsiz else "ret" if c.plan is None else "plan"  # noqa
    f = []
    if tur(a) != tur(b):
        f.append("karar türü")
    if a.sorulan != b.sorulan:
        f.append("sorular")
    if (a.plan is None) != (b.plan is None) or (a.plan is not None and a.plan.to_dict() != b.plan.to_dict()):
        f.append("son plan")
    if a.uyari != b.uyari:
        f.append("uyarı")
    if a.diger != b.diger:
        f.append("Diğer")
    return f


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    DEGERLENDIRICI.genis = True
    satirlar = [json.loads(s) for s in KAYIT.read_text(encoding="utf-8").splitlines() if s.strip()]
    t1, t3 = ornekleri_oku(GEL_DOSYALARI[3]), ornekleri_oku(komut_yolu(Path("taze_tur3.jsonl")))
    turler, uyusmayan, eski_c, yeni_c, ks = Counter(), 0, [], [], []
    for orn, bugun, kayit in ((t1, date(2026, 12, 6), satirlar[:len(t1)]),
                              (t3, date(2026, 12, 10), satirlar[len(t1):])):
        onceki = dict(enumerate(kayit))
        eski = canli_adaylar(orn, bugun, io.StringIO(), onceki)       # kayıttan: sunucuya sorulmaz, yazılmaz
        c_ = Olcum(orn, None, bugun).calistirici()
        for i, (o, (ad, _)) in enumerate(zip(orn, eski)):
            f = set()
            try:
                pl = c_.planlayici(o.veri)
                sec = S.Secici(pl, hamlar=lambda komut, m, i=i: (kayit[i]["hamlar"][m], kayit[i].get("bitis", {}).get(m, "")))
                yeni_ad = sec.adaylar(o.komut)
                if list(yeni_ad) != list(ad) or any(
                        (x.bozuk, x.neden, x.plan.to_dict() if x.plan else None)
                        != (ad[m].bozuk, ad[m].neden, ad[m].plan.to_dict() if ad[m].plan else None)
                        for m, x in yeni_ad.items()):
                    f.add("adaylar")
                k = Komut(o, ad)
                c = {m: a.plan for m, a in yeni_ad.items() if not a.bozuk}
                eski_h = lambda kk: kontrollu(kk, politika("P5", kk), False, True, set())       # noqa: E731
                yeni_h = lambda kk: yeni_cikis(kk.o, c, sec.yurutucu)                          # noqa: E731
                for alt, serbest in (o.beklenenler() if o.beklenen is not None else [(None, False)]):
                    kk = Komut.__new__(Komut)
                    from eval.egitim.secim_simulasyonu import tek_alternatifle
                    kk.__dict__ = {**k.__dict__, "o": tek_alternatifle(o, alt, serbest) if alt is not None else o}
                    f.update(farklar(eski_h(kk), yeni_h(kk)))
                ec, yc = alternatifli(eski_h, k), alternatifli(yeni_h, k)
                f.update(farklar(ec, yc))
                eski_c.append(ec)
                yeni_c.append(yc)
                ks.append(k)
            except Exception as e:          # noqa: BLE001
                f.add(f"hata ({type(e).__name__})")
            uyusmayan += bool(f)
            turler.update(f)
    if olc(ks, eski_c) != olc(ks, yeni_c):
        turler["ölçüler (toplam)"] += 1
    print(f"komut: {len(satirlar)} | uyuşmayan komut: {uyusmayan}")
    print("uyuşmazlık türleri: " + (", ".join(f"{t} {n}" for t, n in sorted(turler.items())) or "yok"))
    return 0 if uyusmayan == 0 and not turler else 1


if __name__ == "__main__":
    raise SystemExit(main())
