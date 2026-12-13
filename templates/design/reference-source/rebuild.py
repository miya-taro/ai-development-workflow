"""Rebuild the GPL reference data; this utility itself is MIT licensed."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


def rebuild(destination):
    source=Path(__file__).resolve().parent
    manifest=json.loads((source/'manifest.json').read_text(encoding='utf-8'))
    parts={}
    for name,digest in manifest.items():
        path=(source/'parts'/name).resolve(strict=True)
        if not path.is_relative_to((source/'parts').resolve()):
            raise ValueError('Part is outside the reference source directory.')
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError(f'Source part changed without a manifest update: {name}')
        parts[name]=data
    destination=Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open('xb') as output:
        with ZipFile(output,'w',ZIP_DEFLATED) as archive:
            for name,data in parts.items():archive.writestr(name,data)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    rebuild(parser.parse_args().output)
