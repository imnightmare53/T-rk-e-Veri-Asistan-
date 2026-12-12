"""Yükleme ve sütun onayı ekranının arayüz dışı yardımcıları.

- Tablo ölçümdeki yolla okunur: data.loader.yukle -> data.reshape.duzenle -> data.profiler.profille.
- Roller ve belirsiz işaretleri nlu/roles.py'den gelir (rolleri_belirle).
- Kullanıcının rol kararları repo dışında saklanır: ~/.turkce_veri_asistani/rol_kararlari.json
  ({dosya SHA256: {sütun: {"rol": ..., "kaynak": "soru" | "kullanici"}}}). TVA_UYGULAMA_KLASORU ile değişir.
  Bu dosyada tablo değeri yoktur: yalnız dosya özeti, sütun adı ve rol. Yüklenen tablonun kopyası saklanmaz.
- P5'e yalnız otomatik rolden FARKLI kararlar gider (rol_uzerine_yaz); hiçbir rol değişmezse sözlük boştur ve
  sistem dondurma-4 ile aynı davranır.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from data.loader import YuklemeSonucu, yukle
from data.profiler import SutunProfili, VeriProfili, profille
from data.reshape import duzenle
from nlu.roles import Rol, SutunRolu, rolleri_belirle
from ui import bicim

ROLLER = ("olcu", "kategori", "zaman", "kimlik")
ROL_ADI = {"olcu": "ölçü", "kategori": "kategori", "zaman": "zaman", "kimlik": "kimlik"}
ADDAN_ROL = {v: k for k, v in ROL_ADI.items()}
ROL_ACIKLAMASI = {
    "olcu": "toplanır ve ortalaması alınır",
    "kategori": "gruplamada kullanılır",
    "zaman": "tarih ve dönemdir",
    "kimlik": "tek bir kaydı belirtir, toplanmaz",
}
KAYNAK_ADI = {"otomatik": "otomatik", "soru": "soru", "kullanici": "kullanıcı"}
KAYNAK_ADDAN = {v: k for k, v in KAYNAK_ADI.items()}
_ICTEN = {Rol.OLCU: "olcu", Rol.BOYUT: "kategori", Rol.ZAMAN: "zaman", Rol.KIMLIK: "kimlik"}
BASKA = "baska"                                  # belirsiz soruda "başka bir şey, tablodan seçeceğim"


def uygulama_klasoru() -> Path:
    return Path(os.environ.get("TVA_UYGULAMA_KLASORU", Path.home() / ".turkce_veri_asistani"))


# --- tablo -------------------------------------------------------------------------------------------------
@dataclass
class YuklenenTablo:
    ad: str
    sha256: str
    yukleme: YuklemeSonucu
    profil: VeriProfili
    roller: dict[str, SutunRolu]                 # otomatik roller (nlu/roles.py)

    @property
    def df(self) -> pd.DataFrame:
        return self.profil.df

    @property
    def belirsizler(self) -> list[str]:
        return [ad for ad, r in self.roller.items() if r.belirsiz]


def ozet_sha256(icerik: bytes) -> str:
    return hashlib.sha256(icerik).hexdigest()


def tablo_yukle(ad: str, icerik: bytes) -> YuklenenTablo:
    """Yüklenen dosyayı ölçümdeki yükleyiciyle okur. Yükleyici dosya yolu ister: içerik geçici bir klasöre yazılır,
    okunur ve hemen silinir; tablonun kopyası diskte kalmaz. Okunamazsa data.loader.VeriOkumaHatasi yükselir."""
    sha = ozet_sha256(icerik)
    uzanti = Path(ad).suffix.lower() or ".csv"
    with tempfile.TemporaryDirectory(prefix="tva_") as gecici:
        yol = Path(gecici) / f"{sha[:16]}{uzanti}"
        yol.write_bytes(icerik)
        yukleme = yukle(yol)
    profil = profille(duzenle(yukleme.df).df)
    return YuklenenTablo(ad, sha, yukleme, profil, rolleri_belirle(profil.sutunlar))


def tablo_ozeti(t: YuklenenTablo) -> dict:
    """Ad, satır ve sütun sayısı, varsa tarih aralığı (ilk tarih sütunu)."""
    tarih = next((sp for sp in t.profil.sutunlar.values() if sp.tip == "tarih" and sp.istatistik.get("ilk") is not None),
                 None)
    return {
        "ad": t.ad,
        "satir": t.profil.satir_sayisi,
        "sutun": len(t.profil.sutunlar),
        "tarih_araligi": (f"{bicim.tarih(tarih.istatistik['ilk'])} – {bicim.tarih(tarih.istatistik['son'])}"
                          if tarih else None),
        "donem": bicim.donem(tarih.istatistik["ilk"], tarih.istatistik["son"]) if tarih else None,
    }


def etkin_roller(t: YuklenenTablo, kararlar: dict[str, dict]) -> dict[str, str]:
    """Sütun -> arayüz rolü (kullanıcı kararı, yoksa otomatik)."""
    return {ad: kararlar.get(ad, {}).get("rol") or arayuz_rolu(r) for ad, r in t.roller.items()}


def ozet_kutulari(t: YuklenenTablo, kararlar: dict[str, dict]) -> list[tuple[str, str]]:
    """Yan paneldeki 2×2 özet: (değer, etiket). Kayıt sayısı, varsa dönem, ilk iki ölçünün toplamı (yoğun
    ölçüde ortalaması)."""
    kutular = [(bicim.sayi(t.profil.satir_sayisi), "kayıt")]
    o = tablo_ozeti(t)
    if o["donem"]:
        kutular.append((o["donem"], "dönem"))
    roller = etkin_roller(t, kararlar)
    for ad in [a for a, r in roller.items() if r == "olcu" and t.profil.sutunlar[a].tip == "sayisal"][:2]:
        seri = pd.to_numeric(t.df[ad], errors="coerce")
        if t.roller[ad].yogun:
            kutular.append((bicim.sayi(seri.mean()), f"ortalama {ad}"))
        else:
            kutular.append((bicim.kisa_sayi(seri.sum()), f"toplam {ad}"))
    return kutular[:4]


# --- roller ------------------------------------------------------------------------------------------------
def arayuz_rolu(r: SutunRolu) -> str:
    return _ICTEN[r.ana]


def alternatif_rol(sp: SutunProfili, r: SutunRolu) -> str:
    """Belirsiz sütunda önerilen rolün yanında sorulacak ikinci rol (nlu/roles.py _belirsiz nedenlerine göre)."""
    simdi = arayuz_rolu(r)
    tam_0_23 = (sp.tip == "sayisal" and sp.istatistik.get("tam_sayi")
                and 0 <= (sp.istatistik.get("min") or 0) and (sp.istatistik.get("maks") or 99) <= 23)
    if simdi == "kimlik":
        return "kategori" if tam_0_23 else "olcu" if sp.tip == "sayisal" else "kategori"
    if simdi == "kategori":
        return "kimlik" if sp.tip == "metin" else "olcu"
    if simdi == "olcu":
        return "kategori"
    return "kategori"


def ornek_degerler(df: pd.DataFrame, ad: str, n: int = 3, duz: bool = False) -> str:
    """İlk n farklı (dolu) değer, Türkçe yazılışıyla. `duz`: sayılar ayırıcısız (kimlik, yıl: 202400001, 2015)."""
    degerler = pd.unique(df[ad].dropna())[:n]
    if duz and pd.api.types.is_numeric_dtype(df[ad]) and not pd.api.types.is_bool_dtype(df[ad]):
        return ", ".join(str(int(d)) if float(d).is_integer() else str(d) for d in degerler)
    return ", ".join(bicim.deger(d) for d in degerler)


def deger_araligi(sp: SutunProfili, df: pd.DataFrame) -> str:
    ist = sp.istatistik
    if sp.tip == "sayisal":
        tur = "tam sayı" if ist.get("tam_sayi") else "ondalıklı"
        return (f"değerler {bicim.sayi(ist.get('min'))} ile {bicim.sayi(ist.get('maks'))} arasında, {tur}, "
                f"{bicim.sayi(sp.benzersiz_sayi)} farklı değer")
    if sp.tip == "tarih":
        return f"tarihler {bicim.tarih(ist.get('ilk'))} ile {bicim.tarih(ist.get('son'))} arasında"
    return f"{bicim.sayi(sp.benzersiz_sayi)} farklı değer, örneğin {ornek_degerler(df, sp.ad)}"


def rol_hatasi(sp: SutunProfili, otomatik: SutunRolu, secilen: str) -> str | None:
    """Seçilen rol bu sütuna verilemiyorsa nedeni (nlu.secim.kullanici_rolleri ile aynı sınır)."""
    if secilen == "zaman" and sp.tip != "tarih" and otomatik.birim is None:
        return f"“{sp.ad}” tarih ya da yıl/ay sütunu değil; zaman rolü verilemez."
    if secilen == "olcu" and sp.tip not in ("sayisal", "mantiksal"):
        return f"“{sp.ad}” sayısal değil; ölçü rolü verilemez."
    return None


def rol_uzerine_yaz(t: YuklenenTablo, kararlar: dict[str, dict]) -> dict[str, str]:
    """P5'e gidecek sözlük: yalnız otomatik rolden farklı kararlar."""
    return {ad: k["rol"] for ad, k in kararlar.items()
            if ad in t.roller and k["rol"] != arayuz_rolu(t.roller[ad])}


# --- rol kararlarının saklanması ---------------------------------------------------------------------------
def kararlar_yolu() -> Path:
    return uygulama_klasoru() / "rol_kararlari.json"


def _hepsi(yol: Path) -> dict:
    if not yol.exists():
        return {}
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def kararlari_oku(sha256: str, yol: Path | None = None) -> dict[str, dict]:
    """{sütun: {"rol", "kaynak"}}; bu dosya için karar yoksa boş."""
    return dict(_hepsi(yol or kararlar_yolu()).get(sha256, {}))


def kararlari_yaz(sha256: str, kararlar: dict[str, dict], yol: Path | None = None) -> None:
    yol = yol or kararlar_yolu()
    hepsi = _hepsi(yol)
    hepsi[sha256] = {ad: {"rol": k["rol"], "kaynak": k["kaynak"]} for ad, k in kararlar.items()}
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".tmp")
    gecici.write_text(json.dumps(hepsi, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(yol)
