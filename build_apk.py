#!/usr/bin/env python3
"""Build the isolated Oil6 app from the original user-owned APK.

No input/output hash loop, authorization changes, package-class renaming, or
installation. Native instruction guards identify the binary porting baseline.
"""
import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import zipfile
from patch_native import patch
from patch_startup import patch_startup_package

ROOT=Path(__file__).resolve().parents[1]
OLD_PACKAGE='com.Mystery.gua'
TEST_PACKAGE='com.Mystery.oil'


def patch_manifest(data, version_code, version_name):
    b=bytearray(data);pos=8;strings=[];changes=[]
    while pos<len(b):
        typ,hs,size=struct.unpack_from('<HHI',b,pos)
        if typ==1:
            count,styles,flags,start,style_start=struct.unpack_from('<IIIII',b,pos+8)
            for idx in range(count):
                off=struct.unpack_from('<I',b,pos+hs+4*idx)[0];q=pos+start+off
                if flags&0x100:
                    def leng(q):
                        n=b[q]
                        return (((n&127)<<8)|b[q+1],q+2) if n&128 else (n,q+1)
                    chars,q=leng(q);length,q=leng(q);encoding='utf-8'
                else:
                    chars=struct.unpack_from('<H',b,q)[0];q+=2
                    if chars&0x8000:
                        chars=((chars&0x7fff)<<16)|struct.unpack_from('<H',b,q)[0];q+=2
                    length=chars*2;encoding='utf-16le'
                s=bytes(b[q:q+length]).decode(encoding);strings.append(s)
                if s==OLD_PACKAGE or s=='1.18.2':
                    new=TEST_PACKAGE if s==OLD_PACKAGE else version_name
                    raw=new.encode(encoding)
                    if len(raw)!=length:raise ValueError('same-length manifest string required')
                    b[q:q+length]=raw;changes.append(dict(old=s,new=new))
        elif typ==0x102:
            name=struct.unpack_from('<I',b,pos+20)[0]
            if strings[name]=='manifest':
                start,attrsize,count=struct.unpack_from('<HHH',b,pos+24)
                for idx in range(count):
                    q=pos+16+start+idx*attrsize
                    ni=struct.unpack_from('<I',b,q+4)[0]
                    if strings[ni]=='versionCode':
                        old=struct.unpack_from('<I',b,q+16)[0]
                        struct.pack_into('<I',b,q+16,version_code)
                        changes.append(dict(attribute='versionCode',old=old,new=version_code))
        if size<=0:raise ValueError('invalid manifest chunk')
        pos+=size
    if len(changes)!=3:raise ValueError('expected package, version name and version code edits')
    return bytes(b),changes


def run_process(argv):
    result=subprocess.run(argv,capture_output=True,text=True,encoding='utf-8',errors='replace',
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    if result.returncode:
        raise RuntimeError('构建工具执行失败：'+str(argv[0])+'\n'+result.stdout+'\n'+result.stderr)
    return result


def build(args):
    from fluid_config import load
    config=load(args.profile) if args.profile else None
    if config:
        args.version_code=config['version_code']; args.version_name=config['version_name']
    src=args.apk.resolve();out=args.output.resolve();sdk=args.tools.resolve()
    if src==out:raise ValueError('input APK must not be overwritten')
    key=(args.keystore or ROOT/'test_signing/wmw_mod_test.p12').resolve()
    if not key.exists():raise FileNotFoundError('Use the supplied fixed test keystore: '+str(key))
    java=args.java or shutil.which('java')
    if not java:raise FileNotFoundError('Java runtime required')
    aligner=sdk/('zipalign.exe' if os.name=='nt' else 'zipalign')
    signer=['java','-jar',str(sdk/'lib/apksigner.jar')]
    signer[0]=str(java)
    out.parent.mkdir(parents=True,exist_ok=True)
    logs={};startup=None;manifest=None
    with tempfile.TemporaryDirectory(prefix='wmw_oil6_') as temp:
        temp=Path(temp);unsigned=temp/'unsigned.apk';aligned=temp/'aligned.apk'
        extra={}
        if not args.no_lab:
            level_dir=ROOT/'examples'/('reaction_lab' if args.lab=='reaction' else '')
            for asset in ['Levels/first_dig.xml','Levels/first_dig.png','Objects/touch_spout_oil.hs']:
                filename={'Levels/first_dig.xml':'oil_lab.xml','Levels/first_dig.png':'oil_lab.png',
                          'Objects/touch_spout_oil.hs':'touch_spout_oil.hs'}[asset]
                folder=ROOT/'examples' if asset.startswith('Objects/') else level_dir
                extra['assets/'+asset]=(folder/filename).read_bytes()
        if config and config['level_png']:
            png=Path(config['level_png']).resolve()
            if not png.is_file():raise FileNotFoundError('关卡 PNG 不存在：'+str(png))
            from PIL import Image
            with Image.open(png) as im:
                if im.format!='PNG' or im.size!=(90,120):raise ValueError('当前实验室 PNG 需要 90×120 像素')
            extra['assets/Levels/first_dig.png']=png.read_bytes()
        if config:
            extra['assets/Mods/fluid_profile.json']=json.dumps({k:v for k,v in config.items() if k!='level_png'},ensure_ascii=False,indent=2).encode('utf-8')
        with zipfile.ZipFile(src) as z,zipfile.ZipFile(unsigned,'w') as dest:
            for item in z.infolist():
                name=item.filename
                if name.startswith('META-INF/') and (name.upper().endswith(('.RSA','.DSA','.EC','.SF')) or name=='META-INF/MANIFEST.MF'):
                    continue
                data=z.read(name)
                if name=='AndroidManifest.xml':data,manifest=patch_manifest(data,args.version_code,args.version_name)
                elif name=='classes.dex':data,startup=patch_startup_package(data,TEST_PACKAGE)
                elif name.startswith('lib/') and name.endswith('/libwmw.so'):
                    abi=name.split('/')[1];data,changes,source=patch(data,abi,config=config)
                    logs[abi]=dict(changes=changes,source=source)
                if name in extra:data=extra.pop(name)
                dest.writestr(copy.copy(item),data)
            for name,data in extra.items():dest.writestr(name,data,compress_type=zipfile.ZIP_DEFLATED)
        run_process([str(aligner),'-f','-P','16','4',str(unsigned),str(aligned)])
        run_process(signer+['sign','--ks',str(key),'--ks-key-alias','wmwmod',
                       '--ks-pass','pass:wmwmodtest','--key-pass','pass:wmwmodtest',
                       '--v1-signing-enabled','true','--v2-signing-enabled','true',
                       '--v3-signing-enabled','false','--v4-signing-enabled','false',
                       '--out',str(out),str(aligned)])
    log=dict(version_code=args.version_code,version_name=args.version_name,package=TEST_PACKAGE,
             level_lab='original' if args.no_lab else args.lab,
             oil_id=5,total_types=6,native=logs,manifest=manifest,startup_package_fix=startup,
             editor_profile=config,tests='Runtime tests NOT RUN, at user request. Older version records are historical.',
             input_apk_untouched=True,output_bytes=out.stat().st_size,
             original_types='0-4 retained; no legacy substitute patch applied',
             signature='signed with supplied wmwmod PKCS12 test key; no verification command run')
    out.with_suffix('.build.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf-8')
    evidence=ROOT/'evidence/current';evidence.mkdir(parents=True,exist_ok=True)
    for abi,details in logs.items():
        (evidence/(abi+'.patch.json')).write_text(json.dumps(details,indent=2),encoding='utf-8')
        folder=evidence/abi;folder.mkdir(exist_ok=True)
        for previous in folder.glob('*.s'):
            if previous.stem not in details['source']['thunks']:
                previous.unlink()  # generated files only; previous source ZIPs retained
        for name,thunk in details['source']['thunks'].items():
            (folder/(name+'.s')).write_text('// VA '+thunk['va']+'\n'+thunk['assembly']+'\n',encoding='utf-8')
    (ROOT/'evidence/layout_oil6.json').write_text(json.dumps({
        'fluid_count':6,'oil_id':5,'name_mapping':{'Steam':0,'Water':1,'Mud/WetMud/DryMud':2,
        'ContaminatedWater':3,'Lava/Ooze':4,'Oil':5},
        'abis':{abi:details['source']['layout'] for abi,details in logs.items()},
        'instance_layout':{'arm64-v8a':{'sizeof':0x3d350,'fluid_stride':240,'count_A':0x3d2e0,'count_B':0x3d310,'oil_sound_pending':0x3d340},
                           'armeabi-v7a':{'sizeof':0x3d270,'fluid_stride':200,'count_A':0x3d200,'count_B':0x3d230,'oil_sound_pending':0x3d260}},
        'collision_index':'6*a+b','collision_entries':36,
        'status':'code generated and APK packaged; runtime observations recorded separately'},indent=2),encoding='utf-8')
    baseline=json.loads((ROOT/'evidence/functions_baseline.json').read_text(encoding='utf-8'))
    (ROOT/'evidence/functions.json').write_text(json.dumps({
        'baseline_functions':baseline,'oil6_thunks':{abi:details['source']['thunks'] for abi,details in logs.items()},
        'patch_sites':{abi:details['changes'] for abi,details in logs.items()},
        'address_kind':'ELF virtual addresses, not assumed file offsets'},indent=2),encoding='utf-8')
    (ROOT/'evidence/native_tests.json').write_text(json.dumps({
        'status':'NOT_RUN_EDITOR','reason':'User explicitly requested implementation and packaging without testing',
        'android_installation':False,'gameplay':False,'local_function_execution':False,
        'historical_runtime_observations':['runtime_v48.json','runtime_v49.json'],
        'historical_results':'history/Original_Project_20261105.zip, do not apply to Oil6'},indent=2),encoding='utf-8')
    print(json.dumps(dict(apk=str(out),package=TEST_PACKAGE,versionCode=args.version_code,
                         versionName=args.version_name,types=6,Oil=5,tests='not run'),indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('apk',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--tools',type=Path,required=True);p.add_argument('--java',type=Path)
    p.add_argument('--profile',type=Path,help='液体编辑器 JSON 配置')
    p.add_argument('--keystore',type=Path);p.add_argument('--no-lab',action='store_true')
    p.add_argument('--lab',choices=['reaction','comparison'],default='reaction')
    p.add_argument('--version-code',type=int,default=55)
    p.add_argument('--version-name',default='1.19.2',help='six ASCII characters, to retain string-pool lengths')
    build(p.parse_args())
