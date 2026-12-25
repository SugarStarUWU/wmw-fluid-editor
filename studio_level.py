"""Keep the native bathroom connection valid when importing edited levels."""
import xml.etree.ElementTree as E


def prepare_level(data, archive, replacements=None):
 """Materialize allocation-critical prefab properties before native loading.

 World selects the C++ class from the level's inline Type before applying the
 .hs defaults. A missing Type plus ConnectedConverter would write Spout fields
 beyond a plain InteractiveObject. Preserve explicitly supplied properties.
 """
 r=E.fromstring(data);changes=[];replacements=replacements or {}
 for obj in r.findall('Object'):
  props=obj.find('Properties')
  if props is None:continue
  values={p.get('name'):p.get('value','') for p in props.findall('Property')}
  filename=values.get('Filename','');key='assets/'+filename.lstrip('/')
  defaults={}
  if filename:
   try:
    raw=replacements[key] if key in replacements else archive.read(key)
    prefab=E.fromstring(raw)
    defaults={p.get('name'):p.get('value','') for p in prefab.findall('DefaultProperties/Property')}
   except KeyError:pass
  for name in ['Type','SpoutType','ConverterType']:
   if name not in values and defaults.get(name):
    E.SubElement(props,'Property',name=name,value=defaults[name]);values[name]=defaults[name]
    changes.append(f'{obj.get("name")}: {name}={defaults[name]} from {filename}')
  if values.get('ConnectedConverter') and values.get('Type','').lower()!='spout':
   raise ValueError('关卡对象 '+obj.get('name','?')+' 连接了转换器，但 Type 不是 spout；请使用喷口资源并设置 Type=spout')
  # A Swampy goal needs its real engine-owned bathroom outlet, not pipe art.
  merged={**defaults,**values}
  if (merged.get('Type','').lower()=='spout' and merged.get('Goal')=='1'
      and merged.get('GoalPreset','').lower()=='swampy'
      and not any(k.startswith('ConnectedSpout') and not k.startswith('ConnectedSpoutProbability') for k in values)):
   E.SubElement(props,'Property',name='ConnectedSpout0',value='SWAMPY_SPOUT')
   E.SubElement(props,'Property',name='ConnectedSpoutProbability0',value='1')
   changes.append(f'{obj.get("name")}: connected Swampy goal to SWAMPY_SPOUT')
 if changes:
  E.indent(r,space='  ')
  data=b'<?xml version="1.0" encoding="utf-8"?>\n'+E.tostring(r,encoding='utf-8')+b'\n'
 data,room_changes=repair_room(data)
 return data,changes+room_changes


def repair_room(data):
 r=E.fromstring(data)
 refs=[p for p in r.iter('Property') if p.get('name','').startswith('ConnectedSpout') and p.get('value')=='SWAMPY_SPOUT']
 if not refs or r.find('Room') is not None:return data,[]
 # Room creates the engine-owned SWAMPY_SPOUT. Do not remove the goal drain
 # or its connection: a missing target is dereferenced during level loading.
 room=E.SubElement(r,'Room');E.SubElement(room,'AbsoluteLocation',value='2 -50')
 E.indent(r,space='  ')
 return b'<?xml version="1.0" encoding="utf-8"?>\n'+E.tostring(r,encoding='utf-8')+b'\n',['Added missing Room for SWAMPY_SPOUT connection at 2 -50']
