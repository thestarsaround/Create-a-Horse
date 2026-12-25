"""The app's own window: a plain Windows window showing the page with WebView2, the web component that comes with Windows.
   Written with ctypes only, so nothing has to be installed. open_window() returns False if WebView2 is not on this computer."""
import ctypes, json, os, re, winreg
import through
from ctypes import wintypes as w, POINTER, byref, c_void_p, c_int, c_uint, c_long, c_wchar_p, c_ssize_t, c_size_t, sizeof

user, kernel, ole, gdi = (ctypes.WinDLL(n, use_last_error=True) for n in ('user32', 'kernel32', 'ole32', 'gdi32'))
WNDPROC = ctypes.WINFUNCTYPE(c_ssize_t, w.HWND, c_uint, w.WPARAM, w.LPARAM)
class WNDCLASS(ctypes.Structure):
    _fields_ = [('cbSize', c_uint), ('style', c_uint), ('proc', WNDPROC), ('a', c_int), ('b', c_int), ('inst', w.HINSTANCE), ('icon', w.HICON), ('cursor', c_void_p), ('back', w.HBRUSH), ('menu', c_wchar_p), ('name', c_wchar_p), ('small', w.HICON)]
user.DefWindowProcW.argtypes = [w.HWND, c_uint, w.WPARAM, w.LPARAM]; user.DefWindowProcW.restype = c_ssize_t
user.CreateWindowExW.argtypes = [w.DWORD, c_wchar_p, c_wchar_p, w.DWORD, c_int, c_int, c_int, c_int, w.HWND, w.HMENU, w.HINSTANCE, c_void_p]; user.CreateWindowExW.restype = w.HWND
user.LoadImageW.argtypes = [w.HINSTANCE, c_wchar_p, c_uint, c_int, c_int, c_uint]; user.LoadImageW.restype = w.HANDLE
user.LoadCursorW.argtypes = [w.HINSTANCE, c_void_p]; user.LoadCursorW.restype = c_void_p
user.MessageBoxW.argtypes = [w.HWND, c_wchar_p, c_wchar_p, c_uint]; user.SetTimer.argtypes = [w.HWND, c_size_t, c_uint, c_void_p]; user.KillTimer.argtypes = [w.HWND, c_size_t]
user.SetWindowPos.argtypes = [w.HWND, w.HWND, c_int, c_int, c_int, c_int, c_uint]; user.ShowWindow.argtypes = [w.HWND, c_int]; user.DestroyWindow.argtypes = [w.HWND]; user.GetClientRect.argtypes = [w.HWND, POINTER(w.RECT)]
ole.CoTaskMemFree.argtypes = [c_void_p]; ole.CoTaskMemFree.restype = None; gdi.CreateSolidBrush.restype = w.HBRUSH; kernel.GetModuleHandleW.restype = w.HMODULE; kernel.GetModuleHandleW.argtypes = [c_wchar_p]


def runtime():
    """newest WebView2 on this computer -> its EmbeddedBrowserWebView.dll"""
    L = []
    for root, sub in ((winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node'), (winreg.HKEY_LOCAL_MACHINE, 'SOFTWARE'), (winreg.HKEY_CURRENT_USER, 'Software')):
        try:
            with winreg.OpenKey(root, sub + r'\Microsoft\EdgeUpdate\ClientState\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}') as k: L.append(winreg.QueryValueEx(k, 'EBWebView')[0])
        except OSError: pass
    for b in (os.environ.get('ProgramFiles(x86)'), os.environ.get('ProgramFiles'), os.environ.get('LOCALAPPDATA')):
        d = os.path.join(b or '', r'Microsoft\EdgeWebView\Application')
        if os.path.isdir(d): L += [os.path.join(d, v) for v in os.listdir(d) if re.fullmatch(r'\d+(\.\d+){3}', v)]
    L = [p for p in L if os.path.exists(os.path.join(p, r'EBWebView\x64\EmbeddedBrowserWebView.dll'))]
    return os.path.join(max(L, key=lambda p: [int(x) for x in os.path.basename(p).split('.')]), r'EBWebView\x64\EmbeddedBrowserWebView.dll') if L else None


def call(obj, i, *args):
    """method number i of a COM object; args = (ctype, value) pairs"""
    f = ctypes.WINFUNCTYPE(c_long, c_void_p, *[t for t, _ in args])(ctypes.cast(ctypes.cast(obj, POINTER(c_void_p))[0], POINTER(c_void_p))[i])
    return f(obj, *[v for _, v in args])
QI, REF = ctypes.WINFUNCTYPE(c_long, c_void_p, c_void_p, POINTER(c_void_p)), ctypes.WINFUNCTYPE(c_uint, c_void_p)
DONE = ctypes.WINFUNCTYPE(c_long, c_void_p, c_long, c_void_p); KEEP = []
def handler(f):
    """COM object with one method: Invoke(result code, object)"""
    def qi(me, iid, out): out[0] = me; return 0
    fs = (QI(qi), REF(lambda me: 2), REF(lambda me: 1), DONE(lambda me, hr, x: f(hr, x) or 0)); table = (c_void_p * 4)(*[ctypes.cast(x, c_void_p) for x in fs]); obj = (c_void_p * 1)(ctypes.addressof(table)); KEEP.append((fs, table, obj)); return ctypes.addressof(obj)


MAIN = [None]      # the app's window, so that its dialogs open on top of it
def guid(s): g = (ctypes.c_byte * 16)(); ole.CLSIDFromString(c_wchar_p(s), byref(g)); return g
def ask_path(folder=False, name='', kind='', title=None):
    """the normal Windows "Save as" or "Select folder" dialog -> path, or None when cancelled"""
    ole.CoInitializeEx(None, 2); d = c_void_p()
    try:
        c = guid('{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}' if folder else '{C0B4E2F3-BA21-4773-8DBA-335EC946EB8B}')
        if ole.CoCreateInstance(byref(c), None, 1, byref(guid('{42F85136-DB7E-439C-85F1-E4075D135FC8}')), byref(d)) < 0: raise OSError('Windows could not open its save window.')
        o = w.DWORD(); call(d, 10, (POINTER(w.DWORD), byref(o))); call(d, 9, (w.DWORD, o.value | 0x40 | (0x20 if folder else 0x2)))
        if title: call(d, 17, (c_wchar_p, title))
        if folder: call(d, 18, (c_wchar_p, 'Save here'))
        else:
            ext = os.path.splitext(name)[1]; T = (c_wchar_p * 2)(f'{kind} (*{ext})', '*' + ext); call(d, 4, (c_uint, 1), (c_void_p, ctypes.addressof(T))); call(d, 15, (c_wchar_p, name)); call(d, 22, (c_wchar_p, ext[1:]))
        hr = call(d, 3, (w.HWND, MAIN[0])) & 0xffffffff
        if hr == 0x800704C7: return None
        if hr: raise OSError('Windows could not open its save window.')
        i, p = c_void_p(), c_void_p(); call(d, 20, (POINTER(c_void_p), byref(i)))
        if call(i, 5, (c_uint, 0x80058000), (POINTER(c_void_p), byref(p))) < 0: raise OSError('This place cannot be used. Please choose a normal folder.')
        r = ctypes.wstring_at(p.value); ole.CoTaskMemFree(p); call(i, 2); return r
    finally:
        if d: call(d, 2)
        ole.CoUninitialize(); AFTER[0]()
AFTER = [lambda: None]      # what follows when one of Windows' own dialogs was closed: back into the game
def yes(text, title='Create a Horse'):
    try: return user.MessageBoxW(MAIN[0], text, title, 0x34 | 0x100) == 6
    finally: AFTER[0]()


def open_window(url, title, icon, data, unsaved, script=None, ingame=None):
    dll = runtime()
    if not dll: return False
    try: user.SetProcessDpiAwarenessContext(c_void_p(-4))
    except Exception: pass
    ole.CoInitializeEx(None, 2); S = {'ctl': None, 'view': None, 'error': None, 'tries': 0}; inst = kernel.GetModuleHandleW(None)
    def fit(h):
        if S['ctl']:
            r = w.RECT(); user.GetClientRect(h, byref(r)); call(S['ctl'], 6, (w.RECT, r))
    def tell(t): call(S['view'], 36, (c_wchar_p, 'Runtime.evaluate'), (c_wchar_p, json.dumps({'expression': t})), (c_void_p, None))
    def send(name, k): S['view'] and call(S['view'], 36, (c_wchar_p, name), (c_wchar_p, json.dumps(k)), (c_void_p, None))
    def zoom(z):
        if S.get('hand'): S['hand'].zoom = z
        S['ctl'] and call(S['ctl'], 8, (ctypes.c_double, z))
    def proc(h, m, a, b):
        if S.get('hand'):
            x = S['hand'].message(m, a, b)
            if x is not None: return x
        if m == 0x0005: fit(h); S['ctl'] and call(S['ctl'], 4, (c_int, a != 1)); return 0           # size, minimised
        if m == 0x0003 and S['ctl']: call(S['ctl'], 23)                                             # moved
        if m == 0x0007 and S['ctl']: call(S['ctl'], 12, (c_int, 0)); return 0                       # focus goes to the page
        if m == 0x02E0: r = ctypes.cast(b, POINTER(w.RECT))[0]; user.SetWindowPos(h, None, r.left, r.top, r.right - r.left, r.bottom - r.top, 0x14); return 0
        if m == 0x0024: p = ctypes.cast(b, POINTER(c_int)); p[6], p[7] = (1000, 640) if not ingame or ingame.state == 'full' else (300, 320) if ingame.state == 'mini' else (20, 20); return 0         # smallest size
        if m == 0x0113 and a == 2: user.KillTimer(h, 2); create(); return 0
        if m == 0x0112 and a & 0xFFF0 == 0xF020 and ingame and ingame.state == 'mini': ingame.ask('bubble'); return 0      # minimised inside the game: a round button
        if m == 0x0113 and a == 3: 
            if S['view']: ingame.tick(h, tell, zoom); S['hand'].tick()
            return 0
        if m == 0x0113 and a == 1: S['view'] and call(S['view'], 36, (c_wchar_p, 'Runtime.evaluate'), (c_wchar_p, json.dumps({'expression': 'window.CAH&&CAH.cur&&!window.ran&&(window.ran=1,(0,eval)(' + json.dumps(script) + '))', 'userGesture': True})), (c_void_p, None)); return 0
        if m == 0x0010:
            t = unsaved()
            if t and not yes(t, title): unsaved(True); return 0
            if S['ctl']: call(S['ctl'], 24); S['ctl'] = None
            user.DestroyWindow(h); return 0
        if m == 0x0002: user.PostQuitMessage(0); return 0
        return user.DefWindowProcW(h, m, a, b)
    keep = WNDPROC(proc); big = user.LoadImageW(None, icon, 1, 0, 0, 0x50); small = user.LoadImageW(None, icon, 1, 16, 16, 0x10)
    c = WNDCLASS(sizeof(WNDCLASS), 0, keep, 0, 0, inst, big, user.LoadCursorW(None, c_void_p(32512)), gdi.CreateSolidBrush(0x00F9EEF3), None, 'CreateAHorse', small); user.RegisterClassExW(byref(c))
    h = user.CreateWindowExW(0, 'CreateAHorse', title, 0x00CF0000, -0x80000000, -0x80000000, 1500, 930, None, None, inst, None)
    try:
        dwm = ctypes.WinDLL('dwmapi')
        for k, v in ((20, 1), (34, 0x00611EA2), (35, 0x00611EA2), (36, 0x00FFFFFF)): dwm.DwmSetWindowAttribute(w.HWND(h), k, byref(c_int(v)), 4)      # title bar (and border) in the app's dark pink, #a21e61
    except Exception: pass
    MAIN[0] = h; user.ShowWindow(h, 3)
    if ingame: S['hand'] = through.Through(h, send, ingame); AFTER[0] = ingame.back
    if ingame: user.SetTimer(h, 3, 60, None)
    def stop(hr):
        # opened right after it was closed: the web component of the last window is still leaving. Try again for a few seconds
        if hr & 0xffffffff in (0x800700aa, 0x8007139f, 0x80004004) and S['tries'] < 40: S['tries'] += 1; user.SetTimer(h, 2, 250, None); return
        S['error'] = hr & 0xffffffff; user.DestroyWindow(h)
        if script: print('window error', hex(S['error']), flush=True)
    def ready(hr, ctl):
        if hr < 0 or not ctl: return stop(hr)
        call(ctl, 1); S['ctl'] = ctl; v = c_void_p(); call(ctl, 25, (POINTER(c_void_p), byref(v))); S['view'] = v.value; s = c_void_p(); call(v.value, 3, (POINTER(c_void_p), byref(s)))
        call(s.value, 10, (c_int, 0)); call(s.value, 12, (c_int, 1 if script else 0)); fit(h); call(ctl, 4, (c_int, 1)); call(v.value, 5, (c_wchar_p, url)); call(ctl, 12, (c_int, 0))
        if script: user.SetTimer(h, 1, 700, None)
    def env(hr, e):
        if hr < 0 or not e: return stop(hr)
        call(e, 1); call(e, 3, (w.HWND, h), (c_void_p, handler(ready)))
    d = ctypes.WinDLL(dll); f = d.CreateWebViewEnvironmentWithOptionsInternal; f.argtypes = [ctypes.c_bool, c_int, c_wchar_p, c_void_p, c_void_p]; f.restype = c_long
    os.makedirs(data, exist_ok=True)
    def create():
        hr = f(True, 0, data, None, handler(env))
        if hr < 0: stop(hr)
    create()
    m = w.MSG()
    while user.GetMessageW(byref(m), None, 0, 0) > 0: user.TranslateMessage(byref(m)); user.DispatchMessageW(byref(m))
    return S['error'] is None
