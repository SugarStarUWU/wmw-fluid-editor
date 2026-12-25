"""APK-owned sound catalogue and single-shot aliases for contact events."""
import copy,json,sys,xml.etree.ElementTree as ET
from pathlib import Path
ALIASES=50000
ZH={30:'绿藻生长',31:'毒水消除绿藻',32:'绿藻固化',42:'泥水混合／咕噜',43:'水变毒水／滋滋',44:'Lava混合／咕噜',53:'毒水嘶声',54:'Lava嘶声',60:'炸弹长倒计时',61:'炸弹短爆炸',203:'气球爆裂',180:'炭燃烧'}

def catalogue(archive):
 root=ET.fromstring(archive.read('assets/Audio/sounds.xml'));names=set(archive.namelist());out=[]
 for g in root.findall('Group'):
  if g.get('wmw_mod')=='contact':continue
  gid=int(g.get('id'));ss=[s for s in g.findall('Sound') if s.get('filename') and 'assets/'+s.get('filename').lstrip('/') in names]
  if not ss:continue
  label=ZH.get(gid,g.get('name',str(gid)))
  out.append({'key':f'group:{gid}','label':f'{label} [{gid}]','group':gid,'member':None,'alias':ALIASES+len(out)})
  for j,s in enumerate(g.findall('Sound')):
   if s not in ss:continue
   out.append({'key':f'sound:{gid}:{j}','label':f'{label} / {Path(s.get("filename")).name} [{gid}:{j}]','group':gid,'member':j,'alias':ALIASES+len(out)})
 return out

def bundled():
 root=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
 return json.loads((root/'evidence/sound_catalog.json').read_text(encoding='utf-8'))

def aliases(data,cat,keys):
 root=ET.fromstring(data)
 for g in list(root.findall('Group')):
  if g.get('wmw_mod')=='contact':root.remove(g)
 groups={int(g.get('id')):g for g in root.findall('Group')};lookup={r['key']:r for r in cat}
 for key in sorted(keys-{'none','auto'}):
  if key not in lookup:raise ValueError('输入 APK 中没有音效：'+key)
  row=lookup[key]
  if row['alias'] in groups:raise ValueError('音效别名编号被占用')
  src=groups.get(row['group'],groups.get(43,next(iter(groups.values()))));g=copy.deepcopy(src);g.set('id',str(row['alias']));g.set('name','WMW_CONTACT_'+str(row['alias']));g.set('loop','false');g.set('alwaysInMemory','true');g.set('wmw_mod','contact')
  if key.startswith('custom:'):
   for node in list(g.findall('Sound')):g.remove(node)
   ET.SubElement(g,'Sound',filename=row['file'],volume='1.0')
  elif row['member'] is not None:
   sound=copy.deepcopy(src.findall('Sound')[row['member']])
   for s in list(g.findall('Sound')):g.remove(s)
   g.append(sound)
  root.append(g)
 ET.indent(root,space='  ');return b'<?xml version="1.0" encoding="UTF-8"?>\n'+ET.tostring(root,encoding='utf-8')+b'\n'


def selected_keys(project):
 keys={r['sound'] for r in project['reactions']}
 keys.update(r['sound'] for r in project['ground_reactions'])
 keys.update(f['drying']['sound'] for f in project['fluids'] if f['drying']['seconds'])
 keys.update(f['spout_sound'] for f in project['fluids'])
 for f in project['fluids']:
  for material in ['algae','coal']:
   action=f['materials'][material]
   if action not in ['erase','rock']:continue
   sound=f['terrain_sounds'][action]
   keys.add('group:'+str(31 if action=='erase' and material=='algae' else 32 if action=='rock' else 180) if sound=='auto' else sound)
  if f['objects']['bomb']=='instant':
   sound=f['terrain_sounds']['bomb'];keys.add('group:61' if sound=='auto' else sound)
 return keys-{'none','auto'}
