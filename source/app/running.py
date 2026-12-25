# Is this game running, and (2017 late, 2018) talking to it while it runs.
import ctypes, importlib, math, os
from ctypes import wintypes as w

k = ctypes.WinDLL('kernel32', use_last_error=True); k.OpenProcess.restype = w.HANDLE; k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]; k.CloseHandle.argtypes = [w.HANDLE]
k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
psapi = ctypes.WinDLL('psapi'); psapi.EnumProcesses.argtypes = [ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]


def pid(client):
    """number of a program running from this game folder, or 0"""
    a = (w.DWORD * 8192)(); n = w.DWORD(); psapi.EnumProcesses(a, ctypes.sizeof(a), ctypes.byref(n)); base = os.path.normcase(os.path.realpath(client)) + os.sep
    for i in range(n.value // 4):
        h = k.OpenProcess(0x1000 | 0x100000, False, a[i])
        if not h: continue
        b = ctypes.create_unicode_buffer(1024); z = w.DWORD(1024); ok = k.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(z)); on = k.WaitForSingleObject(h, 0) == 0x102; k.CloseHandle(h)
        if ok and on and os.path.normcase(os.path.realpath(b.value)).startswith(base) and b.value.lower().endswith('.exe'): return a[i]
    return 0


SIGN = b'JorvikPlaceHorse'
POS, TURN, GET_POS, GET_TURN = 0x10C, 0x110, 0x12D, 0x111
OPEN = {}


def link(name, p):
    m = importlib.import_module(name); L = OPEN.get(p)
    if L and L.alive(): return L
    if SIGN not in m.SIGNS: m.SIGNS = (*m.SIGNS, SIGN)
    L = OPEN[p] = m.Link(p, SIGN); return L


def where(name, p):
    """-> place and turn of the player's horse"""
    L = link(name, p); j = L.job(); a = j.find('global/Horse'); j.unless(a); b = j.put(b'\0' * 16); c = j.put(b'\0' * 16); j.message(a, GET_POS, b); j.message(a, GET_TURN, c); r = j.run()
    if not r[0]: return None
    x, q = L.floats(b, 3), L.floats(c, 4)
    return (x, whole(q)) if any(x) else None


def whole(q):                                  # these games give a turn in degrees; the files want it as four numbers
    if q[3] or abs(sum(v * v for v in q) - 1) < .001: return tuple(q)
    a = math.radians(q[1]) / 2; return 0., math.sin(a), 0., math.cos(a)


def move(name, p, actor, pos, turn):
    L = link(name, p); j = L.job(); a = j.find('global/%s' % actor); j.unless(a); j.message(a, POS, j.floats(*pos)); j.message(a, TURN, j.floats(0, math.degrees(2 * math.atan2(turn[1], turn[3])), 0, 0)); return bool(j.run()[0])
