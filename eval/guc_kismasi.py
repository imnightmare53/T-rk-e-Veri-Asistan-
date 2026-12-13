"""Bilge sürecinin Windows güç kısmasını (EcoQoS, "yürütme hızı kısması") açıkça kapatır ve geri okuyarak doğrular
(kullanıcı kararı 2026-12-13, K2'den sonra; DONDURMA.md, "Dondurma-5: Bilge sürecinin güç kısması kapalı").

Neden: ölçüm betiği Bilge sunucusunu kendi penceresi olmayan bir alt süreç olarak başlatır; Windows böyle bir süreci
arka plan işi sayıp kısabilir. Aynı sunucuda, aynı 20 ifadeyle (K2'den sonraki inceleme): Windows'a bırakıldığında
ortanca 585 / 561 ms, kısma zorla kapatıldığında 214 / 188 ms (gidiş-dönüşte, sunucu kendi konsolundayken 187 ms),
zorla açıldığında 1052 ms.

Bu bir KAPIDIR: ayar uygulanamaz ya da geri okunduğunda kapalı görünmezse ölçüm başlamaz
(eval/taze5_olcum.py: başlangıç kontrolünde örnek bir alt süreçle, deneme hakkı yanmadan; ölçümde Bilge süreci
açıldığı anda, yüklemeden önce).

Windows API: SetProcessInformation / GetProcessInformation, ProcessPowerThrottling (4),
PROCESS_POWER_THROTTLING_STATE {Version 1, ControlMask, StateMask}; ControlMask'te EXECUTION_SPEED (0x1) biti açık ve
StateMask'te kapalı = "bu süreçte kısma kapalı" (Windows'un sezgisi devre dışı). Yönetici yetkisi gerekmez (kendi alt
sürecimiz). Yalnız standart kütüphane.
"""
from __future__ import annotations

import ctypes
import os
from typing import Any

PROCESS_POWER_THROTTLING = 4                  # PROCESS_INFORMATION_CLASS.ProcessPowerThrottling
EXECUTION_SPEED = 0x1                         # PROCESS_POWER_THROTTLING_EXECUTION_SPEED
SURUM = 1                                     # PROCESS_POWER_THROTTLING_CURRENT_VERSION
_ERISIM = 0x0200 | 0x0400                     # PROCESS_SET_INFORMATION | PROCESS_QUERY_INFORMATION


class _Durum(ctypes.Structure):
    _fields_ = [("Version", ctypes.c_ulong), ("ControlMask", ctypes.c_ulong), ("StateMask", ctypes.c_ulong)]


def _k32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    k.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    for ad in ("SetProcessInformation", "GetProcessInformation"):
        getattr(k, ad).argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
    return k


def kapali_mi(control: int | None, state: int | None) -> bool:
    return control is not None and bool(control & EXECUTION_SPEED) and not (state & EXECUTION_SPEED)


def kismayi_kapat(pid: int) -> dict[str, Any]:
    """{"pid", "uygulandi", "control", "state", "dogrulandi", "hata"}. dogrulandi: geri okunan durum "kapalı"."""
    d: dict[str, Any] = {"pid": pid, "uygulandi": False, "control": None, "state": None, "dogrulandi": False,
                         "hata": None}
    if os.name != "nt":
        d["hata"] = "Windows değil"
        return d
    k = _k32()
    h = k.OpenProcess(_ERISIM, False, pid)
    if not h:
        d["hata"] = f"OpenProcess başarısız (hata {ctypes.get_last_error()})"
        return d
    try:
        s = _Durum(SURUM, EXECUTION_SPEED, 0)
        d["uygulandi"] = bool(k.SetProcessInformation(h, PROCESS_POWER_THROTTLING, ctypes.byref(s), ctypes.sizeof(s)))
        if not d["uygulandi"]:
            d["hata"] = f"SetProcessInformation başarısız (hata {ctypes.get_last_error()})"
        okunan = durum_oku_tutamac(k, h)
        d.update(okunan)
        d["dogrulandi"] = d["uygulandi"] and kapali_mi(d["control"], d["state"])
        if d["uygulandi"] and not d["dogrulandi"] and d["hata"] is None:
            d["hata"] = "geri okunan durum kapalı değil"
    finally:
        k.CloseHandle(h)
    return d


def durum_oku_tutamac(k, h) -> dict[str, Any]:
    s = _Durum(SURUM, 0, 0)
    if not k.GetProcessInformation(h, PROCESS_POWER_THROTTLING, ctypes.byref(s), ctypes.sizeof(s)):
        return {"control": None, "state": None, "hata": f"GetProcessInformation başarısız (hata {ctypes.get_last_error()})"}
    return {"control": s.ControlMask, "state": s.StateMask}


def durum_oku(pid: int) -> dict[str, Any]:
    """Yalnız okur: {"pid", "control", "state", "kapali", "hata"}."""
    d: dict[str, Any] = {"pid": pid, "control": None, "state": None, "kapali": False, "hata": None}
    if os.name != "nt":
        d["hata"] = "Windows değil"
        return d
    k = _k32()
    h = k.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        d["hata"] = f"OpenProcess başarısız (hata {ctypes.get_last_error()})"
        return d
    try:
        d.update(durum_oku_tutamac(k, h))
    finally:
        k.CloseHandle(h)
    d["kapali"] = kapali_mi(d["control"], d["state"])
    return d


class _Surec32(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong), ("th32ProcessID", ctypes.c_ulong),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", ctypes.c_ulong), ("cntThreads", ctypes.c_ulong),
                ("th32ParentProcessID", ctypes.c_ulong), ("pcPriClassBase", ctypes.c_long), ("dwFlags", ctypes.c_ulong),
                ("szExeFile", ctypes.c_wchar * 260)]


def alt_surecler(pid: int) -> list[int]:
    """pid'in bütün torunları (Toolhelp32 anlık görüntüsü). Bat dosyası (cmd) ve venv'in python.exe'si asıl
    sunucuyu alt süreç olarak başlatır: kısma, sunucunun kendisine uygulanmalı."""
    if os.name != "nt":
        return []
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k.CreateToolhelp32Snapshot.argtypes = [ctypes.c_ulong, ctypes.c_ulong]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    h = k.CreateToolhelp32Snapshot(0x2, 0)              # TH32CS_SNAPPROCESS
    if not h or h == ctypes.c_void_p(-1).value:
        return []
    ebeveyn: dict[int, list[int]] = {}
    try:
        e = _Surec32()
        e.dwSize = ctypes.sizeof(e)
        ok = k.Process32FirstW(h, ctypes.byref(e))
        while ok:
            ebeveyn.setdefault(e.th32ParentProcessID, []).append(e.th32ProcessID)
            ok = k.Process32NextW(h, ctypes.byref(e))
    finally:
        k.CloseHandle(h)
    sonuc, bekleyen = [], [pid]
    while bekleyen:
        for c in ebeveyn.get(bekleyen.pop(), []):
            if c not in sonuc and c != pid:
                sonuc.append(c)
                bekleyen.append(c)
    return sonuc


class AgacKismasi:
    """Bir süreç ağacında (başlatılan süreç + torunları) kısmayı kapatır; yeni doğan torunlara da uygular.
    Ölçüm betiği sunucu açılırken bunu her yoklamada çağırır (yüklemeden önce etkili olsun diye)."""

    def __init__(self, kok_pid: int, kapat=kismayi_kapat, torunlar=alt_surecler):
        self.kok_pid, self._kapat, self._torunlar = kok_pid, kapat, torunlar
        self.sonuclar: dict[int, dict[str, Any]] = {}

    def uygula(self) -> list[dict[str, Any]]:
        """Henüz uygulanmamış süreçlere uygular; başarısız olanları döner (kapanmış süreçler sayılmaz)."""
        hatali = []
        for pid in [self.kok_pid, *self._torunlar(self.kok_pid)]:
            if pid in self.sonuclar and self.sonuclar[pid]["dogrulandi"]:
                continue
            d = self._kapat(pid)
            self.sonuclar[pid] = d
            if not d["dogrulandi"] and "OpenProcess" not in (d.get("hata") or ""):
                hatali.append(d)
        return hatali


def satir(d: dict[str, Any], ne_zaman: str) -> str:
    ok = d.get("dogrulandi", d.get("kapali"))
    return (f"Bilge güç kısması ({ne_zaman}): pid {d.get('pid')}, ControlMask {d.get('control')}, StateMask "
            f"{d.get('state')}: {'kapalı (doğrulandı)' if ok else 'KAPATILAMADI'}"
            + (f" ({d['hata']})" if d.get("hata") and not ok else ""))
