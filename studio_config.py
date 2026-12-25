"""General fluid project schema. Names, not transient IDs, key reactions."""
import copy,json,math,re
from pathlib import Path
BASE=['Steam','Water','Mud','ContaminatedWater','Lava']
VISUALS={'none':'无粒子特效','poof':'原生散开特效（Poof）','splash':'原生水花'}
DUCK_GLOW={'auto':'跟随填充颜色','native':'官方原色','off':'关闭'}
MAX_FLUIDS=12
MATERIALS={'engine':'原生','block':'不反应/阻挡','pass':'穿过','erase':'消除','rock':'固化为岩石'}
POLICIES={
 'bomb':{'engine':'原生','ignore':'不触发','instant':'立即引爆'},
 'pipe':{'engine':'传输','block':'禁止进入','absorb':'吸收不传出'},
 'balloon':{'engine':'原生','ignore':'不破坏','pop':'破坏气球'},
 'icyhot':{'engine':'原生','ignore':'不被吸收','feed':'作为蒸汽供能'},
 'fan':{'engine':'可被吹动','ignore':'不被吹动'},
 'vacuum':{'engine':'可被吸引','ignore':'不被吸引'},
 'switch':{'engine':'原生','ignore':'不触发','on':'接触开启','off':'接触关闭'},
}
COLORS=['default','red','blue','green','purple','yellow','brown']
COLOR_ZH=['默认','橙／红','蓝','绿','紫','黄','棕']

def fluid(name,base='Water',custom=True):
 return {'name':name,'custom':custom,'physics_base':base,'material':base,'icon_base':base,'icon_png':'','particle_png':'','valve_png':'','valve_color':'','tint':False,'display_color':'#00C8FF','png_color':'#FF0080' if custom else None,'gravity':1.,'damping':0.01 if base=='Steam' else 0.,'viscosity':1.,'layer_rank':None,'protect_mud':False,'spout_sound':'auto','spout_sound_cooldown':30,'drying':{'sound':'none','sound_cooldown':15,'seconds':0.,'result':'Water','still_speed':5.,'dry_color':'#BFA078','moisten_by':['Water']},'materials':{'coal':'engine','algae':'engine'},'terrain_sounds':{'erase':'auto','rock':'auto','bomb':'auto'},'objects':{k:'engine' for k in POLICIES},'switch_colors':{k:'inherit' for k in COLORS}}

def project():
 return {'schema':2,'custom_sounds':[],'fluids':[fluid(n,n,False) for n in BASE],'reactions':[],'renames':{},'soils':[],'ground_reactions':[],'version_code':137,'version_name':'1.27.4','level_xml':'','level_png':'','ducks':[],'duck_placements':[],'hud_duck':'','goal_fluids':['Water']}

def migrate(c):
 if c.get('schema')==2:
  p=copy.deepcopy(c)
  p.setdefault('custom_sounds',[]);p.setdefault('ducks',[]);p.setdefault('duck_placements',[]);p.setdefault('hud_duck','');p.setdefault('goal_fluids',['Water']);p.setdefault('soils',[]);p.setdefault('ground_reactions',[])
  for s in p['soils']:
   s.setdefault('texture_png','');s.setdefault('tile_cells',8);s.setdefault('texture_mapping','level');s.setdefault('border_color','#49365F');s.setdefault('material','Dirt')
  for f in p['fluids']:
   f.setdefault('spout_sound','auto');f.setdefault('spout_sound_cooldown',30)
   f.setdefault('terrain_sounds',{'erase':'auto','rock':'auto','bomb':'auto'})
   f.setdefault('icon_base',f['material'])
   f.setdefault('drying',{'seconds':0.,'result':'Water'})
   f['drying'].setdefault('sound','none');f['drying'].setdefault('sound_cooldown',15);f['drying'].setdefault('still_speed',5.);f['drying'].setdefault('dry_color','#BFA078');f['drying'].setdefault('moisten_by',['Water'])
   for k in ['icon_png','particle_png','valve_png','valve_color']:f.setdefault(k,'')
  for d in p['ducks']:
   d.setdefault('objects',[]);d.setdefault('coexist',[]);d.setdefault('kill',[]);d.setdefault('consume',True);d.setdefault('glow','auto')
   for k in ['empty_png','full_png','fill_png','hud_empty_png','hud_full_png']:d.setdefault(k,'')
  for r in p['ground_reactions']:r.setdefault('sound','none');r.setdefault('sound_cooldown',15)
  for r in p['reactions']:
   if type(r.get('sound',False)) is bool:r['sound']='group:43' if r.get('sound') else 'none'
   r.setdefault('explode',False);r.setdefault('grace',15);r.setdefault('cooldown',15);r.setdefault('volume',1.);r.setdefault('stable_lava',True);r.setdefault('visual','none')
  return p
 if c.get('schema')!=1:raise ValueError('不支持的流体配置版本')
 p=project();f=fluid(c['name']);f.update({k:c[k] for k in ['display_color','png_color','gravity','damping','viscosity','protect_mud','materials']});f['tint']=True;f['objects'].update(c['objects']);p['fluids'].append(f)
 if c.get('layering'):
  p['fluids'][1]['layer_rank']=0;f['layer_rank']=1;p['fluids'][3]['layer_rank']=2
 for peer,r in c['pairs'].items():
  peer=c['name'] if peer=='Oil' else peer
  cv=lambda a:c['name'] if a=='Oil' else a
  p['reactions'].append({'a':c['name'],'b':peer,'a_result':cv(r['self']),'b_result':cv(r['other']),'pass':r['pass'],'sound':r['sound']})
 if c['name']!='Oil':p['renames']['Oil']=c['name']
 p['version_code']=max(58,c.get('version_code',57)+1);p['version_name']=version_name(p['version_code'])
 return migrate(p)

def version_name(code):
 v=137+code
 return f'1.{v//10:02d}.{v%10}' if v<1000 else '1.99.9'

def validate(raw):
 p=migrate(raw);fs=p['fluids'];names=[f['name'] for f in fs]
 if len(p['custom_sounds'])>64:raise ValueError('最多导入64个音效')
 sn=[r['name'] for r in p['custom_sounds']]
 if len(set(sn))!=len(sn) or any(not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',n) for n in sn):raise ValueError('自定义音效名称无效或重复')
 for r in p['custom_sounds']:
  if not isinstance(r.get('wav'),str) or type(r.get('seconds')) not in [int,float] or not 0<r['seconds']<=30:raise ValueError('自定义音效数据无效')
 from studio_custom_audio import all_references
 if any(x.startswith('custom:') and x[7:] not in sn for x in all_references(p)):raise ValueError('音效设置引用了已经删除的自定义音效')
 if not 5<=len(fs)<=MAX_FLUIDS:raise ValueError(f'当前支持总共 5–{MAX_FLUIDS} 种液体')
 if names[:5]!=BASE or any(fs[i]['custom'] for i in range(5)):raise ValueError('原有五类及其 ID 必须保留')
 if len({n.lower() for n in names})!=len(names):raise ValueError('液体名称重复')
 soils=[s['name'] for s in p['soils']]
 if len(soils)>16 or len(set(soils))!=len(soils):raise ValueError('自定义土壤最多16种，名称不能重复')
 for s in p['soils']:
  if s['material'] not in ['Dirt','Rock']:raise ValueError('自定义地形类型应为Dirt或Rock')
  if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',s['name']) or s['name'] in ['Dirt','Rock']:raise ValueError('土壤名称使用英文数字下划线，不能为Dirt或Rock')
  if not re.fullmatch(r'#[0-9a-fA-F]{6}',s['png_color']):raise ValueError('土壤映射色必须为#RRGGBB')
  s['png_color']=s['png_color'].upper()
  if not isinstance(s['border_color'],str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',s['border_color']):raise ValueError('土壤外框颜色必须为#RRGGBB')
  s['border_color']=s['border_color'].upper()
  if type(s['tile_cells']) is not int or not 1<=s['tile_cells']<=256:raise ValueError('土壤平铺大小为1–256格')
  if s['texture_mapping'] not in ['level','repeat']:raise ValueError('地形贴图方式应为level或repeat')
  if not isinstance(s['texture_png'],str):raise ValueError('土壤贴图数据必须为PNG')
 ground_results=['keep','erase','rock','dirt','algae','coal','pass']+['soil:'+n for n in soils]
 dry_results=names+['@Dirt','@Rock','@Algae','@Coal']+['soil:'+n for n in soils]
 for old,new in p['renames'].items():
  if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',old) or new not in names:raise ValueError('名称迁移记录无效')
  if old.lower() in {n.lower() for n in names} or old.lower() in {'wetmud','drymud','ooze'}:raise ValueError('名称迁移不能覆盖现有液体')
 reserved={'#FFFFFF','#705B31','#715B31','#474747','#A6A6A6','#282828','#198B26','#B20815','#FFEA00','#8B1987','#2B21FE','#BE652F','#00038F','#3F321B','#271987'}
 pixels=set()
 for i,f in enumerate(fs):
  d=f['drying']
  if f['spout_sound'] not in ['auto','none'] and not re.fullmatch(r'(group:\d+|sound:\d+:\d+|custom:[A-Za-z][A-Za-z0-9_]{0,31})',f['spout_sound']):raise ValueError('未知喷水音效')
  if type(f['spout_sound_cooldown']) is not int or not 1<=f['spout_sound_cooldown']<=255:raise ValueError('喷水音效间隔为1–255帧')
  if type(d['seconds']) not in [int,float] or not math.isfinite(d['seconds']) or not 0<=d['seconds']<=36000 or (d['seconds'] and d['seconds']<0.05) or d['result'] not in dry_results:raise ValueError('干燥秒数为0或0.05–36000；结果必须引用已有液体或地形')
  if type(d['still_speed']) not in [int,float] or not math.isfinite(d['still_speed']) or not 0.05<=d['still_speed']<=100:raise ValueError('静置速度阈值为0.05–100')
  if not re.fullmatch(r'#[0-9a-fA-F]{6}',d['dry_color']):raise ValueError('干燥颜色为#RRGGBB')
  if not isinstance(d['moisten_by'],list) or any(n not in names for n in d['moisten_by']):raise ValueError('加湿液体引用无效')
  if i>=5 and d['seconds']:d['moisten_by']=[n for n in names if n!=f['name']]
  if not isinstance(d['sound'],str) or (d['sound']!='none' and not re.fullmatch(r'(group:\d+|sound:\d+:\d+|custom:[A-Za-z][A-Za-z0-9_]{0,31})',d['sound'])):raise ValueError('未知干燥音效')
  if type(d['sound_cooldown']) is not int or not 1<=d['sound_cooldown']<=255:raise ValueError('干燥音效间隔为1–255帧')
  if i<5 and d['seconds']:raise ValueError('此干燥扩展只应用于自定义液体，保留原生五类机制')
  if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',f['name']):raise ValueError('名称使用 1–32 位英文、数字或下划线，首位为字母')
  if i>=5 and f['name'].lower() in {'wetmud','drymud','ooze'}:raise ValueError('不能占用原液体别名')
  if f['icon_base'] not in BASE:raise ValueError('未知转换器图标基础')
  if f['valve_color'] and not re.fullmatch(r'#[0-9a-fA-F]{6}',f['valve_color']):raise ValueError('水管颜色必须为 #RRGGBB 或留空')
  if f['physics_base'] not in BASE or f['material'] not in BASE:raise ValueError('未知基础物理/材质')
  for k,lo,hi in [('gravity',-5,5),('damping',0,.95),('viscosity',0,10)]:
   x=f[k]
   if type(x) not in (int,float) or not math.isfinite(x) or not lo<=x<=hi:raise ValueError(f'{f["name"]}: {k} 超出范围')
  if f['layer_rank'] is not None and (type(f['layer_rank']) is not int or not -100<=f['layer_rank']<=100):raise ValueError('分层数值为 -100～100 整数，或留空')
  if not re.fullmatch(r'#[0-9a-fA-F]{6}',f['display_color']):raise ValueError('显示颜色必须为 #RRGGBB')
  if i>=5:
   color=str(f['png_color']).upper()
   if not re.fullmatch(r'#[0-9A-F]{6}',color) or color in reserved or color in pixels:raise ValueError('PNG 映射色重复、格式错误或占用原有映射')
   pixels.add(color);f['png_color']=color
  if set(f['terrain_sounds'])!={'erase','rock','bomb'} or any(not isinstance(v,str) or not (v in ['auto','none'] or re.fullmatch(r'(group:\d+|sound:\d+:\d+|custom:[A-Za-z][A-Za-z0-9_]{0,31})',v)) for v in f['terrain_sounds'].values()):raise ValueError('未知地形音效')
  if set(f['objects'])!=set(POLICIES) or any(v not in POLICIES[k] for k,v in f['objects'].items()):raise ValueError('未知对象反应')
  if any(v not in MATERIALS for v in f['materials'].values()):raise ValueError('未知地形反应')
  if set(f['switch_colors'])!=set(COLORS) or any(v not in list(POLICIES['switch'])+['inherit'] for v in f['switch_colors'].values()):raise ValueError('未知彩色开关规则')
 if len(p['ducks'])>16:raise ValueError('最多16个鸭子配置')
 dn=[d['name'] for d in p['ducks']]
 if len(set(dn))!=len(dn):raise ValueError('鸭子名称重复')
 for d in p['ducks']:
  if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',d['name']):raise ValueError('鸭子名称使用英文数字下划线')
  if d['style'] not in ['normal','steam','poison','allie','baby','mega','bunny']:raise ValueError('未知鸭子图片')
  if d['glow'] not in DUCK_GLOW:raise ValueError('未知鸭子光晕模式')
  if not d['accept'] or any(n not in names for n in d['accept']+d['coexist']+d['kill']):raise ValueError('鸭子充能/共存/死亡列表无效')
  if type(d['consume']) is not bool:raise ValueError('未知鸭子消耗选项')
 if p['hud_duck'] not in ['', 'native']+dn:raise ValueError('HUD引用未知鸭子')
 if not p['goal_fluids'] or any(n not in names for n in p['goal_fluids']):raise ValueError('目标水管至少接受一种已有液体')
 if len(p['duck_placements'])>10:raise ValueError('最多新增10只关卡鸭子')
 for d in p['duck_placements']:
  if d['profile'] not in dn or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,40}',d['object']):raise ValueError('新增鸭子引用无效')
  if not all(type(d[k]) in (int,float) and math.isfinite(d[k]) for k in ['x','y']):raise ValueError('鸭子位置无效')
 seen=set()
 for soil in p['soils']:
  color=soil['png_color']
  if color in reserved or color in pixels:raise ValueError('土壤PNG映射色占用原色或与液体重复')
  pixels.add(color)
 ground_seen=set()
 for r in p['ground_reactions']:
  if r['fluid'] not in names or r['ground'] not in ['Dirt','Rock']+soils:raise ValueError('地形反应引用未知液体、原版地形或自定义地形')
  if r['ground_result'] not in ground_results or r['fluid_result'] not in names+['keep','remove']:raise ValueError('泥土反应结果引用无效')
  if not isinstance(r['sound'],str) or (r['sound']!='none' and not re.fullmatch(r'(group:\d+|sound:\d+:\d+|custom:[A-Za-z][A-Za-z0-9_]{0,31})',r['sound'])):raise ValueError('未知地形接触音效')
  if type(r['sound_cooldown']) is not int or not 1<=r['sound_cooldown']<=255:raise ValueError('地形音效间隔为1–255帧')
  key=(r['fluid'],r['ground'])
  if key in ground_seen:raise ValueError('重复的液体/土壤组合')
  ground_seen.add(key)
 for r in p['reactions']:
  if r['visual'] not in VISUALS:raise ValueError('未知粒子特效')
  if type(r['stable_lava']) is not bool:raise ValueError('Lava产物保护选项无效')
  if not isinstance(r['sound'],str) or (r['sound']!='none' and not re.fullmatch(r'(group:\d+|sound:\d+:\d+|custom:[A-Za-z][A-Za-z0-9_]{0,31})',r['sound'])):raise ValueError('未知音效格式')
  if not 0<=r['grace']<=120 or type(r['grace']) is not int:raise ValueError('产物保护为 0–120 帧')
  if type(r['cooldown']) is not int or not 1<=r['cooldown']<=255:raise ValueError('音效/爆炸间隔为 1–255 帧')
  if type(r['explode']) is not bool or not 0<=r['volume']<=2:raise ValueError('爆炸或音量无效')
  if r['a'] not in names or r['b'] not in names:raise ValueError('反应引用了不存在的液体')
  if r['a_result'] not in names+['keep','remove','@Algae','@Coal'] or r['b_result'] not in names+['keep','remove','@Algae','@Coal']:raise ValueError('反应结果引用了不存在的液体')
  key=tuple(sorted([r['a'],r['b']]))
  if key in seen:raise ValueError('液体组合反应重复')
  seen.add(key)
  if r['a']==r['b'] and r['a_result']!=r['b_result']:raise ValueError('同种液体双方结果须一致')
 if type(p['version_code']) is not int or p['version_code']<58:raise ValueError('版本号须不小于 58')
 if not re.fullmatch(r'\d\.\d{2}\.\d',p['version_name']):raise ValueError('版本名称使用 1.19.5 这样的六字符格式')
 return p

def matrix(p):
 fs=p['fluids'];names=[f['name'] for f in fs];n=len(fs);rows=[bytearray(4) for _ in range(n*n)]
 def action(name):return 0 if name=='keep' else 15 if name=='remove' else 13 if name=='@Algae' else 14 if name=='@Coal' else names.index(name)+1
 for r in p['reactions']:
  a,b=names.index(r['a']),names.index(r['b']);x,y=action(r['a_result']),action(r['b_result']);s=0
  row=bytes([(x|s) if x else 0,(y|s) if y else 0,int(r['pass']),16]);rows[a*n+b][:]=row;rows[b*n+a][:]=bytes([row[1],row[0],row[2],16])
 for a,fa in enumerate(fs):
  for b,fb in enumerate(fs):
   rows[a*n+b][3]|=int(fb['protect_mud'] and a==2)*128 | int(fa['protect_mud'] and b==2)*32
 return b''.join(rows)

def remove_fluid(p,name):
 if name in BASE:raise ValueError('不能删除原有液体')
 p['fluids']=[f for f in p['fluids'] if f['name']!=name]
 p['goal_fluids']=[n for n in p['goal_fluids'] if n!=name] or ['Water']
 for d in p['ducks']:
  d['accept']=[n for n in d['accept'] if n!=name] or ['Water'];d['coexist']=[n for n in d['coexist'] if n!=name];d['kill']=[n for n in d.get('kill',[]) if n!=name]
 p['reactions']=[r for r in p['reactions'] if name not in (r['a'],r['b'])]
 p['ground_reactions']=[r for r in p['ground_reactions'] if r['fluid']!=name]
 for f in p['fluids']:
  f['drying']['moisten_by']=[n for n in f['drying']['moisten_by'] if n!=name]
  if f['drying']['result']==name:f['drying']['result']='Water'
 for r in p['ground_reactions']:
  if r['fluid_result']==name:r['fluid_result']='keep'
 for r in p['reactions']:
  for k in ['a_result','b_result']:
   if r[k]==name:r[k]='Water'
 p['renames'][name]='Water'
 for k,v in list(p['renames'].items()):
  if v==name:p['renames'][k]='Water'


def load(path):return validate(json.loads(Path(path).read_text(encoding='utf-8-sig')))
