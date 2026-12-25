# While the app is a little window inside the game, it must never take over from the game: a game that fills the whole screen goes to the taskbar as
# soon as another window does. So the little window is of the kind that is never made active, its web page is switched off for the mouse, and what
# the user does with the mouse and types into a text field is handed to the page from here.
import collections, ctypes, time, unicodedata
from ctypes import wintypes as w, byref

user = ctypes.WinDLL('user32', use_last_error=True); kernel = ctypes.WinDLL('kernel32')
HOOK = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, w.WPARAM, w.LPARAM)
class KEY(ctypes.Structure): _fields_ = [('vk', w.DWORD), ('scan', w.DWORD), ('flags', w.DWORD), ('time', w.DWORD), ('extra', ctypes.c_size_t)]
for n, a, r in (('GetWindowLongPtrW', [w.HWND, ctypes.c_int], ctypes.c_ssize_t), ('SetWindowLongPtrW', [w.HWND, ctypes.c_int, ctypes.c_ssize_t], ctypes.c_ssize_t), ('GetWindow', [w.HWND, ctypes.c_uint], w.HWND), ('EnableWindow', [w.HWND, w.BOOL], w.BOOL), ('IsWindowEnabled', [w.HWND], w.BOOL),
                ('SetCapture', [w.HWND], w.HWND), ('GetCursorPos', [ctypes.POINTER(w.POINT)], w.BOOL), ('ScreenToClient', [w.HWND, ctypes.POINTER(w.POINT)], w.BOOL), ('GetWindowRect', [w.HWND, ctypes.POINTER(w.RECT)], w.BOOL), ('PostMessageW', [w.HWND, ctypes.c_uint, w.WPARAM, w.LPARAM], w.BOOL),
                ('SendMessageW', [w.HWND, ctypes.c_uint, w.WPARAM, w.LPARAM], ctypes.c_ssize_t), ('SetWindowPos', [w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint], w.BOOL), ('SetWindowsHookExW', [ctypes.c_int, HOOK, w.HINSTANCE, w.DWORD], w.HANDLE), ('UnhookWindowsHookEx', [w.HANDLE], w.BOOL),
                ('CallNextHookEx', [w.HANDLE, ctypes.c_int, w.WPARAM, w.LPARAM], ctypes.c_ssize_t), ('GetForegroundWindow', [], w.HWND), ('GetWindowThreadProcessId', [w.HWND, ctypes.POINTER(w.DWORD)], w.DWORD), ('GetKeyboardLayout', [w.DWORD], w.HANDLE), ('GetAsyncKeyState', [ctypes.c_int], ctypes.c_short),
                ('ToUnicodeEx', [ctypes.c_uint, ctypes.c_uint, ctypes.c_char_p, w.LPWSTR, ctypes.c_int, ctypes.c_uint, w.HANDLE], ctypes.c_int), ('TrackMouseEvent', [ctypes.c_void_p], w.BOOL), ('GetDpiForWindow', [w.HWND], ctypes.c_uint)):
    f = getattr(user, n); f.argtypes, f.restype = a, r
kernel.GetModuleHandleW.restype = w.HMODULE; kernel.GetModuleHandleW.argtypes = [w.LPCWSTR]
class LEAVE(ctypes.Structure): _fields_ = [('size', w.DWORD), ('flags', w.DWORD), ('h', w.HWND), ('time', w.DWORD)]
class TITLE(ctypes.Structure): _fields_ = [('size', w.DWORD), ('bar', w.RECT), ('state', w.DWORD * 6), ('at', w.RECT * 6)]      # where the buttons of a title bar are
QUIET, TYPED = 0x08000000, 0x8001                # a window that is never made active; our message "keys are waiting"
BUTTONS = {0x201: ('left', 1, 1), 0x202: ('left', 1, 0), 0x204: ('right', 2, 1), 0x205: ('right', 2, 0), 0x207: ('middle', 4, 1), 0x208: ('middle', 4, 0)}
MODS = {0x10, 0x11, 0x12, 0x14, 0x5B, 0x5C, 0x90, 0x91, *range(0xA0, 0xA6)}; DEAD = {'´': '\u0301', '`': '\u0300', '^': '\u0302', '¨': '\u0308', '~': '\u0303', '˚': '\u030a', '¸': '\u0327', 'ˇ': '\u030c'}
short = lambda v: ctypes.c_short(v & 0xFFFF).value
down = lambda k: user.GetAsyncKeyState(k) < 0


LAST = [None]


class Through:
    def __init__(s, h, send, ingame):
        LAST[0] = s; s.h, s.send, s.game = h, send, ingame; s.on = False; s.held = 0; s.hold = None; s.click = (0, 0, 0, 0); s.keys = collections.deque(); s.mine = set(); s.hook = None; s.dead = ''; s.typing = False; s.inside = False; s.zoom = 1; s.keep = HOOK(s.key)

    def children(s):
        c = user.GetWindow(s.h, 5)
        while c: yield c; c = user.GetWindow(c, 2)

    def tick(s):
        on = s.game.state != 'full'
        if on != s.on:
            s.on = on; x = user.GetWindowLongPtrW(s.h, -20); user.SetWindowLongPtrW(s.h, -20, x | QUIET if on else x & ~QUIET); s.send('Emulation.setFocusEmulationEnabled', {'enabled': on}); s.held = 0; s.hold = None
        for c in s.children():
            if bool(user.IsWindowEnabled(c)) == on: user.EnableWindow(c, not on)
        if s.game.typing and not s.typing: s.typing = True
        if s.typing:
            f = user.GetForegroundWindow(); p = w.POINT(); r = w.RECT(); user.GetCursorPos(byref(p)); user.GetWindowRect(s.h, byref(r)); out = down(1) and not s.held and not s.hold and not (r.left <= p.x < r.right and r.top <= p.y < r.bottom)
            if not on or not s.game.typing or out or s.game.state != 'mini' or not s.game.found or f not in (s.game.found['hwnd'], s.h): s.stop(on)
        if bool(s.hook) != s.typing:
            if s.typing: s.hook = user.SetWindowsHookExW(13, s.keep, kernel.GetModuleHandleW(None), 0); s.typing = bool(s.hook)
            else: user.UnhookWindowsHookEx(s.hook); s.hook = None; s.mine.clear(); s.keys.clear()

    def stop(s, tell=True):
        s.typing = s.game.typing = False
        if tell: s.send('Runtime.evaluate', {'expression': 'window.INGAME&&INGAME.leave()'})

    # ---- the mouse
    def mouse(s, kind, x, y, **k): d = (user.GetDpiForWindow(s.h) or 96) / 96 * s.zoom; s.send('Input.dispatchMouseEvent', dict(type=kind, x=x / d, y=y / d, modifiers=(2 if down(0x11) else 0) | (8 if down(0x10) else 0) | (1 if down(0x12) else 0), buttons=s.held, **k))

    def message(s, m, a, b):
        """a message of the window -> an answer, or None when it is not for us"""
        if m == TYPED: s.typed(); return 0
        if not s.on: return None
        if m == 0x0021: return 3                 # clicked: do not become active
        if s.hold: return s.moving(m)
        if m == 0x200:
            if not s.inside: s.inside = True; user.TrackMouseEvent(byref(LEAVE(ctypes.sizeof(LEAVE), 2, s.h, 0)))
            s.mouse('mouseMoved', short(b), short(b >> 16), button=next((n for n, v, _ in BUTTONS.values() if s.held & v), 'none')); return 0
        if m == 0x2A3: s.inside = False; s.held or s.mouse('mouseMoved', -5, -5); return 0
        if m in BUTTONS:
            n, v, press = BUTTONS[m]; x, y = short(b), short(b >> 16)
            if s.game.state == 'bubble':
                if m == 0x201: s.start('bubble')
                return 0
            if press:
                t, x0, y0, c = s.click; now = time.time(); c = c % 3 + 1 if now - t < .5 and abs(x - x0) + abs(y - y0) < 8 else 1; s.click = now, x, y, c; s.held |= v; user.SetCapture(s.h)
            else: s.held &= ~v; s.held or user.ReleaseCapture()
            s.mouse('mousePressed' if press else 'mouseReleased', x, y, button=n, clickCount=s.click[3]); return 0
        if m in (0x20A, 0x20E):
            p = w.POINT(short(b), short(b >> 16)); user.ScreenToClient(s.h, byref(p)); v = short(a >> 16); s.mouse('mouseWheel', p.x, p.y, deltaX=v if m == 0x20E else 0, deltaY=-v if m == 0x20A else 0); return 0
        if m == 0xA1: a in (2, 8, 20, *range(10, 18)) and s.start(a); return 0
        if m in (0xA2, 0xA3, 0xA4, 0xA5): return 0

    def start(s, what):                          # the title bar, an edge, a button of the title bar or the round button is held
        p = w.POINT(); r = w.RECT(); user.GetCursorPos(byref(p)); user.GetWindowRect(s.h, byref(r)); s.hold = what, p.x, p.y, (r.left, r.top, r.right, r.bottom); s.far = 0; user.SetCapture(s.h)

    def over(s, what, p):                       # let go on the same button? (Windows itself says "title bar" for all of it when asked at this moment)
        t = TITLE(ctypes.sizeof(TITLE)); user.SendMessageW(s.h, 0x33F, 0, ctypes.addressof(t)); b = t.at[2 if what == 8 else 5]
        return b.left <= p.x < b.right and b.top <= p.y < b.bottom if b.right > b.left else s.far < 12

    def moving(s, m):
        what, x0, y0, (l, t, r, b) = s.hold; p = w.POINT(); user.GetCursorPos(byref(p)); dx, dy = p.x - x0, p.y - y0; s.far = max(s.far, abs(dx) + abs(dy)); a = s.game.area()
        if m == 0x202 or m == 0x215:
            s.hold = None; user.ReleaseCapture()
            if m == 0x202 and what == 'bubble' and s.far < 6: s.game.ask('mini')
            if m == 0x202 and what in (8, 20) and s.over(what, p): s.game.ask('bubble') if what == 8 else user.PostMessageW(s.h, 0x10, 0, 0)
            return 0
        if m != 0x200: return None if m not in BUTTONS else 0
        if what in (8, 20) or not a or s.far < 4: return 0
        if what in (2, 'bubble'): W, H = r - l, b - t; user.SetWindowPos(s.h, None, max(a[0], min(a[0] + a[2] - W, l + dx)), max(a[1], min(a[1] + a[3] - H, t + dy)), 0, 0, 0x15); return 0
        if what in (10, 13, 16): l = max(a[0], min(r - 300, l + dx))
        if what in (11, 14, 17): r = min(a[0] + a[2], max(l + 300, r + dx))
        if what in (12, 13, 14): t = max(a[1], min(b - 320, t + dy))
        if what in (15, 16, 17): b = min(a[1] + a[3], max(t + 320, b + dy))
        user.SetWindowPos(s.h, None, l, t, r - l, b - t, 0x14); return 0

    # ---- typing: the keys go to the page instead of the game, only while one of its text fields is in use
    def key(s, code, a, b):
        try:
            if code == 0 and s.typing:
                k = ctypes.cast(b, ctypes.POINTER(KEY))[0]; v = k.vk; up = bool(k.flags & 0x80); ctrl, alt = down(0x11), down(0x12); gr = down(0xA5) and ctrl
                if v == 0xE7 or v not in MODS:
                    if up:
                        if v in s.mine: s.mine.discard(v); s.keys.append((v, k.scan, k.flags, True, None)); user.PostMessageW(s.h, TYPED, 0, 0); return 1
                    elif (not alt or gr) and not down(0x5B) and not down(0x5C) and user.GetForegroundWindow() in (s.h, s.game.found and s.game.found['hwnd']):
                        s.mine.add(v); s.keys.append((v, k.scan, k.flags, False, (down(0x10), ctrl, gr, user.GetKeyState(0x14) & 1))); user.PostMessageW(s.h, TYPED, 0, 0); return 1
        except Exception: pass
        return user.CallNextHookEx(None, code, a, b)

    def text(s, v, scan, st):
        if v == 0xE7: return chr(scan)
        shift, ctrl, gr, caps = st; S = bytearray(256); S[0x10] = S[0xA0] = 0x80 * bool(shift); S[0x14] = caps
        if ctrl and not gr: return ''
        if gr: S[0x11] = S[0x12] = S[0xA5] = S[0xA2] = 0x80
        o = ctypes.create_unicode_buffer(8); n = user.ToUnicodeEx(v, scan, bytes(S), o, 8, 4, user.GetKeyboardLayout(user.GetWindowThreadProcessId(user.GetForegroundWindow(), None)))
        if n < 0: s.dead, was = o.value[:1], s.dead; return was
        t = o.value[:n] if n > 0 else ''
        if t and s.dead: d, s.dead = s.dead, ''; c = unicodedata.normalize('NFC', t + DEAD.get(d, '')); t = d if t == ' ' else c if len(c) == 1 and d in DEAD else d + t
        return t

    def typed(s):
        while s.keys:
            v, scan, flags, up, st = s.keys.popleft()
            if v == 0x1B:
                if not up: s.stop()
                continue
            k = dict(windowsVirtualKeyCode=v, nativeVirtualKeyCode=v)
            if up: s.send('Input.dispatchKeyEvent', dict(k, type='keyUp')); continue
            t = s.text(v, scan, st); k['modifiers'] = (2 if st[1] and not st[2] else 0) | (8 if st[0] else 0)
            if v == 13: t = '\r'
            c = {65: 'selectAll', 67: 'copy', 86: 'paste', 88: 'cut', 90: 'undo', 89: 'redo'}.get(v) if st[1] and not st[2] else None
            if c: k['commands'] = [c]
            name = {8: 'Backspace', 9: 'Tab', 13: 'Enter', 33: 'PageUp', 34: 'PageDown', 35: 'End', 36: 'Home', 37: 'ArrowLeft', 38: 'ArrowUp', 39: 'ArrowRight', 40: 'ArrowDown', 46: 'Delete'}.get(v)
            if name: k['key'] = k['code'] = name
            if t and (t >= ' ' or t == '\r'): k.update(type='keyDown', text=t, unmodifiedText=t); k.setdefault('key', t)
            else: k['type'] = 'rawKeyDown'
            s.send('Input.dispatchKeyEvent', k)
