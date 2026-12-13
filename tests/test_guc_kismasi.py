"""Bilge sürecinin güç kısması (EcoQoS) kapısı (eval/guc_kismasi.py; kullanıcı kararı 2026-12-13)."""
import subprocess
import sys

import pytest

from eval import guc_kismasi as g

pencere = pytest.mark.skipif(sys.platform != "win32", reason="Windows")


@pytest.mark.parametrize("control, state, kapali", [(1, 0, True), (0, 0, False), (1, 1, False), (None, None, False),
                                                    (3, 2, True)])
def test_kapali_mi(control, state, kapali):
    assert g.kapali_mi(control, state) is kapali


@pencere
def test_gercek_surecte_kapat_ve_geri_oku():
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        assert g.durum_oku(p.pid)["kapali"] is False          # Windows'a bırakılmış (açık ayar yok)
        d = g.kismayi_kapat(p.pid)
        assert d["uygulandi"] and d["dogrulandi"] and (d["control"], d["state"]) == (1, 0)
        assert g.durum_oku(p.pid)["kapali"] is True
        assert "kapalı (doğrulandı)" in g.satir(d, "deneme")
    finally:
        p.kill()


@pencere
def test_olmayan_surec():
    d = g.kismayi_kapat(4_000_000)
    assert not d["dogrulandi"] and "OpenProcess" in d["hata"] and "KAPATILAMADI" in g.satir(d, "x")


@pencere
def test_alt_surecler_cmd_agaci():
    p = subprocess.Popen(["cmd", "/c", sys.executable, "-c", "import os, time; print(os.getpid(), flush=True); "
                          "time.sleep(30)"], stdout=subprocess.PIPE, text=True)
    try:
        gercek = int(p.stdout.readline())
        assert gercek in g.alt_surecler(p.pid)
        a = g.AgacKismasi(p.pid)
        assert a.uygula() == [] and a.sonuclar[gercek]["dogrulandi"]
    finally:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)


def test_agac_yeni_torunlara_uygular_kapanmis_sureci_saymaz():
    torun = [[], [5], [5, 6]]
    cagri = []

    def kapat(pid):
        cagri.append(pid)
        if pid == 6:
            return {"pid": 6, "dogrulandi": False, "hata": "OpenProcess başarısız (hata 87)"}   # kapanmış
        return {"pid": pid, "dogrulandi": True, "hata": None}

    a = g.AgacKismasi(1, kapat=kapat, torunlar=lambda p: torun.pop(0))
    assert a.uygula() == [] and a.uygula() == [] and a.uygula() == []
    assert cagri == [1, 5, 6]                                   # doğrulananlar yeniden denenmez


def test_agac_basarisizlik_doner():
    a = g.AgacKismasi(1, kapat=lambda p: {"pid": p, "dogrulandi": False, "hata": "SetProcessInformation başarısız"},
                      torunlar=lambda p: [])
    assert len(a.uygula()) == 1
