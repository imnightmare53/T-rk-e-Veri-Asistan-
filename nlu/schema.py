"""Analiz planı: komut anlama, yürütücü, grafik ve deneyler arasındaki ortak sözleşme.

Örnek:
    {
      "islem": "toplam",
      "olcu": "satis_tutari",
      "olcu2": null,
      "boyut": "bolge",
      "zaman": {"sutun": "tarih", "periyot": "ay"},
      "filtreler": [{"sutun": "tarih", "op": "yil==", "deger": 2024}],
      "siralama": {"yon": "azalan", "n": 5},
      "grafik": "sutun",
      "guven": 0.82,
      "uyarilar": []
    }

Alanlar:
    olcu   : ana sayısal sütun (dağılım grafiğinde Y ekseni)
    olcu2  : ikinci sayısal sütun; yalnızca "iliski" işleminde (dağılım grafiğinde X ekseni)
    boyut  : gruplama yapılan kategorik sütun
    siralama: sonucu değere göre sırala ve ilk n satırı al (her işlemle kullanılabilir)

Kapsam genişletmesi (karar 2026-12-08, K1-K5); yeni alanlar boşken to_dict()'e yazılmaz (eski planlar aynı kalır):
    ek_olculer: aynı işlemin uygulandığı diğer ölçüler ("ortalama vize ve final notu"): sonuçta ölçü başına bir
                sütun, sıralama ilk ölçüye (olcu) göre
    pay    : {"kosul": [...]} sonucu yüzde olarak verir (yalnız sayım ve toplam).
             kosul boş : her grubun toplamdaki payı ("bölgelerin satıştaki payı"; zaman + boyut varsa dönem içinde)
             kosul dolu: koşulu sağlayanların oranı ("SGK'lı hastaların oranı"): pay koşulu sağlayan satırlar,
                         payda bütün satırlar (filtreler ikisine de uygulanır)
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Islem(str, Enum):
    TOPLAM = "toplam"
    ORTALAMA = "ortalama"
    SAYIM = "sayim"
    MIN = "min"
    MAKS = "maks"
    DAGILIM = "dagilim"
    EGILIM = "egilim"
    LISTE = "liste"
    ILISKI = "iliski"      # iki ölçü arasındaki ilişki (olcu + olcu2)
    MEDYAN = "medyan"
    STD_SAPMA = "std_sapma"  # örneklem standart sapması (n-1)


class Grafik(str, Enum):
    SUTUN = "sutun"
    CIZGI = "cizgi"
    PASTA = "pasta"
    DAGILIM = "dagilim"
    HISTOGRAM = "histogram"
    TABLO = "tablo"
    SAYI = "sayi"


class Periyot(str, Enum):
    GUN = "gun"
    HAFTA = "hafta"
    AY = "ay"
    CEYREK = "ceyrek"
    YIL = "yil"
    # Döngüsel (yıllar birleşik): ayın adı, haftanın günü, günün saati. Sonuç zaman serisi değil, sıralı kategori.
    AY_ADI = "ay_adi"
    HAFTANIN_GUNU = "haftanin_gunu"
    SAAT = "saat"


DONGUSEL = {Periyot.AY_ADI, Periyot.HAFTANIN_GUNU, Periyot.SAAT}

# Sıralama ve "ilk N" bir işlem türü DEĞİLDİR: her işlemle birlikte `siralama` alanıyla ifade edilir.
# ("En çok satış yapılan 5 şehir" = islem: toplam + siralama: {azalan, 5}). Böylece her komutun tek doğru planı olur.

# yil== / ay==   : tarih sütununun yılı / ayı (1-12). Sayısal yıl sütununda yil== düz eşitliktir.
# ay_in          : tarih sütununun ayı listede (tüm yıllar): "ocak-mart arası" [1, 2, 3], "ilk yarı" [1..6]
# yil_in         : tarih sütununun yılı listede: "2022 ve 2024'te" [2022, 2024] (iki yil== hiçbir satıra uymaz)
# arasi          : [alt, üst], iki uç dahil
# son_n_gun/ay   : verideki SON tarihe göre son N gün / ay (bugüne göre değil)
# not in         : değer listede değil ("Mocha ve Çay dışındaki"); boş değerler koşulu sağlamaz
# dolu           : değer boş değil (deger kullanılmaz): "işten ayrılan çalışanlar" -> ayrılış tarihi dolu
# gun_in         : haftanın günü listede, 1 = Pazartesi ... 7 = Pazar: "hafta sonu" [6, 7], "hafta içi" [1..5]
# saat_arasi     : günün saati [alt, üst], iki uç dahil (0-23): "akşam 18'den sonra" [18, 23]; tarih sütununda
#                  gerçek saat bilgisi olmalı (hepsi 00:00 ise çalışmaz)
# icerir / icermez: metin değerinde geçiyor / geçmiyor (deger metin ya da liste = herhangi biri); Türkçe büyük-küçük
#                  harf kuralı ve Türkçe karaktersiz karşılaştırma (Grup 2 değer dizini ile aynı: ascii_katla)
FILTRE_OPLARI = {"==", "!=", ">", ">=", "<", "<=", "in", "not in", "arasi", "yil==", "ay==", "ay_in", "yil_in",
                 "son_n_gun", "son_n_ay", "dolu", "gun_in", "saat_arasi", "icerir", "icermez"}


@dataclass
class Zaman:
    sutun: str
    periyot: Periyot = Periyot.AY


@dataclass
class Filtre:
    sutun: str
    op: str
    deger: Any

    def __post_init__(self) -> None:
        if self.op not in FILTRE_OPLARI:
            raise ValueError(f"Geçersiz filtre operatörü: {self.op!r}")
        if self.op in ("ay==", "ay_in"):       # ay 1-12 (model ay_in'e yıl yazabiliyor: [2021, 2022])
            for a in (self.deger if isinstance(self.deger, (list, tuple)) else [self.deger]):
                try:
                    gecerli = 1 <= int(a) <= 12 and float(a) == int(a)
                except (TypeError, ValueError):
                    gecerli = False
                if not gecerli:
                    raise ValueError(f"Geçersiz ay: {a!r} ({self.op})")


@dataclass
class Siralama:
    yon: str = "azalan"  # "artan" | "azalan"
    n: int | None = None

    def __post_init__(self) -> None:
        if self.yon not in ("artan", "azalan"):
            raise ValueError(f"Geçersiz sıralama yönü: {self.yon!r}")


@dataclass
class Pay:
    kosul: list[Filtre] = field(default_factory=list)


@dataclass
class AnalizPlani:
    islem: Islem
    olcu: str | None = None
    olcu2: str | None = None
    boyut: str | None = None
    zaman: Zaman | None = None
    filtreler: list[Filtre] = field(default_factory=list)
    siralama: Siralama | None = None
    grafik: Grafik | None = None
    guven: float = 1.0
    uyarilar: list[str] = field(default_factory=list)
    ek_olculer: list[str] = field(default_factory=list)
    pay: Pay | None = None

    def __post_init__(self) -> None:
        # Yapısal kontrol; anlamsal kontroller nlu/validator.py'de.
        if self.islem is Islem.ILISKI and not (self.olcu and self.olcu2):
            raise ValueError("'iliski' işlemi için 'olcu' ve 'olcu2' birlikte verilmelidir")
        if self.ek_olculer and not self.olcu:
            raise ValueError("'ek_olculer' için önce 'olcu' verilmelidir")

    # --- dönüştürme -------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["islem"] = self.islem.value
        d["grafik"] = self.grafik.value if self.grafik else None
        if self.zaman:
            d["zaman"]["periyot"] = self.zaman.periyot.value
        if not self.ek_olculer:
            del d["ek_olculer"]
        if self.pay is None:
            del d["pay"]
        return d

    def to_json(self, **kwargs: Any) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, **kwargs)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AnalizPlani":
        zaman = d.get("zaman")
        siralama = d.get("siralama")
        return cls(
            islem=Islem(d["islem"]),
            olcu=d.get("olcu"),
            olcu2=d.get("olcu2"),
            boyut=d.get("boyut"),
            zaman=Zaman(zaman["sutun"], Periyot(zaman.get("periyot", "ay"))) if zaman else None,
            filtreler=[Filtre(**f) for f in d.get("filtreler", [])],
            siralama=Siralama(**siralama) if siralama else None,
            grafik=Grafik(d["grafik"]) if d.get("grafik") else None,
            guven=d.get("guven", 1.0),
            uyarilar=list(d.get("uyarilar", [])),
            ek_olculer=list(d.get("ek_olculer") or []),
            pay=Pay([Filtre(**f) for f in d["pay"].get("kosul") or []]) if d.get("pay") else None,
        )

    @classmethod
    def from_json(cls, s: str) -> "AnalizPlani":
        return cls.from_dict(json.loads(s))
