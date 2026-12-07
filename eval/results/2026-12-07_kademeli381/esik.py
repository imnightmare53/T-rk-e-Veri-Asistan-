"""Reddetme eşiği, maliyet ölçütü (ROADMAP: yanlış cevap 2, cevaplanabilir komutu reddetmek 1, doğru cevap ve
anlamamalıyı reddetmek 0; anlamamalıya cevap yanlış). Kademeli sistemin eşiksiz kaydından hesaplanır: eşik t'de
açıklanamayan kelimesi t'den fazla olan ve planı olan komut kısmen anlaşıldı olur (planı çalışmaz, model
çağrılmaz). Seçim elle + kullanıcı kümelerinde; 381 bilgi için."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
k = [json.loads(l) for l in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if l.strip()]
ESIKLER = [None, 0, 1, 2, 3, 4, 5]


def sonuc(x, t):
    """(cevaplandı mı, ilk doğru, ilk 2'de doğru) eşik t'de."""
    cevap = x["plan_var"]
    if cevap and t is not None and len(x["aciklanamayan"]) > t:
        return False, False, False
    return cevap, x["ilk"] and cevap, x["ilk2"] and cevap


def tablo(kayitlar, baslik):
    print(f"\n## {baslik} (n={len(kayitlar)}; cevaplanmalı {sum(not x['anlamamali'] for x in kayitlar)}, "
          f"anlamamalı {sum(x['anlamamali'] for x in kayitlar)})")
    print("| eşik | maliyet | yanlış cevap | gereksiz red | anlamamalıya cevap | kapsama | cevaplananda doğruluk |"
          " ilk 2'de doğru | düşen doğru kural planı |")
    print("|---|---|---|---|---|---|---|---|---|")
    satirlar = []
    for t in ESIKLER:
        yanlis = red = an_cevap = cevaplanan = dogru = ilk2 = dusen = 0
        for x in kayitlar:
            c, d, d2 = sonuc(x, t)
            if x["anlamamali"]:
                an_cevap += c
                continue
            if not c:
                red += 1
                dusen += x["plan_var"] and x["ilk"]
            else:
                cevaplanan += 1
                dogru += d
                yanlis += not d
            ilk2 += d2
        maliyet = 2 * (yanlis + an_cevap) + red
        n = sum(not x["anlamamali"] for x in kayitlar)
        satirlar.append((maliyet, t))
        print(f"| {'yok' if t is None else '≤' + str(t)} | {maliyet} | {yanlis} | {red} | {an_cevap} | "
              f"{cevaplanan}/{n} | {dogru}/{cevaplanan} (%{100 * dogru / max(cevaplanan, 1):.1f}) | {ilk2} | {dusen} |")
    return satirlar


secim = tablo([x for x in k if x["kume"] in ("elle", "kullanici")], "SEÇİM: elle + kullanıcı")
for d in ("elle", "kullanici", "sablon"):
    tablo([x for x in k if x["kume"] == d], d)
tablo(k, "381, bilgi için")
en_az = min(m for m, _ in secim)
print("\nen düşük maliyet:", en_az, "eşikler:", [("yok" if t is None else t) for m, t in secim if m == en_az])
