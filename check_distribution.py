"""Validate a source distribution without a game APK, network or hashes."""
import argparse,json,re,sys
from pathlib import Path

REQUIRED=['README.md','VERSION','LICENSE_STATUS.md','THIRD_PARTY.md',
          'requirements.txt','app/editor.py','app/assets/studio.ico',
          'tools/studio_builder.py','tools/patch_startup.py',
          'tools/package_release.py','tools/build_editor.ps1',
          'native/ground_runtime.c','native/build_runtime.py',
          'evidence/sound_catalog.json','evidence/legacy_restore.json',
          'build_tools/zipalign.exe','build_tools/lib/apksigner.jar',
          'build_tools/NOTICE.txt','test_signing/wmw_mod_test.p12',
          'docs/BUILDING.md','docs/COMPATIBILITY.md','docs/PUBLISHING.md']
LOCAL_FOLDERS={'builds','imported','history','presets','projects','outputs','work',
               'dist','release','release-assets','.venv','venv'}

def check_repository(root):
    root=Path(root).resolve();missing=[p for p in REQUIRED if not (root/p).is_file()]
    if missing:raise ValueError('Missing required files: '+', '.join(missing))
    version=(root/'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+',version):raise ValueError('Invalid VERSION')
    files=[];forbidden=[]
    for p in root.rglob('*'):
        rel=p.relative_to(root)
        if set(rel.parts)&{'.git','__pycache__'}:continue
        if p.is_symlink():raise ValueError('Unexpected symlink: '+str(rel))
        if not p.is_file():continue
        if set(rel.parts)&LOCAL_FOLDERS:continue
        # Build products may exist locally but are never source export inputs.
        if p.name=='FluidStudio.exe' or rel.parts[:2]==('runtime','java'):continue
        files.append(p)
        if p.suffix.lower() in ['.apk','.aab','.apks','.xapk','.so','.dex']:
            forbidden.append(str(rel))
        if p.name=='editor_state.json' or p.name.startswith('.env'):
            forbidden.append(str(rel))
        if p.name.endswith(('.project.json','.profile.json','.build.json')):
            forbidden.append(str(rel))
        if p.suffix.lower() in ['.p12','.jks','.keystore','.key','.pem'] and rel.as_posix()!='test_signing/wmw_mod_test.p12':
            forbidden.append(str(rel))
        if p.stat().st_size>=100*1024*1024:forbidden.append(str(rel)+' (GitHub file limit)')
    if forbidden:raise ValueError('Unexpected public source input: '+', '.join(forbidden))
    sys.path.insert(0,str(root/'tools'))
    from studio_config import validate
    samples=[]
    for p in sorted((root/'examples').glob('*.json')):
        data=validate(json.loads(p.read_text(encoding='utf-8-sig')))
        if data.get('level_xml') or data.get('level_png') or data['custom_sounds']:
            raise ValueError('Example includes imported user resources')
        for f in data['fluids']:
            if any(f.get(k) for k in ['icon_png','particle_png','valve_png']):
                raise ValueError('Example includes imported image')
        samples.append(p.name)
    native={}
    for abi in ['arm64-v8a','armeabi-v7a']:
        raw=(root/'native'/(abi+'.bin')).read_bytes()
        meta=json.loads((root/'native'/(abi+'.json')).read_text(encoding='utf-8'))
        if len(raw)!=meta['size'] or meta.get('relocations')!=0 or meta.get('alignment')!=4096:
            raise ValueError('Invalid owned runtime metadata: '+abi)
        if any(type(v) is not int or v<0 or v>=len(raw) for v in meta['exports'].values()):
            raise ValueError('Export outside owned blob: '+abi)
        native[abi]={'bytes':len(raw),'exports':len(meta['exports']),'relocations':0}
    # Undo records consist of sparse original instruction blocks, not full libraries.
    legacy=json.loads((root/'evidence/legacy_restore.json').read_text(encoding='utf-8'))
    sparse={}
    for abi,record in legacy.items():
        size=sum(len(bytes.fromhex(raw)) for offset,raw in record['chunks'])
        if size>=record['original_size']//10:raise ValueError('Unexpectedly large undo record')
        sparse[abi]=size
    return {'version':version,'source_files':len(files),'forbidden_inputs':[],
            'examples_validated':samples,'native_owned_blobs':native,
            'legacy_sparse_bytes':sparse,'game_apk_required':False,
            'github_actions_run':False,'hash_validation':False}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--repository',type=Path,default=Path(__file__).resolve().parents[1])
    ap.add_argument('--report',type=Path);args=ap.parse_args();result=check_repository(args.repository)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
