import json
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
S = Path(sys.argv[1]).parent
k = [json.loads(l) for l in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if l.strip()]
kural = json.load(open(S / "o2_sonra.json", encoding="utf-8"))           # yalnız kurallar (bugünkü kod)


def say(kayitlar, ad):
    n = len(kayitlar)
    cevapli = [x for x in kayitlar if not x["anlamamali"]]
    an = [x for x in kayitlar if x["anlamamali"]]
    print(f"\n## {ad} (n={n}; cevaplanmalı {len(cevapli)}, anlamamalı {len(an)})")
    print(f"ilk planda doğru: {sum(x['ilk'] for x in cevapli)}  ilk 2'de doğru: {sum(x['ilk2'] for x in cevapli)}")
    print(f"anlamamalı doğru reddedildi: {sum(x['ilk'] for x in an)}/{len(an)}")
    print(f"soru: {sum(x['soru'] for x in kayitlar)}  (model seçeneği: {sum(x['model_secenek'] for x in kayitlar)})"
          f"  alternatif: {sum(x['alt'] for x in kayitlar)}  kısmi teklif: {sum(x['kismi'] for x in kayitlar)}")
    gereksiz = [x for x in kayitlar if x["soru"] and x["ilk"] and not x["belirsiz"] and not x["anlamamali"]]
    print(f"gereksiz soru (ilk plan doğru, belirsiz değil): {len(gereksiz)}"
          f"  (model seçeneği olan: {sum(x['model_secenek'] for x in gereksiz)})")
    yararli = [x for x in kayitlar if x["model_secenek"] and not x["ilk"] and x["model_dogru"]]
    zararli = [x for x in kayitlar if x["model_secenek"] and x["ilk"] and not x["belirsiz"]]
    print(f"model seçeneği yararlı (kural ✗, model ✓): {len(yararli)}; gereksiz (kural ✓): {len(zararli)}")
    print("yol:", dict(Counter(x["yol"] for x in kayitlar)))
    print("elenme:", dict(Counter(e for x in kayitlar for e in x["elenme"])))


say(k, "kademeli, tamamı")
for d in ("sablon", "elle", "kullanici"):
    say([x for x in k if x["kume"] == d], d)

# yalnız kurallarla karşılaştırma
anahtar = {f"{x['kume']}:{x['komut']}": x for x in k}
print("\n## yalnız kural -> kademeli")
ku_ilk = sum(v["ilk"] for v in kural.values()); ku_ilk2 = sum(v["ilk2"] for v in kural.values())
print(f"ilk: {ku_ilk} -> {sum(x['ilk'] for x in k)}  ilk2: {ku_ilk2} -> {sum(x['ilk2'] for x in k)}"
      f"  soru: {sum(v['soru'] for v in kural.values())} -> {sum(x['soru'] for x in k)}")
for a, x in anahtar.items():
    v = kural.get(a)
    if v and (v["ilk"], v["ilk2"]) != (x["ilk"], x["ilk2"]):
        print(f"  {a[:80]}: ilk {v['ilk']}->{x['ilk']} ilk2 {v['ilk2']}->{x['ilk2']} yol={x['yol']} {x['elenme']}")
print("\nmodele giden ve anlamamalı:", [(x["komut"][:50], x["yol"]) for x in k if x["anlamamali"] and x["yol"] != "yalniz_kural"])
sureler = sorted(x["sure"] for x in k if x["yol"] not in ("yalniz_kural",))
if sureler:
    print(f"\nmodel çağrısı: {len(sureler)} komut, süre medyan {sureler[len(sureler)//2]:.1f}s, en çok {sureler[-1]:.1f}s")
print("istem jeton en çok:", max((x["istem_jeton"] or 0) for x in k))
print("model_yok:", [(x["komut"][:40], x["hata"][:60]) for x in k if x["yol"] == "model_yok"])
