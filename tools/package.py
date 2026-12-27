# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a Windows first-run download with the Python standard library."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
NAME = "RUBICK-Media-2.0.0"
REQUIRED = """START.cmd CZYTAJ.txt LICENSE THIRD_PARTY.md RUBICK-Media.ico
tools/setup.cmd tools/windows.json tools/install.py
Ikony/Katalog.html Ikony/katalog.json Ikony/RUBICK.png
licencje/Artistic licencje/GPL-2 licencje/GPL-3 licencje/LGPL-2.1
licencje/LGPL-3 licencje/SKLADNIKI.txt""".split()


def build():
    files = [ROOT / f for f in REQUIRED]
    files.extend(ROOT.glob("src/*.py"))
    files.extend(ROOT.glob("Ikony/*.svg"))
    if ROOT / "src/start.py" not in files:
        raise ValueError("Missing entry point")
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    package = out / (NAME + "-Windows-x64.zip")
    with ZipFile(package, "w") as archive:
        for path in sorted(files):
            if path.resolve() != path or not path.is_file():
                raise ValueError(path)
            item = ZipInfo(NAME + "/" + path.relative_to(ROOT).as_posix(), (2026, 12, 27, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, path.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(package) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP verification failed")
    record = sha256(package.read_bytes()).hexdigest() + "  " + package.name + "\n"
    (out / "SHA256SUMS.txt").write_bytes(record.encode("ascii"))
    print(record.strip())


if __name__ == "__main__":
    build()
