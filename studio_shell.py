"""Portable desktop shell and grouped, scrollable workspaces."""
import os
import shutil
from pathlib import Path
import tkinter as tk
from tkinter import ttk

GROUPS = [
 ('液体', '基础参数、外观与喷水', ['基础参数', '图片与水管', '播放设置']),
 ('反应与机关', '液体碰撞与装置行为', ['液体碰撞', '地形与机关']),
 ('地形与干燥', '泥土、石头与凝固', ['干燥凝固', '自定义地形', '地形反应']),
 ('鸭子与目标', '鸭子图片、充能与通关', ['鸭子', '目标水管与HUD']),
 ('音效库', '导入与试听', ['音效资源']),
 ('生成 APK', '导入 APK、修改设置、一键生成', ['一键打包', '替换关卡（可选）']),
]

def java_path(root):
 bundled = Path(root)/'runtime/java/bin/java.exe'
 if bundled.is_file():return str(bundled)
 return shutil.which('java') or ''

class Shell:
 def setup_style(self):
  from tkinter import font
  for name in ['TkDefaultFont','TkTextFont','TkMenuFont']:
   font.nametofont(name).configure(family='Microsoft YaHei UI',size=10)
  self.option_add('*Listbox.Background', '#FFFFFF')
  self.option_add('*Listbox.Foreground', '#263248')
  self.option_add('*Listbox.selectBackground', '#DCEBEA')
  self.option_add('*Listbox.selectForeground', '#145B58')
  self.configure(bg='#F3F5F8')
  s=ttk.Style(self);s.theme_use('clam')
  s.configure('.',background='#F3F5F8',foreground='#263248',font=('Microsoft YaHei UI',10))
  s.configure('TFrame',background='#F3F5F8')
  s.configure('TLabel',background='#F3F5F8')
  s.configure('TButton',padding=(12,7),background='#FFFFFF',borderwidth=1,relief='flat')
  s.map('TButton',background=[('active','#E7EEF3'),('pressed','#DCE6EE')])
  s.configure('Primary.TButton',background='#137C76',foreground='#FFFFFF',font=('Microsoft YaHei UI',10,'bold'),padding=(20,10))
  s.map('Primary.TButton',background=[('disabled','#89AEAB'),('active','#0D6964'),('pressed','#0B5955')],foreground=[('disabled','#FFFFFF')])
  s.configure('TEntry',fieldbackground='#FFFFFF',padding=6,bordercolor='#D5DFE8')
  s.configure('TCombobox',fieldbackground='#FFFFFF',padding=5,arrowsize=14)
  s.map('TCombobox',fieldbackground=[('readonly','#FFFFFF')])
  s.configure('TCheckbutton',padding=4)
  s.configure('TLabelframe',bordercolor='#DDE4ED',relief='solid')
  s.configure('TLabelframe.Label',font=('Microsoft YaHei UI',10,'bold'),foreground='#145B58')
  s.configure('TNotebook',borderwidth=0,tabmargins=(0,0,0,12))
  s.configure('TNotebook.Tab',padding=(16,9),background='#E9EDF2',borderwidth=0)
  s.map('TNotebook.Tab',background=[('selected','#FFFFFF')],foreground=[('selected','#137C76')])
  s.configure('Treeview',background='#FFFFFF',fieldbackground='#FFFFFF',rowheight=32,borderwidth=0)
  s.configure('Treeview.Heading',background='#E9EEF3',foreground='#637187',padding=(7,8),relief='flat')
  s.map('Treeview',background=[('selected','#DCEDEA')],foreground=[('selected','#145B58')])
  s.configure('Sidebar.Treeview',background='#1C2D43',fieldbackground='#1C2D43',foreground='#E5EDF7',rowheight=30)
  s.map('Sidebar.Treeview',background=[('selected','#30546A')],foreground=[('selected','#FFFFFF')])
  s.configure('Title.TLabel',font=('Microsoft YaHei UI',20,'bold'))
  s.configure('Muted.TLabel',foreground='#718097')
  s.configure('Heading.TLabel',font=('Microsoft YaHei UI',11,'bold'))
  s.configure('TProgressbar',background='#137C76',troughcolor='#E2E9EF',borderwidth=0)

 def make_shell(self,root):
  self.setup_style()
  self.title('小顽皮流体工坊 0.9.3')
  icon=Path(root)/'app/assets/studio.ico'
  if icon.is_file():self.iconbitmap(str(icon))
  width=max(1120,min(1440,self.winfo_screenwidth()-60));height=max(700,min(940,self.winfo_screenheight()-100))
  self.geometry(f'{width}x{height}');self.minsize(1120,700)
  top=ttk.Frame(self,padding=(18,12));top.pack(fill='x')
  ttk.Label(top,text='流体工坊',font=('Microsoft YaHei UI',15,'bold')).pack(side='left',padx=(0,20))
  for label,fn in [('导入 APK',self.import_apk),('新建工程',self.new),('打开工程',self.open_project),('保存工程',self.save_project)]:
   ttk.Button(top,text=label,command=self.guard(fn)).pack(side='left',padx=3)
  self.build_button=ttk.Button(top,text='一键生成 APK',style='Primary.TButton',command=self.guard(self.start_build));self.build_button.pack(side='right')
  self.apk=tk.StringVar(value=self.state.get('apk',''))
  main=ttk.Frame(self);main.pack(fill='both',expand=True)
  side=tk.Frame(main,bg='#1C2D43',width=210);side.pack(side='left',fill='y');side.pack_propagate(False)
  tk.Label(side,text='WORKSPACE  /  0.9',bg='#1C2D43',fg='#8DA6BE',font=('Segoe UI',9,'bold'),anchor='w',padx=18,pady=16).pack(fill='x')
  self.nav_buttons=[];self.workspaces={};self.notebooks={};self.page_groups={};self.scroll_pages=[]
  for title,subtitle,labels in GROUPS:
   button=tk.Button(side,text=title,command=lambda k=title:self.navigate(k),anchor='w',bg='#1C2D43',fg='#B8C9DB',activebackground='#30546A',activeforeground='white',relief='flat',bd=0,padx=20,pady=10,font=('Microsoft YaHei UI',11))
   button.pack(fill='x',padx=8,pady=2);self.nav_buttons.append((title,button))
   for label in labels:self.page_groups[label]=title
  tk.Frame(side,bg='#33455B',height=1).pack(fill='x',padx=16,pady=(18,12))
  row=tk.Frame(side,bg='#1C2D43');row.pack(fill='x',padx=16)
  tk.Label(row,text='当前液体',bg='#1C2D43',fg='#8DA6BE',font=('Microsoft YaHei UI',10)).pack(side='left')
  for text,fn in [('+',self.add),('−',self.delete)]:
   tk.Button(row,text=text,command=self.guard(fn),bg='#30445B',fg='white',relief='flat',bd=0,width=3).pack(side='right',padx=2)
  tableframe=tk.Frame(side,bg='#1C2D43');tableframe.pack(fill='both',expand=True,padx=12,pady=(8,12))
  self.table=ttk.Treeview(tableframe,columns=('id','name','material','base','gravity','damping','viscosity','rank'),displaycolumns=('id','name'),show='headings',height=8,selectmode='browse',style='Sidebar.Treeview')
  self.table.heading('id',text='ID');self.table.heading('name',text='名称');self.table.column('id',width=30,stretch=False);self.table.column('name',width=150,minwidth=80)
  scroll=ttk.Scrollbar(tableframe,orient='vertical',command=self.table.yview);scroll.pack(side='right',fill='y');self.table.configure(yscrollcommand=scroll.set)
  self.table.pack(side='left',fill='both',expand=True);self.table.bind('<<TreeviewSelect>>',self.change_selection)
  self.fluid_summary=tk.StringVar();tk.Label(side,textvariable=self.fluid_summary,bg='#1C2D43',fg='#9EB5CA',font=('Microsoft YaHei UI',9),anchor='w',justify='left',padx=16,pady=12).pack(fill='x')
  content=ttk.Frame(main,padding=(22,14,20,0));content.pack(side='left',fill='both',expand=True)
  heading=ttk.Frame(content);heading.pack(fill='x',pady=(0,14))
  self.page_title=tk.StringVar();self.page_subtitle=tk.StringVar()
  ttk.Label(heading,textvariable=self.page_title,style='Title.TLabel').pack(anchor='w')
  ttk.Label(heading,textvariable=self.page_subtitle,style='Muted.TLabel').pack(anchor='w',pady=(3,0))
  self.tabs=ttk.Frame(content);self.tabs.pack(fill='both',expand=True)
  for title,_,_ in GROUPS:
   frame=ttk.Frame(self.tabs);self.workspaces[title]=frame
   nb=ttk.Notebook(frame);nb.pack(fill='both',expand=True);self.notebooks[title]=nb
  self.status=tk.StringVar(value='导入 APK 开始编辑，或打开已有工程。')
  bottom=ttk.Frame(self,padding=(16,8));bottom.pack(fill='x')
  ttk.Label(bottom,textvariable=self.status,style='Muted.TLabel').pack(side='left',fill='x',expand=True)
  ttk.Label(bottom,text='Windows 便携版 · 无需安装环境',style='Muted.TLabel').pack(side='right')
  self.bind_all('<MouseWheel>',self.scroll_workspace,add='+')
  self.bind_all('<Shift-MouseWheel>',self.scroll_workspace,add='+')
  self.navigate('液体')

 def page(self,label,padding=12):
  nb=self.notebooks[self.page_groups[label]]
  outer=ttk.Frame(nb);nb.add(outer,text=label)
  canvas=tk.Canvas(outer,bg='#F3F5F8',highlightthickness=0,bd=0)
  vs=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview);hs=ttk.Scrollbar(outer,orient='horizontal',command=canvas.xview)
  canvas.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
  outer.columnconfigure(0,weight=1);outer.rowconfigure(0,weight=1)
  canvas.grid(row=0,column=0,sticky='nsew')
  body=ttk.Frame(canvas,padding=padding);win=canvas.create_window(0,0,window=body,anchor='nw')
  def layout(event=None):
   rw,rh=body.winfo_reqwidth(),body.winfo_reqheight();cw,ch=canvas.winfo_width(),canvas.winfo_height()
   canvas.itemconfigure(win,width=max(rw,cw),height=max(rh,ch));canvas.configure(scrollregion=(0,0,max(rw,cw),max(rh,ch)))
   if rw>cw:hs.grid(row=1,column=0,sticky='ew')
   else:hs.grid_remove()
   if rh>ch:vs.grid(row=0,column=1,sticky='ns')
   else:vs.grid_remove()
  body.bind('<Configure>',layout);canvas.bind('<Configure>',layout)
  self.scroll_pages.append((body,canvas));return body

 def scroll_workspace(self,event):
  widget=self.winfo_containing(event.x_root,event.y_root)
  if widget is None:return
  # Lists, dropdowns and logs keep their own wheel behavior.
  if widget.winfo_class() in ('Treeview','Listbox','Text','TCombobox'):return
  chain=set();current=widget
  while current is not None:
   chain.add(str(current));current=getattr(current,'master',None)
  for body,canvas in self.scroll_pages:
   if str(body) in chain or str(canvas) in chain:
    if event.state&1:canvas.xview_scroll(-int(event.delta/120),'units')
    else:canvas.yview_scroll(-int(event.delta/120),'units')
    return 'break'

 def navigate(self,key):
  for title,frame in self.workspaces.items():
   if title==key:frame.pack(fill='both',expand=True)
   else:frame.pack_forget()
  for title,b in self.nav_buttons:b.configure(bg='#30546A' if title==key else '#1C2D43',fg='#FFFFFF' if title==key else '#B8C9DB')
  title,subtitle,_=next(g for g in GROUPS if g[0]==key)
  self.page_title.set(title);self.page_subtitle.set(subtitle)

 def order_pages(self):
  for title,_,labels in GROUPS:
   nb=self.notebooks[title]
   by_label={nb.tab(child,'text'):child for child in nb.tabs()}
   for i,label in enumerate(labels):nb.insert(i,by_label[label])

 def summary(self,index):
  f=self.p['fluids'][index]
  self.fluid_summary.set(f"{f['name']}\n重力 {f['gravity']:g}    阻尼 {f['damping']:g}\n黏性 {f['viscosity']:g}    {f['material']}")

 def set_building(self,busy):
  self.build_button.configure(state='disabled' if busy else 'normal',text='正在生成…' if busy else '一键生成 APK')
  self.page_build_button.configure(state='disabled' if busy else 'normal')

 def open_output(self):
  path=Path(self.paths['output'].get());path.mkdir(parents=True,exist_ok=True);os.startfile(path)
