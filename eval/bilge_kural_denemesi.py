"""Bilge'nin ürünün sütun eşleştiricisine bağlanmasının gerçek sunucuyla denemesi (kullanıcı kararı K2, 2026-12-13).

Gidiş-dönüş betiği Bilge'yi embedding deneyinin kendi puanlamasıyla (eval/sutun_deneyi.py) doğruladı. Bu deneme
ürünün yolunu gerçek Bilge'yle bir kez çalıştırır: Planlayici -> column_matcher anlam katmanı -> nlu/bilge_anlam.py
-> Bilge sunucusu. Yalnız KURAL planları (dil modeli yok; Gemma kapalı olabilir), 116 geliştirme komutu (tur1 +
taze_tur3; canlı provanın kümesi). taze_tur5 açılmaz. Rapor yalnız sayı verir (komut, sütun adı yazılmaz).

    .venv\\Scripts\\python -m eval.bilge_kural_denemesi

Önkoşul: Bilge portu (8081) kapalı; betik sunucuyu kendisi başlatır ve kapatır (taze5_olcum ile aynı başlatıcı).

Ne ölçülür:
  1. K değişmedi mi: model yokken 116 kural sonucunun izi eval/k_kural_planlari_sha256.json ile aynı (değişiklikten
     önce alındı).
  2. K+Bilge: kaç komutun kural sonucu K'ninkinden farklı (plan farklı / yalnız ikinci seçenek, soru, uyarı farklı),
     kaç komutta anlam kanıtı kullanıldı, kaç Bilge isteği gitti (toplam, komut başına), tek ifade gecikmesi,
     tablo başına sütun kodlama süresi, bitiş denetimi, E4-boyunca (bilgi).
Doğruluk ölçülmez (karar verdirmek için değil, bağlantının çalıştığını görmek için).
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from datetime import date
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def anlam_kaniti_var(sonuc) -> bool:
    from nlu.column_matcher import ANLAM
    for e in (sonuc.adimlar or {}).get("eslesmeler", []) or []:
        for a in [e.secilen, *e.alternatifler]:
            if any(k.tur == ANLAM for k in a.kanitlar):
                return True
    return False


def main(argv: list[str] | None = None) -> int:
    from eval import bellek_kapilari as kapi
    from eval import olcum_kaydi as kayit
    from eval.egitim.canli_prova import surum
    from eval.k_kural_referansi import REFERANS, iz, karsilastir, kumeler, kural_izleri
    from eval.run_experiments import ornekleri_oku
    from eval.taze5_olcum import BilgeSureci
    from eval.taze_tur import Olcum, _sonuc
    from nlu.bilge_anlam import BilgeAnlam
    from nlu.bilge_istemci import BilgeHatasi, BilgeIstemcisi, BilgeModu, beklenen_kimlik

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cikti", type=Path, default=KOK / "eval" / "results" / f"{date.today()}_bilge_kural_denemesi.md")
    a = ap.parse_args(argv)
    rapor = [f"# Bilge kural denemesi (K2; {time.strftime('%Y-%m-%d %H:%M')})", "", f"Kod: commit `{surum()}`.", ""]

    def yaz(s: str = "") -> None:
        print(s, flush=True)
        rapor.append(s)

    import json
    ref = json.loads(REFERANS.read_text(encoding="utf-8"))
    dosyalar, k_izleri = kural_izleri()
    ayni, farkli, sorunlar = karsilastir(dosyalar, k_izleri, ref)
    yaz("## 1. K (model yok) değişmedi mi")
    for s in sorunlar:
        yaz(f"- SORUN: {s}")
    yaz(f"- kural sonuçları referansla (kod {ref['kod'][:12]}) {ayni}/{len(ref['izler'])} aynı, {farkli} farklı")
    yaz()

    if kapi.port_acik():
        yaz("DURDU: Bilge portu (8081) açık; betik sunucuyu kendisi başlatır.")
        a.cikti.write_text("\n".join(rapor) + "\n", encoding="utf-8")
        return 1
    for s in kayit.guc_satirlari(kayit.guc_durumu()):
        yaz(s)
    from eval.taze5_olcum import kisma_on_denetimi
    ok, kisma_satiri = kisma_on_denetimi()
    yaz(kisma_satiri)
    if not ok:
        yaz("DURDU: Bilge sürecinin güç kısması kapatılamıyor ya da doğrulanamıyor.")
        a.cikti.write_text("\n".join(rapor) + "\n", encoding="utf-8")
        return 1
    gunluk = a.cikti.with_suffix(".bilge_sunucu.log")
    surec = BilgeSureci(gunluk)
    isi = kayit.IsiKaydedici().baslat()
    kodu = 1
    try:
        acilis = surec.baslat()
        ist = BilgeIstemcisi(BilgeModu.ZORUNLU, beklenen=beklenen_kimlik())
        s = ist.baslat()
        yaz(f"Bilge sunucusu {acilis:.1f} sn'de hazır (yükleme {s.get('yukleme_sn')} sn); kimlik ön kayıtla aynı")
        yaz(surec.kisma_dogrula(s.get("pid"), "sunucu hazır"))
        yaz(kapi.e4((s.get("bellek_mb") or {}).get("calisma_kumesi"), "ilk komuttan önce")["satir"])
        ist.bellek_penceresi_baslat()
        isi.isaret("K+Bilge kural planları")
        yaz("\n## 2. K+Bilge (yalnız kural planları)")
        toplam = {"n": 0, "plan_farkli": 0, "yalniz_diger_farkli": 0, "anlam_kaniti": 0, "istekli_komut": 0}
        komut_istekleri, kodlama = [], {}
        k_i = 0
        for ad, yol, bugun in kumeler():
            orn = ornekleri_oku(yol)
            k_c = Olcum(orn, None, bugun).calistirici()
            olcum = Olcum(orn, None, bugun)
            ortak = BilgeAnlam(ist)
            olcum._anlam = ortak
            c = olcum.calistirici(anlam=True)
            for veri in dict.fromkeys(o.veri for o in orn):
                pl = c.planlayici(veri)
                pl.anlam = ortak.tablo_icin(veri, list(pl.sozluk.sutun_kelimeleri))
                pl.anlam.hazirla()
            kodlama.update({f"{ad}:{i}": v for i, v in enumerate(ortak.hazirlama_sn.values(), 1)})
            say = {"n": 0, "plan_farkli": 0, "yalniz_diger_farkli": 0, "anlam_kaniti": 0, "istekli_komut": 0}
            for o in orn:
                once = ist.istek_sayisi
                kb = _sonuc(sonuc_ham := c.planlayici(o.veri).planla(o.komut))
                k = _sonuc(k_c.planlayici(o.veri).planla(o.komut))
                n_istek = ist.istek_sayisi - once
                komut_istekleri.append(n_istek)
                say["n"] += 1
                say["istekli_komut"] += n_istek > 0
                say["anlam_kaniti"] += anlam_kaniti_var(sonuc_ham)
                if iz(kb) != iz(k):
                    ayni_plan = (None if kb.plan is None else kb.plan.to_dict()) == \
                                (None if k.plan is None else k.plan.to_dict())
                    say["yalniz_diger_farkli" if ayni_plan else "plan_farkli"] += 1
                if iz(k) != ref["izler"][k_i]:
                    yaz(f"- SORUN: {ad} {say['n']}. komutta K sonucu referanstan farklı")
                k_i += 1
            for x in say:
                toplam[x] += say[x]
            yaz(f"- {ad}: {say['n']} komut; kural planı K'ninkinden farklı {say['plan_farkli']}, yalnız ikinci "
                f"seçenek/soru/uyarı farklı {say['yalniz_diger_farkli']}; anlam kanıtı kullanılan {say['anlam_kaniti']}; "
                f"Bilge'ye istek giden {say['istekli_komut']}")
        yaz(f"- **toplam**: {toplam['n']} komut; plan farklı {toplam['plan_farkli']}, yalnız diğerleri farklı "
            f"{toplam['yalniz_diger_farkli']}; anlam kanıtı {toplam['anlam_kaniti']}; istek giden "
            f"{toplam['istekli_komut']}")
        yaz(f"- ifade istekleri: toplam {sum(komut_istekleri)}, komut başına ortalama "
            f"{statistics.mean(komut_istekleri):.2f}, en çok {max(komut_istekleri)} (aynı ifade ikinci kez sorulmaz)")
        yaz(f"- sütun kodlama: {len(kodlama)} tablo, toplam {sum(kodlama.values()):.2f} sn, en uzun "
            f"{max(kodlama.values(), default=0):.2f} sn")
        yaz("\n## 3. Son kontroller ve kayıtlar (bilgi)")
        son = ist.bitis_denetimi()
        yaz(surec.kisma_dogrula(son.get("pid"), "deneme sonunda"))
        yaz(f"bitiş denetimi: istek {son['istek_sayisi']}, hata {son['hata_sayisi']}, gönderilemeyen "
            f"{son['gonderilemeyen_sayisi']}")
        yaz(kapi.e4_boyunca(son.get("bellek_penceresi"), "deneme boyunca")["satir"])
        yaz("/kodla gecikmeleri:")
        for x in kayit.gecikme_ozeti(ist.gecikmeler):
            yaz(f"- {x}")
        kodu = 0 if not sorunlar and farkli == 0 else 1
    except BilgeHatasi as e:
        yaz(f"\nDURDU: BilgeHatasi: {e}")
    except Exception as e:                                   # noqa: BLE001 - rapora tür yazılır, metin yazılmaz
        from eval.taze5_muhur import OlcumGecersiz
        yaz(f"\nDURDU: {type(e).__name__}" + (f": {e}" if isinstance(e, OlcumGecersiz) else ""))
    finally:
        isi.durdur()
        surec.kapat()
    for s in isi.ozet_satirlari():
        yaz(s)
    yaz(f"\nBilge sunucusu günlüğü: {gunluk.name}")
    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    a.cikti.write_text("\n".join(rapor) + "\n", encoding="utf-8")
    print(f"\nRapor: {a.cikti}")
    return kodu


if __name__ == "__main__":
    sys.exit(main())
