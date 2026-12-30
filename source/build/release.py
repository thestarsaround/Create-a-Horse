"""Packs an update. First build the app (build.py) with VERSION in app/update.py one higher than the last one sent out, and a new NAME.
  python release.py "What is new"   -> folder "Updates/version N" with the files to upload, signed with the private key
The first version holds everything, later ones only what changed since; what was sent out is remembered in Updates/sent.json.
Never delete an older version online: the installer fetches all of them, one after another."""
import os, sys, json, hashlib, zipfile, subprocess, re
A = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app')); H = os.path.abspath(os.path.join(A, '..', '..')); R = os.environ.get('CAH_OUT') or os.path.join(H, '..', 'Updates')
KEY = os.path.join(os.environ.get('CAH_KEYS') or os.path.join(H, '..', 'Update key - keep private'), 'key.pem'); EXE = os.path.join(H, 'Create a Horse.exe'); MOST = 1500 << 20      # GitHub takes files up to 2 GB
sys.path.insert(0, A); sys.dont_write_bytecode = True
import update


def link(name, n):
    w = update.WHERE; return (w.replace('/latest/download/update.json', '/download/v%s/' % n) if 'github.com' in w else w.rsplit('/', 1)[0] + '/v%s/' % n) + name


def files():
    out = {}
    for top in ('library', 'fonts'):
        for d, _, F in os.walk(os.path.join(H, top)):
            for f in F: p = os.path.join(d, f); out[os.path.relpath(p, H).replace('\\', '/')] = update.sha(p)
    return out


def main(news):
    os.makedirs(R, exist_ok=True); S = os.path.join(R, 'sent.json'); n = update.VERSION; now = files()
    old = dict(version=0, files={}, packs=[])
    if os.path.exists(S):
        with open(S, encoding='utf8') as f: old = json.load(f)
    if not update.WHERE: raise SystemExit('No web address in app/update.py yet.')
    if update.NEWS[-1][:2] != (n, update.NAME): raise SystemExit('app/news.py has no words for this version yet.')
    if n != old['version'] + 1: raise SystemExit('VERSION in app/update.py must be %d.' % (old['version'] + 1))
    if os.path.getmtime(EXE) < max(os.path.getmtime(os.path.join(d, f)) for d, _, F in os.walk(A) if '__pycache__' not in d for f in F): raise SystemExit('Build the app first (build.py).')
    out = os.path.join(R, 'version ' + update.NAME); os.makedirs(out); L = sorted(k for k, v in now.items() if old['files'].get(k) != v); gone = sorted(set(old['files']) - set(now)); packs = list(old['packs']); parts = [[]]; size = 0
    for k in L:
        s = os.path.getsize(os.path.join(H, k))
        if size + s > MOST and parts[-1]: parts.append([]); size = 0
        parts[-1].append(k); size += s
    if L or gone:
        for i, P in enumerate(parts):
            name = 'files%d.zip' % (i + 1); p = os.path.join(out, name)
            with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as z:
                for k in P: z.write(os.path.join(H, k), k, zipfile.ZIP_DEFLATED if k.endswith(('.bin', '.json', '.scene')) else zipfile.ZIP_STORED)
            packs.append(dict(version=n, url=link(name, update.NAME), size=os.path.getsize(p), sha=update.sha(p), gone=gone if i == 0 else []))
    with open(EXE, 'rb') as a, open(os.path.join(out, 'app.exe'), 'wb') as b: b.write(a.read())
    data = json.dumps(dict(version=n, name=update.NAME, news=news, exe=dict(url=link('app.exe', update.NAME), size=os.path.getsize(EXE), sha=update.sha(EXE)), packs=packs), ensure_ascii=False)
    sign = subprocess.run(['openssl', 'dgst', '-sha256', '-sign', KEY], input=data.encode(), capture_output=True, check=True).stdout.hex()
    if not update.genuine(data.encode(), sign): raise SystemExit('The key does not fit the app.')
    with open(os.path.join(out, 'update.json'), 'w', encoding='utf8') as f: json.dump(dict(data=data, sign=sign), f)
    with open(S + '.new', 'w', encoding='utf8') as f: json.dump(dict(version=n, files=now, packs=packs), f)
    os.replace(S + '.new', S); print('version', n, '|', len(L), 'files changed,', len(gone), 'gone |', out, {f: os.path.getsize(os.path.join(out, f)) for f in os.listdir(out)})


if __name__ == '__main__':
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    main(sys.argv[1])
