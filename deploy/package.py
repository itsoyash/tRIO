"""Build the deployment archive from a positive list, excluding local configuration."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import sys

ROOT = Path(__file__).resolve().parents[1]
FILES = ('account.html','Dokane.html','accounts.py','workspace.py','pilot.py',
         'register.py','stores.py','management.js','barcode.js','manage.html','pico.py','pico_tools.py','requirements.txt')


def package(path):
    with ZipFile(path,'w',compression=ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(ROOT/'outputs'/name,name)
    with ZipFile(path) as archive:
        assert archive.testzip() is None and set(archive.namelist()) == set(FILES)


if __name__ == '__main__':
    package(sys.argv[1])
