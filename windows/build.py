"""Build the Windows installer from a clean checkout and a dedicated venv."""
import argparse
from importlib import metadata
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.1.0'
ASSETS = ['app.js', 'review.js', 'index.html', 'folio.css', 'sw.js', 'manifest.webmanifest',
          'reading.js', 'reading.css', 'icon-180.png', 'icon-192.png', 'icon-512.png', 'LICENSE', 'README.md']
PLUGIN = ['_meta.lua', 'main.lua', 'highlights.lua', 'receive.lua']
PATCHES = ['1-folio-resume.lua', '2-folio-usb.lua', '2-reading-type.lua', '9-folio-resume.lua']


def build(compiler, out):
    out.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='build-',dir=out))
    icon = stage/'Folio.ico'
    with Image.open(ROOT/'icon-512.png') as image:
        image.save(icon, sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
    args = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--windowed', '--onedir',
            '--noupx', '--name', 'Folio', '--icon', str(icon), '--exclude-module', 'PIL',
            '--distpath', str(stage/'dist'), '--workpath', str(stage/'work'), '--specpath', str(stage)]
    files = [(ROOT/name, '.') for name in ASSETS] + [(icon, '.')]
    files.extend((ROOT/'bookdrop.koplugin'/name, 'bookdrop.koplugin') for name in PLUGIN)
    files.extend((ROOT/'extras'/'patches'/name, 'extras/patches') for name in PATCHES)
    for source, dest in files:
        args.extend(['--add-data', f'{source};{dest}'])
    subprocess.run(args + [str(ROOT/'windows_app.py')], cwd=stage, check=True)
    bundle = stage/'dist'/'Folio'
    for path in bundle.rglob('*'):
        if path.suffix.lower() in {'.epub','.kfx','.mdx','.pdf','.url','.log','.json'} or path.name=='pair.lua':
            raise ValueError(f'Unexpected file in bundle: {path.name}')
    licenses = bundle/'licenses'
    licenses.mkdir()
    (licenses/'Python.txt').write_bytes((Path(sys.base_prefix)/'LICENSE.txt').read_bytes())
    for name, filename in [('segno','LICENSE'), ('pyinstaller','COPYING.txt')]:
        license_file = next(f for f in metadata.files(name) if f.name==filename)
        (licenses/(name+'.txt')).write_bytes(license_file.locate().read_bytes())
    subprocess.run([str(compiler), '/Qp', f'/DStage={stage}', f'/DVersion={VERSION}',
                    f'/O{out}', str(ROOT/'windows'/'setup.iss')], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('compiler', type=Path, help='Path to Inno Setup 7 ISCC.exe')
    parser.add_argument('--out', type=Path, default=ROOT/'dist')
    options = parser.parse_args()
    build(options.compiler.resolve(), options.out.resolve())
