"""Updates: looks for a newer version, fetches it quietly and puts it in place when the app closes or opens.
Nothing about the person or the computer is sent: it only downloads files, as opening a web page does. An update counts only with the maker's signature."""
import os, sys, json, hashlib, shutil, subprocess, zipfile, threading, time

NAME = '1.9'                                   # what people see; also the name of the release online (v1.1)
VERSION = 10                                   # one more with every update (source/build/release.py checks it)
NEWS = ['Horses you add to a game now have the special animations of their breed: the trick with Space while standing still, the special gait with Shift while speeding up from a walk.', 'From 2025 on the game itself unlocks both at horse level 7. The gait works from 2016 on.', 'The games of 2014 to 2016 had no key for a trick, so the app also changes a few bytes of the game program there. Removing the horses puts them back. If the game program is not one the app knows, it is left alone, and the horses there do no trick.', 'A horse you buy keeps its own coat and mane, also when the game server was already running when you added it. Before, it could turn into a bay with odd legs.', 'Horses you placed or bought earlier get all this as soon as you open Add to game and choose that game, while the game is closed.', 'From now on an update is shown right when you open the app, and the app then closes and opens again by itself.']      # what is new in this version, shown once after the update
WHERE = 'https://github.com/thestarsaround/Create-a-Horse/releases/latest/download/update.json'      # the web address of update.json; empty: no updates
KEY = int('B509E98B3D1D770CDC7EA677883F5B61F42ABEF924F6568CF22C885094955AA7521E5199CD2CB06533A9E54C517BCE71EF061CAFE1118A9FCA625A9DE26F8C538547FBC50A022C2D63B549C7E2073CAB4258666E730764B13DFB24F3B6D7F7E81602285C3BEFB510091D57EF03B811C2631CF12F2DE29FA1B8245C5B6647F759179F37C79B776721090848E820D67CEBA20F753D179D71A20DFC0AA36F4598436714F6D01C8FEE8F0211BEC29574D1D0E357912E9A864FD8D12E7987025364008D33621A0E9CF191E10804F90BBDA824195FAC35BFD1E9D6F08D248D476998C11798ACD016B2C2D2AE51F552A57B2B24456C131019079511942919D05B985C433BF53020BFE5A66ED56A0E3A12029FD1C565D6CD48CA791BE5A487A7A9FB436B9099C1EE1D7365721760573524ECFB4C87548071B5F12E34C109D364FF970B29830840CFFED0A9FF3083CE40E073DFA54B8D99D863EA9E7A65CE3B380A589EF1B846CDB9B1CBCB98D4B882D6FDF6F5707E78735FA7CF374DDA0049A25CB1C193', 16)
CURL = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'curl.exe')
NOW = {'state': '', 'version': VERSION, 'own': VERSION, 'mine': NAME, 'news': '', 'whatsnew': NEWS, 'name': '', 'auto': False}      # state: '' nothing new, 'loading', 'ready'. auto: the app may close and open again by itself
PARTS = []                                     # the files being fetched: (where, how big)
HIDE = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
HEAD = bytes.fromhex('3031300d060960864801650304020105000420')


def how():
    """what the page asks for: with how much of the new version is here"""
    def size(p):
        try: return os.path.getsize(p)
        except OSError: return 0
    return dict(NOW, got=sum(min(size(p), n) for p, n in PARTS), size=sum(n for _, n in PARTS))


def genuine(text, sign):
    """RSA with SHA-256: is this text signed with the maker's key?"""
    n = (KEY.bit_length() + 7) // 8; want = HEAD + hashlib.sha256(text).digest(); want = b'\0\1' + b'\xff' * (n - len(want) - 3) + b'\0' + want
    try: return pow(int(sign, 16), 65537, KEY).to_bytes(n, 'big') == want
    except (ValueError, OverflowError): return False


def fetch(url, to, most):
    """one file from the web, with the program Windows has for it; a download that broke off goes on where it was"""
    if not url.startswith('https://') and not url.startswith('http://127.0.0.1:'): raise ValueError('address')
    safe = 'https' if url.startswith('https://') else 'http'
    r = subprocess.run([CURL, '-q', '-sS', '-L', '--fail', '--proto', '=' + safe, '--proto-redir', '=' + safe, '-A', 'CreateAHorse', '--connect-timeout', '20', '--speed-limit', '500', '--speed-time', '60', '--retry', '2', '--max-filesize', str(most), '-C', '-', '-o', to, url], capture_output=True, creationflags=HIDE)
    if r.returncode: raise OSError('download %d' % r.returncode)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        while b := f.read(1 << 20): h.update(b)
    return h.hexdigest()


def inside(name):
    """only the app's own two folders, never anywhere else"""
    p = name.split('/'); return len(p) > 1 and p[0] in ('library', 'fonts') and not any(x in ('', '.', '..') or ':' in x or '\\' in x for x in p)


def manifest(d):
    f = os.path.join(d, 'update.json')
    if os.path.exists(f): os.remove(f)
    fetch(WHERE, f, 1 << 20)
    with open(f, encoding='utf8') as x: J = json.load(x)
    if not genuine(J['data'].encode(), J['sign']): raise ValueError('signature')
    return json.loads(J['data'])


def part(d, x, name):                          # a piece of the update, whole and unchanged
    p = os.path.join(d, name)
    if os.path.exists(p) and os.path.getsize(p) >= x['size'] and sha(p) != x['sha']: os.remove(p)
    if not os.path.exists(p) or os.path.getsize(p) < x['size']: fetch(x['url'], p, x['size'])
    if sha(p) != x['sha']: os.remove(p); raise ValueError('damaged')
    return p


def look(home):
    """newer version? -> downloaded and checked in the folder 'update', nothing of the app is touched yet"""
    d = os.path.join(home, 'update')
    os.makedirs(d, exist_ok=True)              # (a protected folder: no updates there)
    J = manifest(d); done = os.path.join(d, 'ready.json')
    if J['version'] <= VERSION: return shutil.rmtree(d, ignore_errors=True)
    if os.path.exists(done):
        with open(done, encoding='utf8') as x: old = json.load(x)
        if old['version'] == J['version']: NOW.update(state='ready', version=J['version'], name=J.get('name', ''), news=J.get('news', '')); return
        os.remove(done); os.path.exists(os.path.join(d, 'new.exe')) and os.remove(os.path.join(d, 'new.exe'))
    new = os.path.join(d, 'new'); shutil.rmtree(new, ignore_errors=True); packs = [p for p in J['packs'] if p['version'] > VERSION]
    if shutil.disk_usage(home).free < 3 * (J['exe']['size'] + sum(p['size'] for p in packs)) + (200 << 20): return
    packs.sort(key=lambda p: p['version']); PARTS[:] = [(os.path.join(d, 'new.exe'), J['exe']['size'])] + [(os.path.join(d, 'pack%d_%d.zip' % (p['version'], i)), p['size']) for i, p in enumerate(packs)]
    NOW.update(state='loading', version=J['version'], name=J.get('name', ''), news=J.get('news', ''))
    part(d, J['exe'], 'new.exe'); gone = []
    for i, p in enumerate(packs):       # every step since this version, the oldest first
        f = part(d, p, 'pack%d_%d.zip' % (p['version'], i))
        with zipfile.ZipFile(f) as z:
            for n in z.namelist():
                if not inside(n): raise ValueError('name')
                z.extract(n, new)
                if n in gone: gone.remove(n)
        for n in p.get('gone', []):
            if not inside(n): raise ValueError('name')
            gone.append(n); q = os.path.join(new, *n.split('/'))
            if os.path.exists(q): os.remove(q)
    with open(done + '.part', 'w', encoding='utf8') as x: json.dump({'version': J['version'], 'sha': J['exe']['sha'], 'gone': gone}, x)
    os.replace(done + '.part', done); NOW.update(state='ready')


def start(home, auto=False):
    """in the background, right at the start; without internet simply nothing happens. auto: see NOW"""
    if not WHERE: return
    NOW['auto'] = auto
    def run():
        try: look(home)
        except Exception as e:
            NOW.update(state='', version=VERSION, why='%s: %s' % (type(e).__name__, e))
            try: os.rmdir(os.path.join(home, 'update'))        # only when it is empty: a download that broke off is kept
            except OSError: pass
    threading.Thread(target=run, daemon=True).start()


def waits(home):
    try:
        with open(os.path.join(home, 'update', 'ready.json'), encoding='utf8') as x: J = json.load(x)
        return J if J['version'] > VERSION else None
    except (OSError, ValueError, KeyError): return None


def retry(f, *a):                              # a virus scanner may hold a file for a moment
    for i in range(20):
        try: return f(*a)
        except PermissionError:
            if i == 19: raise
            time.sleep(.25)


def put(home, exe):
    """the update takes its place. Broken off in the middle (power cut), it goes on at the next start -> True if the new program is there"""
    J = waits(home); d = os.path.join(home, 'update'); new = os.path.join(d, 'new'); fresh = os.path.join(d, 'new.exe')
    if not J: return False
    try:
        if not os.path.exists(fresh) or sha(fresh) != J['sha']: shutil.rmtree(d, ignore_errors=True); return False
        for r, _, F in os.walk(new):
            for f in F:
                p = os.path.join(r, f); q = os.path.join(home, os.path.relpath(p, new)); os.makedirs(os.path.dirname(q), exist_ok=True); retry(os.replace, p, q)
        for n in J['gone']:
            q = os.path.join(home, *n.split('/'))
            if inside(n) and os.path.exists(q): retry(os.remove, q)
        old = exe + '.old'
        if os.path.exists(old): retry(os.remove, old)
        retry(os.rename, exe, old)             # a running program can be renamed, not replaced
        try: retry(os.rename, fresh, exe)
        except OSError: os.rename(old, exe); raise
        shutil.rmtree(d, ignore_errors=True); return True
    except OSError: return False               # as before; it tries again next time


def tidy(exe):
    """the program from before the update"""
    def run():
        for _ in range(40):
            try: os.remove(exe + '.old'); return
            except FileNotFoundError: return
            except OSError: time.sleep(.5)
    threading.Thread(target=run, daemon=True).start()


def spell(exe):
    """until 1.2 the program was written "Create A Horse.exe": the same file for Windows, only its capital A goes (shortcuts still find it)"""
    d, n = os.path.split(exe)
    try:
        for f in os.listdir(d):
            if f == 'Create A Horse.exe' and n.lower() == f.lower(): os.rename(os.path.join(d, f), os.path.join(d, 'Create a Horse.exe'))
    except OSError: pass                       # the next start tries again


def again(exe):
    subprocess.Popen([exe], cwd=os.path.dirname(exe), env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1'), close_fds=True)
