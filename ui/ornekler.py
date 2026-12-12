"""Yan paneldeki örnek komutlar: sütun rollerinden şablonla (model kullanılmaz)."""
from __future__ import annotations

from data.profiler import VeriProfili
from nlu.roles import Rol, SutunRolu

PERIYOT_GORE = {"gun": "günlere", "hafta": "haftalara", "ay": "aylara", "ceyrek": "çeyreklere", "yil": "yıllara"}


def ornek_komutlar(profil: VeriProfili, roller: dict[str, SutunRolu], n: int = 3) -> list[str]:
    """En çok n örnek komut. Sırayla: kategori bazında ölçü ("Bölge bazında toplam Satış Adedi"; ek gerekmez),
    zamana göre ölçü (yoksa kategoriye göre kayıt sayısı), iki ölçünün ilişkisi (yoksa ölçünün dağılımı). Yoğun
    ölçüde (fiyat, puan, yaş) toplam yerine ortalama.
    Şablonlar geliştirme tablolarında kurallarla denendi. "İlk N" kalıbı kullanılmaz: adında sayı geçen sütunda
    ("Tüketim (m3)") kurallar o sayıyı N sanıyor."""
    olculer = [ad for ad, r in roller.items() if r.ana is Rol.OLCU]
    kategoriler = [ad for ad, r in roller.items() if r.ana is Rol.BOYUT]
    tarihler = [ad for ad, r in roller.items() if r.ana is Rol.ZAMAN and profil.sutunlar[ad].tip == "tarih"]

    def hesap(o: str) -> str:
        return "ortalama" if roller[o].yogun else "toplam"

    komutlar = []
    if olculer and kategoriler:
        komutlar.append(f"{kategoriler[0]} bazında {hesap(olculer[0])} {olculer[0]}")
    if olculer and tarihler:
        per = profil.sutunlar[tarihler[0]].istatistik.get("onerilen_periyot", "ay")
        komutlar.append(f"{PERIYOT_GORE.get(per, 'aylara')} göre {hesap(olculer[0])} {olculer[0]}")
    elif kategoriler:
        komutlar.append(f"her {kategoriler[-1]} için kaç kayıt var")
    if len(olculer) >= 2:
        komutlar.append(f"{olculer[0]} ile {olculer[1]} arasındaki ilişki")
    elif olculer:
        komutlar.append(f"{olculer[0]} sütununun dağılımı")
    if len(komutlar) < n and kategoriler:
        komutlar.append(f"{kategoriler[0]} sütununun dağılımı")
    if len(komutlar) < n and kategoriler and f"her {kategoriler[0]} için kaç kayıt var" not in komutlar:
        komutlar.append(f"her {kategoriler[0]} için kaç kayıt var")
    return komutlar[:n]
