"""Import an original/edited APK and rebuild from reversible native port data."""
import argparse,copy,json,os,struct,tempfile,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from studio_config import project as new_project,validate,migrate,BASE,COLORS
from studio_audio import catalogue,aliases,selected_keys
from studio_native import patch
from studio_undo import make as make_undo,restore
from build_apk import run_process
from patch_startup import patch_startup_package
ROOT=Path(__file__).resolve().parents[1]
PROJECT_ASSET='assets/Mods/fluid_project.json'
UNDO_ASSET='assets/Mods/fluid_undo.json'

def read_manifest(data):
 b=bytearray(data);strings=[];entries=[];attrs={};pos=8
 while pos<len(b):
  typ,hs,size=struct.unpack_from('<HHI',b,pos)
  if typ==1:
   count,_,flags,start,_=struct.unpack_from('<IIIII',b,pos+8)
   for idx in range(count):
    q=pos+start+struct.unpack_from('<I',b,pos+hs+4*idx)[0]
    if flags&0x100:
     def length(q):
      n=b[q];return ((((n&127)<<8)|b[q+1]),q+2) if n&128 else (n,q+1)
     chars,q=length(q);n,q=length(q);enc='utf-8'
    else:
     n=struct.unpack_from('<H',b,q)[0];q+=2
     if n&0x8000:n=((n&0x7fff)<<16)|struct.unpack_from('<H',b,q)[0];q+=2
     n*=2;enc='utf-16le'
    strings.append(bytes(b[q:q+n]).decode(enc));entries.append((q,n,enc))
  elif typ==0x102 and strings[struct.unpack_from('<I',b,pos+20)[0]]=='manifest':
   start,astride,count=struct.unpack_from('<HHH',b,pos+24)
   for i in range(count):
    q=pos+16+start+i*astride;name=strings[struct.unpack_from('<I',b,q+4)[0]];raw=struct.unpack_from('<I',b,q+8)[0];kind=b[q+15];v=struct.unpack_from('<I',b,q+16)[0]
    if name in ['package','versionName','versionCode']:attrs[name]={'value':strings[v if kind==3 else raw] if kind==3 or raw!=0xffffffff and name!='versionCode' else v,'index':v if kind==3 else raw,'offset':q+16}
  if size<=0:raise ValueError('Manifest 格式错误')
  pos+=size
 return b,strings,entries,attrs

def patch_manifest(data,code,name):
 b,strings,entries,a=read_manifest(data);pkg=a['package']['value']
 if pkg not in ['com.Mystery.gua','com.Mystery.oil']:raise ValueError('当前只适配此 WMW1 样本及其测试包')
 for key,value in [('package','com.Mystery.oil'),('versionName',name)]:
  q,n,enc=entries[a[key]['index']];raw=value.encode(enc)
  if len(raw)!=n:raise ValueError('Manifest 字符串长度不适配')
  b[q:q+n]=raw
 struct.pack_into('<I',b,a['versionCode']['offset'],code)
 return bytes(b),pkg

def read_apk(path,workspace=None):
 with zipfile.ZipFile(path) as z:
  if PROJECT_ASSET in z.namelist():p=validate(json.loads(z.read(PROJECT_ASSET)));kind='studio'
  elif 'assets/Mods/fluid_profile.json' in z.namelist():p=validate(json.loads(z.read('assets/Mods/fluid_profile.json')));kind='editor01'
  else:p=new_project();kind='original'
  _,_,_,attrs=read_manifest(z.read('AndroidManifest.xml'))
  p['audio_catalog']=catalogue(z)
  p['version_code']=max(137,p['version_code'],attrs['versionCode']['value']+1)
  from studio_config import version_name
  p['version_name']=version_name(p['version_code'])
  if workspace:
   workspace=Path(workspace);workspace.mkdir(parents=True,exist_ok=True)
   for ext,key in [('xml','level_xml'),('png','level_png')]:
    name=f'assets/Levels/first_dig.{ext}'
    if name in z.namelist():
     dest=workspace/f'first_dig.{ext}';dest.write_bytes(z.read(name));p[key]=str(dest.resolve())
  return p,{'kind':kind,'package':attrs['package']['value'],'version_code':attrs['versionCode']['value'],'source':str(Path(path).resolve())}

def xml_edits(data,renames):
 if not renames:return data
 try:root=ET.fromstring(data)
 except ET.ParseError:return data
 changed=False;lookup={k.lower():v for k,v in renames.items()}
 for prop in root.iter('Property'):
  key=prop.get('name','');v=prop.get('value')
  if (key.startswith('FluidType') or key in ['StartingFluidType','AllowedFluid']) and isinstance(v,str) and v.lower() in lookup:
   prop.set('value',lookup[v.lower()]);changed=True
 if not changed:return data
 ET.indent(root,space='  ')
 return b'<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(root,encoding='utf-8')+b'\n'

def color_asset(data,archive=None):
 try:r=ET.fromstring(data)
 except ET.ParseError:return data
 props=r.find('DefaultProperties')
 if props is None or props.find("Property[@name='Type'][@value='switch']") is None:return data
 sprites=[s.get('filename','') for s in r.findall('Sprites/Sprite')]
 gears=[s for s in sprites if 'gear' in s.lower()]
 images=[]
 for sprite in gears or sprites:
  frames=[]
  if archive:
   try:frames=[f.get('name','') for f in ET.fromstring(archive.read('assets/'+sprite.lstrip('/'))).iter('Frame')]
   except (KeyError,ET.ParseError):pass
  images.extend(frames or [sprite])
 images=' '.join(images).lower().replace('puprle','purple')
 # In this sample the "brown" sprite actually references GEAR_PUPRLE.
 # Resolve its frames rather than assuming the asset filename is its color.
 index=next((i for i,c in enumerate(COLORS) if i and c in images),0)
 if not index and 'orange' in images:index=COLORS.index('red')
 old=props.find("Property[@name='WMWColorIndex']")
 if old is None:old=ET.SubElement(props,'Property',name='WMWColorIndex')
 old.set('value',str(index));ET.indent(r,space='  ')
 return b'<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(r,encoding='utf-8')+b'\n'

def pack(args):
 print('步骤 1/5 · 整理工程与关卡资源',flush=True)
 p=validate(args.project);src=Path(args.apk).resolve();out=Path(args.output).resolve()
 if src==out:raise ValueError('不能覆盖输入 APK')
 out.parent.mkdir(parents=True,exist_ok=True);logs={};undo={}
 with zipfile.ZipFile(src) as z,tempfile.TemporaryDirectory(prefix='wmw_studio_') as tmp:
  tmp=Path(tmp);oldkind='studio' if PROJECT_ASSET in z.namelist() else 'editor01' if 'assets/Mods/fluid_profile.json' in z.namelist() else 'original'
  oldundo=json.loads(z.read(UNDO_ASSET)) if UNDO_ASSET in z.namelist() else json.loads((ROOT/'evidence/legacy_restore.json').read_text(encoding='utf-8')) if oldkind=='editor01' else {}
  p['audio_catalog']=catalogue(z)
  audio_keys=selected_keys(p)
  from studio_custom_audio import assets as audio_assets,merged_catalog
  replacements=audio_assets(p)
  for key,ext in [('level_xml','xml'),('level_png','png')]:
   file=p[key]
   if file:
    file=Path(file)
    if not file.is_file():raise ValueError('找不到关卡文件：'+str(file))
    data=file.read_bytes()
    if ext=='xml':
     r=ET.fromstring(data)
     if r.tag!='Objects':raise ValueError('关卡 XML 根节点应为 Objects')
    else:
     import io
     from PIL import Image
     with Image.open(io.BytesIO(data)) as im:
      if im.format!='PNG':raise ValueError('地形图片必须为 PNG')
    replacements[f'assets/Levels/first_dig.{ext}']=data
  if (bool(p['level_xml'])!=bool(p['level_png'])):raise ValueError('关卡 XML 和 PNG 请一起选择，或都留空保留 APK 中的关卡')
  from studio_media import collect
  replacements.update(collect(p,z,replacements.get('assets/Levels/first_dig.xml',z.read('assets/Levels/first_dig.xml'))))
  from studio_level import prepare_level
  level_key='assets/Levels/first_dig.xml'
  level_repairs=[]
  if level_key in replacements:
   replacements[level_key],level_repairs=prepare_level(replacements[level_key],z,replacements)
  with zipfile.ZipFile(tmp/'unsigned.apk','w') as dest:
   for item in z.infolist():
    name=item.filename
    if name.startswith('META-INF/') and (name.upper().endswith(('.RSA','.DSA','.EC','.SF')) or name=='META-INF/MANIFEST.MF'):continue
    if name in [PROJECT_ASSET,UNDO_ASSET,'assets/Mods/fluid_profile.json']:continue
    data=replacements.pop(name,z.read(name))
    if name=='assets/Audio/sounds.xml':data=aliases(data,merged_catalog(p),audio_keys)
    if name=='AndroidManifest.xml':data,oldpkg=patch_manifest(data,p['version_code'],p['version_name'])
    elif name=='classes.dex':
     # Manifest precedes classes.dex in this input; read independently if ZIP order differs.
     _,_,_,attrs=read_manifest(z.read('AndroidManifest.xml'))
     if attrs['package']['value']=='com.Mystery.gua':data,_=patch_startup_package(data,'com.Mystery.oil')
    elif name.startswith('lib/') and name.endswith('/libwmw.so'):
     abi=name.split('/')[1]
     original=restore(data,oldundo[abi]) if oldundo else data
     print('步骤 2/5 · 编译 '+abi+' 原生补丁',flush=True)
     data,changes,source=patch(original,abi,p);undo[abi]=make_undo(original,data);logs[abi]={'changes':changes,'source':source}
    if name.startswith('assets/') and name.endswith(('.xml','.hs')):
     data=xml_edits(data,p['renames'])
     if name.startswith('assets/Objects/') and name.endswith('.hs'):data=color_asset(data,z)
    dest.writestr(copy.copy(item),data)
   for name,data in replacements.items():dest.writestr(name,xml_edits(data,p['renames']) if name.endswith('.xml') else data,compress_type=zipfile.ZIP_DEFLATED)
   embedded=copy.deepcopy(p);embedded['level_xml']='';embedded['level_png']=''
   dest.writestr(PROJECT_ASSET,json.dumps(embedded,ensure_ascii=False,indent=2).encode(),compress_type=zipfile.ZIP_DEFLATED)
   dest.writestr(UNDO_ASSET,json.dumps(undo,separators=(',',':')).encode(),compress_type=zipfile.ZIP_DEFLATED)
  if not logs:raise ValueError('APK 中没有受支持的原生库')
  tools=Path(args.tools);java=str(args.java);key=ROOT/'test_signing/wmw_mod_test.p12'
  print('步骤 3/5 · 整理安装包布局',flush=True)
  run_process([str(tools/'zipalign.exe'),'-f','-P','16','4',str(tmp/'unsigned.apk'),str(tmp/'aligned.apk')])
  print('步骤 4/5 · 使用固定测试签名',flush=True)
  run_process([java,'-jar',str(tools/'lib/apksigner.jar'),'sign','--ks',str(key),'--ks-key-alias','wmwmod','--ks-pass','pass:wmwmodtest','--key-pass','pass:wmwmodtest','--v1-signing-enabled','true','--v2-signing-enabled','true','--v3-signing-enabled','false','--v4-signing-enabled','false','--out',str(out),str(tmp/'aligned.apk')])
 print('步骤 5/5 · 保存 APK 与工程记录',flush=True)
 record={'version_code':p['version_code'],'version_name':p['version_name'],'fluid_count':len(p['fluids']),'project':p,'native':logs,'input_kind':oldkind,'level_repairs':level_repairs,'runtime':'not run','sha256_validation':False}
 out.with_suffix('.build.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
 out.with_suffix('.project.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
 for abi,v in logs.items():(ROOT/'evidence'/f'studio_{abi}.json').write_text(json.dumps(v,indent=2),encoding='utf-8')
 print('已生成：'+str(out));return out

if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('apk',type=Path);ap.add_argument('output',type=Path);ap.add_argument('--project',type=Path,required=True);ap.add_argument('--tools',type=Path,required=True);ap.add_argument('--java',type=Path,required=True);a=ap.parse_args();file=a.project.resolve();a.project=json.loads(file.read_text(encoding='utf-8-sig'))
 for key in ['level_xml','level_png']:
  if a.project.get(key) and not Path(a.project[key]).is_absolute():a.project[key]=str((file.parent/a.project[key]).resolve())
 pack(a)
