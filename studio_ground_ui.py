"""Project controls for drying, diggable soil profiles and soil contact rules."""
import copy,base64
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,colorchooser
from studio_config import validate

class GroundFeatures:
 def make_ground(self):
  tab=self.page('干燥凝固')
  dry=ttk.LabelFrame(tab,text='自定义液体干燥',padding=8);dry.pack(fill='x')
  self.dry_v={k:tk.StringVar() for k in ['fluid','seconds','result','still_speed','dry_color']};self.dry_on=tk.BooleanVar()
  self.dry_boxes={}
  for i,(k,label) in enumerate([('fluid','液体'),('seconds','干燥秒数'),('result','干燥后变为')]):
   ttk.Label(dry,text=label).grid(row=0,column=i,padx=5,sticky='w')
   box=ttk.Entry(dry,textvariable=self.dry_v[k],width=14) if k=='seconds' else ttk.Combobox(dry,textvariable=self.dry_v[k],state='readonly',width=24)
   box.grid(row=1,column=i,padx=5,pady=4);self.dry_boxes[k]=box
  self.dry_boxes['fluid'].bind('<<ComboboxSelected>>',lambda e:self.load_drying())
  ttk.Checkbutton(dry,text='启用干燥',variable=self.dry_on).grid(row=1,column=3,padx=8)
  ttk.Button(dry,text='保存干燥设置',command=self.guard(self.save_drying)).grid(row=1,column=4,padx=8)
  ttk.Label(dry,text='干燥时渐变到 #RRGGBB').grid(row=2,column=0,sticky='w',padx=5);ttk.Entry(dry,textvariable=self.dry_v['dry_color'],width=14).grid(row=2,column=1,padx=5);ttk.Button(dry,text='选颜色',command=self.dry_pick_color).grid(row=2,column=4,padx=5)
  self.dry_sound=tk.StringVar(value='无音效');ttk.Label(dry,text='凝固／干燥音效').grid(row=3,column=0,sticky='w',padx=5);self.sound_box(dry,self.dry_sound,width=42).grid(row=3,column=1,columnspan=3,padx=5,pady=4,sticky='w')
  tab=self.page('自定义地形')
  soils=ttk.LabelFrame(tab,text='自定义地形',padding=14);soils.pack(fill='both',expand=True)
  self.soil_tree=ttk.Treeview(soils,columns=('name','kind','color','border'),show='headings',height=3,selectmode='browse')
  for k,t in [('name','名称'),('kind','类型'),('color','PNG 映射色'),('border','外框颜色')]:self.soil_tree.heading(k,text=t);self.soil_tree.column(k,width=180)
  self.soil_tree.grid(row=0,column=0,columnspan=5,sticky='ew');self.soil_tree.bind('<<TreeviewSelect>>',lambda e:self.load_soil())
  self.soil_name=tk.StringVar();self.soil_color=tk.StringVar(value='#A05E36');self.soil_selected=None;self.soil_texture='';self.soil_tile=tk.StringVar(value='8');self.soil_image_label=tk.StringVar(value='原生泥土')
  ttk.Label(soils,text='名称').grid(row=1,column=0);ttk.Entry(soils,textvariable=self.soil_name,width=24).grid(row=1,column=1,padx=5,pady=6)
  ttk.Label(soils,text='PNG #RRGGBB').grid(row=1,column=2);ttk.Entry(soils,textvariable=self.soil_color,width=14).grid(row=1,column=3,padx=5)
  buttons=ttk.Frame(soils);buttons.grid(row=2,column=0,columnspan=5,sticky='w')
  for title,fn in [('新建',self.new_soil),('保存地形',self.save_soil),('删除地形',self.delete_soil)]:ttk.Button(buttons,text=title,command=self.guard(fn)).pack(side='left',padx=5)
  ttk.Label(soils,text='贴图').grid(row=3,column=0);ttk.Label(soils,textvariable=self.soil_image_label).grid(row=3,column=1,sticky='w')
  ttk.Button(soils,text='选择 PNG',command=self.guard(self.soil_image)).grid(row=3,column=2)
  ttk.Button(soils,text='清除贴图',command=lambda:self.soil_image(True)).grid(row=3,column=3)
  self.soil_mapping=tk.StringVar(value='整张关卡')
  ttk.Label(soils,text='贴图方式').grid(row=4,column=0,sticky='w');ttk.Combobox(soils,textvariable=self.soil_mapping,state='readonly',values=['整张关卡','小块重复'],width=22).grid(row=4,column=1,padx=5,pady=4)
  ttk.Label(soils,text='重复时覆盖格数').grid(row=4,column=2);ttk.Entry(soils,textvariable=self.soil_tile,width=10).grid(row=4,column=3,pady=4)
  self.soil_border=tk.StringVar(value='#49365F')
  ttk.Label(soils,text='PNG 外框颜色').grid(row=5,column=0,sticky='w');ttk.Entry(soils,textvariable=self.soil_border,width=14).grid(row=5,column=1,padx=5,pady=4)
  ttk.Button(soils,text='选外框颜色',command=self.soil_pick_border).grid(row=5,column=2,padx=5)
  self.soil_kind=tk.StringVar(value='泥土（可挖）')
  ttk.Label(soils,text='类型').grid(row=6,column=0,sticky='w');ttk.Combobox(soils,textvariable=self.soil_kind,state='readonly',values=['泥土（可挖）','石头（不可挖）'],width=22).grid(row=6,column=1,padx=5,pady=4)
  tab=self.page('地形反应')
  contact=ttk.LabelFrame(tab,text='液体接触地形',padding=14);contact.pack(fill='both',expand=True)
  self.ground_v={k:tk.StringVar() for k in ['fluid','ground','ground_result','fluid_result']};self.ground_boxes={}
  for i,(k,t) in enumerate([('fluid','液体'),('ground','接触的地形'),('ground_result','地形结果'),('fluid_result','液体变为')]):
   ttk.Label(contact,text=t).grid(row=0,column=i,sticky='w',padx=4)
   box=ttk.Combobox(contact,textvariable=self.ground_v[k],state='readonly',width=25);box.grid(row=1,column=i,padx=4,pady=4);self.ground_boxes[k]=box
  buttons=ttk.Frame(contact);buttons.grid(row=2,column=0,columnspan=4,sticky='w')
  ttk.Button(buttons,text='保存地形反应',command=self.guard(self.save_ground_rule)).pack(side='left',padx=4,pady=4)
  ttk.Button(buttons,text='删除所选规则',command=self.guard(self.delete_ground_rule)).pack(side='left',padx=4)
  self.ground_sound=tk.StringVar(value='无音效');ttk.Label(contact,text='转换音效').grid(row=4,column=0,sticky='w',padx=4);self.sound_box(contact,self.ground_sound,width=48).grid(row=4,column=1,columnspan=3,padx=4,pady=4,sticky='w')
  self.ground_tree=ttk.Treeview(contact,columns=('fluid','ground','gr','fr'),show='headings',height=4,selectmode='browse')
  for k,t in [('fluid','液体'),('ground','接触的地形'),('gr','地形结果'),('fr','液体结果')]:self.ground_tree.heading(k,text=t);self.ground_tree.column(k,width=210)
  self.ground_tree.grid(row=3,column=0,columnspan=4,sticky='nsew');contact.rowconfigure(3,weight=1)
  self.ground_tree.bind('<<TreeviewSelect>>',lambda e:self.load_ground_rule())
 def refresh_ground(self,select_soil=None):
  if not hasattr(self,'dry_boxes'):return
  if select_soil is None and self.soil_selected is not None:select_soil=self.soil_name.get()
  fs=[f['name'] for f in self.p['fluids']];ss=[s['name'] for s in self.p['soils']]
  self.dry_labels={**{n:n for n in fs},'普通泥土':'@Dirt','岩石':'@Rock','绿藻':'@Algae','炭':'@Coal',**{('石头：' if s['material']=='Rock' else '泥土：')+s['name']:'soil:'+s['name'] for s in self.p['soils']}}
  self.ground_labels={'不腐蚀／阻挡':'keep','腐蚀／消除':'erase','变为原版岩石':'rock','变为原版泥土':'dirt','变为绿藻':'algae','变为炭':'coal','穿过':'pass',**{'变为自定义地形：'+n:'soil:'+n for n in ss}}
  self.contact_ground_labels={'原版泥土（Dirt）':'Dirt','原版石头（Rock）':'Rock',**{('自定义石头：' if s['material']=='Rock' else '自定义泥土：')+s['name']:s['name'] for s in self.p['soils']}}
  ground_names={v:k for k,v in self.contact_ground_labels.items()}
  self.dry_boxes['fluid'].configure(values=fs[5:]);self.dry_boxes['result'].configure(values=list(self.dry_labels))
  if self.dry_v['fluid'].get() not in fs[5:]:self.dry_v['fluid'].set(fs[5] if len(fs)>5 else '')
  self.load_drying()
  self.soil_selected=None;self.soil_tree.delete(*self.soil_tree.get_children())
  for i,s in enumerate(self.p['soils']):self.soil_tree.insert('','end',iid=str(i),values=(s['name'],'石头（不可挖）' if s['material']=='Rock' else '泥土（可挖）',s['png_color'],s['border_color']))
  selected=next((i for i,s in enumerate(self.p['soils']) if s['name']==select_soil),None)
  if selected is not None:self.soil_tree.selection_set(str(selected));self.load_soil()
  for k,values in [('fluid',fs),('ground',list(self.contact_ground_labels)),('ground_result',list(self.ground_labels)),('fluid_result',['保持','删除']+fs)]:
   self.ground_boxes[k].configure(values=values)
   if self.ground_v[k].get() not in values:self.ground_v[k].set(values[0])
  self.ground_tree.delete(*self.ground_tree.get_children())
  reverse={v:k for k,v in self.ground_labels.items()}
  for i,r in enumerate(self.p['ground_reactions']):self.ground_tree.insert('','end',iid=str(i),values=(r['fluid'],ground_names[r['ground']],reverse[r['ground_result']],self.result_label(r['fluid_result'])))
 def load_drying(self):
  f=next((f for f in self.p['fluids'][5:] if f['name']==self.dry_v['fluid'].get()),None)
  if not f:return
  self.dry_v['still_speed'].set(str(f['drying']['still_speed']));self.dry_v['dry_color'].set(f['drying']['dry_color'])
  self.dry_sound.set(self.sound_labels[f['drying']['sound']])
  d=f['drying'];self.dry_on.set(bool(d['seconds']));self.dry_v['seconds'].set(str(d['seconds'] or 5));self.dry_v['result'].set(next(k for k,v in self.dry_labels.items() if v==d['result']))
 def dry_pick_color(self):
  color=colorchooser.askcolor(self.dry_v['dry_color'].get(),parent=self)[1]
  if color:self.dry_v['dry_color'].set(color.upper())
 def save_drying(self):
  q=copy.deepcopy(self.p);f=next((f for f in q['fluids'][5:] if f['name']==self.dry_v['fluid'].get()),None)
  if f is None:raise ValueError('请选择一种自定义液体')
  f['drying']={'seconds':float(self.dry_v['seconds'].get()) if self.dry_on.get() else 0.,'result':self.dry_labels[self.dry_v['result'].get()],'still_speed':float(self.dry_v['still_speed'].get()),'dry_color':self.dry_v['dry_color'].get().strip().upper(),'moisten_by':[x['name'] for x in q['fluids'] if x['name']!=f['name']],'sound':self.sound_key(self.dry_sound.get()),'sound_cooldown':f['drying'].get('sound_cooldown',15)}
  self.p=validate(q);self.status.set('干燥设置已保存')
 def new_soil(self):
  self.soil_mapping.set('整张关卡')
  self.soil_border.set('#49365F');self.soil_kind.set('泥土（可挖）')
  names={s['name'] for s in self.p['soils']};i=1
  while 'CustomSoil'+str(i) in names:i+=1
  colors={f['png_color'] for f in self.p['fluids']}|{s['png_color'] for s in self.p['soils']};color=0xA05E36
  while f'#{color:06X}' in colors:color+=1
  self.soil_selected=None;self.soil_tree.selection_remove(*self.soil_tree.selection());self.soil_name.set('CustomSoil'+str(i));self.soil_color.set(f'#{color:06X}');self.soil_texture='';self.soil_image_label.set('原生泥土');self.soil_tile.set('8')
 def load_soil(self):
  ids=self.soil_tree.selection()
  if not ids:return
  self.soil_selected=int(ids[0]);s=self.p['soils'][self.soil_selected];self.soil_name.set(s['name']);self.soil_color.set(s['png_color']);self.soil_texture=s['texture_png'];self.soil_tile.set(str(s['tile_cells']));self.soil_image_label.set('已导入 PNG' if self.soil_texture else '原生泥土')
  self.soil_mapping.set('小块重复' if s['texture_mapping']=='repeat' else '整张关卡')
  self.soil_border.set(s['border_color']);self.soil_kind.set('石头（不可挖）' if s['material']=='Rock' else '泥土（可挖）')
 def soil_pick_border(self):
  color=colorchooser.askcolor(self.soil_border.get(),parent=self)[1]
  if color:self.soil_border.set(color.upper())
 def soil_image(self,clear=False):
  if clear:self.soil_texture='';self.soil_image_label.set('原生泥土');return
  path=filedialog.askopenfilename(filetypes=[('PNG','*.png')])
  if not path:return
  from studio_media import png
  self.soil_texture=base64.b64encode(png(Path(path).read_bytes())).decode();self.soil_image_label.set(Path(path).name)
 def save_soil(self):
  q=copy.deepcopy(self.p);s={'name':self.soil_name.get().strip(),'png_color':self.soil_color.get().strip().upper(),'texture_png':self.soil_texture,'tile_cells':int(self.soil_tile.get()),'border_color':self.soil_border.get().strip().upper(),'material':'Rock' if self.soil_kind.get()=='石头（不可挖）' else 'Dirt'}
  s['texture_mapping']='repeat' if self.soil_mapping.get()=='小块重复' else 'level'
  if self.soil_selected is None:q['soils'].append(s)
  else:
   old=q['soils'][self.soil_selected]['name'];q['soils'][self.soil_selected]=s
   for f in q['fluids']:
    if f['drying']['result']=='soil:'+old:f['drying']['result']='soil:'+s['name']
   for r in q['ground_reactions']:
    if r['ground']==old:r['ground']=s['name']
    if r['ground_result']=='soil:'+old:r['ground_result']='soil:'+s['name']
  self.p=validate(q);self.refresh_ground(s['name']);self.status.set('地形配置已保存')
 def delete_soil(self):
  if self.soil_selected is None:return
  q=copy.deepcopy(self.p);name=q['soils'].pop(self.soil_selected)['name']
  for f in q['fluids']:
   if f['drying']['result']=='soil:'+name:f['drying']['result']='@Dirt'
  q['ground_reactions']=[r for r in q['ground_reactions'] if r['ground']!=name]
  for r in q['ground_reactions']:
   if r['ground_result']=='soil:'+name:r['ground_result']='keep'
  self.p=validate(q);self.refresh_ground();self.status.set('地形配置已删除')
 def save_ground_rule(self):
  v={k:s.get() for k,s in self.ground_v.items()};q=copy.deepcopy(self.p)
  r={'fluid':v['fluid'],'ground':self.contact_ground_labels[v['ground']],'ground_result':self.ground_labels[v['ground_result']],'fluid_result':self.result_value(v['fluid_result']),'sound':self.sound_key(self.ground_sound.get()),'sound_cooldown':15}
  old=next((i for i,x in enumerate(q['ground_reactions']) if (x['fluid'],x['ground'])==(r['fluid'],r['ground'])),None)
  if old is None:q['ground_reactions'].append(r)
  else:q['ground_reactions'][old]=r
  self.p=validate(q);self.refresh_ground();self.status.set('地形反应已保存')
 def load_ground_rule(self):
  ids=self.ground_tree.selection()
  if not ids:return
  r=self.p['ground_reactions'][int(ids[0])];self.ground_sound.set(self.sound_labels[r['sound']])
  self.ground_v['fluid'].set(r['fluid'])
  self.ground_v['ground'].set(next(k for k,v in self.contact_ground_labels.items() if v==r['ground']))
  self.ground_v['ground_result'].set(next(k for k,v in self.ground_labels.items() if v==r['ground_result']));self.ground_v['fluid_result'].set(self.result_label(r['fluid_result']))
 def delete_ground_rule(self):
  ids=self.ground_tree.selection()
  if not ids:return
  del self.p['ground_reactions'][int(ids[0])];self.refresh_ground()
