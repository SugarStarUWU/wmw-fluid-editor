"""WMW Fluid Studio desktop application. Runtime testing is left to the user."""
import argparse,contextlib,copy,json,os,queue,shutil,sys,threading,time,traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,colorchooser,simpledialog
ROOT=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from studio_config import BASE,MAX_FLUIDS,MATERIALS,POLICIES,COLORS,COLOR_ZH,VISUALS,project,fluid,validate,load,remove_fluid,version_name
from studio_audio import bundled
import studio_builder
studio_builder.ROOT=ROOT

class Writer:
 def __init__(self,q):self.q=q
 def write(self,s):
  if s:self.q.put(('log',s))
  return len(s)
 def flush(self):pass

from studio_shell import Shell,java_path
from studio_ui import Features
from studio_custom_audio import AudioLibrary,merged_catalog

class Editor(Shell,Features,AudioLibrary,tk.Tk):
 def __init__(self):
  super().__init__()
  self.p=project();self.selected=None;self.busy=False;self.events=queue.Queue();self.loading=False
  try:self.state=json.loads((ROOT/'editor_state.json').read_text(encoding='utf-8'))
  except (OSError,ValueError):self.state={}
  self.make_shell(ROOT)
  self.basic=self.page('基础参数');self.pairs=self.page('液体碰撞');self.world=self.page('地形与机关');self.buildtab=self.page('一键打包')
  self.vars={};self.custom_widgets=[];self.worldvars={};self.colorvars={}
  self.soundvars={};self.sound_combos=[];self.update_sounds();self.make_basic();self.make_pairs();self.make_world();self.make_audio();self.make_build();self.make_extra();self.order_pages()
  self.refresh(0);self.restore_source();self.after(100,self.drain);self.protocol('WM_DELETE_WINDOW',self.close)

 def guard(self,fn):
  def call():
   if self.busy:return
   try:fn()
   except Exception as e:messagebox.showerror('无法完成',str(e),parent=self)
  return call
 def entry(self,parent,label,var,row,col=0,choices=None):
  ttk.Label(parent,text=label).grid(row=row,column=col,padx=6,pady=7,sticky='w')
  w=ttk.Combobox(parent,textvariable=var,values=choices,state='readonly',width=23) if choices is not None else ttk.Entry(parent,textvariable=var,width=26)
  w.grid(row=row,column=col+1,padx=6,pady=7,sticky='ew');return w
 def make_basic(self):
  for key in ['name','physics_base','material','display_color','png_color','gravity','damping','viscosity','layer_rank']:self.vars[key]=tk.StringVar()
  for key in ['tint','protect_mud']:self.vars[key]=tk.BooleanVar()
  identity=ttk.LabelFrame(self.basic,text='名称与外观',padding=14);identity.pack(fill='x',pady=(0,14))
  motion=ttk.LabelFrame(self.basic,text='运动与分层',padding=14);motion.pack(fill='x',pady=(0,14))
  groups=[(identity,[('name','XML 名称',None),('material','渲染材质',BASE),('display_color','液体显示色',None),('png_color','关卡 PNG 映射色',None)]),(motion,[('physics_base','物理基础',BASE),('gravity','重力倍率',None),('damping','积分阻尼',None),('viscosity','黏性倍率',None)])]
  for parent,fields in groups:
   for i,(key,label,choices) in enumerate(fields):
    row,col=divmod(i,2);col*=3
    w=self.entry(parent,label,self.vars[key],row,col,choices);self.custom_widgets.append((w,choices is not None))
    if key in ['display_color','png_color']:ttk.Button(parent,text='选色',command=lambda k=key:self.pick(k)).grid(row=row,column=col+2,padx=4)
   parent.columnconfigure(1,weight=1);parent.columnconfigure(4,weight=1)
  self.entry(motion,'分层顺序（低→高）',self.vars['layer_rank'],2)
  for parent,key,label in [(identity,'tint','启用显示色染色'),(motion,'protect_mud','接触时暂停原生泥浆干燥')]:
   w=ttk.Checkbutton(parent,text=label,variable=self.vars[key]);w.grid(row=3,column=0,columnspan=6,sticky='w',padx=6,pady=(10,0));self.custom_widgets.append((w,False))
  ttk.Button(self.basic,text='应用参数',style='Primary.TButton',command=self.guard(self.apply)).pack(anchor='w')
 def pick(self,k):
  if self.selected is None or self.selected<5:return
  c=colorchooser.askcolor(self.vars[k].get(),parent=self)[1]
  if c:self.vars[k].set(c.upper())
 def update_sounds(self):
  cat=merged_catalog(self.p)
  self.sound_labels={'none':'无音效','auto':'自动（原生对应音效）',**{r['key']:r['label'] for r in cat}}
  self.sound_values={v:k for k,v in self.sound_labels.items()}
 def sound_key(self,label):
  if label in self.sound_values:return self.sound_values[label]
  if label in self.sound_labels:return label
  raise ValueError('请从音效列表选择完整条目')
 def sound_box(self,parent,var,auto=False,width=48):
  vals=[v for k,v in self.sound_labels.items() if auto or k!='auto']
  box=ttk.Combobox(parent,textvariable=var,values=vals,width=width)
  self.sound_combos.append((box,auto))
  def search(event):
   if event.keysym in ['Up','Down','Return','Escape','Tab']:return
   text=var.get().lower();current=[v for k,v in self.sound_labels.items() if auto or k!='auto'];box.configure(values=[v for v in current if text in v.lower()] if text else current)
  box.bind('<KeyRelease>',search);return box
 def make_pairs(self):
  row=ttk.Frame(self.pairs);row.pack(fill='x')
  self.rv={k:tk.StringVar() for k in ['a','b','a_result','b_result','sound','grace','cooldown','volume','visual']}
  self.rv['visual'].set(VISUALS['none'])
  self.rv.update({k:tk.BooleanVar() for k in ['pass','explode','stable_lava']})
  for k,v in {'sound':'无音效','grace':'15','cooldown':'15','volume':'1.0'}.items():self.rv[k].set(v)
  self.rv['stable_lava'].set(True)
  self.pair_combos={}
  for i,(k,label) in enumerate([('a','液体 A'),('b','液体 B'),('a_result','A 变成'),('b_result','B 变成')]):
   ttk.Label(row,text=label).grid(row=0,column=i,padx=5,sticky='w');w=ttk.Combobox(row,textvariable=self.rv[k],state='readonly',width=23);w.grid(row=1,column=i,padx=5,pady=6);self.pair_combos[k]=w
  audio=ttk.Frame(self.pairs);audio.pack(fill='x',pady=4)
  ttk.Label(audio,text='接触音效（可输入筛选）').pack(side='left',padx=6);self.sound_box(audio,self.rv['sound']).pack(side='left',padx=6)
  ttk.Label(audio,text='音量').pack(side='left');ttk.Entry(audio,textvariable=self.rv['volume'],width=5).pack(side='left',padx=6)
  visual=ttk.Frame(self.pairs);visual.pack(fill='x',pady=4);ttk.Label(visual,text='接触／转换粒子特效').pack(side='left',padx=6);ttk.Combobox(visual,textvariable=self.rv['visual'],values=list(VISUALS.values()),state='readonly',width=28).pack(side='left',padx=6)
  controls=ttk.Frame(self.pairs);controls.pack(fill='x',pady=4)
  for k,t in [('pass','互相穿过'),('explode','接触爆炸'),('stable_lava','保留 Lava 产物')]:ttk.Checkbutton(controls,text=t,variable=self.rv[k]).pack(side='left',padx=6)
  for k,t in [('grace','产物保护帧'),('cooldown','音效/爆炸间隔帧')]:
   ttk.Label(controls,text=t).pack(side='left',padx=6);ttk.Entry(controls,textvariable=self.rv[k],width=5).pack(side='left')
  buttons=ttk.Frame(self.pairs);buttons.pack(fill='x',pady=4)
  for t,fn in [('保存此组合',self.save_rule),('删除此组合规则',self.delete_rule),('读取所选组合',self.read_rule)]:ttk.Button(buttons,text=t,command=self.guard(fn)).pack(side='left',padx=6)
  self.rules=ttk.Treeview(self.pairs,columns=('a','b','ar','br','pass','sound','explode','grace'),show='headings',height=5,selectmode='browse')
  for k,t in [('a','液体 A'),('b','液体 B'),('ar','A 变成'),('br','B 变成'),('pass','穿过'),('sound','音效'),('explode','爆炸'),('grace','产物保护帧')]:self.rules.heading(k,text=t);self.rules.column(k,width=105)
  self.rules.column('sound',width=240)
  self.rules.pack(fill='both',expand=True);self.rules.bind('<<TreeviewSelect>>',lambda e:self.read_rule_table())
 def make_audio(self):
  tab=self.page('播放设置')
  for i,(k,t) in enumerate([('erase','消除炭/绿藻'),('rock','固化炭/绿藻'),('bomb','立即引爆炸弹')]):
   v=tk.StringVar();self.soundvars[k]=v;ttk.Label(tab,text=t).grid(row=i,column=0,padx=6,pady=12,sticky='w');self.sound_box(tab,v,True,80).grid(row=i,column=1,padx=6,pady=12,sticky='ew')
  ttk.Button(tab,text='应用音效',command=self.guard(self.apply)).grid(row=3,column=1,sticky='w',padx=6,pady=12)
  self.spout_sound=tk.StringVar(value='自动（原生对应音效）');ttk.Label(tab,text='选中液体的喷水音效').grid(row=4,column=0,sticky='w',padx=6);self.sound_box(tab,self.spout_sound,True,80).grid(row=4,column=1,padx=6,pady=5,sticky='ew')
  self.spout_interval=tk.StringVar(value='30');ttk.Label(tab,text='喷水音效间隔（帧）').grid(row=5,column=0,sticky='w',padx=6);ttk.Entry(tab,textvariable=self.spout_interval,width=8).grid(row=5,column=1,sticky='w',padx=6)
  self.make_audio_library(self.page('音效资源'),start=0)
  tab.columnconfigure(1,weight=1)
 def make_world(self):
  left=ttk.Frame(self.world);left.pack(side='left',fill='both',expand=True)
  right=ttk.Frame(self.world);right.pack(side='left',fill='both',expand=True,padx=20)
  labels={'coal':'炭','algae':'绿藻','bomb':'炸弹','pipe':'水管','balloon':'水气球','icyhot':'冰火装置供能','fan':'风扇吹力','vacuum':'吸力','switch':'开关默认'}
  for i,k in enumerate(labels):
   choices=MATERIALS if k in ['coal','algae'] else POLICIES[k];v=tk.StringVar();self.worldvars[k]=(v,choices)
   self.entry(left,labels[k],v,i,choices=list(choices.values()))
  self.switchchoices={'inherit':'继承开关默认',**POLICIES['switch']}
  for i,(k,t) in enumerate(zip(COLORS,COLOR_ZH)):
   v=tk.StringVar();self.colorvars[k]=v;self.entry(right,t+'色开关',v,i,choices=list(self.switchchoices.values()))
  ttk.Button(right,text='应用机关规则',command=self.guard(self.apply)).grid(row=8,column=1,sticky='w',padx=6,pady=12)
 def make_build(self):
  self.paths={k:tk.StringVar(value=self.state.get(k,default)) for k,default in [('level_xml',''),('level_png',''),('output',str(ROOT/'builds')),('tools',str(ROOT/'build_tools')),('java',java_path(ROOT))]}
  # Portable runtime/tool paths belong to this copy, never to a previous PC.
  if (ROOT/'runtime/java/bin/java.exe').is_file():self.paths['java'].set(java_path(ROOT))
  if (ROOT/'build_tools/zipalign.exe').is_file():self.paths['tools'].set(str(ROOT/'build_tools'))
  source=ttk.LabelFrame(self.buildtab,text='01  ·  输入 APK',padding=14);source.pack(fill='x',pady=(0,12))
  ttk.Entry(source,textvariable=self.apk).pack(side='left',fill='x',expand=True)
  ttk.Button(source,text='导入 APK',command=self.guard(self.import_apk)).pack(side='left',padx=(8,0))
  levelpage=self.page('替换关卡（可选）')
  level=ttk.LabelFrame(levelpage,text='可选 · 替换第一关',padding=14);level.pack(fill='x',pady=(0,12))
  ttk.Label(level,text='仅在需要替换第一关时选择 XML 和 PNG。默认保留导入 APK 的关卡。',style='Muted.TLabel').grid(row=0,column=0,columnspan=3,sticky='w',pady=(0,8))
  for i,(k,label) in enumerate([('level_xml','关卡 XML'),('level_png','地形 PNG')],1):
   self.entry(level,label,self.paths[k],i);ttk.Button(level,text='选择文件',command=lambda key=k:self.browse(key)).grid(row=i,column=2,padx=6)
  level.columnconfigure(1,weight=1)
  output=ttk.LabelFrame(self.buildtab,text='02  ·  生成与保存',padding=14);output.pack(fill='x',pady=(0,12))
  self.entry(output,'输出目录',self.paths['output'],0);ttk.Button(output,text='选择目录',command=lambda:self.browse('output')).grid(row=0,column=2,padx=6);output.columnconfigure(1,weight=1)
  actions=ttk.Frame(output);actions.grid(row=1,column=0,columnspan=3,sticky='ew',pady=(12,4))
  self.page_build_button=ttk.Button(actions,text='一键生成 APK',style='Primary.TButton',command=self.guard(self.start_build));self.page_build_button.pack(side='left')
  ttk.Button(actions,text='打开输出目录',command=self.guard(self.open_output)).pack(side='left',padx=10)
  ttk.Label(actions,text='自动编译补丁 · 打包关卡 · 对齐签名 · 递增版本',style='Muted.TLabel').pack(side='left',padx=6)
  self.progress=ttk.Progressbar(output,mode='indeterminate');self.progress.grid(row=2,column=0,columnspan=3,sticky='ew',pady=(12,0))
  self.code=tk.StringVar(value='137');self.vname=tk.StringVar(value='1.27.4')
  advanced=ttk.Frame(self.buildtab);advanced.pack(fill='x')
  self.advanced=ttk.Frame(advanced,padding=(0,8));self.advanced_on=tk.BooleanVar(value=False)
  def toggle():
   if self.advanced_on.get():self.advanced.pack(fill='x')
   else:self.advanced.pack_forget()
  ttk.Checkbutton(advanced,text='高级设置与构建日志',variable=self.advanced_on,command=toggle).pack(anchor='w')
  for i,(k,label) in enumerate([('tools','构建工具目录'),('java','Java 运行环境')]):
   self.entry(self.advanced,label,self.paths[k],i);ttk.Button(self.advanced,text='选择',command=lambda key=k:self.browse(key)).grid(row=i,column=2,padx=6)
  self.entry(self.advanced,'下一版本号',self.code,2);self.entry(self.advanced,'版本名称',self.vname,3)
  self.advanced.columnconfigure(1,weight=1)
  self.log=tk.Text(self.advanced,height=9,wrap='word',font=('Consolas',9),bg='#18283D',fg='#DFEAF5',insertbackground='white',relief='flat',padx=12,pady=10)
  self.log.grid(row=4,column=0,columnspan=3,sticky='ew',pady=8)
 def browse(self,k):
  path=filedialog.askdirectory(parent=self) if k in ['output','tools'] else filedialog.askopenfilename(parent=self,filetypes=[(k,'*.'+{'level_xml':'xml','level_png':'png','java':'exe'}[k]),('所有文件','*.*')])
  if path:
   self.paths[k].set(path)
   if k in ['level_xml','level_png']:
    other='level_png' if k=='level_xml' else 'level_xml';sibling=Path(path).with_suffix('.png' if k=='level_xml' else '.xml')
    if sibling.is_file():self.paths[other].set(str(sibling))
 def sync_project(self):
  self.sync_extra()
  self.p['version_code']=int(self.code.get());self.p['version_name']=self.vname.get().strip()
  for k in ['level_xml','level_png']:self.p[k]=self.paths[k].get().strip()
 def save_current(self):
  if self.selected is None:return
  q=copy.deepcopy(self.p);f=q['fluids'][self.selected];old=f['name']
  if self.selected>=5:
   for k in ['name','physics_base','material','display_color','png_color','icon_base','valve_color']:f[k]=self.vars[k].get().strip()
   for k in ['gravity','damping','viscosity']:f[k]=float(self.vars[k].get())
   for k in ['tint','protect_mud']:f[k]=self.vars[k].get()
  rank=self.vars['layer_rank'].get().strip();f['layer_rank']=int(rank) if rank else None
  for k,(v,choices) in self.worldvars.items():f['materials' if k in ['coal','algae'] else 'objects'][k]=next(a for a,b in choices.items() if b==v.get())
  for k,v in self.colorvars.items():f['switch_colors'][k]=next(a for a,b in self.switchchoices.items() if b==v.get())
  for k,v in self.soundvars.items():f['terrain_sounds'][k]=self.sound_key(v.get())
  f['spout_sound']=self.sound_key(self.spout_sound.get());f['spout_sound_cooldown']=int(self.spout_interval.get())
  if old!=f['name']:
   q['goal_fluids']=[f['name'] if n==old else n for n in q['goal_fluids']]
   for d in q['ducks']:
    for key in ['accept','coexist','kill']:d[key]=[f['name'] if n==old else n for n in d[key]]
   for other in q['fluids']:
    other['drying']['moisten_by']=[f['name'] if n==old else n for n in other['drying']['moisten_by']]
    if other['drying']['result']==old:other['drying']['result']=f['name']
   for r in q['ground_reactions']:
    if r['fluid']==old:r['fluid']=f['name']
    if r['fluid_result']==old:r['fluid_result']=f['name']
   for r in q['reactions']:
    for k in ['a','b','a_result','b_result']:
     if r[k]==old:r[k]=f['name']
   for k,v in list(q['renames'].items()):
    if v==old:q['renames'][k]=f['name']
   for alias in list(q['renames']):
    if alias.lower()==f['name'].lower():del q['renames'][alias]
   if old.lower()!=f['name'].lower():q['renames'][old]=f['name']
  self.p=validate(q)
 def apply(self):
  self.save_current();self.save_duck();self.sync_project();self.p=validate(self.p);self.refresh(self.selected);self.status.set('已应用')
 def refresh(self,index=None):
  self.loading=True
  self.update_sounds();self.refresh_audio_library()
  for box,auto in self.sound_combos:box.configure(values=[v for k,v in self.sound_labels.items() if auto or k!='auto'])
  self.table.delete(*self.table.get_children())
  for i,f in enumerate(self.p['fluids']):self.table.insert('','end',iid=str(i),values=(i,f['name'],f['material'],f['physics_base'],f['gravity'],f['damping'],f['viscosity'],'' if f['layer_rank'] is None else f['layer_rank']))
  names=[f['name'] for f in self.p['fluids']]
  for k,w in self.pair_combos.items():
   vals=names if k in ['a','b'] else ['保持','删除','生成绿藻','生成炭']+names;w.configure(values=vals)
   if self.rv[k].get() not in vals:self.rv[k].set(vals[0])
  self.rules.delete(*self.rules.get_children())
  for i,r in enumerate(self.p['reactions']):self.rules.insert('','end',iid=str(i),values=(r['a'],r['b'],self.result_label(r['a_result']),self.result_label(r['b_result']),'是' if r['pass'] else '否',self.sound_labels.get(r['sound'],r['sound']),'是' if r['explode'] else '否',r['grace']))
  self.selected=None
  if index is not None:
   index=min(index,len(names)-1);self.table.selection_set(str(index));self.show_fluid(index)
  self.code.set(str(self.p['version_code']));self.vname.set(self.p['version_name'])
  for k in ['level_xml','level_png']:self.paths[k].set(self.p[k])
  self.refresh_extra()
  self.loading=False
 def show_fluid(self,index):
  self.selected=index;f=self.p['fluids'][index];self.summary(index)
  self.show_extra_fluid(f)
  for k,v in self.vars.items():v.set('' if f[k] is None else f[k])
  if index<5:
   self.vars['display_color'].set('原生材质颜色')
   self.vars['png_color'].set(['#00038F','#2B21FE','#BE652F','#8B1987','#3F321B'][index])
  for w,iscombo in self.custom_widgets:w.configure(state=('readonly' if iscombo else 'normal') if index>=5 else 'disabled')
  for k,(v,choices) in self.worldvars.items():v.set(choices[f['materials' if k in ['coal','algae'] else 'objects'][k]])
  for k,v in self.colorvars.items():v.set(self.switchchoices[f['switch_colors'][k]])
  for k,v in self.soundvars.items():v.set(self.sound_labels[f['terrain_sounds'][k]])
  self.spout_sound.set(self.sound_labels[f['spout_sound']]);self.spout_interval.set(str(f['spout_sound_cooldown']))
 def change_selection(self,e):
  if self.loading:return
  ids=self.table.selection()
  if not ids:return
  idx=int(ids[0])
  if idx==self.selected:return
  try:self.save_current();self.show_fluid(idx)
  except Exception as e:
   messagebox.showerror('请先修正参数',str(e),parent=self)
   if self.selected is not None:self.table.selection_set(str(self.selected))
 def add(self):
  self.save_current();self.sync_project()
  if len(self.p['fluids'])>=MAX_FLUIDS:raise ValueError('当前版本最多七种自定义液体')
  names=[f['name'].lower() for f in self.p['fluids']];i=1
  while ('fluid'+str(i)).lower() in names:i+=1
  name=simpledialog.askstring('新增液体','XML 名称',initialvalue='Fluid'+str(i),parent=self)
  if not name:return
  q=copy.deepcopy(self.p);f=fluid(name);colors={x['png_color'] for x in q['fluids']}|{s['png_color'] for s in q['soils']};c=0xFF0080
  while f'#{c:06X}' in colors:c+=1
  f['png_color']=f'#{c:06X}';q['fluids'].append(f)
  for old in list(q['renames']):
   if old.lower()==name.lower():del q['renames'][old]
  self.p=validate(q);self.refresh(len(q['fluids'])-1)
 def delete(self):
  if self.selected is None:return
  self.save_current();self.sync_project();idx=self.selected;remove_fluid(self.p,self.p['fluids'][idx]['name']);self.refresh(max(0,idx-1))
 def new(self):self.p=project();self.refresh(0);self.status.set('新工程：五种原有液体')
 def restore_source(self):
  path=self.apk.get().strip()
  if not path:return
  try:self.load_apk_path(path);self.status.set(f"已恢复上次 APK：{len(self.p['fluids'])} 种液体；默认保留包内关卡")
  except Exception as e:
   self.apk.set('');self.status.set('上次 APK 无法读取，请重新导入：'+str(e))
 def load_apk_path(self,path):
  p,info=studio_builder.read_apk(path);self.p=p;self.apk.set(str(path));self.refresh(5 if len(p['fluids'])>5 else 1)
  return info
 def import_apk(self):
  path=filedialog.askopenfilename(parent=self,filetypes=[('Android APK','*.apk')])
  if not path:return
  self.load_apk_path(path)
  self.status.set(f"已导入 {len(self.p['fluids'])} 种液体；默认保留 APK 内关卡")
 def open_project(self):
  path=filedialog.askopenfilename(parent=self,filetypes=[('工程 JSON','*.json')])
  if not path:return
  p=load(path)
  for k in ['level_xml','level_png']:
   if p[k] and not Path(p[k]).is_absolute():p[k]=str((Path(path).parent/p[k]).resolve())
  self.p=p;self.refresh(5 if len(p['fluids'])>5 else 0);self.status.set('已打开 '+path)
 def save_project(self):
  self.apply();path=filedialog.asksaveasfilename(parent=self,initialfile='FluidProject.json',defaultextension='.json',filetypes=[('工程 JSON','*.json')])
  if not path:return
  path=Path(path);p=copy.deepcopy(self.p)
  for k,ext in [('level_xml','xml'),('level_png','png')]:
   if p[k]:
    folder=path.parent/(path.stem+'_assets');folder.mkdir(exist_ok=True);dest=folder/('first_dig.'+ext)
    if Path(p[k]).resolve()!=dest.resolve():shutil.copy2(p[k],dest)
    p[k]=str(dest.relative_to(path.parent))
  path.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8');self.status.set('已保存工程及关卡文件')
 @staticmethod
 def result_label(v):return {'keep':'保持','remove':'删除','@Algae':'生成绿藻','@Coal':'生成炭'}.get(v,v)
 @staticmethod
 def result_value(v):return {'保持':'keep','删除':'remove','生成绿藻':'@Algae','生成炭':'@Coal'}.get(v,v)
 def rule_index(self,a,b):return next((i for i,r in enumerate(self.p['reactions']) if {r['a'],r['b']}=={a,b}),None)
 def read_rule(self):
  i=self.rule_index(self.rv['a'].get(),self.rv['b'].get())
  if i is None:
   self.rv['visual'].set(VISUALS['none'])
   for k in ['a_result','b_result']:self.rv[k].set('保持')
   for k in ['pass','explode','stable_lava']:self.rv[k].set(False)
   self.rv['stable_lava'].set(True)
   for k,v in {'sound':'无音效','grace':'15','cooldown':'15','volume':'1.0'}.items():self.rv[k].set(v)
   return
  self.load_rule(i)
 def read_rule_table(self):
  if self.loading:return
  ids=self.rules.selection()
  if ids:self.load_rule(int(ids[0]))
 def load_rule(self,i):
  for k,v in self.p['reactions'][i].items():
   if k in self.rv:self.rv[k].set(self.result_label(v) if k.endswith('_result') else self.sound_labels[v] if k=='sound' else VISUALS[v] if k=='visual' else v)
 def save_rule(self):
  self.save_current();self.sync_project();r={k:self.result_value(v.get()) if k.endswith('_result') else v.get() for k,v in self.rv.items()};r['sound']=self.sound_key(r['sound']);r['visual']=next(k for k,v in VISUALS.items() if v==r['visual']);r['grace']=int(r['grace']);r['cooldown']=int(r['cooldown']);r['volume']=float(r['volume']);q=copy.deepcopy(self.p)
  i=self.rule_index(r['a'],r['b'])
  if i is None:q['reactions'].append(r)
  else:q['reactions'][i]=r
  self.p=validate(q);self.refresh(self.selected);self.status.set('组合反应已保存')
 def delete_rule(self):
  i=self.rule_index(self.rv['a'].get(),self.rv['b'].get())
  if i is not None:del self.p['reactions'][i];self.refresh(self.selected)
 def start_build(self):
  if not Path(self.apk.get()).is_file():
   self.import_apk()
   if not Path(self.apk.get()).is_file():return
  self.navigate('生成 APK')
  self.apply();src=Path(self.apk.get());outdir=Path(self.paths['output'].get());tools=Path(self.paths['tools'].get());java=Path(self.paths['java'].get())
  if not src.is_file():raise ValueError('请先导入兼容的 APK')
  if not java.is_file():raise ValueError('内置 Java 不完整，请完整解压便携包后运行；也可在高级设置中选择 Java 17。')
  if not (tools/'zipalign.exe').is_file() or not (tools/'lib/apksigner.jar').is_file():raise ValueError('构建工具目录不完整')
  _,source_info=studio_builder.read_apk(src)
  p=copy.deepcopy(self.p);code=max(137,source_info['version_code']+1,p['version_code'],self.state.get('last_version_code',97)+1)
  outdir.mkdir(parents=True,exist_ok=True)
  while (outdir/f'WMW_Fluids_v{code}.apk').exists():code+=1
  p.update(version_code=code,version_name=version_name(code));out=outdir/f'WMW_Fluids_v{code}.apk'
  self.busy=True;self.set_building(True);self.progress.start(12);self.status.set('正在构建双 ABI APK…');self.log.delete('1.0','end')
  args=argparse.Namespace(apk=src,output=out,project=p,tools=tools,java=java)
  def work():
   try:
    with contextlib.redirect_stdout(Writer(self.events)),contextlib.redirect_stderr(Writer(self.events)):studio_builder.pack(args)
    self.events.put(('done',(out,p)))
   except Exception:self.events.put(('error',traceback.format_exc()))
  threading.Thread(target=work,daemon=True).start()
 def drain(self):
  try:
   while True:
    kind,data=self.events.get_nowait()
    if kind=='log':
     self.log.insert('end',data);self.log.see('end')
     if data.startswith('步骤 '):self.status.set(data.strip())
    else:
     self.busy=False;self.set_building(False);self.progress.stop()
     if kind=='done':
      out,p=data;self.state['last_version_code']=p['version_code'];self.p['version_code']=p['version_code']+1;self.p['version_name']=version_name(self.p['version_code']);self.code.set(str(self.p['version_code']));self.vname.set(self.p['version_name']);self.status.set('已生成 '+str(out));self.persist();messagebox.showinfo('已生成',str(out)+'\n可直接更新安装测试包。',parent=self)
     else:
      self.advanced_on.set(True);self.advanced.pack(fill='x');self.log.insert('end',data);self.log.see('end');self.status.set('构建未完成，详见日志');messagebox.showerror('构建失败',data[-1600:],parent=self)
  except queue.Empty:pass
  self.after(100,self.drain)
 def persist(self):
  self.state.update(apk=self.apk.get(),**{k:v.get() for k,v in self.paths.items() if k not in ['level_xml','level_png']});(ROOT/'editor_state.json').write_text(json.dumps(self.state,ensure_ascii=False,indent=2),encoding='utf-8')
 def close(self):
  if self.busy:messagebox.showinfo('正在构建','完成后即可关闭。',parent=self);return
  self.persist();self.destroy()

if __name__=='__main__':
 if '--build-apk' in sys.argv:
  from studio_cli import main
  sys.exit(main(ROOT))
 Editor().mainloop()
