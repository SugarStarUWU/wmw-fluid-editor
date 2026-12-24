"""Replace only the first laboratory PNG, preserving its XML objects."""
import argparse
import shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def import_png(source):
    dest=ROOT/'examples/reaction_lab'
    archived=dest/'source/oil_lab_user_v54.png'
    if source.resolve()!=archived.resolve():
        shutil.copyfile(source,archived)
    shutil.copyfile(archived,dest/'oil_lab.png')
    print('First-level PNG imported; laboratory XML objects preserved.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('png',type=Path,nargs='?',default=ROOT/'examples/reaction_lab/source/oil_lab_user_v54.png')
    import_png(parser.parse_args().png)
