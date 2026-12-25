"""python setup.py <working folder> [where to put it] [--all]: "Create a Horse Setup.exe", small, downloads the newest version from the address in app/update.py.
With --all: one big file with everything in it (build the app first, build.py)."""
import os, sys, struct, subprocess, zipfile, shutil
D = os.path.dirname(os.path.abspath(__file__)); H = os.path.abspath(os.path.join(D, '..', '..', '..')); ALL = '--all' in sys.argv; V = [a for a in sys.argv if a != '--all']; W = os.path.abspath(V[1]); O = os.path.join(V[2] if len(V) > 2 else os.path.join(H, '..'), 'Create a Horse Setup.exe')
os.makedirs(W, exist_ok=True); stub = os.path.join(W, 'stub.exe'); csc = os.path.join(os.environ['SystemRoot'], r'Microsoft.NET\Framework64\v4.0.30319\csc.exe')
sys.path.insert(0, os.path.join(H, 'source', 'app')); sys.dont_write_bytecode = True; import update
if not ALL and not update.WHERE: raise SystemExit('No web address in app/update.py yet.')
made = os.path.join(W, 'Made.cs')
with open(made, 'w') as f: f.write('static class Made { public const string WHERE = "%s", KEY = "%X"; }' % (update.WHERE, update.KEY))
subprocess.run([csc, '/nologo', '/target:winexe', '/optimize', '/out:' + stub, '/win32icon:' + os.path.join(H, 'source', 'app', 'icon.ico'), '/win32manifest:' + os.path.join(D, 'app.manifest'), '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll', '/r:System.Web.Extensions.dll', os.path.join(D, 'setup.cs'), made], check=True)
if not ALL: shutil.copyfile(stub, O); print(O, os.path.getsize(O), 'bytes'); sys.exit()
t = O + '.part'; shutil.copyfile(stub, t); a = os.path.getsize(t); n = 0; Z = os.path.join(W, 'all.zip')
with zipfile.ZipFile(Z, 'w') as z:
    z.write(os.path.join(H, 'Create a Horse.exe'), 'Create a Horse.exe')
    for top in ('fonts', 'library'):
        for d, _, F in os.walk(os.path.join(H, top)):
            for f in F: p = os.path.join(d, f); z.write(p, os.path.relpath(p, H).replace('\\', '/'), zipfile.ZIP_DEFLATED if f.endswith(('.bin', '.json')) else zipfile.ZIP_STORED); n += 1
with open(t, 'ab') as o, open(Z, 'rb') as i: shutil.copyfileobj(i, o, 1 << 22); o.write(struct.pack('<Q', os.path.getsize(Z)) + b'CAHSETUP')
os.remove(Z)
if os.path.getsize(t) >= 4 << 30: raise SystemExit('Windows cannot start programs over 4 GB.')
os.replace(t, O); print(O, n, 'files', round(os.path.getsize(O) / 1e9, 2), 'GB')
