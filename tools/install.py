# SPDX-License-Identifier: GPL-3.0-or-later
"""Install a private, version-locked Windows runtime without pip or admin rights."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
import hashlib, json, shutil, sys, tempfile, zipfile

BASE = Path(__file__).resolve().parents[1]
PYTHON = '76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0'
EXIF = '5f3fbd6803f8e5850aa7c998e3d482b7c3cd6bd2729d642cfa3d7fd85953bd09'
EXIF_URL = 'https://sourceforge.net/projects/exiftool/files/exiftool-13.71_64.zip/download'
LOCK = json.loads((BASE/'tools/windows.json').read_text(encoding='utf-8'))

def verify(path, expected):
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
            raise ValueError(f'SHA256 mismatch: {path.name}')

def fetch(path, expected, source):
    if not path.exists():
        url = source()
        request = Request(url, headers={'User-Agent':'RUBICK-Media/2.0.0'})
        with urlopen(request, timeout=100) as response, path.open('xb') as f:
            if urlsplit(response.url).scheme != 'https':
                raise ValueError('HTTPS required')
            shutil.copyfileobj(response, f, 1024*1024)
    verify(path, expected)
    return path

def wheel_url(name, spec):
    with urlopen(spec['pypi'], timeout=45) as response:
        files = json.load(response)['urls']
    for entry in files:
        if entry['filename'].casefold() == name.casefold() and entry['digests']['sha256'] == spec['sha256']:
            url = entry['url']
            if urlsplit(url).scheme=='https' and urlsplit(url).hostname=='files.pythonhosted.org':
                return url
    raise ValueError(f'No matching wheel: {name}')

def install(cache, base=BASE):
    verify(cache/'python.zip', PYTHON)
    for name in ('runtime','exiftool'):
        path = base/name
        if path.exists() or path.is_symlink():
            raise FileExistsError('Use a clean new directory: '+str(path))
    with tempfile.TemporaryDirectory(dir=base, prefix='.setup-') as stage:
        rt = Path(stage)/'runtime'
        with zipfile.ZipFile(cache/'python.zip') as archive:
            archive.extractall(rt)
        (rt/'python313._pth').write_bytes(b'python313.zip\r\n.\r\n..\\src\r\n')
        for n,(name,spec) in enumerate(LOCK.items(),2):
            print(f'[{n}/6] {name}',flush=True)
            wheel = fetch(cache/name,spec['sha256'],lambda:wheel_url(name,spec))
            with zipfile.ZipFile(wheel) as archive:
                archive.extractall(rt, members=spec['members'])
        print('[6/6] ExifTool 13.71 x64',flush=True)
        exif = fetch(cache/'exif.zip',EXIF,lambda:EXIF_URL)
        with zipfile.ZipFile(exif) as archive:
            archive.extractall(stage)
        et = Path(stage)/'exiftool-13.71_64'
        (et/'exiftool(-k).exe').rename(et/'exiftool.exe')
        (rt/'.rubick-2.0.0').write_text('2.0.0\n', encoding='ascii')
        et.rename(base/'exiftool')
        try:
            rt.rename(base/'runtime')
        except Exception:
            (base/'exiftool').rename(et)
            raise

if __name__ == '__main__':
    install(Path(sys.argv[1]).resolve())
