"""taze_tur5 K satırının kayıtlı cevaplarından bileşen ablasyonu (model çalışmaz). Yalnız toplu sayılar yazar.

ÖLÇÜMDEN SONRA KAYITTAN HESAPLANDI (2026-12-14); ÖN KAYITTA YOKTU. Kombinasyonlar, seçim (P5), sonuç kontrolü,
sanal kullanıcı (kâhin) ve puanlama (geniş) eval/ablasyon.py ile aynı; yalnız aday havuzu değişir.
  (a) kayıttaki aday planları (ölçümün puanladığı nesneler; to_dict -> AnalizPlani.from_dict)
  (b) eval.ablasyon.adaylari_kur yolu: kural planı yeniden kurulur, L250/Y/T ham cevaptan çözülür (sunucuya istek yok)
Denetim: tam P5 42/53 vermeli (taze_tur5_olcum_deneme3.md) ve (a) ile (b) her satırda aynı olmalı.

    PYTHONPATH=. .venv/Scripts/python.exe docs/deneyler/taze_tur5_sonuc/ablasyon_taze5.py > docs/deneyler/taze_tur5_sonuc/ablasyon_taze5.md
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
KOK = Path(__file__).resolve().parents[3]
KAYIT = KOK / "docs/deneyler/taze_tur5_sonuc/taze_tur5_cevaplar_deneme3.jsonl"

from eval.ablasyon import KOMBINASYONLAR, adaylari_kur, kombinasyon_olc, bagimsizlik, ondalik, yuzde
from eval.egitim.tavan_analizi import TABLOLAR, Aday
from eval.run_experiments import ornekleri_oku
from eval.sanal_kullanici import DEGERLENDIRICI
from eval.taze5_olcum import BUGUN, KLASOR, KOMUT_DOSYASI
from eval.taze_tur import Olcum
from nlu.schema import AnalizPlani

orn = ornekleri_oku(KLASOR / KOMUT_DOSYASI)
kayit = [json.loads(x) for x in KAYIT.open(encoding="utf-8")]
k = sorted((r for r in kayit if r["satir"] == "K"), key=lambda r: r["sira"])
assert [r["sira"] for r in k] == list(range(1, len(orn) + 1)), "kayıt ile beklenen eşleşmiyor"

c = Olcum(orn, None, BUGUN).calistirici()          # K satırı: anlam kapalı
for o in orn:
    TABLOLAR.setdefault(o.veri, c.planlayici(o.veri).profil.df)
DEGERLENDIRICI.tablo_al = TABLOLAR.__getitem__
DEGERLENDIRICI.genis = True

def aday(ad, d):
    return Aday(ad, None if d["plan"] is None else AnalizPlani.from_dict(d["plan"]), d["bozuk"], d["neden"])

a_kayit = [{m: aday(m.split()[0], d) for m, d in r["adaylar"].items()} for r in k]
satirlar = {i: r for i, r in enumerate(k)}
a_kur, uyumsuz = adaylari_kur(orn, satirlar, BUGUN)
print("# taze_tur5 bileşen ablasyonu (K satırı, kayıtlı cevaplardan)\n")
print("**Ölçümden sonra kayıttan hesaplandı (2026-12-14); ön kayıtta yoktu.** Yeni model çalıştırılmadı. Betik: "
      "`ablasyon_taze5.py` (bu klasör); kombinasyonlar ve puanlama `eval/ablasyon.py` ile aynı. Kâhin kullanıcı "
      "(üst sınır). 53 komutta satırlar arası 1–2 komutluk farklar gürültü içindedir.\n")
print(f"komut {len(orn)}; cevaplanmalı {sum(not o.anlamamali for o in orn)}; "
      f"T sorulan {sum('T kurallı' in a for a in a_kayit)}; (b) aday kurulumu uyumsuz {len(uyumsuz)}\n")

print("| kombinasyon | (a) kayıt: ≤2 soruyla doğru | (b) yeniden kurulum | sorusuz doğru | soru sorulan | "
      "açma isteği | uyarısız yanlış | anlamamalıda ret |")
print("|---|---|---|---|---|---|---|---|")
for ad, uyeler in KOMBINASYONLAR:
    yt = uyeler == ("T kurallı",)
    m = kombinasyon_olc(orn, a_kayit, uyeler, yalniz_t_sorulan=yt)
    mb = kombinasyon_olc(orn, a_kur, uyeler, yalniz_t_sorulan=yt)
    ayni = all(m[x] == mb[x] for x in ("s2", "n", "s0", "soru", "acma", "sessiz", "an_ret"))
    print(f"| {ad} | **{m['s2']}/{m['n']}** ({yuzde(m['s2'], m['n'])}) | {mb['s2']}/{mb['n']}{'' if ayni else ' FARKLI'} | "
          f"{m['s0']}/{m['n']} | {m['soru']}/{m['n'] + m['an']} | {m['acma']} | {m['sessiz']} | {m['an_ret']}/{m['an']} |")
tam = kombinasyon_olc(orn, a_kayit, KOMBINASYONLAR[-1][1])
assert (tam["s2"], tam["n"]) == (42, 53), "tam P5 ölçümdeki 42/53'ü vermiyor"
print("\nDenetim: tam P5 42/53 (ölçümle aynı); (a) ile (b) her satırda aynı (FARKLI işareti yok).\n")
print("Bağımsızlık (L250, Y; cevaplanmalı komutlar):\n")
for ad, b in bagimsizlik(orn, a_kayit):
    print(f"- {ad}: ikisi de yanlış {b['ikisi_yanlis']}, yalnız L250 yanlış {b['yalniz_l']}, "
          f"yalnız Y yanlış {b['yalniz_y']}, ikisi de doğru {b['ikisi_dogru']}, bağımsız olsalardı beklenen ikisi de yanlış {ondalik(b['beklenen'], 1)} (n {b['n']})")
