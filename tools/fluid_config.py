"""Validated, declarative editor profile. No arbitrary code is accepted."""
import copy
import json
import math
import re
from pathlib import Path

TYPE_NAMES=['Steam','Water','Mud','ContaminatedWater','Lava','Oil']
MATERIAL_ACTIONS={'engine':'原引擎反应','block':'不反应，保持阻挡','pass':'穿过，不改变地形','erase':'消除接触格','rock':'固化为岩石'}
BOMB_ACTIONS={'engine':'原触发条件','ignore':'不触发炸弹','instant':'接触立即引爆'}
SWITCH_ACTIONS={'engine':'正常触发','ignore':'不触发机关','off':'接触关闭机关'}
PIPE_ACTIONS={'engine':'正常传输','block':'禁止进入水管','absorb':'管口吸收，不传出'}
RESULTS={'keep':'保持原样','remove':'消失','Steam':'变成蒸汽','Water':'变成水','Mud':'变成泥浆','ContaminatedWater':'变成毒水','Lava':'变成 Lava','Oil':'变成自定义液体'}

def defaults():
    pairs={n:{'self':'keep','other':'keep','pass':False,'sound':False} for n in TYPE_NAMES}
    pairs['Steam']['pass']=True
    pairs['Lava'].update(self='Steam',sound=True)
    return {'schema':1,'name':'Oil','display_color':'#FFBE00','png_color':'#FFBE00',
            'gravity':1.0,'damping':0.0,'viscosity':1.0,'layering':True,'protect_mud':True,
            'pairs':pairs,'materials':{'coal':'engine','algae':'engine'},
            'objects':{'bomb':'engine','switch':'engine','pipe':'engine'},
            'level_png':'','version_code':55,'version_name':'1.19.2'}

def validate(data):
    if not isinstance(data,dict):raise ValueError('配置必须是 JSON 对象')
    allowed=set(defaults());unknown=set(data)-allowed
    if unknown:raise ValueError('未知配置字段：'+', '.join(sorted(unknown)))
    out=defaults();out.update(copy.deepcopy(data))
    if out['schema']!=1:raise ValueError('不支持的配置版本')
    if not isinstance(out['name'],str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',out['name']):raise ValueError('液体 XML 名称须为 1–32 个英文字母、数字或下划线，首位为字母')
    if out['name'].lower() in {'steam','water','mud','wetmud','drymud','contaminatedwater','lava','ooze'}:raise ValueError('新增液体名称不能占用原液体名称')
    # Oil remains a compatibility alias for existing laboratory XML.
    reserved={'#FFFFFF','#715B31','#705B31','#474747','#A6A6A6','#282828','#198B26','#B20815','#FFEA00','#8B1987','#2B21FE','#BE652F','#00038F','#3F321B','#271987'}
    for key in ['display_color','png_color']:
        if not isinstance(out[key],str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',out[key]):raise ValueError('颜色须为 #RRGGBB')
        out[key]=out[key].upper()
    if out['png_color'] in reserved:raise ValueError('画图映射色已被原生地形或液体占用，请选择另一种颜色')
    for key,lo,hi in [('gravity',-5,5),('damping',0,0.95),('viscosity',0,10)]:
        value=out[key]
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not lo<=value<=hi:raise ValueError(f'{key} 的范围是 {lo}–{hi}')
        out[key]=float(value)
    for key in ['layering','protect_mud']:
        if type(out[key]) is not bool:raise ValueError(key+' 必须是布尔值')
    if not isinstance(out['pairs'],dict) or set(out['pairs'])!=set(TYPE_NAMES):raise ValueError('需要包含六种液体的接触规则')
    for name,rule in out['pairs'].items():
        if not isinstance(rule,dict) or set(rule)!={'self','other','pass','sound'}:raise ValueError('液体反应字段不完整：'+name)
        if rule['self'] not in RESULTS or rule['other'] not in RESULTS:raise ValueError('未知反应结果：'+name)
        if type(rule['pass']) is not bool or type(rule['sound']) is not bool:raise ValueError('反应开关必须是布尔值')
        if name=='Oil' and rule['self']!=rule['other']:raise ValueError('自定义液体与自身接触时，双方结果必须相同')
    if not isinstance(out['materials'],dict) or set(out['materials'])!={'coal','algae'} or any(x not in MATERIAL_ACTIONS for x in out['materials'].values()):raise ValueError('未知地形反应')
    if not isinstance(out['objects'],dict) or set(out['objects'])!={'bomb','switch','pipe'}:raise ValueError('机关规则不完整')
    for key,choices in [('bomb',BOMB_ACTIONS),('switch',SWITCH_ACTIONS),('pipe',PIPE_ACTIONS)]:
        if out['objects'][key] not in choices:raise ValueError('未知物体反应：'+key)
    if type(out['version_code']) is not int or not 55<=out['version_code']<=2147483647:raise ValueError('版本号须为不小于 55 的整数')
    if not isinstance(out['version_name'],str) or not re.fullmatch(r'[0-9]\.[0-9]{2}\.[0-9]',out['version_name']):raise ValueError('版本名称使用六字符格式，例如 1.19.2')
    if not isinstance(out['level_png'],str):raise ValueError('关卡图片路径必须是文本')
    return out

def load(path):
    return validate(json.loads(Path(path).read_text(encoding='utf-8-sig')))

def action_code(result):
    return 0 if result=='keep' else 7 if result=='remove' else TYPE_NAMES.index(result)+1

def rgba_value(color):
    return int.from_bytes(bytes.fromhex(color[1:])+b'\xff','little')

def desc_overrides(bits,cfg):
    """POD writes after native C++ copy; SharedPtr fields are never touched."""
    import struct
    color=rgba_value(cfg['display_color'])
    if bits==64:
        lines=['mov w8,#5','str w8,[x0]',f'mov w8,#{color&65535}',f'movk w8,#{color>>16},lsl #16']
        lines += [f'stp w8,w8,[x0,#{off}]' for off in range(0x38,0x60,8)]
        for off,scale in [(0x84,cfg['gravity']),(0x98,cfg['viscosity']),(0x9c,cfg['viscosity'])]:
            if scale==1:continue
            raw=struct.unpack('<I',struct.pack('<f',scale))[0]
            lines += [f'mov w8,#{raw&65535}',f'movk w8,#{raw>>16},lsl #16','fmov s0,w8',f'ldr s1,[x0,#{off}]','fmul s1,s1,s0',f'str s1,[x0,#{off}]']
    else:
        lines=['mov r2,#5','str r2,[r0]',f'movw r12,#{color&65535}',f'movt r12,#{color>>16}']
        lines += [f'str r12,[r0,#{off}]' for off in range(0x1c,0x44,4)]
        for off,scale in [(0x68,cfg['gravity']),(0x7c,cfg['viscosity']),(0x80,cfg['viscosity'])]:
            if scale==1:continue
            raw=struct.unpack('<I',struct.pack('<f',scale))[0]
            lines += [f'movw r12,#{raw&65535}',f'movt r12,#{raw>>16}','vmov s0,r12',f'vldr s2,[r0,#{off}]','vmul.f32 s2,s2,s0',f'vstr s2,[r0,#{off}]']
    return '\n'.join(lines)
