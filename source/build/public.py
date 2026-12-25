"""python public.py: copies the code that may be seen by everyone to "GitHub/Create-a-Horse" next to the app's folder.
Left out: library, game pictures, the update key, the tests. Stops when a file names a folder of this computer or holds an e-mail address."""
import os, re, shutil
H = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); O = os.path.join(H, '..', 'GitHub', 'Create-a-Horse')
BAD = re.compile(rb'[A-Za-z]:[/\\]+Users[/\\]|PRIVATE' + rb' KEY|[\w.+-]+@[\w-]+\.(com|net|org)\b')
L = {}
for top in ('app', 'build'):
    for d, D, F in os.walk(os.path.join(H, 'source', top)):
        D[:] = [x for x in D if x not in ('__pycache__', 'public', 'fx', 'fixed')]
        for f in F: p = os.path.join(d, f); L[os.path.relpath(p, H).replace('\\', '/')] = p
for f in ('README.md', 'LICENSE', 'gitignore'): L[f.replace('git', '.git')] = os.path.join(H, 'source', 'build', 'public', f)
bad = [(k, m.group()) for k, p in L.items() for m in [BAD.search(open(p, 'rb').read())] if m]
if bad: raise SystemExit('Not copied, personal? %s' % bad)
for d, D, F in os.walk(O):
    D[:] = [x for x in D if x != '.git']
    for f in F:
        p = os.path.join(d, f)
        if os.path.relpath(p, O).replace('\\', '/') not in L: os.remove(p)
for k, p in L.items(): t = os.path.join(O, k); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copyfile(p, t)
print(len(L), 'files', sum(map(os.path.getsize, L.values())), 'bytes')
