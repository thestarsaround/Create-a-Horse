# Makes "Create a Horse.exe" next to the library. Run: python build.py <folder for its working files>
import os, shutil, subprocess, sys
A = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app')); H = os.path.abspath(os.path.join(A, '..', '..')); W = os.path.abspath(sys.argv[1]); N = "Create a Horse"
subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onefile', '--windowed', '--name', N, '--icon', A + '/icon.ico', '--add-data', A + '/ui;ui', '--add-data', A + '/icon.ico;.', '--add-binary', os.path.join(H, '..', '..', 'Image Converter', 'texconv.exe') + ';.',
                '--workpath', W + '/build', '--specpath', W, '--distpath', W + '/dist', '--exclude-module', 'tkinter', A + '/server.py'], check=True)
shutil.copy2(os.path.join(W, 'dist', N + '.exe'), H); print('done', os.path.getsize(os.path.join(H, N + '.exe')))
