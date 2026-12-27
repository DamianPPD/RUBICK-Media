# Components and credits

The Windows ZIP contains RUBICK Media source, artwork, launch scripts and license notices. Setup downloads six versioned archives on the user's computer. The locked filenames, hashes and selected wheel files are in [windows.json](tools/windows.json), [install.py](tools/install.py) and [setup.cmd](tools/setup.cmd).

| Component | Purpose | Upstream and notices |
| --- | --- | --- |
| CPython 3.13.12 x64 | Embedded interpreter and SQLite | [Python release](https://www.python.org/downloads/release/python-31312/) · PSF terms and included licenses in `runtime/LICENSE.txt` |
| PySide6 Essentials, Addons and Shiboken6 6.10.2 | Desktop interface, playback and SVG | [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.10.2) · [Qt sources](https://download.qt.io/archive/qt/6.10/6.10.2/submodules/) · [LGPL v3](licencje/LGPL-3) for the selected Qt modules |
| PyAV 16.1.0 | Frame access and video processing | [PyAV](https://github.com/PyAV-Org/PyAV/tree/v16.1.0) · BSD · see `runtime/av-16.1.0.dist-info/licenses` |
| FFmpeg libraries included by Qt and PyAV | Playback, encoding and muxing | [FFmpeg](https://ffmpeg.org/) · [PyAV build sources](https://github.com/PyAV-Org/pyav-ffmpeg) · applicable GPL or LGPL terms depend on the upstream build |
| ExifTool 13.71 by Phil Harvey | Metadata extraction in a separate process | [ExifTool](https://exiftool.org/) · [distribution](https://sourceforge.net/projects/exiftool/files/) · see the included Perl and Artistic/GPL notices |

See [component details](licencje/SKLADNIKI.txt) and [license texts](licencje/). The installer sets the embedded Python module path and renames the ExifTool executable. Other bundled upstream components retain their own terms. Review the applicable source and notice requirements before redistributing an installed environment.

The project banner and sample landscape use AI-generated artwork. Screenshots show the application running against demonstration data.
