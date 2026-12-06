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


# Sıralama ve "ilk N" bir işlem türü DEĞİLDİR: her işlemle birlikte `siralama` alanıyla ifade edilir.
# ("En çok satış yapılan 5 şehir" = islem: toplam + siralama: {azalan, 5}). Böylece her komutun tek doğru planı olur.

# yil== / ay==   : tarih sütununun yılı / ayı (1-12). Sayısal yıl sütununda yil== düz eşitliktir.
# ay_in          : tarih sütununun ayı listede (tüm yıllar): "ocak-mart arası" [1, 2, 3], "ilk yarı" [1..6]
# yil_in         : tarih sütununun yılı listede: "2022 ve 2024'te" [2022, 2024] (iki yil== hiçbir satıra uymaz)
# arasi          : [alt, üst], iki uç dahil
# son_n_gun/ay   : verideki SON tarihe göre son N gün / ay (bugüne göre değil)
# not in         : değer listede değil ("Mocha ve Çay dışındaki"); boş değerler koşulu sağlamaz
# dolu           : değer boş değil (deger kullanılmaz): "işten ayrılan çalışanlar" -> ayrılış tarihi dolu
FILTRE_OPLARI = {"==", "!=", ">", ">=", "<", "<=", "in", "not in", "arasi", "yil==", "ay==", "ay_in", "yil_in",
                 "son_n_gun", "son_n_ay", "dolu"}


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


@dataclass
class Siralama:
    yon: str = "azalan"  # "artan" | "azalan"
    n: int | None = None

    def __post_init__(self) -> None:
        if self.yon not in ("artan", "azalan"):
            raise ValueError(f"Geçersiz sıralama yönü: {self.yon!r}")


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

    def __post_init__(self) -> None:
        # Yapısal kontrol; anlamsal kontroller nlu/validator.py'de.
        if self.islem is Islem.ILISKI and not (self.olcu and self.olcu2):
            raise ValueError("'iliski' işlemi için 'olcu' ve 'olcu2' birlikte verilmelidir")

    # --- dönüştürme -------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["islem"] = self.islem.value
        d["grafik"] = self.grafik.value if self.grafik else None
        if self.zaman:
            d["zaman"]["periyot"] = self.zaman.periyot.value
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
        )

    @classmethod
    def from_json(cls, s: str) -> "AnalizPlani":
        return cls.from_dict(json.loads(s))
