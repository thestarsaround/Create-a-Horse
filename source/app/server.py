"""Create a Horse: small local server (this computer only) + app window."""
import sys, os, io, json, struct, zipfile, threading, subprocess, tempfile, shutil
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
from PIL import Image
Image.MAX_IMAGE_PIXELS = 16384 * 16384
FROZEN = getattr(sys, 'frozen', False)
HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.dirname(sys.executable) if FROZEN else os.path.abspath(os.path.join(HERE, '..', '..'))
RES = getattr(sys, '_MEIPASS', HERE)
UI = os.path.join(RES, 'ui'); LIB = os.path.join(HOME, 'library'); DEV = '--dev' in sys.argv
TEXCONV = next((p for p in (os.path.join(RES, 'texconv.exe'), os.path.join(HOME, '..', '..', 'Image Converter', 'texconv.exe')) if os.path.exists(p)), None)
import pictures
pictures.TEXCONV = TEXCONV or ''
import ingame, mix, sale, update
INGAME = [None]
STATE = {'unsaved': False}
PLACES = {}      # places chosen in a save dialog: the page can only write there
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
TYPES = {'.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.ico': 'image/x-icon', '.bin': 'application/octet-stream'}
DDS = {'bc1': 'BC1_UNORM', 'bc3': 'BC3_UNORM', 'bc7': 'BC7_UNORM', 'rgba': 'B8G8R8A8_UNORM'}


def texconv(src, args, ext):
    """run Microsoft's converter on one picture -> bytes of the result"""
    if not TEXCONV: raise ValueError('The DDS converter (texconv.exe) is missing.')
    d = tempfile.mkdtemp(prefix='createahorse_')
    try:
        p = os.path.join(d, 'in' + src[0]); out = os.path.join(d, 'out'); os.mkdir(out)
        with open(p, 'wb') as f: f.write(src[1])
        r = subprocess.run([TEXCONV, '-nologo', '-y', *args, '-o', out, '--', p], capture_output=True, creationflags=NOWIN, timeout=300)
        q = os.path.join(out, 'in' + ext)
        if not os.path.exists(q): raise ValueError('This DDS file is damaged or of a kind this app cannot read.')
        with open(q, 'rb') as f: return f.read()
    finally: shutil.rmtree(d, ignore_errors=True)


def decode(name, data):
    """png, dds, tga, jpg, webp, bmp ... -> RGBA picture"""
    dds = data[:4] == b'DDS '
    try:
        im = Image.open(io.BytesIO(data), formats=['TGA'] if name.lower().endswith('.tga') else None); im.load()
        if dds and im.mode not in ('RGB', 'RGBA'): raise ValueError
    except Exception:
        if not dds: raise ValueError('This file is not a picture this app can read.')
        im = Image.open(io.BytesIO(texconv(('.dds', data), ['-f', 'R8G8B8A8_UNORM', '-m', '1', '-ft', 'png'], '.png'))); im.load()
    if im.mode.startswith('I') or im.mode == 'F':
        im = im.convert('I').point(lambda x: x / 256).convert('L')
    return im if im.mode == 'RGBA' else im.convert('RGBA')


def encode(fmt, w, h, px, kind):
    im = Image.frombytes('RGBA', (w, h), px); b = io.BytesIO()
    if fmt == 'png': im.save(b, 'PNG', compress_level=6); return b.getvalue()
    if fmt == 'tga': im.save(b, 'TGA'); return b.getvalue()
    if fmt == 'dds':
        if kind == 'bc1': im.putalpha(255)
        im.save(b, 'TGA'); a = ['-f', DDS[kind], '-m', '0', '-ft', 'dds']
        if kind != 'bc7': a.append('-dx9')
        if w % 4 or h % 4: a += ['-w', str((w + 3) // 4 * 4), '-h', str((h + 3) // 4 * 4)]
        return texconv(('.tga', b.getvalue()), a, '.dds')
    raise ValueError('Unknown format')


# several files in one message: u32 length + json [[name, size], ...] + the files
def pack(files):
    j = json.dumps([[n, len(d)] for n, d in files]).encode(); return struct.pack('<I', len(j)) + j + b''.join(d for _, d in files)
def unpack(b):
    n = struct.unpack_from('<I', b)[0]; o = 4 + n; r = []
    for name, size in json.loads(b[4:o]): r.append((name, b[o:o + size])); o += size
    return r


# ---------- My horses: the horses the user saved, outside the app folder so a new version of the app keeps them
def mine_dir():
    if DEV: d = os.path.join(tempfile.gettempdir(), 'cah_test_my_horses')       # tests never touch the user's own horses
    else:
        import ctypes; buf = ctypes.create_unicode_buffer(300); ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)
        d = os.path.join(buf.value or os.path.expanduser('~'), 'Create a Horse', 'My horses')
    os.makedirs(d, exist_ok=True); return d
MINE = mine_dir()
if DEV: [os.remove(os.path.join(MINE, f)) for f in os.listdir(MINE) if os.path.isfile(os.path.join(MINE, f))]
def mine_id(q):
    i = q.get('id', '')
    if not i.isalnum() or len(i) > 40: raise ValueError('Unknown horse.')
    return i
def mine_new():
    import time, random; return '%x%04x' % (int(time.time() * 1000), random.randrange(65536))
def mine_put(i, files):
    for ext, data in files:
        f = os.path.join(MINE, i + '.' + ext); t = f + '.part'
        with open(t, 'wb') as x: x.write(data)
        os.replace(t, f)
def mine_meta(i):
    with open(os.path.join(MINE, i + '.json'), encoding='utf8') as x: return json.load(x)


def clean(n):
    n = ''.join('_' if c in '<>:"/\\|?*' or ord(c) < 32 else c for c in n).strip(' .'); return n if os.path.splitext(n)[0] and n[0] != '.' else 'texture' + os.path.splitext('x' + n)[1]


def font(bold):
    """the user's own Cocon file from the "fonts" folder; one file is enough for everything"""
    d = os.path.join(HOME, 'fonts'); L = [f for f in (sorted(os.listdir(d)) if os.path.isdir(d) else []) if f.lower().endswith(('.ttf', '.otf', '.woff', '.woff2'))]
    def rank(f):
        n = f.lower(); b = any(k in n for k in ('bold', 'black', 'heavy')); return ('ital' in n, b != bold, 'cond' in n or 'light' in n, n)
    return os.path.join(d, min(L, key=rank)) if L else None


SET = {'file': None, 'v': {}}; SETLOCK = threading.Lock()
def settings_open(folder):
    """dark mode, brush and the like live in a small file: the web component's own memory can be lost when the window closes"""
    SET['file'] = os.path.join(folder, 'settings.json')
    try:
        with open(SET['file'], encoding='utf8') as f: v = json.load(f)
        if isinstance(v, dict): SET['v'] = {k: x for k, x in v.items() if isinstance(k, str) and isinstance(x, str)}
    except (OSError, ValueError): pass
def settings_put(new):
    with SETLOCK:
        SET['v'].update({k: v for k, v in new.items() if isinstance(k, str) and isinstance(v, str) and len(k) < 40 and len(v) < 100000})
        if SET['file']:
            os.makedirs(os.path.dirname(SET['file']), exist_ok=True); t = SET['file'] + '.new'
            with open(t, 'w', encoding='utf8') as f: json.dump(SET['v'], f)
            os.replace(t, SET['file'])


MIXED = {}; MIXLOCK = threading.Lock(); CAT = [None]
def mixed(id):
    """where the hair of one model lies on the body of another"""
    with MIXLOCK:
        if id not in MIXED:
            if CAT[0] is None:
                with open(os.path.join(LIB, 'catalogue.json'), encoding='utf8') as f: CAT[0] = mix.Cat({m['id']: m for m in json.load(f)['models']})
            if '~' not in id or id not in CAT[0]: raise ValueError('Unknown model.')
            while len(MIXED) > 24: MIXED.pop(next(iter(MIXED)))
            MIXED[id] = mix.places(mix.load(LIB, CAT[0][id]))
        return MIXED[id]


class Web(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def reply(self, code, body=b'', kind='application/octet-stream', **h):
        self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(body))); h.setdefault('Cache_Control', 'no-cache')
        for k, v in h.items(): self.send_header(k.replace('_', '-'), str(v))
        self.end_headers()
        if self.command != 'HEAD': self.wfile.write(body)
    def mine(self):
        """only this app's own page may talk to the server"""
        p = self.server.server_port; ok = (f'127.0.0.1:{p}', f'localhost:{p}'); o = self.headers.get('Origin')
        return self.headers.get('Host') in ok and (not o or o.split('//')[-1] in ok)
    def do_GET(self):
        if not self.mine(): return self.reply(403)
        p = unquote(urlparse(self.path).path); root = UI
        if p in ('/font/regular', '/font/bold'):
            f = font(p.endswith('bold'))
            if not f: return self.reply(404)
            with open(f, 'rb') as x: return self.reply(200, x.read(), 'font/' + os.path.splitext(f)[1][1:].lower())
        if p == '/mix':
            try: return self.reply(200, mixed(parse_qs(urlparse(self.path).query)['m'][0]))
            except Exception as e: sale.trouble(e); return self.reply(400, ('These two do not go together: ' + (str(e) or type(e).__name__)).encode(), 'text/plain; charset=utf-8')
        if p == '/skin':
            try: i = parse_qs(urlparse(self.path).query)['id'][0]; mixed(i); return self.reply(200, mix.skin(mix.load(LIB, CAT[0][i])))
            except Exception as e: sale.trouble(e); return self.reply(400, ('The 3D model of this mix cannot be made: ' + (str(e) or type(e).__name__)).encode(), 'text/plain; charset=utf-8')
        if p == '/update': return self.reply(200, json.dumps(dict(update.how(), unsaved=STATE['unsaved'])).encode(), 'application/json')
        if p == '/say': return self.reply(200, json.dumps({'say': sale.NOW['say']}).encode(), 'application/json')
        if p == '/mine/list':
            L = []
            for f in sorted(os.listdir(MINE)):
                if f.endswith('.json') and os.path.exists(os.path.join(MINE, f[:-5] + '.horse')):
                    try: L.append(mine_meta(f[:-5]))
                    except (OSError, ValueError): pass
            return self.reply(200, json.dumps(L).encode(), 'application/json')
        if p.startswith('/placed/'):
            try: _, _, n, k = p.split('/'); return self.reply(200, sale.game().raw(int(n), k))
            except (OSError, ValueError, KeyError): return self.reply(404)
        if p.startswith('/mine/'): root = MINE; p = p[5:]
        elif p.startswith(('/lib/', '/pics/')): root = LIB; p = p[p.index('/', 1):]      # the page asks for /pics/: pictures kept under the old address for a day were shown after updates
        elif DEV and p.startswith('/dev/'): root = os.path.join(HOME, 'source', 'build'); p = p[4:]
        f = os.path.normpath(os.path.join(root, (p if p != '/' else '/index.html').lstrip('/')))
        if not f.startswith(os.path.normpath(root) + os.sep) or not os.path.isfile(f): return self.reply(404)
        if root == UI and os.path.basename(f) in ('index.html', 'place.html'):
            with open(f, encoding='utf8') as x: return self.reply(200, x.read().replace('<script>', '<script>window.CAH_SET=' + json.dumps(SET['v']).replace('<', '\\u003c') + ';</script>\n<script>', 1).encode('utf8'), 'text/html; charset=utf-8')
        s = os.stat(f); tag = f'"{s.st_mtime_ns:x}-{s.st_size:x}"'
        if self.headers.get('If-None-Match') == tag: return self.reply(304)
        with open(f, 'rb') as x: self.reply(200, x.read(), TYPES.get(os.path.splitext(f)[1].lower(), 'application/octet-stream'), ETag=tag)
    do_HEAD = do_GET
    def do_POST(self):
        if not self.mine(): self.close_connection = True; return self.reply(403)
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; b = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        try:
            if u.path == '/set': settings_put(json.loads(b)); return self.reply(200)
            if u.path == '/decode':
                im = decode(q.get('name', ''), b); return self.reply(200, im.tobytes(), X_Size=f'{im.width} {im.height}')
            if u.path == '/encode': return self.reply(200, encode(q['fmt'], int(q['w']), int(q['h']), b, q.get('kind', 'bc3')))
            if u.path == '/mine/put':      # a horse saved to My horses: its painting, card picture and facts
                i = q.get('id') and mine_id(q) or mine_new(); F = dict(unpack(b)); J = json.loads(F['json']); J['id'] = i
                import time; J['changed'] = int(time.time() * 1000); J.setdefault('made', J['changed'])
                if q.get('id') and os.path.exists(os.path.join(MINE, i + '.json')): J['made'] = mine_meta(i).get('made', J['made'])
                mine_put(i, [('horse', F['horse']), ('webp', F['webp']), ('json', json.dumps(J).encode())]); return self.reply(200, json.dumps(J).encode(), 'application/json')
            if u.path == '/mine/copy':
                i = mine_id(q); n = mine_new(); J = mine_meta(i); import time; J.update(id=n, name=q.get('name') or J.get('name', 'Horse') + ' (copy)', made=int(time.time() * 1000), changed=int(time.time() * 1000))
                for ext in ('horse', 'webp'): shutil.copyfile(os.path.join(MINE, i + '.' + ext), os.path.join(MINE, n + '.' + ext))
                mine_put(n, [('json', json.dumps(J).encode())]); return self.reply(200, json.dumps(J).encode(), 'application/json')
            if u.path == '/mine/rename':
                i = mine_id(q); J = mine_meta(i); J['name'] = (q.get('name') or '').strip()[:80] or J.get('name'); mine_put(i, [('json', json.dumps(J).encode())]); return self.reply(200, json.dumps(J).encode(), 'application/json')
            if u.path == '/mine/remove':   # not erased: moved to a "Removed" folder next to the others
                i = mine_id(q); R = os.path.join(MINE, 'Removed'); os.makedirs(R, exist_ok=True)
                for ext in ('horse', 'webp', 'json'):
                    f = os.path.join(MINE, i + '.' + ext)
                    if os.path.exists(f): os.replace(f, os.path.join(R, i + '.' + ext))
                return self.reply(200)
            if u.path == '/restart':           # the new version, now: closes like the x does, asking about unsaved work
                from window import MAIN; import ctypes; STATE['restart'] = True; ctypes.windll.user32.PostMessageW(MAIN[0], 0x10, 0, 0); return self.reply(200)
            if u.path == '/plain':             # the graphics card keeps failing: start again without it, until the next version
                from window import MAIN
                if STATE.get('plain') or not MAIN[0] or not FROZEN: return self.reply(409)
                settings_put({'gfx': json.dumps(update.NAME)}); import ctypes; STATE['unsaved'] = False; STATE['restart'] = True; ctypes.windll.user32.PostMessageW(MAIN[0], 0x10, 0, 0); return self.reply(200)
            if u.path == '/unsaved': STATE['unsaved'] = q.get('v') == '1'; return self.reply(200)
            if u.path == '/win':
                if INGAME[0]: INGAME[0].ask(q.get('do'), int(q.get('x', 0)), int(q.get('y', 0)))
                return self.reply(200, json.dumps(INGAME[0].info() if INGAME[0] else {}).encode(), 'application/json')
            if DEV and u.path == '/dev/key':
                import ctypes, through; t = through.LAST[0]; k = through.KEY(int(q['vk']), int(q.get('scan', 0)), 0x80 if q.get('up') else 0, 0, 0); return self.reply(200, json.dumps([t.key(0, 0, ctypes.addressof(k)), t.typing, bool(t.hook)]).encode())
            if u.path == '/unsold': sale.NOW['unsaved'] = q.get('v') == '1'; return self.reply(200)
            if u.path == '/give': return self.reply(200, json.dumps({'n': sale.give(PLACES[q['id']][clean(q['name'])])}).encode(), 'application/json')
            if u.path.startswith('/do/'): return self.reply(200, json.dumps(sale.act(u.path[4:], q, b)).encode(), 'application/json')
            if u.path == '/ask':
                from window import ask_path, yes
                names = [clean(n) for n in json.loads(b)]; many = q.get('folder') == '1'; p = ask_path(many, names[0], q.get('kind', ''), 'Choose a folder for your textures' if many else None)
                if not p: return self.reply(204)
                if many: P = {n: os.path.join(p, n) for n in names}
                else:
                    e = os.path.splitext(names[0])[1]; P = {names[0]: p if p.lower().endswith(e.lower()) else p + e}
                if any(os.path.normcase(os.path.abspath(x)).startswith(os.path.normcase(os.path.abspath(LIB)) + os.sep) for x in P.values()):   # the presets stay as they are
                    from window import MAIN; import ctypes; ctypes.windll.user32.MessageBoxW(MAIN[0], 'This is the app\'s own library folder, where the preset horses live.\n\nPlease choose another folder.', 'Create a Horse', 0x30); return self.reply(204)
                old = [os.path.basename(x) for x in P.values() if x != p and os.path.exists(x)]
                if old and not yes('Already in this folder:\n\n' + '\n'.join(old) + '\n\nReplace?'): return self.reply(204)
                i = str(len(PLACES) + 1); PLACES[i] = P; return self.reply(200, json.dumps({'id': i, 'names': {n: os.path.basename(x) for n, x in P.items()}}).encode(), 'application/json')
            if u.path == '/write':
                f = PLACES[q['id']][clean(q['name'])]; t = f + '.part'
                try:
                    with open(t, 'wb') as x: x.write(b)
                    os.replace(t, f)
                except OSError:
                    if os.path.exists(t): os.remove(t)
                    raise ValueError('This file could not be saved there. It may be open in another program, or the folder is protected.')
                return self.reply(200)
            if DEV and u.path == '/dev/log':
                with open(os.environ.get('CAH_LOG') or os.path.join(tempfile.gettempdir(), 'cah_test.txt'), 'wb') as x: x.write(b)
                return self.reply(200)
            if u.path == '/zip':
                o = io.BytesIO()
                with zipfile.ZipFile(o, 'w', zipfile.ZIP_STORED) as z:
                    for n, d in unpack(b): z.writestr(n, d)
                return self.reply(200, o.getvalue())
            if u.path == '/unzip':
                with zipfile.ZipFile(io.BytesIO(b)) as z:
                    L = [i for i in z.infolist() if not i.is_dir() and '__MACOSX' not in i.filename]
                    if sum(i.file_size for i in L) > 1 << 30: raise ValueError('This zip is too big.')
                    return self.reply(200, pack([(i.filename, z.read(i)) for i in L]))
            if DEV and u.path == '/dev/put':
                f = os.path.normpath(os.path.join(LIB, 'stencils', q['as']))
                if not f.startswith(os.path.join(LIB, 'stencils')): return self.reply(403)
                os.makedirs(os.path.dirname(f), exist_ok=True)
                with open(f, 'wb') as x: x.write(b)
                return self.reply(200)
            if DEV and u.path == '/dev/save':
                f = os.path.normpath(os.path.join(LIB, 'thumbs', q['as']))
                if not f.startswith(os.path.join(LIB, 'thumbs')): return self.reply(403)
                os.makedirs(os.path.dirname(f), exist_ok=True)
                w, h = int(q['w']), int(q['h']); Image.frombytes('RGBA', (w, h), b).save(f, 'WEBP', quality=86, method=4); return self.reply(200)
            self.reply(404)
        except zipfile.BadZipFile: self.reply(400, b'This zip file cannot be opened.', 'text/plain; charset=utf-8')
        except Exception as e:
            if not isinstance(e, ValueError): sale.trouble(e)
            self.reply(400, (str(e) or 'Something went wrong with this file.').encode(), 'text/plain; charset=utf-8')


class Server(ThreadingHTTPServer):
    daemon_threads = True; allow_reuse_address = False; request_queue_size = 64
    def handle_error(self, *a): pass


def browser():
    for base in (os.environ.get('ProgramFiles(x86)'), os.environ.get('ProgramFiles'), os.environ.get('LOCALAPPDATA')):
        for p in (r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe'):
            if base and os.path.exists(os.path.join(base, p)): return os.path.join(base, p)


def message(t):
    import ctypes; ctypes.windll.user32.MessageBoxW(0, t, 'Create a Horse', 0x40)


def asked(stays=False):
    if stays: STATE['restart'] = False; return        # the window stays open after all
    return sale.asked() or (STATE['unsaved'] and 'Your painting is not saved or exported yet.\n\nClose the app anyway?')


def bring():
    """the games chosen in "Place a Horse", from when that was an app of its own"""
    f = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Place a Horse', 'settings.json')
    if 'games' in SET['v'] or not os.path.exists(f): return
    try:
        with open(f, encoding='utf8') as x: v = json.load(x)
        settings_put({k: v[k] for k in ('games', 'game', 'shut') if isinstance(v.get(k), str)})
    except (OSError, ValueError): pass


def main():
    if not os.path.exists(os.path.join(LIB, 'catalogue.json')):
        return message('The "library" folder with the horses is missing.\n\nKeep "Create a Horse.exe" in the same folder as "library".')
    port = int(next((a[7:] for a in sys.argv if a.startswith('--port=')), 0)); plain = not port and '--dev' not in sys.argv
    first = plain
    try: s = Server(('127.0.0.1', 47815 if plain else port), Web)      # the same address every time, so the page remembers its settings
    except OSError:
        if not plain: raise
        s = Server(('127.0.0.1', 0), Web); first = False               # already in use, for example by a second copy of the app
    if FROZEN and first and update.waits(HOME):                        # an update was fetched last time and not put in place yet
        s.server_close()
        if update.put(HOME, sys.executable): update.again(sys.executable); return os._exit(0)
        s = Server(('127.0.0.1', 47815), Web)
    if FROZEN: update.spell(sys.executable); update.tidy(sys.executable); update.start(HOME, first and '--serve' not in sys.argv and not update.waits(HOME))      # (one that could not be put in place just now would close and open the app for ever)
    data = DEV and os.environ.get('CAH_DATA') or os.path.join(os.environ.get('LOCALAPPDATA', tempfile.gettempdir()), 'Create a Horse')
    if not DEV or os.environ.get('CAH_DATA'): settings_open(data)      # test runs leave the user's settings alone
    if not DEV: bring()
    sale.setup(LIB, SET, settings_put, unpack)
    if '--serve' in sys.argv: print('http://127.0.0.1:%d' % s.server_port, flush=True); return s.serve_forever()
    threading.Thread(target=s.serve_forever, daemon=True).start(); url = 'http://127.0.0.1:%d/' % s.server_port
    run = next((a[6:] for a in sys.argv if a.startswith('--run=')), None) if DEV else None
    from window import open_window
    STATE['plain'] = SET['v'].get('gfx') == json.dumps(update.NAME)       # draw without the graphics card, because it failed before
    os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = '--disable-domain-blocking-for-3d-apis' + (' --use-angle=d3d11-warp' if STATE['plain'] else '')
    def chosen(client):                        # the game that is running is the one horses go into
        if SET['v'].get('game') != client: settings_put({'game': client})
    INGAME[0] = ingame.InGame(sale.known_games, lambda: SET['v'].get('ingame') != 'false', chosen)
    if open_window(url, 'Create a Horse - by @thestarsaround', os.path.join(RES, 'icon.ico'), data, asked, open(run, encoding='utf8').read() if run else None, INGAME[0]):
        if FROZEN and first: s.shutdown(); s.server_close(); update.put(HOME, sys.executable)
        if FROZEN and STATE.get('restart'): update.again(sys.executable)
        return os._exit(0)
    b = browser()     # no web component on this computer: use a browser instead
    if b: return subprocess.run([b, '--app=' + url, '--user-data-dir=' + os.path.join(data, 'browser'), '--no-first-run', '--no-default-browser-check', '--start-maximized'])
    import webbrowser; webbrowser.open(url); message('Create a Horse is open in your web browser.\n\nKeep this message open while you paint. Press OK when you are done.')


if __name__ == '__main__': main()
