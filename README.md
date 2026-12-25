# Create a Horse

A Windows app for painting horses in the style of Star Stable, looking at them in 3D, and putting them into an offline version of the game on your own computer.

This is a fan project. It is not made, checked or supported by Star Stable Entertainment. Star Stable and its horses, tack and pictures belong to them.

## Install

1. Download **Create-a-Horse-Setup.exe** from the [newest release](https://github.com/thestarsaround/Create-a-Horse/releases/latest).
2. Start it. It downloads the app (about 2.9 GB) and makes a shortcut. If the connection breaks, start it again and it goes on where it stopped.

You need 64-bit Windows 10 or 11. Windows may say it protected your PC, because the app has no paid certificate: click "More info", then "Run anyway".

## Updates

When it is open, the app looks for a newer version here and downloads it in the background. It is put in place when you close the app. Every update is signed, and the app refuses one that is not. The app sends nothing about you or your computer. GitHub sees the download, as with any web page.

## The code

- `source/app`: the app (Python) and its window (`ui`: HTML, CSS, JavaScript)
- `source/build`: the scripts that made the library, the app and the installer

Not in here: the library with the models and pictures (it comes with the release), the pictures taken from the game that the build scripts read, the key that signs updates, and the scripts that test the app in a running game. If you make your own version, use your own key and web address in `source/app/update.py`.

To build the app you need Python with PyInstaller and Pillow, and `texconv.exe` from Microsoft's DirectXTex in a folder `Image Converter` next to the app's folder:

    python source/build/build.py <folder for working files>

## Copyright

Copyright (c) 2026 thestarsaround. All rights reserved. You may download the app and use it. You may look at the code here, but please do not reuse it, change it or share your own version without asking first.

The names, models and pictures of Star Stable belong to Star Stable Entertainment.
