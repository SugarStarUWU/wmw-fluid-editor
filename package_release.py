"""Create public portable and source archives without user/game files."""
import argparse,re,shutil,zipfile
from pathlib import Path

EVIDENCE=['terrain_093_host.json','terrain_093_abi.json','terrain_093_release.json',
          'github_distribution_093.json','sound_catalog.json','legacy_restore.json','portable_092.json',
          'corrosion_091_host.json','corrosion_091_abi.json',
          'corrosion_native_addresses.json','release_092_checks.json',
          'github_distribution_092.json']

def release_name(root):
    version=(root/'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+',version):raise ValueError('Invalid VERSION')
    return 'WMW_Fluid_Studio_'+version

def portable_files(root):
    version=(root/'VERSION').read_text(encoding='utf-8').strip()
    for name in ['FluidStudio.exe','README.md','快速开始.txt','VERSION','CHANGELOG.md',
                 'UPDATE_'+version+'_zh.md','THIRD_PARTY.md','LICENSE_STATUS.md',
                 '启动液体工坊.bat']:
        yield root/name
    yield from (root/'docs').rglob('*.md')
    for folder in ['runtime/java','build_tools','test_signing','licenses']:
        yield from (p for p in (root/folder).rglob('*') if p.is_file())
    for name in ['sound_catalog.json','legacy_restore.json']:
        yield root/'evidence'/name
    for abi in ['arm64-v8a','armeabi-v7a']:
        for suffix in ['.bin','.json']:yield root/'native'/(abi+suffix)
    yield root/'app/assets/studio.ico'

def source_files(root):
    for folder in ['app','tools','native','licenses','test_signing','build_tools',
                   'docs','examples','.github']:
        for p in (root/folder).rglob('*'):
            if not p.is_file() or '__pycache__' in p.parts:continue
            if p.suffix.lower() in ['.elf','.apk','.so','.pyc','.pyo','.pdb']:continue
            if p.suffix.lower()=='.exe' and not p.is_relative_to(root/'build_tools'):continue
            yield p
    yield from root.glob('*.md')
    for name in ['requirements.txt','BUILD_LOCAL.ps1','快速开始.txt',
                 '启动液体工坊.bat','VERSION','.gitignore','.gitattributes',
                 'runtime/README.md']:
        yield root/name
    for name in EVIDENCE:
        p=root/'evidence'/name
        if p.is_file():yield p

def write_zip(path,root,files,name=None):
    name=name or release_name(root)
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files:
            z.write(p,(Path(name)/p.relative_to(root)).as_posix())

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--destination',type=Path,required=True)
    ap.add_argument('--source-only',action='store_true',help='No EXE or JRE required')
    args=ap.parse_args();root=Path(__file__).resolve().parents[1]
    from check_distribution import check_repository
    check_repository(root)
    dest=args.destination.resolve();name=release_name(root)
    source=list(source_files(root));portable=[]
    if not args.source_only:
        if not (root/'runtime/java/bin/java.exe').is_file():
            raise SystemExit('Run tools/fetch_runtime.py or supply the portable JRE first.')
        portable=list(portable_files(root))
    missing=[str(p.relative_to(root)) for p in source+portable if not p.is_file()]
    if missing:raise SystemExit('Missing files: '+', '.join(missing))
    outputs=[dest/(name+'_Source.zip')]
    if not args.source_only:outputs.extend([dest/name,dest/(name+'_Windows.zip')])
    if any(p.exists() for p in outputs):raise SystemExit('Output exists; choose another destination.')
    dest.mkdir(parents=True,exist_ok=True)
    if portable:
        release=dest/name;release.mkdir()
        for p in portable:
            q=release/p.relative_to(root);q.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(p,q)
        write_zip(dest/(name+'_Windows.zip'),root,portable,name)
        print('Portable:',release)
    write_zip(dest/(name+'_Source.zip'),root,source,name)
    print('Source:',dest/(name+'_Source.zip'))

if __name__=='__main__':main()
