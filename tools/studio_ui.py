"""Editor controls for portable images, duck definitions and goal inputs."""
import base64,copy
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,simpledialog
from studio_config import BASE,validate,DUCK_GLOW
from studio_media import png,STYLES
from studio_ground_ui import GroundFeatures

class Features(GroundFeatures):
 def make_extra(self):
  self.media=self.page('图片与水管',padding=10)
  for k in ['icon_base','valve_color']:self.vars[k]=tk.StringVar()
  w=self.entry(self.media,'转换器备用图标',self.vars['icon_base'],0,choices=BASE);self.custom_widgets.append((w,True))
  w=self.entry(self.media,'水管阀门色 #RRGGBB',self.vars['valve_color'],1);self.custom_widgets.append((w,False))
  self.media_labels={}
  for row,(k,label) in enumerate([('icon_png','转换器 PNG'),('particle_png','液体粒子 PNG'),('valve_png','水管阀门 PNG')],2):
   ttk.Label(self.media,text=label).grid(row=row,column=0,padx=6,pady=10,sticky='w');v=tk.StringVar();self.media_labels[k]=v;ttk.Label(self.media,textvariable=v).grid(row=row,column=1,sticky='w');ttk.Button(self.media,text='选择 PNG',command=self.guard(lambda key=k:self.fluid_image(key))).grid(row=row,column=2,padx=5);ttk.Button(self.media,text='恢复默认',command=self.guard(lambda key=k:self.fluid_image(key,True))).grid(row=row,column=3,padx=5)
  ttk.Button(self.media,text='应用图片与颜色',command=self.guard(self.apply)).grid(row=5,column=1,sticky='w',padx=6,pady=8)
  tab=self.page('鸭子',padding=10)
  top=ttk.Frame(tab);top.pack(fill='x');self.duck_choice=tk.StringVar();self.duck_combo=ttk.Combobox(top,textvariable=self.duck_choice,state='readonly',width=22);self.duck_combo.pack(side='left');self.duck_combo.bind('<<ComboboxSelected>>',lambda e:self.load_duck())
  for title,fn in [('新建鸭子',self.new_duck),('删除鸭子',self.delete_duck),('保存鸭子',self.save_duck),('加入第一关',self.spawn_duck)]:ttk.Button(top,text=title,command=self.guard(fn)).pack(side='left',padx=4)
  body=ttk.Frame(tab);body.pack(fill='both',expand=True,pady=8);left=ttk.Frame(body);left.pack(side='left',fill='both',expand=True);right=ttk.Frame(body);right.pack(side='left',fill='both',expand=True,padx=12)
  self.dv={k:tk.StringVar() for k in ['name','style','objects','x','y','glow']};self.dv['consume']=tk.BooleanVar(value=True);self.duck_selected=None;self.duck_images={};self.duck_image_labels={}
  self.entry(left,'鸭子名称',self.dv['name'],0);self.entry(left,'官方图片样式',self.dv['style'],1,choices=list(STYLES));self.entry(left,'绑定对象名（逗号分隔）',self.dv['objects'],2)
  ttk.Checkbutton(left,text='充能时消耗液滴',variable=self.dv['consume']).grid(row=3,column=0,columnspan=2,sticky='w',padx=6)
  lists=ttk.Frame(left);lists.grid(row=4,column=0,columnspan=2,sticky='ew',pady=8);self.duck_lists={}
  for j,(k,t) in enumerate([('accept','接受并充能'),('coexist','共存，不充能不伤害'),('kill','接触即死亡（优先）')]):
   frame=ttk.Frame(lists);frame.pack(side='left',fill='both',expand=True,padx=3);ttk.Label(frame,text=t).pack();box=tk.Listbox(frame,selectmode='multiple',exportselection=False,height=7,width=18);box.pack(fill='both',expand=True);self.duck_lists[k]=box
  for row,(k,t) in enumerate([('empty_png','未充满 PNG'),('full_png','充满后 PNG'),('fill_png','充能填充 PNG'),('hud_empty_png','HUD 未充满 PNG'),('hud_full_png','HUD 充满后 PNG')]):
   ttk.Label(right,text=t).grid(row=row,column=0,padx=5,pady=7,sticky='w');v=tk.StringVar(value='官方/默认');self.duck_image_labels[k]=v;ttk.Label(right,textvariable=v,width=12).grid(row=row,column=1);ttk.Button(right,text='选择',command=self.guard(lambda key=k:self.duck_image(key))).grid(row=row,column=2);ttk.Button(right,text='清除',command=self.guard(lambda key=k:self.duck_image(key,True))).grid(row=row,column=3)
  self.dv['x'].set('0');self.dv['y'].set('20');self.entry(right,'新增位置 X',self.dv['x'],5);self.entry(right,'新增位置 Y',self.dv['y'],6)
  self.spawn_status=tk.StringVar();ttk.Label(right,textvariable=self.spawn_status).grid(row=7,column=0,columnspan=4,sticky='w')
  self.entry(right,'光晕与放射光',self.dv['glow'],8,choices=list(DUCK_GLOW.values()))
  goal=self.page('目标水管与HUD');ttk.Label(goal,text='小顽皮目标水管接受（可多选）').pack(anchor='w');self.goal_box=tk.Listbox(goal,selectmode='multiple',exportselection=False,height=8,width=32);self.goal_box.pack(anchor='w',pady=8)
  self.hud_choice=tk.StringVar(value='每只鸭子独立');ttk.Label(goal,text='鸭子 HUD 显示').pack(anchor='w');self.hud_combo=ttk.Combobox(goal,textvariable=self.hud_choice,state='readonly',width=32);self.hud_combo.pack(anchor='w',pady=8);ttk.Button(goal,text='应用目标与HUD',command=self.guard(self.apply)).pack(anchor='w')
  self.make_ground()
 def fluid_image(self,key,clear=False):
  if self.selected is None or self.selected<5:return
  self.save_current()
  if clear:self.p['fluids'][self.selected][key]=''
  else:
   file=filedialog.askopenfilename(parent=self,filetypes=[('PNG','*.png')])
   if not file:return
   self.p['fluids'][self.selected][key]=base64.b64encode(png(Path(file).read_bytes())).decode('ascii')
  self.show_fluid(self.selected)
 def show_extra_fluid(self,f):
  for k,v in self.media_labels.items():v.set('已嵌入 PNG' if f[k] else '默认')
 def refresh_extra(self):
  names=[f['name'] for f in self.p['fluids']];self.goal_box.delete(0,'end')
  for i,n in enumerate(names):
   self.goal_box.insert('end',n)
   if n in self.p['goal_fluids']:self.goal_box.selection_set(i)
  ds=[d['name'] for d in self.p['ducks']];self.duck_combo.configure(values=ds);self.hud_combo.configure(values=['每只鸭子独立','原生']);self.hud_choice.set('原生' if self.p['hud_duck']=='native' else '每只鸭子独立')
  if self.duck_choice.get() not in ds:self.duck_choice.set(ds[0] if ds else '')
  self.load_duck();self.spawn_status.set(f"本工程新增 {len(self.p['duck_placements'])} 只鸭子")
  self.refresh_ground()
 def sync_extra(self):
  names=[f['name'] for f in self.p['fluids']];self.p['goal_fluids']=[names[i] for i in self.goal_box.curselection()];self.p['hud_duck']={'每只鸭子独立':'','原生':'native'}.get(self.hud_choice.get(),self.hud_choice.get())
 def load_duck(self):
  self.duck_selected=next((i for i,d in enumerate(self.p['ducks']) if d['name']==self.duck_choice.get()),None)
  names=[f['name'] for f in self.p['fluids']]
  for k,box in self.duck_lists.items():
   box.delete(0,'end')
   for n in names:box.insert('end',n)
  if self.duck_selected is None:return
  d=self.p['ducks'][self.duck_selected]
  for k in ['name','style','consume']:self.dv[k].set(d[k])
  self.dv['glow'].set(DUCK_GLOW[d['glow']])
  self.dv['objects'].set(','.join(d['objects']));self.duck_images={k:d[k] for k in self.duck_image_labels}
  for k,v in self.duck_image_labels.items():v.set('已嵌入 PNG' if d[k] else '官方/默认')
  for k,box in self.duck_lists.items():
   for i,n in enumerate(names):
    if n in d[k]:box.selection_set(i)
 def new_duck(self):
  self.save_current();name=simpledialog.askstring('新建鸭子','英文名称',initialvalue='CustomDuck'+str(len(self.p['ducks'])+1),parent=self)
  if not name:return
  d={'name':name,'style':'normal','objects':[],'accept':['Water'],'coexist':[],'kill':[],'consume':True,'glow':'auto',**{k:'' for k in self.duck_image_labels}}
  q=copy.deepcopy(self.p);q['ducks'].append(d);self.p=validate(q);self.duck_choice.set(name);self.refresh_extra()
 def save_duck(self):
  if self.duck_selected is None:return
  q=copy.deepcopy(self.p);old=q['ducks'][self.duck_selected]['name'];names=[f['name'] for f in q['fluids']];d=q['ducks'][self.duck_selected]
  d.update(name=self.dv['name'].get().strip(),style=self.dv['style'].get(),consume=self.dv['consume'].get(),objects=[n.strip() for n in self.dv['objects'].get().split(',') if n.strip()],**self.duck_images)
  d['glow']=next(k for k,v in DUCK_GLOW.items() if v==self.dv['glow'].get())
  for k,box in self.duck_lists.items():d[k]=[names[i] for i in box.curselection()]
  if old!=d['name']:
   for place in q['duck_placements']:
    if place['profile']==old:place['profile']=d['name']
   if q['hud_duck']==old:q['hud_duck']=d['name']
  self.p=validate(q)
  if self.hud_choice.get()==old:self.hud_choice.set(d['name'])
  self.duck_choice.set(d['name']);self.duck_combo.configure(values=[d['name'] for d in q['ducks']]);self.hud_combo.configure(values=['每只鸭子独立','原生']);self.status.set('鸭子配置已保存')
 def delete_duck(self):
  if self.duck_selected is None:return
  name=self.p['ducks'].pop(self.duck_selected)['name'];self.p['duck_placements']=[d for d in self.p['duck_placements'] if d['profile']!=name]
  if self.p['hud_duck']==name:self.p['hud_duck']=''
  self.duck_selected=None;self.refresh_extra()
 def duck_image(self,key,clear=False):
  if self.duck_selected is None:return
  if clear:self.duck_images[key]=''
  else:
   file=filedialog.askopenfilename(parent=self,filetypes=[('PNG','*.png')])
   if not file:return
   self.duck_images[key]=base64.b64encode(png(Path(file).read_bytes())).decode('ascii')
  self.duck_image_labels[key].set('已嵌入 PNG' if self.duck_images[key] else '官方/默认')
 def spawn_duck(self):
  if self.duck_selected is None:return
  self.save_duck();name=self.p['ducks'][self.duck_selected]['name'];i=len(self.p['duck_placements'])+1
  while any(d['object']==name+'_'+str(i) for d in self.p['duck_placements']):i+=1
  q=copy.deepcopy(self.p);q['duck_placements'].append({'profile':name,'object':name+'_'+str(i),'x':float(self.dv['x'].get()),'y':float(self.dv['y'].get())});self.p=validate(q);self.spawn_status.set(f"本工程新增 {len(q['duck_placements'])} 只鸭子")
