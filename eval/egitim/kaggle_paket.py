"""Kaggle'a yüklenecek gizli veri setinin klasörü + yüklemeden önce sızıntı denetimi (karar 2026-12-09).

    python -m eval.egitim.kaggle_paket --kaynak C:/Users/Tunahan/yerel_modeller/egitim/tam \
        --cikti C:/Users/Tunahan/yerel_modeller/egitim/kaggle_yukle

Klasöre dört dosya girer: lora_egit.py (projedeki), egitim.jsonl ve dogrulama.jsonl (kaynaktan), kod.zip (colab_paket
ile yeniden üretilir: güncel kod + yalnız doğrulama tabloları). Yanına yukleme_denetimi.json (özetler ve sayılar).
--adaptor KLASÖR verilirse (yeniden eğitim deneyi: L250) adapter_config.json, adapter_model.safetensors ve istem.json
l250/ altına kopyalanır; istemi kısa olmalı. Özetler alt klasörlerdeki dosyaları da kapsar (yol: l250/...).

Denetimler (biri tutmazsa klasör boşaltılır, çıkış 1):
  1. kod.zip'te adında kilitli/taze/tur1/kullanici geçen dosya yok; tablo olarak yalnız doğrulama tabloları var.
  2. Eğitim ve doğrulama tabloları: kilitliyle çakışma ihtiyatıyla çıkarılan tablolar (uretec.KILITLI_IHTIYAT) ve
     taze veri dosyalarının adları yok; doğrulamada müze yok.
  3. Taze veri dosyalarının (TAZE_KLASORU) içeriği kod.zip'teki hiçbir dosyayla aynı değil (sha256).
  4. Taze komut dosyalarındaki ve kilitli komut dosyasındaki hiçbir komut (küçük harf, boşluk sadeleştirilmiş)
     eğitim/doğrulama istemlerinde geçmiyor: tam komut eşleşmesi ve 12+ karakterlik satırların metin içinde aranması.
     Taze ve kilitli dosyalar yalnız bu karşılaştırma için okunur; ekrana ve rapora YALNIZ SAYI yazılır.
Kaggle yüklenen zip'i açar (2026-12-09): rapordaki kod_icerik (zip içi yol -> sha256) defterin açılmış klasörü
dosya dosya denetlemesi içindir.
  5. İstem: bütün örneklerin sistem iletisi kısa istem (nlu/yerel_model.KISA_SISTEM).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

from eval.egitim.colab_paket import KOK, YASAK, dosyalar
from eval.egitim.uretec import KILITLI_IHTIYAT
from eval.taze_klasoru import KILITLI_KLASORU, SONUC_KLASORU, TAZE_KLASORU, VERI_UZANTILARI

KOMUT = re.compile(r"^Komut: (.*)$", re.M)
EN_KISA_PARCA = 12


def sade(m: str) -> str:
    return " ".join(m.casefold().split())


def sha(yol: Path | bytes) -> str:
    return hashlib.sha256(yol if isinstance(yol, bytes) else yol.read_bytes()).hexdigest()


def satirlar(yol: Path) -> list[dict]:
    return [json.loads(s) for s in yol.read_text(encoding="utf-8").splitlines() if s.strip()]


def gizli_komutlar(taze: Path = TAZE_KLASORU, kilitli: Path = KILITLI_KLASORU) -> tuple[set[str], int]:
    """(sadeleştirilmiş komutlar, okunan dosya sayısı). Taze: taze_*.jsonl'lerin "komut" alanı (yorum satırları
    atlanır); kilitli: kilitli klasöründeki .txt dosyalarının boş olmayan satırları. İçerik döndürülür, yazılmaz."""
    komutlar, n = set(), 0
    if taze.is_dir():
        for p in taze.rglob("taze_*.jsonl"):
            if SONUC_KLASORU in p.parents:
                continue
            n += 1
            for s in p.read_text(encoding="utf-8").splitlines():
                s = s.strip()
                if s.startswith("{"):
                    k = json.loads(s).get("komut")
                    if k:
                        komutlar.add(sade(k))
    if kilitli.is_dir():
        for p in kilitli.glob("*.txt"):
            if "sutun" in p.name:                       # sütun başvurusu komut değil
                continue
            n += 1
            for s in p.read_text(encoding="utf-8").splitlines():
                komutlar |= parcalar(s)
    return komutlar, n


def parcalar(satir: str) -> set[str]:
    """Biçimi bilinmeyen satırdan adaylar: bütün satır, baştaki numara/imi atılmış hâli, | ; sekme ile ayrılan
    parçalar (kilitli dosyanın düzenine bakılmadan)."""
    adaylar = {satir, re.sub(r"^\s*[\d]+[.)\-:]?\s*|^\s*[-*•]\s*", "", satir)}
    for a in list(adaylar):
        adaylar |= set(re.split(r"[|;\t]", a))
    return {sade(a) for a in adaylar if a.strip()}


def taze_veri_dosyalari(taze: Path = TAZE_KLASORU) -> list[Path]:
    if not taze.is_dir():
        return []
    return [p for p in taze.rglob("*") if p.is_file() and p.suffix.lower() in VERI_UZANTILARI
            and KILITLI_KLASORU not in p.parents and SONUC_KLASORU not in p.parents]


def denetle(egitim: list[dict], dogrulama: list[dict], zip_yolu: Path, kisa_sistem: str,
            gizli: set[str], taze_veri: list[Path]) -> tuple[dict, list[str]]:
    """(sayılar, hatalar). Hata metinlerinde komut içeriği yok."""
    hatalar, sayi = [], {}
    # 1. kod.zip
    with zipfile.ZipFile(zip_yolu) as z:
        adlar = z.namelist()
        icerik = {ad: sha(z.read(ad)) for ad in adlar}
    yasak = [a for a in adlar if any(y in a.lower() for y in YASAK)]
    dog_tablolari = {d["veri"] for d in dogrulama}
    zip_tablolari = {a.split("eval/datasets/", 1)[1] for a in adlar if a.startswith("eval/datasets/")}
    sayi["zip_dosya"] = len(adlar)
    sayi["kod_icerik"] = {ad: o for ad, o in icerik.items() if not ad.endswith("/")}   # Kaggle zip'i açar
    sayi["zip_tablolari"] = sorted(zip_tablolari)
    if yasak:
        hatalar.append(f"kod.zip'te yasak adlı {len(yasak)} dosya")
    if not zip_tablolari <= dog_tablolari:
        hatalar.append(f"kod.zip'te doğrulama dışı tablo: {sorted(zip_tablolari - dog_tablolari)}")
    # 2. tablolar
    tablolar = {Path(d["veri"]).name for d in egitim} | {Path(d["veri"]).name for d in dogrulama}
    taze_adlari = {p.name for p in taze_veri}
    ihtiyat = sorted(t for t in tablolar if any(Path(t).stem == k for k in KILITLI_IHTIYAT))
    sayi["egitim_tablolari"] = sorted({Path(d["veri"]).name for d in egitim})
    sayi["dogrulama_tablolari"] = sorted({Path(d["veri"]).name for d in dogrulama})
    if ihtiyat:
        hatalar.append(f"kilitli ihtiyatıyla çıkarılan tablo var: {ihtiyat}")
    if tablolar & taze_adlari:
        hatalar.append(f"taze veri dosyası adıyla aynı tablo: {len(tablolar & taze_adlari)}")
    if any("muze" in Path(d["veri"]).name for d in dogrulama):
        hatalar.append("doğrulamada müze tablosu var")
    # 3. taze veri içeriği
    taze_ozet = {sha(p) for p in taze_veri}
    ayni = sum(o in taze_ozet for o in icerik.values())
    sayi["taze_veri_dosyasi"], sayi["zip_taze_ayni_icerik"] = len(taze_veri), ayni
    if ayni:
        hatalar.append(f"kod.zip'te taze veri dosyasıyla aynı içerikli {ayni} dosya")
    # 4. komutlar
    metinler, komutlar = [], set()
    for d in egitim + dogrulama:
        kullanici = " ".join(m["content"] for m in d["messages"] if m["role"] == "user")
        metinler.append(sade(kullanici))
        komutlar |= {sade(k) for k in KOMUT.findall(kullanici)}
        if d.get("komut"):
            komutlar.add(sade(d["komut"]))
    hepsi = "\n".join(metinler)
    tam = len(gizli & komutlar)
    parca = sum(1 for g in gizli if len(g) >= EN_KISA_PARCA and g in hepsi)
    sayi["gizli_komut"], sayi["tam_eslesme"], sayi["metin_icinde"] = len(gizli), tam, parca
    if tam or parca:
        hatalar.append(f"taze/kilitli komut eğitim verisinde: tam {tam}, metin içinde {parca} (içerik yazılmadı)")
    # 5. istem
    sistem = [d["messages"][0]["content"] if d["messages"][0]["role"] == "system" else None
              for d in egitim + dogrulama]
    kisa_degil = sum(s != kisa_sistem for s in sistem)
    sayi["kisa_istem_degil"] = kisa_degil
    if kisa_degil:
        hatalar.append(f"kısa istemle olmayan {kisa_degil} örnek")
    return sayi, hatalar


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kaynak", type=Path, required=True, help="egitim.jsonl ve dogrulama.jsonl'in klasörü")
    p.add_argument("--cikti", type=Path, required=True, help="Kaggle'a yüklenecek klasör (proje dışında)")
    p.add_argument("--adaptor", type=Path, default=None, help="yalnız doğrulamayla ölçülecek adaptör (l250/ olarak)")
    a = p.parse_args(argv)
    if KOK in a.cikti.resolve().parents:
        print("Çıktı klasörü proje dışında olmalı.", file=sys.stderr)
        return 2
    from nlu.yerel_model import KISA_SISTEM
    if a.cikti.exists():
        shutil.rmtree(a.cikti)
    a.cikti.mkdir(parents=True)
    for ad in ("egitim.jsonl", "dogrulama.jsonl"):
        shutil.copy2(a.kaynak / ad, a.cikti / ad)
    shutil.copy2(KOK / "eval/egitim/lora_egit.py", a.cikti / "lora_egit.py")
    if a.adaptor:
        (a.cikti / "l250").mkdir()
        for ad in ("adapter_config.json", "adapter_model.safetensors", "istem.json"):
            shutil.copy2(a.adaptor / ad, a.cikti / "l250" / ad)
    egitim, dogrulama = satirlar(a.cikti / "egitim.jsonl"), satirlar(a.cikti / "dogrulama.jsonl")
    with zipfile.ZipFile(a.cikti / "kod.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in dosyalar({d["veri"] for d in dogrulama}):
            z.write(f, f.relative_to(KOK).as_posix())
    gizli, n_gizli = gizli_komutlar()
    sayi, hatalar = denetle(egitim, dogrulama, a.cikti / "kod.zip", KISA_SISTEM, gizli, taze_veri_dosyalari())
    sayi["gizli_dosya"] = n_gizli
    sayi["egitim_ornek"], sayi["dogrulama_ornek"] = len(egitim), len(dogrulama)
    if a.adaptor and json.loads((a.cikti / "l250" / "istem.json").read_text(encoding="utf-8"))["istem"] != "kisa":
        hatalar.append("adaptör kısa istemle eğitilmemiş")
    if n_gizli == 0:
        hatalar.append(f"taze/kilitli komut dosyası bulunamadı ({TAZE_KLASORU}): denetim yapılamadı")
    for k, v in sayi.items():
        if k != "kod_icerik":
            print(f"{k:22} {v}")
    if hatalar:
        shutil.rmtree(a.cikti)
        print("\nYÜKLEME YOK, klasör silindi:\n- " + "\n- ".join(hatalar))
        return 1
    rapor = {"dosyalar": {f.relative_to(a.cikti).as_posix(): sha(f) for f in sorted(a.cikti.rglob("*")) if f.is_file()},
             "istem": "kisa", "adaptor": str(a.adaptor) if a.adaptor else None, **sayi}
    (a.cikti / "yukleme_denetimi.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nTAMAM: {a.cikti} içindeki {len(rapor['dosyalar']) + 1} dosya (alt klasörler dahil) Kaggle'a yüklenebilir.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
