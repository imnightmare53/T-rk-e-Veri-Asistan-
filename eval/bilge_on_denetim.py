"""Bilge istek ön denetimi: K+Bilge satırının göndereceği /kodla isteklerini sunucu açılmadan, çevrimdışı denetler
(dondurma-5c, kullanıcı kararı 2026-12-14; taze_tur5 deneme 2 kimlik_gecersiz ile GEÇERSİZ olduktan sonra).

taze5_olcum'un başlangıç kontrollerinde, deneme hakkı sayılmadan ÖNCE çalışır; tutmazsa ÖLÇÜM BAŞLAMADI.

Nasıl: ölçümle AYNI kod yolu (eval.taze_tur.Olcum.calistirici(anlam=True), nlu.bilge_anlam.BilgeAnlam.tablo_icin ve
hazirla, nlu.column_matcher.eslestir) sunucusuz bir istemciyle (CevrimdisiIstemci) çalıştırılır. İstemci ürünün
BilgeIstemcisi'dir (zorunlu mod, kimlik ön kayıttan); yalnız ağ çağrısı (_gonder) değiştirilmiştir: gövde sunucunun
kendi istek çözücüsüne (nlu.bilge_sunucu.istek_coz → nlu.bilge_kurallari.istek_denetimi) verilir, kural tutmazsa
sunucunun 400'ü gibi hata olur, tutarsa sıfır vektör döner. Hiçbir ağ isteği yapılmaz (ne Bilge'ye ne Gemma'ya).

Denetlenen istekler:
  - tablo başına sütun isteği (kimlik, metin sayısı, metin uzunluğu): ölçümdekiyle birebir aynı istek;
  - ifade istekleri: sıfır vektörle hiçbir benzerlik eşiği geçmez, bu yüzden anlam katmanı her çözülemeyen dizi için
    önce dizinin tamamını, sonra 2-4 kelimelik BÜTÜN alt dizilerini sorar (eşleşmesiz dal: olası isteklerin en geniş
    kümesi). Eşleşme bulunan dalda katman ifadeyi zayıf eşleşmelerle genişletebilir; o metin de komutun kök
    biçimlerinden oluşan bir dizidir, bu yüzden her komut için bütün kelimelerin kök metni (üst sınır) ayrıca
    denetlenir: o sınırı geçmeyen hiçbir ifade metin_uzun olamaz, UTF-8'e çevrilebiliyorsa hiçbir parçası da
    çevrilemez olamaz;
  - E3 ısınma ifadeleri (geliştirme ayar kümesi; ölçümdeki kimliklerle).

Çıktı yalnız sayılardır (tablo başına metin sayısı, en uzun metin, kimlik uzunluğu; olası ifade isteği sayısı, en uzun
ifade, üst sınır; ısınma isteği sayısı). Tablo adı, sütun adı, komut ya da ifade yazılmaz. Diske bir şey yazılmaz
(önbellek, anlamlandırma, kayıt yok): tests/test_bilge_on_denetim.py bunu Python denetim kancasıyla (dosya yazma,
klasör, silme, ağ bağlantısı) gösterir.
"""
from __future__ import annotations

import base64
from datetime import date
from typing import Any

from nlu.bilge_istemci import BilgeHatasi, BilgeIstemcisi, BilgeModu, _IstekHatasi, _duz, beklenen_kimlik
from nlu.bilge_kurallari import EN_UZUN_KIMLIK, EN_UZUN_METIN, istek_denetimi


class CevrimdisiIstemci(BilgeIstemcisi):
    """Sunucusuz BilgeIstemcisi: /saglik ön kayıttaki kimliği verir; /kodla gövdesini sunucunun istek_coz'una verir
    (aynı kurallar), tutarsa sıfır vektör döndürür. İstekleri yalnız sayı olarak tutar."""

    def __init__(self, beklenen: dict[str, Any] | None = None):
        beklenen = beklenen if beklenen is not None else beklenen_kimlik()
        super().__init__(BilgeModu.ZORUNLU, adres="http://cevrimdisi.invalid", beklenen=beklenen)
        self._boyut = int(beklenen["boyut"])
        self._sifir = base64.b64encode(bytes(4 * self._boyut)).decode("ascii")
        self.istekler: list[dict[str, Any]] = []        # {"kimlik": str|None, "n": int, "en_uzun": int}
        self._no = 0

    def _gonder(self, yol: str, veri: bytes | None, zaman_asimi: float | None) -> dict[str, Any]:
        from nlu.bilge_sunucu import _Hata, istek_coz
        if yol == "/saglik":
            return {**self.beklenen, "durum": "hazir", "pid": 0, "baslangic": "cevrimdisi", "istek_sayisi": 0,
                    "hata_sayisi": 0, "gonderilemeyen_sayisi": 0}
        if yol != "/kodla":
            raise _IstekHatasi(f"çevrimdışı: {yol} yok")
        try:
            kimlik, metinler = istek_coz(veri or b"")
        except _Hata as h:
            raise _IstekHatasi(f"HTTP {h.kod} ({h.neden})")
        self._no += 1
        self.istekler.append({"kimlik": kimlik, "n": len(metinler), "en_uzun": max(len(m) for m in metinler)})
        return {"kimlik": kimlik, "istek_no": self._no, "boyut": self._boyut, "dtype": "float32",
                "vektorler_b64": [self._sifir] * len(metinler), "sure_ms": 0.0}


def _kok_metni(tokenler) -> str:
    """Komutun bütün kelimelerinin anlam katmanındaki biçimi (Bilge'de tablo boş: kök, kesmesiz), sırayla."""
    return _duz(" ".join(t.kok.replace("'", "") for t in tokenler))


def bilge_on_denetimi(orn, bugun: date, isinma_ifadeleri: list[str] | None = None,
                      isinma_etiketleri: tuple[tuple[str, int, int], ...] = (),
                      istemci: CevrimdisiIstemci | None = None) -> tuple[bool, list[str]]:
    """(geçti mi, içeriksiz satırlar). orn: ölçülecek komutlar (Ornek); isinma_ifadeleri + etiketleri: (etiket,
    baş, son) dilimleri, ölçümdeki E3 çağrılarıyla aynı kimliklerle. istemci: yalnız testler (ör. eşleşen dal)."""
    from eval.taze_tur import Olcum
    from nlu.bilge_anlam import BilgeAnlam
    from nlu.column_matcher import eslestir
    from nlu.normalizer import normalize

    ist = istemci if istemci is not None else CevrimdisiIstemci()
    satirlar: list[str] = []
    try:
        ist.baslat()
        olcum = Olcum(orn, None, bugun)
        ortak = BilgeAnlam(ist)
        olcum._anlam = ortak                       # ölçümdeki gibi (taze5_olcum.Taze5Olcum.kb_satiri)
        c = olcum.calistirici(anlam=True)
        tablolar = list(dict.fromkeys(o.veri for o in orn))
        for veri in tablolar:
            pl = c.planlayici(veri)
            pl.anlam = ortak.tablo_icin(veri, list(pl.sozluk.sutun_kelimeleri))
            pl.anlam.hazirla()
        tablo_istekleri = list(ist.istekler)
        for i, r in enumerate(tablo_istekleri, 1):
            satirlar.append(f"Bilge ön denetimi, tablo {i}: {r['n']} sütun metni, en uzun {r['en_uzun']} karakter, "
                            f"kimlik {len(r['kimlik'] or '')} karakter")
        bos = len(tablolar) - len(tablo_istekleri)
        if bos:
            satirlar.append(f"Bilge ön denetimi: {bos} tablonun gönderilecek sütun metni yok (istek gitmez)")

        n0 = len(ist.istekler)
        ust_sinir = 0
        ust_kodlanamayan = 0
        for o in orn:
            pl = c.planlayici(o.veri)
            t = normalize(o.komut, pl.sozluk).tokenler
            k = _kok_metni(t)
            ust_sinir = max(ust_sinir, len(k))
            try:
                k.encode("utf-8")
            except UnicodeEncodeError:
                ust_kodlanamayan += 1
            eslestir(t, pl.sozluk, pl.anlam)       # planlayıcının _planla'sındaki çağrı; sıfır vektör: eşleşmesiz dal
        ifade = ist.istekler[n0:]
        satirlar.append(f"Bilge ön denetimi, ifadeler (eşleşmesiz dal, en geniş küme): {len(ifade)} olası istek, en "
                        f"uzun {max((r['en_uzun'] for r in ifade), default=0)} karakter; üst sınır (komutun bütün "
                        f"kelimelerinin kök metni) en uzun {ust_sinir} karakter (sınır {EN_UZUN_METIN})")

        n1 = len(ist.istekler)
        for etiket, bas, son in isinma_etiketleri:
            for j, m in enumerate((isinma_ifadeleri or [])[bas:son]):
                ist.ifade_kodla(m, kimlik=f"{etiket}:{j}")
        if isinma_etiketleri:
            isn = ist.istekler[n1:]
            satirlar.append(f"Bilge ön denetimi, E3 ısınma: {len(isn)} istek, en uzun "
                            f"{max((r['en_uzun'] for r in isn), default=0)} karakter, kimlik en uzun "
                            f"{max((len(r['kimlik'] or '') for r in isn), default=0)} karakter")
    except BilgeHatasi as e:
        return False, satirlar + [f"Bilge ön denetimi KALDI: {e}"]
    except Exception as e:                         # noqa: BLE001 - ileti içerik taşıyabilir: yalnız tür
        return False, satirlar + [f"Bilge ön denetimi KALDI: beklenmeyen hata ({type(e).__name__})"]

    sorunlar = []
    if ust_sinir > EN_UZUN_METIN:
        sorunlar.append(f"bir komutun kök metni {ust_sinir} karakter (> {EN_UZUN_METIN}): eşleşme dalında "
                        "metin_uzun olabilir")
    if ust_kodlanamayan:
        sorunlar.append(f"{ust_kodlanamayan} komutun kök metni UTF-8'e çevrilemiyor")
    # İstemci her isteği göndermeden önce, sunucu çözücüsü de aldıktan sonra zaten denetledi; burada yine aynı
    # fonksiyonla, kayıtlı sayılar üzerinden (savunma: kimlik uzunluğu).
    if any(len(r["kimlik"] or "") > EN_UZUN_KIMLIK for r in ist.istekler):
        sorunlar.append("kimliği uzun istek var")
    if sorunlar:
        return False, satirlar + [f"Bilge ön denetimi KALDI: {s}" for s in sorunlar]
    satirlar.append(f"Bilge ön denetimi GEÇTİ: {len(ist.istekler)} istek, hepsi sunucunun kurallarıyla geçerli "
                    f"(istek_denetimi)")
    return True, satirlar


__all__ = ["CevrimdisiIstemci", "bilge_on_denetimi", "istek_denetimi"]
