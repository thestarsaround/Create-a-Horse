# While the user is logged into their game, the app's window becomes a little window inside the game's window: it lies on top of the game,
# moves with it, stays within it, and can shrink to a round button. The game itself is not touched.
import ctypes, json, os, threading, time
from ctypes import wintypes as w, byref

import running, servers

user = ctypes.WinDLL('user32', use_last_error=True); k = running.k; gdi = ctypes.WinDLL('gdi32')
ENUM = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
for n, a, r in (('EnumWindows', [ENUM, w.LPARAM], w.BOOL), ('GetWindowThreadProcessId', [w.HWND, ctypes.POINTER(w.DWORD)], w.DWORD), ('IsWindowVisible', [w.HWND], w.BOOL), ('IsIconic', [w.HWND], w.BOOL), ('IsWindow', [w.HWND], w.BOOL), ('GetClientRect', [w.HWND, ctypes.POINTER(w.RECT)], w.BOOL),
                ('GetWindowRect', [w.HWND, ctypes.POINTER(w.RECT)], w.BOOL), ('ClientToScreen', [w.HWND, ctypes.POINTER(w.POINT)], w.BOOL), ('GetForegroundWindow', [], w.HWND), ('SetForegroundWindow', [w.HWND], w.BOOL), ('GetWindow', [w.HWND, ctypes.c_uint], w.HWND), ('GetAncestor', [w.HWND, ctypes.c_uint], w.HWND),
                ('SetWindowPos', [w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint], w.BOOL), ('ShowWindow', [w.HWND, ctypes.c_int], w.BOOL), ('GetWindowLongPtrW', [w.HWND, ctypes.c_int], ctypes.c_ssize_t), ('SetWindowLongPtrW', [w.HWND, ctypes.c_int, ctypes.c_ssize_t], ctypes.c_ssize_t),
                ('SetWindowRgn', [w.HWND, w.HANDLE, w.BOOL], ctypes.c_int), ('GetDpiForWindow', [w.HWND], ctypes.c_uint), ('PostMessageW', [w.HWND, ctypes.c_uint, w.WPARAM, w.LPARAM], w.BOOL), ('GetClassNameW', [w.HWND, w.LPWSTR, ctypes.c_int], ctypes.c_int)):
    f = getattr(user, n); f.argtypes, f.restype = a, r
gdi.CreateEllipticRgn.restype = w.HANDLE
FULL, MINI, BUBBLE = 0x00CF0000, 0x00CE0000 & ~0x00010000, -0x80000000      # kinds of window: normal, normal without the "bigger" button, bare
NOTOP, TOP = w.HWND(-2), w.HWND(-1); STILL = 0x13                          # neither moved, sized nor made active


def pids(clients):
    """{folder of a game: number of the program running from it}"""
    a = (w.DWORD * 8192)(); n = w.DWORD(); running.psapi.EnumProcesses(a, ctypes.sizeof(a), byref(n)); base = {os.path.normcase(os.path.realpath(c)) + os.sep: c for c in clients}; out = {}
    for i in range(n.value // 4):
        h = k.OpenProcess(0x1000 | 0x100000, False, a[i])
        if not h: continue
        b = ctypes.create_unicode_buffer(1024); z = w.DWORD(1024); ok = k.QueryFullProcessImageNameW(h, 0, b, byref(z)) and k.WaitForSingleObject(h, 0) == 0x102; k.CloseHandle(h)
        if ok: p = os.path.normcase(os.path.realpath(b.value)); out.update({c: a[i] for d, c in base.items() if p.startswith(d) and p.endswith('.exe')})
    return out


def started(pid):
    """when this program was started"""
    h = k.OpenProcess(0x1000, False, pid); T = [w.FILETIME() for _ in range(4)]
    if not h: return time.time()
    ok = k.GetProcessTimes(w.HANDLE(h), *(byref(t) for t in T)); k.CloseHandle(h); t = T[0]
    return ((t.dwHighDateTime << 32) + t.dwLowDateTime) / 1e7 - 11644473600 if ok else time.time()


def window_of(pid):
    """the game's own window: the biggest one of that program"""
    L = []
    def each(h, _):
        p = w.DWORD(); user.GetWindowThreadProcessId(h, byref(p))
        if p.value == pid and user.IsWindowVisible(h):
            c = ctypes.create_unicode_buffer(80); user.GetClassNameW(h, c, 80); r = w.RECT(); user.GetWindowRect(h, byref(r)); s = (r.right - r.left) * (r.bottom - r.top)
            if c.value != 'ConsoleWindowClass' and (s > 90000 or user.IsIconic(h)): L.append((s, h))
        return True
    user.EnumWindows(ENUM(each), 0); return max(L)[1] if L else None


def logged_in(client, since, seen):
    """has the player come into the world? The offline servers write down where the player is; without such a file the time since the window appeared has to do"""
    try: L = [f for f in servers._saves(client) if os.path.exists(f)]
    except Exception: L = []
    if any(os.path.getmtime(f) > since + 5 for f in L) and time.time() - seen > 8: return True
    return time.time() - seen > (240 if L else 60)


class InGame:
    """state: full, mini or bubble. A thread looks for the game; all changes to the window are made by the window's own timer"""
    def __init__(s, games, on, chosen):
        s.games, s.on, s.chosen = games, on, chosen; s.state = 'full'; s.found = None; s.want = None; s.done = set(); s.seen = {}; s.last = None; s.size = None; s.spot = None; s.top = None; s.hidden = False; s.told = None; s.typing = False; s.asked = False; s.shift = [0, 0]; threading.Thread(target=s.look, daemon=True).start()

    def look(s):
        while True:
            try:
                P = pids(s.games()); now = None
                for c, p in P.items():
                    h = window_of(p)
                    if not h: continue
                    t = s.seen.setdefault(p, (time.time(), started(p))); now = dict(client=c, pid=p, hwnd=h, ready=p in s.done or logged_in(c, t[1], t[0]))
                    if now['ready']: break
                if now and now['ready'] and now['pid'] not in s.done:
                    s.done.add(now['pid']); s.chosen(now['client'])
                    if s.on(): s.want = 'mini'
                s.found = now
            except Exception: pass
            time.sleep(1.5)

    def info(s): return dict(state=s.state, game=bool(s.found), ready=bool(s.found and s.found['ready']))

    def ask(s, what, dx=0, dy=0):
        if what == 'drag': s.shift[0] += dx; s.shift[1] += dy
        elif what == 'type': s.typing = bool(dx)
        elif what in ('mini', 'bubble', 'full') and (what == 'full' or s.found): s.want = what; s.asked = True

    def back(s):
        """a dialog of Windows was open: the game comes back to the front"""
        if s.state != 'full' and s.found: h = s.found['hwnd']; user.IsIconic(h) and user.ShowWindow(h, 9); user.SetForegroundWindow(h)

    def area(s):
        h = s.found and s.found['hwnd']
        if not h or not user.IsWindow(h) or user.IsIconic(h): return None
        r = w.RECT(); p = w.POINT(0, 0); user.GetClientRect(h, byref(r)); user.ClientToScreen(h, byref(p)); return (p.x, p.y, r.right, r.bottom) if r.right > 200 and r.bottom > 150 else None

    def tick(s, h, tell, zoom):
        """from the window's timer. h: our window; tell(text): runs a line of script in the page"""
        a = s.area()
        if s.state != 'full' and not s.found: s.want = 'full'
        if s.want and s.want != 'full' and not a:      # the game is in the taskbar, as one that fills the screen always is while another program is used
            if s.asked and s.found: user.ShowWindow(s.found['hwnd'], 9); user.SetForegroundWindow(s.found['hwnd']); s.asked = False
        elif s.want: s.change(h, s.want, a, zoom); s.want = None; s.told = None; s.asked = False
        if s.told != json.dumps(s.info()): s.told = json.dumps(s.info()); tell('window.CAH&&CAH.win&&CAH.win(%s)' % s.told)
        if s.state == 'full': return
        if not a:                              # the game is small in the taskbar: so are we
            if s.found and not s.hidden: user.ShowWindow(h, 0); s.hidden = True
            return
        if s.hidden: user.ShowWindow(h, 8); s.hidden = False
        r = w.RECT(); user.GetWindowRect(h, byref(r)); W, H = r.right - r.left, r.bottom - r.top; x, y = r.left, r.top
        if s.last and s.last != a:             # the game moved or has another size: the same place in it, near the same edge
            x, y = (a[i] + round((v - s.last[i]) * max(0, a[2 + i] - z) / max(1, s.last[2 + i] - z)) for i, v, z in ((0, x, W), (1, y, H)))
        x += s.shift[0]; y += s.shift[1]; s.shift = [0, 0]; s.last = a; W2, H2 = min(W, a[2]), min(H, a[3]); x = max(a[0], min(a[0] + a[2] - W2, x)); y = max(a[1], min(a[1] + a[3] - H2, y))
        if (x, y, W2, H2) != (r.left, r.top, W, H) and not user.GetAsyncKeyState(1) or (x, y) != (r.left, r.top) and s.state == 'bubble': user.SetWindowPos(h, None, x, y, W2, H2, 0x14)
        if s.state == 'bubble': s.spot = x - a[0], y - a[1]
        else: s.size = x - a[0], y - a[1], W2, H2
        f = user.GetForegroundWindow(); root = user.GetAncestor(f, 3) if f else None; p = w.DWORD(); user.GetWindowThreadProcessId(f, byref(p)); near = f == s.found['hwnd'] or root == h or f == h or p.value in (s.found['pid'], os.getpid())
        if near != s.top:
            s.top = near
            if near: user.SetWindowPos(h, TOP, 0, 0, 0, 0, STILL)
            else:                              # another program is in front: right above the game, not above that program
                user.SetWindowPos(h, NOTOP, 0, 0, 0, 0, STILL); q = user.GetWindow(s.found['hwnd'], 3); user.SetWindowPos(h, q if q and q != h else w.HWND(0), 0, 0, 0, 0, STILL)

    def change(s, h, to, a, zoom):
        if to == s.state or to != 'full' and not a: return
        d = (user.GetDpiForWindow(h) or 96) / 96; user.SetWindowRgn(h, None, True)
        if s.hidden: user.ShowWindow(h, 8); s.hidden = False
        if to == 'full':
            s.state = to; user.SetWindowPos(h, NOTOP, 0, 0, 0, 0, STILL); user.SetWindowLongPtrW(h, -16, FULL | 0x10000000); zoom(1); user.SetWindowPos(h, None, 60, 60, int(1300 * d), int(820 * d), 0x24); user.ShowWindow(h, 3); s.top = None; return
        if s.state == 'full': user.ShowWindow(h, 4)      # never made active: see through.py
        s.state = to; s.last = a; s.top = None
        if to == 'mini':
            W, H = min(int(470 * d), int(a[2] * .6)), min(int(660 * d), int(a[3] * .86)); x, y, W, H = s.size or (a[2] - W - int(14 * d), (a[3] - H) // 2, W, H); user.SetWindowLongPtrW(h, -16, MINI | 0x10000000); zoom(.8)
        else:
            W = H = int(58 * d); x, y = s.spot or (a[2] - W - int(16 * d), a[3] // 2 - H // 2); user.SetWindowLongPtrW(h, -16, (BUBBLE & 0xFFFFFFFF) | 0x10000000); zoom(1)
        user.SetWindowPos(h, TOP, a[0] + x, a[1] + y, W, H, 0x30)
        if to == 'bubble': user.SetWindowRgn(h, gdi.CreateEllipticRgn(0, 0, W + 1, H + 1), True)
