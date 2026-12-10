#!/usr/bin/env python3
"""Crea imágenes ligeras conservando los originales; después actualiza el catálogo."""
import subprocess
import tempfile
import argparse
import re
from pathlib import Path
from importlib.machinery import SourceFileLoader

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'assets/fotos'
TARGET = ROOT / 'assets/optimizado'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--force', action='store_true', help='Regenera también las versiones existentes')
args = parser.parse_args()

def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)

# Orientación EXIF -> operaciones de sips que dejan la foto derecha.
ORIENTATIONS = {
    2: ['-f', 'horizontal'],
    3: ['-r', '180'],
    4: ['-f', 'vertical'],
    5: ['-r', '90', '-f', 'horizontal'],
    6: ['-r', '90'],
    7: ['-r', '270', '-f', 'horizontal'],
    8: ['-r', '270'],
}

def orientation(source):
    value = subprocess.check_output(['exiftool', '-n', '-s3', '-Orientation', str(source)], text=True).strip()
    return int(value or 1)

def upright(source, temporary):
    """Gira los píxeles: muchos navegadores ignoran la orientación EXIF en WebP."""
    operations = ORIENTATIONS.get(orientation(source))
    if not operations:
        return source
    current = source
    # Una operación por paso para que sips respete el orden.
    for step in range(0, len(operations), 2):
        output = Path(temporary) / f'upright-{step}.png'
        run('sips', '-s', 'format', 'png', *operations[step:step + 2], str(current), '--out', str(output))
        current = output
    return current

for source in sorted(SOURCE.rglob('*')):
    if source.suffix.lower() not in {'.jpg', '.jpeg', '.png'}:
        continue
    for folder, size, quality in [('fotos', 1600, '80'), ('miniaturas', 480, '75')]:
        target = TARGET / folder / source.relative_to(SOURCE).with_suffix(source.suffix + '.webp')
        target.parent.mkdir(parents=True, exist_ok=True)
        if not args.force and target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
            continue
        with tempfile.TemporaryDirectory() as temporary:
            # Las fotos ya derechas se convierten directamente, sin pasar por
            # el decodificador de sips (puede dar imágenes negras en algunos entornos).
            image = upright(source, temporary)
            info = subprocess.check_output(['sips', '-g', 'pixelWidth', '-g', 'pixelHeight', str(image)], text=True)
            width = int(re.search(r'pixelWidth: (\d+)', info)[1])
            height = int(re.search(r'pixelHeight: (\d+)', info)[1])
            scale = min(1, size / max(width, height))
            resized = str(Path(temporary) / 'image.webp')
            run('cwebp', '-quiet', '-metadata', 'icc', '-resize', str(max(1, round(width * scale))), str(max(1, round(height * scale))), '-q', quality, str(image), '-o', resized)
            Path(resized).replace(target)

catalog = SourceFileLoader('catalog', str(ROOT / 'actualizar-fotos.py')).load_module()
print(f'Catálogo actualizado: {catalog.update()} fotos y videos.')
