# Build and test

## Windows release ZIP

From a clean source checkout use Python 3.13 and run `python tools/package.py`. The standard-library packager creates `dist/RUBICK-Media-2.0.0-Windows-x64.zip` and `dist/SHA256SUMS.txt`. It includes the source modules and launcher. It excludes local runtimes, archives and sample media.

On Windows, compare the SHA-256 printed by `Get-FileHash .\RUBICK-Media-2.0.0-Windows-x64.zip` with the release checksum. Extract to a new writable directory. Run **START.cmd** and press **Y**. The first launch uses Windows PowerShell, embedded CPython and HTTPS. Each dependency is checked against its pinned SHA-256 before extraction. No system Python is needed for normal use.

If a download fails, check network access and free space. If setup reports a checksum mismatch, stop and check the upstream file. Keep verification enabled. Use a fresh application directory for upgrades and reopen the same archive.

## Development tests on Linux

Use Python 3.13, ExifTool and the FFmpeg command line. On Ubuntu install `libimage-exiftool-perl ffmpeg libegl1 libxkbcommon0` first.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt Pillow
PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
python tools/package.py
(cd dist && sha256sum --check SHA256SUMS.txt)
```

Tests create temporary sample files. The test suite does not verify Windows shell integration or GPU driver behavior. For a Windows smoke test, check installation in a directory with spaces, a second launch offline, playback, a JPG capture, an edited clip with one mute and a merge. Use disposable sample media and an empty test archive.
