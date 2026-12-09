"""Komut satırı arayüzü: görselleştirme olmadan dönüşümü test etmek için.

Kullanım:
    python -m nlu <veri.csv|xlsx> "<Türkçe komut>"
    python -m nlu <veri.csv|xlsx>                     # etkileşimli mod
    python -m nlu <veri.csv|xlsx> --plan plan.json    # NLU olmadan, elle yazılmış planı çalıştır
    python -m nlu <veri.csv|xlsx> --plan '{"islem": "sayim", "boyut": "Bölge"}'
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from data.executor import BOS_GOSTERIM, PlanHatasi, Sonuc, calistir
from data.loader import VeriOkumaHatasi, yukle
from data.profiler import VeriProfili, profille
from data.reshape import duzenle
from nlu.case_roles import DEGER_FILTRESI, KARSILASTIRMA, PERIYOT_ROLU, olcu_sutunlari, rolleri_cikar
from nlu.column_matcher import eslestir
from nlu.intent import niyet_bul
from nlu.normalizer import ISLEV, SAYI, normalize
from nlu.planner import RED_ESIGI, Ayarlar, Planlayici
from nlu.roles import SutunRolu, rolleri_belirle
from nlu.schema import AnalizPlani
from nlu.sozluk import Sozluk, veri_sozlugu
from nlu.zaman import zaman_ifadeleri


def _profil_yazdir(profil: VeriProfili, roller: dict[str, SutunRolu]) -> None:
    for s in profil.sutunlar.values():
        print(f"\n  {s.ad}  [{s.tip}{', ' + s.tarih_bicimi if s.tarih_bicimi else ''}]")
        print(f"    eksik: {s.eksik_sayi} (%{s.eksik_oran * 100:.0f}) · "
              f"benzersiz: {s.benzersiz_sayi} (%{s.benzersiz_oran * 100:.0f})")
        ist = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.istatistik.items()}
        if "en_sik" in ist:
            ist["en_sik"] = ", ".join(f"{d} ({n})" for d, n in ist["en_sik"][:5])
        print("    " + " · ".join(f"{k}: {v}" for k, v in ist.items()))
        if s.ipuclari:
            print(f"    ipuçları: {', '.join(s.ipuclari)}")
        r = roller[s.ad]
        yan = f" (yan: {', '.join(y.value for y in r.yanlar)})" if r.yanlar else ""
        print(f"    rol: {r.ana.value}{yan} · {r.gerekce}")
    print()


def _cozumleme_yazdir(komut: str, sozluk: Sozluk, anlam=None, roller: dict[str, SutunRolu] | None = None,
                      hal_ekleri: bool = True) -> None:
    print()
    print(f"  {'kelime':<16} {'tür':<7} {'kök':<12} {'ekler':<26} {'kaynak':<7} sözlük kaydı")
    tokenler = normalize(komut, sozluk).tokenler
    for t in tokenler:
        ekler = "+".join(f"{e.yuzey}({e.tur})" for e in t.ekler) or "—"
        kayit = ", ".join(sorted(f"{k.tur}:{k.hedef}" for k in t.kayitlar if k.tur != "islev")) or "—"
        kok = t.kok if t.tur != SAYI else f"{t.deger:g}"
        print(f"  {t.yuzey:<16} {t.tur:<7} {kok:<12} {ekler:<26} {t.kaynak or '—':<7} {kayit}")
    zamanlar = zaman_ifadeleri(tokenler)
    if zamanlar:
        print()
        print("  Zaman ifadeleri:")
    for z in zamanlar:
        ifade = " ".join(t.yuzey for t in tokenler[z.bas:z.bit])
        karsilik = ", ".join(f"{op} {d}" for op, d in z.kosullar) or (f"periyot={z.periyot}" if z.periyot else "—")
        print(f"  {ifade:<24} {z.tur:<10} {karsilik:<40} {z.aciklama}{'' if z.kesin else '  [aday]'}")
    eslesmeler = eslestir(tokenler, sozluk, anlam)
    if eslesmeler:
        print()
        print("  Sütun eşleşmeleri:")
    for e in eslesmeler:
        hedef = f"{e.sutun} == {e.deger!r}" if e.deger is not None else e.sutun
        gerekce = "; ".join(k.aciklama for k in e.secilen.kanitlar)
        print(f"  {e.ifade:<24} {hedef:<32} {e.puan:.2f}  {gerekce}{'  [BELİRSİZ]' if e.belirsiz else ''}")
        for a in e.alternatifler[:3]:
            alt = f"{a.sutun} == {a.deger!r}" if a.deger is not None else a.sutun
            print(f"  {'':<24}   alternatif: {alt} ({a.puan:.2f})")
    if roller is not None:
        ipuclari = rolleri_cikar(tokenler, eslesmeler, zamanlar, roller, ekler_kullanilsin=hal_ekleri)
        if ipuclari:
            print()
            print("  Rol ipuçları:" + ("" if hal_ekleri else "  (--no-case-roles: ekler kullanılmadı)"))
        for r in ipuclari:
            if r.rol == KARSILASTIRMA:
                hedef = f"{r.sutun or '?'} {r.op} {r.deger:g}"
            elif r.rol == DEGER_FILTRESI:
                hedef = f"{r.sutun} == {r.deger!r}"
            elif r.rol == PERIYOT_ROLU:
                hedef = str(r.deger)
            else:
                hedef = r.sutun or "—"
            print(f"  {r.ifade:<24} {r.rol:<15} {hedef:<28} {r.puan:.2f}  {r.kanit}")
        n = niyet_bul(tokenler, eslesmeler, ipuclari, zamanlar, olcu_sutunlari(roller))
        print()
        print(f"  İşlem: {n.islem.value} ({n.guven:.2f}) · {n.kanit}")
        if n.belirsiz:
            print(f"    Bunu mu demek istediniz? {' / '.join(a.value for a in [n.islem, *n.alternatifler])}")
        if n.siralama:
            print(f"    Sıralama: {n.siralama.yon}" + (f", ilk {n.siralama.n}" if n.siralama.n else ""))
        if n.istenen_grafik:
            print(f"    İstenen grafik: {n.istenen_grafik.value}")
        for notu in n.notlar:
            print(f"    · {notu}")
    print()


def _isle(komut: str, planlayici, kismi_goster: bool = False):
    """Komutu planlar ve çalıştırır; sonucu döndürür (etkileşimli modda seçenek numarasıyla seçim için)."""
    sonuc = planlayici.planla(komut)
    kademe = sonuc.adimlar.get("kademe")
    if kademe is not None and kademe.yol == "model_yok":
        print(f"[Uyarı] Dil modeline ulaşılamadı ({kademe.neden}); yalnız kurallar kullanıldı.")
    if sonuc.anlasilmadi:
        print(sonuc.mesaj)
        if sonuc.alternatifler:
            print("[Bunu mu demek istediniz?]")
            for i, s in enumerate(sonuc.alternatifler, 1):
                print(f"  {i}. {s.etiket}: {s.aciklama}")
        if sonuc.kismi_plan is not None:
            if not kismi_goster:
                print("[Kısmi sonuç] Yalnız anladığım kısmı görmek için --kismi ile çalıştırın.")
                return sonuc
            print(f"[UYARI] Bu sonuç sorunuzun tamamı DEĞİL: '{sonuc.anlasilmayan_kisim}' kısmı uygulanmadı.")
            _plani_calistir(sonuc.kismi_plan, planlayici.profil.df)
            print(f"[UYARI] Yukarıdaki tablo sorunuzun tamamı değil: '{sonuc.anlasilmayan_kisim}' uygulanmadı.")
        return sonuc
    plan = sonuc.plan
    print(f"[Açıklama] {sonuc.aciklama}")
    print(f"[Grafik] {plan.grafik.value} · güven {plan.guven:.2f}")
    for u in plan.uyarilar:
        print("[Uyarı]", u)
    if sonuc.alternatifler:
        print("[Bunu mu demek istediniz?]")
        for i, s in enumerate(sonuc.alternatifler, 1):
            print(f"  {i}. {s.etiket}: {s.aciklama}")
        print("  (seçmek için numarasını yazın)")
    _plani_calistir(plan, planlayici.profil.df)
    for n in sonuc.notlar:
        print("[Not]", n)
    for i, s in enumerate(sonuc.gorunumler, len(sonuc.alternatifler) + 1):
        print(f"[{i}] {s.etiket}")
    return sonuc


def _sec(numara: int, sonuc, planlayici) -> None:
    """Etkileşimli modda son komutun seçeneklerinden birini çalıştırır; tarih sütunu seçimi hatırlanır."""
    secenekler = [] if sonuc is None else sonuc.alternatifler + sonuc.gorunumler
    if not 1 <= numara <= len(secenekler):
        print("Bu numarada bir seçenek yok.")
        return
    secenek = secenekler[numara - 1]
    planlayici.secenek_secildi(secenek)
    print(f"[Seçilen] {secenek.etiket}: {secenek.aciklama}")
    if planlayici.tarih_tercihi:
        print(f"[Not] Bu tabloda tarih sütunu olarak {planlayici.tarih_tercihi} kullanılacak.")
    _plani_calistir(secenek.plan, planlayici.profil.df)


def _plan_oku(deger: str) -> AnalizPlani:
    """--plan değeri: .json dosya yolu ya da doğrudan JSON metni."""
    yol = Path(deger)
    metin = yol.read_text(encoding="utf-8") if yol.suffix.lower() == ".json" and yol.is_file() else deger
    return AnalizPlani.from_dict(json.loads(metin))


def _plani_calistir(plan: AnalizPlani, df) -> None:
    print("[Plan]", plan.to_json())
    try:
        sonuc = calistir(df, plan)
    except PlanHatasi as e:
        print(f"[Plan çalıştırılamadı] {e}")
        return
    _sonuc_yazdir(sonuc)


def _sonuc_yazdir(s: Sonuc) -> None:
    eksen = " · ".join(f"{k}={v}" for k, v in (("x", s.x), ("y", s.y), ("renk", s.renk)) if v)
    print(f"[Sonuç] tür={s.tur}" + (f" · {eksen}" if eksen else "")
          + f" · satır: {s.satir_once} -> {s.satir_sonra} (filtre sonrası)")
    for u in s.uyarilar:
        print("[Uyarı]", u)
    for k, v in s.ek.items():
        print(f"[{k}] {v:.3f}" if isinstance(v, float) else f"[{k}] {v}")
    if s.tur == "sayi":
        d = s.deger
        print(f"  {s.y}: {BOS_GOSTERIM}" if pd.isna(d) else f"  {s.y}: {d:,.2f}" if isinstance(d, float)
              else f"  {s.y}: {d}")
    else:
        print(s.tablo.to_string(max_rows=30, float_format=lambda x: f"{x:,.2f}", na_rep=BOS_GOSTERIM))


def main(argv: list[str] | None = None) -> int:
    # Windows konsolunda Türkçe karakterlerin bozulmaması için
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8")

    p =argparse.ArgumentParser(prog="python -m nlu", description="Türkçe komut -> analiz planı")
    p.add_argument("veri", help="CSV veya XLSX dosyası")
    p.add_argument("komut", nargs="?", help="Türkçe komut (verilmezse etkileşimli mod)")
    p.add_argument("--profil", action="store_true", help="sütun profillerini göster")
    p.add_argument("--cozumle", action="store_true", help="komutun kelime kelime çözümlemesini göster")
    p.add_argument("--plan", help="NLU olmadan çalıştırılacak plan: .json dosyası ya da JSON metni")
    p.add_argument("--genis-kalsin", action="store_true",
                   help="geniş tabloyu (yıllar sütun adı) uzun biçime çevirme")
    p.add_argument("--anlam", action="store_true",
                   help="anlam modelini de kullan (varsayılan kapalı; taze turda ablasyon satırı)")
    p.add_argument("--no-anlam", action="store_true", help=argparse.SUPPRESS)   # eski bayrak: varsayılan zaten
    p.add_argument("--no-normalize", action="store_true")
    p.add_argument("--no-case-roles", action="store_true")
    p.add_argument("--no-roles", action="store_true")
    p.add_argument("--no-validator", action="store_true")
    p.add_argument("--no-english", action="store_true", help="İngilizce sütun adlarını çevirme")
    p.add_argument("--no-anlamlandirma", action="store_true",
                   help="sütun anlamlandırmayı (modelin Türkçe karşılıkları, Ö1) kapat")
    p.add_argument("--no-scope", action="store_true", help="kapsam denetimini kapat")
    p.add_argument("--no-classifier", action="store_true", help="işlem sınıflandırıcısı yedeğini kapat")
    p.add_argument("--kismi", action="store_true",
                   help="kısmen anlaşılan komutta anlaşılan kısmın sonucunu uyarıyla göster (Grup 5)")
    p.add_argument("--model", action="store_true",
                   help="kademeli: kuralların açıklayamadığı kelime varsa yerel dil modeline de sor "
                        "(sunucu: python -m nlu.model_sunucu; yoksa yalnız kurallar)")
    p.add_argument("--red-esigi", type=int, default=RED_ESIGI,
                   help=f"açıklanamayan kelime sayısı bunu geçerse kısmen anlaşıldı (varsayılan {RED_ESIGI}; "
                        "-1: kapalı)")
    a = p.parse_args(argv)

    ayarlar = Ayarlar(
        normalizasyon=not a.no_normalize,
        hal_eki_rolleri=not a.no_case_roles,
        rol_tespiti=not a.no_roles,
        gecerlilik_denetimi=not a.no_validator,
        anlam=a.anlam and not a.no_anlam,
        ingilizce_sozluk=not a.no_english,
        sutun_anlamlandirma=not a.no_anlamlandirma,
        kapsam_denetimi=not a.no_scope,
        siniflandirici=not a.no_classifier,
        red_esigi=None if a.red_esigi < 0 else a.red_esigi,
    )
    try:
        yuklenen = yukle(a.veri)
    except VeriOkumaHatasi as e:
        print(f"Veri yüklenemedi: {e}", file=sys.stderr)
        return 1
    duzenlenen = duzenle(yuklenen.df, genis_cevir=not a.genis_kalsin)
    df = duzenlenen.df
    bilgi = [f"{len(df)} satır, {len(df.columns)} sütun"]
    if yuklenen.kodlama:
        bilgi.append(f"kodlama={yuklenen.kodlama}, ayraç={yuklenen.ayrac!r}, ondalık={yuklenen.ondalik!r}")
    if yuklenen.sayfa:
        bilgi.append(f"sayfa={yuklenen.sayfa}")
    print("[Veri]", " · ".join(bilgi))
    print("[Sütunlar]", ", ".join(df.columns))
    for u in yuklenen.uyarilar:
        print("[Uyarı]", u)
    for d in duzenlenen.donusumler:
        print("[Dönüşüm]", d)
    profil = profille(df)
    df = profil.df
    for u in profil.uyarilar:
        print("[Uyarı]", u)
    roller = rolleri_belirle(profil.sutunlar, ad_ipuclari_kullanilsin=not a.no_roles)
    if a.profil:
        _profil_yazdir(profil, roller)

    if a.plan:
        try:
            plan = _plan_oku(a.plan)
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            print(f"Plan okunamadı: {e}", file=sys.stderr)
            return 1
        _plani_calistir(plan, df)
        return 0
    anlam = None
    if a.anlam and not a.no_anlam:
        from nlu.anlam import MODEL_DOSYASI, anlam_modeli
        anlam = anlam_modeli()
        if anlam is None:
            print(f"[Uyarı] Anlam modeli yok ({MODEL_DOSYASI}); yalnız kurallarla eşleştiriliyor. "
                  "Üretmek için: python -m eval.anlam.kur")
    karsiliklar = None
    if ayarlar.sutun_anlamlandirma:
        from nlu.anlamlandirma import anlamlandir
        sonuc = anlamlandir(profil)
        karsiliklar = sonuc.anlamlandirma
        if sonuc.uyari:
            print(f"[Uyarı] {sonuc.uyari}")
        if karsiliklar is not None:
            _anlamlandirma_yazdir(karsiliklar)
    planlayici = Planlayici(profil, ayarlar, anlam, anlamlandirma=karsiliklar)
    if a.model:
        from nlu.kademeli import KademeliPlanlayici
        from nlu.yerel_model import YerelModel
        planlayici = KademeliPlanlayici(planlayici, YerelModel(zaman_asimi=60), tablo_adi=Path(a.veri).name)
    if a.komut:
        if a.cozumle:
            _cozumleme_yazdir(a.komut, planlayici.sozluk, anlam, planlayici.roller, not a.no_case_roles)
        _isle(a.komut, planlayici, a.kismi)
        return 0
    print("Komut girin (çıkmak için boş satır):")
    son = None
    while komut := input("> ").strip():
        if komut.isdigit():
            _sec(int(komut), son, planlayici)
            continue
        if komut.startswith("#"):          # #Sütun Adı = karşılık1, karşılık2  (ya da #Sütun Adı / Değer = ...)
            planlayici = _anlamlandirma_duzelt(komut[1:], planlayici, profil, ayarlar, anlam, a)
            continue
        if a.cozumle:
            _cozumleme_yazdir(komut, planlayici.sozluk, anlam, planlayici.roller, not a.no_case_roles)
        son = _isle(komut, planlayici, a.kismi)
    return 0


def _anlamlandirma_yazdir(k) -> None:
    satirlar = [s for s in k.tablo() if s["Türkçesi"]]
    if not satirlar:
        return
    print(f"Sütunları şöyle anladım ({k.kaynak}; düzeltmek için: #Sütun = karşılık1, karşılık2 "
          "ya da #Sütun / Değer = karşılık):")
    for s in satirlar:
        print(f"  {s['sütun']}{' / ' + s['değer'] if s['değer'] else ''}: {s['Türkçesi']}")


def _anlamlandirma_duzelt(metin: str, planlayici, profil, ayarlar, anlam, a):
    """Kullanıcı düzeltmesi: tablo satırı güncellenir, saklanır (duzeltildi), sözlük yeniden kurulur."""
    from nlu.anlamlandirma import Anlamlandirma, kaydet
    taban = getattr(planlayici, "pl", planlayici)
    eski = taban.anlamlandirma
    if eski is None or "=" not in metin:
        print("Düzeltme: #Sütun = karşılık1, karşılık2  (anlamlandırma yoksa düzeltilemez)")
        return planlayici
    sol, sag = (x.strip() for x in metin.split("=", 1))
    sutun, _, deger = (x.strip() for x in sol.partition("/"))
    satirlar = eski.tablo()
    hedef = [s for s in satirlar if s["sütun"] == sutun and s["değer"] == deger]
    if hedef:
        hedef[0]["Türkçesi"] = sag
    else:
        satirlar.append({"sütun": sutun, "değer": deger, "Türkçesi": sag})
    yeni = Anlamlandirma.tablodan(satirlar, eski)
    kaydet(profil, yeni)
    _anlamlandirma_yazdir(yeni)
    yeni_pl = Planlayici(profil, ayarlar, anlam, anlamlandirma=yeni)
    if yeni_pl is not taban and taban is not planlayici:
        from nlu.kademeli import KademeliPlanlayici
        from nlu.yerel_model import YerelModel
        return KademeliPlanlayici(yeni_pl, YerelModel(zaman_asimi=60), tablo_adi=Path(a.veri).name)
    return yeni_pl


if __name__ == "__main__":
    sys.exit(main())
