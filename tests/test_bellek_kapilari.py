"""Dondurma-5 bellek kapıları (eval/bellek_kapilari.py): eşikler ve bugünkü raporların sayıları (2026-12-13)."""
import json

import pytest

from eval import bellek_kapilari as k

GUN = 1_765_000_000.0          # sabit bir "şimdi" (epoch sn)


def test_esiklerin_gerekcesi():
    assert round(k.TENSOR_MB, 2) == 4837.26                       # 1.268.058.112 × 4 bayt
    assert k.TENSOR_MB + k.KUTUPHANE_CK_MB == pytest.approx(5596.26) and k.E4_MB == 5500
    assert k.e5_formulu(8842, 4356, 570) == k.E5_GB == 17.5         # 2. gidiş-dönüşün açılış ölçümleri
    assert k.e5_formulu(6000, 1500, 450) == 12.0                    # eski E1 sanal formülünün testindeki sayılar


@pytest.mark.parametrize("ck, gecti", [(5660, True), (5663, True), (5792, True), (5814, True), (5500, True),
                                       (943, False), (5499, False), (4837, False)])
def test_e4_raporlardaki_sayilar(ck, gecti):
    """2. gidiş-dönüş (5660, 5792), bf16 raporu (5663, 5814) geçer; 1. gidiş-dönüş (943) kalır."""
    assert k.e4(ck, "x")["gecti"] is gecti


def test_e4_okunamazsa_kalir():
    assert not k.e4(None, "ölçüm sonunda")["gecti"]


@pytest.mark.parametrize("bos, e5, e6", [(21119, True, True), (7990, False, True), (1041, False, False),
                                         (17920, True, True), (17919, False, True), (2048, False, True)])
def test_sanal_kapilar(bos, e5, e6):
    """21119: bf16 raporu başlangıç; 7990: 2. gidiş-dönüş iki sunucu yüklü; 1041: 1. gidiş-dönüş."""
    sistem = {"sanal_bos": bos}
    assert k.e5(sistem)["gecti"] is e5 and k.e6(sistem)["gecti"] is e6
    assert not k.e5(None)["gecti"] and not k.e6(None)["gecti"]


def test_e3():
    assert k.e3(184.4)["gecti"] and k.e3(300.0)["gecti"] and not k.e3(300.1)["gecti"]
    s = k.e3(310, "E3-son", "ölçüm sonunda")
    assert s["ad"] == "E3-son" and "<= 300 ms: KALDI" in s["satir"]


def _kayit(tmp_path, zaman, acilis, gecti=True):
    yol = tmp_path / "e5.json"
    yol.write_text(json.dumps({"zaman": zaman, "zaman_metin": "t", "acilis": acilis, "sistem_mb": {"sanal_bos": 1},
                               "ortam_satirlari": ["Bilgi: Edge WebView (...)"],
                               "kapi": {"ad": "E5", "gecti": gecti, "satir": "E5 (...): ...: GEÇTİ"}}),
                   encoding="utf-8")
    return yol


def test_e5_kaydi_gecerli(tmp_path):
    yol = _kayit(tmp_path, GUN - 10 * 60, GUN - 3600)
    kayit, neden = k.e5_oku(yol, simdi=GUN, acilis=GUN - 3600 + 5)
    assert neden == ""
    gecti, satirlar = k.e5_rapor_satirlari(kayit, neden, simdi=GUN)
    assert gecti and "10 dk önce, aynı açılış" in satirlar[0] and any("WebView" in s for s in satirlar)


def test_e5_kaydi_gecersiz(tmp_path):
    assert "yok" in k.e5_oku(tmp_path / "yok.json", simdi=GUN, acilis=GUN)[1]
    yol = _kayit(tmp_path, GUN - 10 * 60, GUN - 3600)
    assert "bu açılışa ait değil" in k.e5_oku(yol, simdi=GUN, acilis=GUN - 600)[1]      # yeniden başlatılmış
    yol = _kayit(tmp_path, GUN - 31 * 60, GUN - 7200)
    assert "31 dk önce" in k.e5_oku(yol, simdi=GUN, acilis=GUN - 7200)[1]
    yol = _kayit(tmp_path, GUN - 60, GUN - 3600, gecti=False)
    kayit, neden = k.e5_oku(yol, simdi=GUN, acilis=GUN - 3600)
    assert neden == "" and k.e5_rapor_satirlari(kayit, neden, simdi=GUN)[0] is False
    gecti, satirlar = k.e5_rapor_satirlari(None, "E5 kaydı yok", simdi=GUN)
    assert not gecti and satirlar == ["E5: E5 kaydı yok: KALDI"]
