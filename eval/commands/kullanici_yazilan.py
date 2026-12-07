"""Kullanıcının görülmemiş veri kümelerine yazdığı komutlar -> gelistirme_kullanici.jsonl (Faz 2, adım 2).

    python -m eval.commands.kullanici_yazilan

Komutlar kullanıcıya aittir: ham hali `kullanici_komutlari.txt`'de değiştirilmeden durur ve buradaki her satır onunla
birebir aynıdır (denetlenir). Beklenen planları ben yazdım, komut anlama sistemi ÇALIŞTIRILMADAN (2026-12-06);
kullanıcı kontrol tablosundan (gelistirme_kullanici_kontrol.md) gözden geçirir. Bu veri kümelerindeki ilk ölçüm
"görülmemiş veri + dış kaynaklı komut" sonucu olarak kaydedilir.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from eval.commands.elle_yazilan import F, P, S, denetle, kontrol_tablosu

KOK = Path(__file__).resolve().parent.parent.parent
HAM = KOK / "eval" / "commands" / "kullanici_komutlari.txt"
CIKTI = KOK / "eval" / "commands" / "gelistirme_kullanici.jsonl"
KONTROL = KOK / "eval" / "commands" / "gelistirme_kullanici_kontrol.md"
DOSYA = {"ayakkabi": "gorulmemis_ayakkabi.csv", "kafe": "gorulmemis_kafe.csv", "kutuphane": "gorulmemis_kutuphane.xlsx",
         "emlak": "gorulmemis_emlak.csv", "kargo": "gorulmemis_kargo.csv"}

KOMUTLAR: list[dict] = []


def K(veri, komut, plan, olgular, belirsiz=False, alt=()):
    d = {"veri": DOSYA[veri], "komut": komut, "beklenen_plan": plan, "olgular": ["gorulmemis", "kullanici"] + olgular,
         "kaynak": "kullanici"}
    if belirsiz:
        d["belirsiz"] = True
        d["alternatif_planlar"] = list(alt)
    KOMUTLAR.append(d)


def AN(veri, komut, olgular):
    KOMUTLAR.append({"veri": DOSYA[veri], "komut": komut, "anlamamali": True,
                     "olgular": ["gorulmemis", "kullanici"] + olgular, "kaynak": "kullanici"})


# --- ayakkabı ---------------------------------------------------------------------------------------
TRH, MG, MK, RN, NO, FY, AD = "Satış Tarihi", "Mağaza", "Marka", "Renk", "Ayakkabı Numarası", "Fiyat", "Adet"
K("ayakkabi", "Bakırköyde bulunan mağazalarda ortalama ayakkabı satışını hesapla.",
  P("ortalama", FY, f=[F(MG, "==", "Bakırköy")]), ["belirsiz", "kesme_yok"], True,
  [P("ortalama", AD, f=[F(MG, "==", "Bakırköy")])])
K("ayakkabi", "Adidas marka ayakkabıların en çok hangi ayakkabı numarasında satılmış.",
  P("toplam", AD, boyut=NO, f=[F(MK, "==", "Adidas")], sir=S("azalan", 1)), ["belirsiz", "satilan", "soru"], True,
  [P("sayim", boyut=NO, f=[F(MK, "==", "Adidas")], sir=S("azalan", 1))])
K("ayakkabi", "2025 yılında satılan ayakkabıların ortalama fiyatı nedir",
  P("ortalama", FY, f=[F(TRH, "yil==", 2025)]), ["zaman"])
K("ayakkabi", "2024 yılının trend renk nedir",
  P("toplam", AD, boyut=RN, f=[F(TRH, "yil==", 2024)], sir=S("azalan", 1)), ["belirsiz", "trend_tuzagi"], True,
  [P("sayim", boyut=RN, f=[F(TRH, "yil==", 2024)], sir=S("azalan", 1))])
K("ayakkabi", "2024 yılında satılan en pahalı ayakkabı fiyatı nedir", P("maks", FY, f=[F(TRH, "yil==", 2024)]),
  ["maks"])

# --- kafe ---------------------------------------------------------------------------------------------
SZ, SU, UR, AD2, FY2, OY, BH = "sipariş zamanı", "şube", "ürün", "adet", "fiyat (₺)", "ödeme yöntemi", "bahşiş"
K("kafe", "en çok bahşiş bırakılan kafe şubesini listele", P("toplam", BH, boyut=SU, sir=S("azalan", 1)),
  ["siralama", "listele_tuzagi"])
AN("kafe", "100 tl altında tatlı bulunmayan kafeleri listele", ["grup_sonrasi_filtre"])  # kullanıcı: en düşük tatlı fiyatı >= 100 olan şubeler
# 2026-12-07 etiket kuralı 3a: Y (kafe = şube) grupsa yoğun ölçü ortalaması + ilk 1 (eski etiket: min)
K("kafe", "Çay fiyatı en ucuz olan kafeyi listele",
  P("ortalama", FY2, boyut=SU, f=[F(UR, "==", "Çay")], sir=S("artan", 1)), ["siralama", "esanlam"])
K("kafe", "müşteriler hangi ödeme yönteminde dah çok bahşiş bırakma eğilimindedir.",
  P("ortalama", BH, boyut=OY, sir=S("azalan", 1)), ["belirsiz", "yazim_hatasi", "egilim_tuzagi"], True,
  [P("toplam", BH, boyut=OY, sir=S("azalan", 1))])
K("kafe", "tek seferde maksimum satılan çay sayısı ve hangi şubede satıldığını bul.",
  P("liste", AD2, f=[F(UR, "==", "Çay")], sir=S("azalan", 1)), ["belirsiz", "liste_siralama"], True,
  [P("maks", AD2, boyut=SU, f=[F(UR, "==", "Çay")], sir=S("azalan", 1))])
K("kafe", "cihangir şubede en çok tercih edilen ürünü görüntüle.",
  P("toplam", AD2, boyut=UR, f=[F(SU, "==", "Cihangir")], sir=S("azalan", 1)), ["belirsiz", "esanlam"], True,
  [P("sayim", boyut=UR, f=[F(SU, "==", "Cihangir")], sir=S("azalan", 1))])

# --- kütüphane (iade süresi bir sütun değil: iki tarihin farkı) ----------------------------------------
TUR, SAY, UYE, SB, GG = "KitapTuru", "SayfaSayisi", "UyeTipi", "Sube", "GecikmeGun"
AN("kutuphane", "ortalama en kısa sürede iade edilen kitap türünü bul.", ["turetilmis_sutun"])
AN("kutuphane", "en erken sürede teslim edilen kitap hangi şubeden ödünç alındıyı görüntüle", ["turetilmis_sutun"])
K("kutuphane", "Öğrenciler daha çok hangi kitap türüne yönelmektedir.",
  P("sayim", boyut=TUR, f=[F(UYE, "==", "Öğrenci")], sir=S("azalan", 1)), ["soru", "esanlam"])
K("kutuphane", "üye tipine göre en çok geç teslim yapan üye tipini görüntüle.",
  P("sayim", boyut=UYE, f=[F(GG, ">", 0)], sir=S("azalan", 1)), ["belirsiz", "esanlam"], True,
  [P("toplam", GG, boyut=UYE, sir=S("azalan", 1))])
K("kutuphane", "roman türündeki kitapların ortalama sayfa sayısını bul.",
  P("ortalama", SAY, f=[F(TUR, "==", "Roman")]), ["sayisi_sutun"])
K("kutuphane", "tıp fakültesi şubesindeki şiir kitaplarının maksimum sayfa sayısını görüntüle.",
  P("maks", SAY, f=[F(SB, "==", "Tıp Fakültesi"), F(TUR, "==", "Şiir")]), ["coklu_filtre", "sayisi_sutun"])

# --- emlak --------------------------------------------------------------------------------------------
IL, ODA, YAS, ISI, EFY = "İlçe", "Oda Sayısı", "Bina Yaşı", "Isınma", "Fiyat (TL)"
K("emlak", " en pahalı beş evin ilçe ve ısınma türünü listele.", P("liste", EFY, sir=S("azalan", 5)),
  ["liste_siralama", "sayi_yaziyla"])
K("emlak", " Of da bulunan 2+1 dairelerin ortalama fiyatını bul.",
  P("ortalama", EFY, f=[F(IL, "==", "Of"), F(ODA, "==", "2+1")]), ["coklu_filtre", "ayri_ek"])
AN("emlak", " her ilçedeki aynı yaştaki 3+1 evlerin kaydını listele.", ["iki_boyut"])  # kullanıcı: iki gruplama
K("emlak", " yaş ortalaması en yüksek beş ilçeyi listele.", P("ortalama", YAS, boyut=IL, sir=S("azalan", 5)),
  ["kismi_sutun", "sayi_yaziyla"])
K("emlak", " ısınma türü doğalgaz olup 25 yaş üzerindeki ev kayıtlarını görüntüle.",
  P("liste", f=[F(ISI, "==", "Doğalgaz (Kombi)"), F(YAS, ">", 25)]), ["kismi_deger", "uzeri"])

# --- kargo --------------------------------------------------------------------------------------------
FR, CS, VS, TS, UC, DU = "firma", "cikis_sehri", "varis_sehri", "teslim_suresi_saat", "ucret_tl", "durum"
K("kargo", "teslim süresi ortalama olarak en az olan firmayı bul.",
  P("ortalama", TS, boyut=FR, sir=S("artan", 1)), ["siralama"])
K("kargo", "kargosu ulaştırılamamış gönderi kayıtlarını listele.", P("liste", f=[F(DU, "!=", "Teslim Edildi")]),
  ["olumsuz", "esanlam"])
K("kargo", "kayıp kargolar daha çok hangi firmada kaybolmuş bul.",
  P("sayim", boyut=FR, f=[F(DU, "==", "Kayıp")], sir=S("azalan", 1)), ["soru"])
K("kargo", "istanbul-trabzon arası en az ücret alan firma bul.",
  P("ortalama", UC, boyut=FR, f=[F(CS, "==", "İstanbul"), F(VS, "==", "Trabzon")], sir=S("artan", 1)),
  ["belirsiz", "guzergah"], True,
  [P("min", UC, boyut=FR, f=[F(CS, "==", "İstanbul"), F(VS, "==", "Trabzon")], sir=S("artan", 1))])
AN("kargo", "teslim süresi belli olmayan kaargo kayıtlarını listele.", ["desteklenmeyen_bos"])


def ham_ile_ayni() -> list[str]:
    """Buradaki komutlar kullanıcının ham dosyasıyla birebir aynı mı (veri adı + komut)."""
    ham = []
    for satir in HAM.read_text(encoding="utf-8").splitlines():
        if satir.strip() and not satir.startswith("#"):
            veri, komut = satir.split("|", 1)
            ham.append((DOSYA[veri.strip()], komut))
    bizim = [(k["veri"], k["komut"]) for k in KOMUTLAR]
    return [] if ham == bizim else [f"ham dosyayla fark: {set(ham) ^ set(bizim)}"]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    hatalar = ham_ile_ayni() + denetle(KOMUTLAR)
    for h in hatalar:
        print("ETİKET HATASI:", h)
    CIKTI.write_text("\n".join(json.dumps(k, ensure_ascii=False) for k in KOMUTLAR) + "\n", encoding="utf-8")
    KONTROL.write_text(kontrol_tablosu(KOMUTLAR, "Kullanıcının yazdığı komutlar"), encoding="utf-8")
    print(f"{len(KOMUTLAR)} komut -> {CIKTI.relative_to(KOK)}, {KONTROL.relative_to(KOK)}")
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main())
