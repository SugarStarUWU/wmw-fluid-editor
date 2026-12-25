"""Portable sound imports, embedded PCM WAV data and unified catalogue rows."""
import base64,copy,io,re,wave
from pathlib import Path

def decode_import(path):
 import miniaudio
 raw=Path(path).read_bytes()
 if len(raw)>64*1024*1024:raise ValueError('音效文件请小于64MB')
 decoded=miniaudio.decode(raw,output_format=miniaudio.SampleFormat.SIGNED16,nchannels=2,sample_rate=44100)
 duration=len(decoded.samples)/(44100*2)
 if not 0<duration<=30:raise ValueError('音效时长应在0–30秒之间')
 out=io.BytesIO()
 with wave.open(out,'wb') as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(44100);w.writeframes(decoded.samples.tobytes())
 return out.getvalue(),duration

def wav_bytes(row):
 try:
  data=base64.b64decode(row['wav'],validate=True)
  with wave.open(io.BytesIO(data),'rb') as w:
   if w.getcomptype()!='NONE' or w.getsampwidth()!=2 or w.getnchannels() not in [1,2] or w.getframerate()!=44100:raise ValueError('非标准音效')
   if not 0<w.getnframes()/44100<=30:raise ValueError('音效时长无效')
  return data
 except Exception as e:raise ValueError('自定义音效WAV损坏：'+row['name']) from e

def merged_catalog(project):
 from studio_audio import bundled
 official=project.get('audio_catalog') or bundled()
 return [r for r in official if not r['key'].startswith('custom:')]+[
  {'key':'custom:'+r['name'],'label':'自定义 / '+r.get('label',r['name'])+' ['+r['name']+']','group':None,'member':None,'alias':60000+i,'file':'/Audio/Mods/'+r['name']+'.wav'}
  for i,r in enumerate(project.get('custom_sounds',[]))]

def assets(project):
 return {'assets/Audio/Mods/'+r['name']+'.wav':wav_bytes(r) for r in project.get('custom_sounds',[])}

def all_references(project):
 refs={r['sound'] for r in project['reactions']}|{r['sound'] for r in project['ground_reactions']}
 for f in project['fluids']:refs.update(f['terrain_sounds'].values());refs.add(f['drying']['sound']);refs.add(f['spout_sound'])
 return refs

class AudioLibrary:
 def make_audio_library(self,tab,start=6):
  import tkinter as tk
  from tkinter import ttk
  group=ttk.LabelFrame(tab,text='导入的音效',padding=8);group.grid(row=start,column=0,columnspan=2,sticky='nsew',pady=8)
  self.audio_tree=ttk.Treeview(group,columns=('label','seconds'),show='headings',height=4,selectmode='browse')
  self.audio_tree.heading('label',text='文件');self.audio_tree.heading('seconds',text='时长（秒）');self.audio_tree.column('label',width=380);self.audio_tree.column('seconds',width=100);self.audio_tree.grid(row=0,column=0,columnspan=3,sticky='ew')
  for j,(title,fn) in enumerate([('导入音效',self.import_sound),('试听所选',self.preview_sound),('删除所选',self.delete_sound)]):ttk.Button(group,text=title,command=self.guard(fn)).grid(row=1,column=j,padx=5,pady=5)
 def refresh_audio_library(self):
  if not hasattr(self,'audio_tree'):return
  self.audio_tree.delete(*self.audio_tree.get_children())
  for r in self.p.get('custom_sounds',[]):self.audio_tree.insert('','end',iid=r['name'],values=(r.get('label',r['name']),round(r['seconds'],2)))
 def import_sound(self):
  from tkinter import filedialog
  from studio_config import validate
  path=filedialog.askopenfilename(parent=self,filetypes=[('音效（WAV/MP3/OGG/FLAC）','*.wav *.mp3 *.ogg *.flac')])
  if not path:return
  if len(self.p['custom_sounds'])>=64:raise ValueError('最多导入64个音效')
  data,seconds=decode_import(path);q=copy.deepcopy(self.p);names={r['name'] for r in q['custom_sounds']};i=1
  while 'CustomSound'+str(i) in names:i+=1
  q['custom_sounds'].append({'name':'CustomSound'+str(i),'label':Path(path).name,'seconds':seconds,'wav':base64.b64encode(data).decode()})
  self.p=validate(q);self.refresh(self.selected);self.status.set('音效已导入，可在各音效下拉框选择')
 def preview_sound(self):
  import tempfile,winsound
  ids=self.audio_tree.selection()
  if not ids:return
  row=next(r for r in self.p['custom_sounds'] if r['name']==ids[0]);path=Path(tempfile.gettempdir())/'wmw_studio_sound_preview.wav';path.write_bytes(wav_bytes(row));winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC)
 def delete_sound(self):
  ids=self.audio_tree.selection()
  if not ids:return
  name=ids[0]
  if 'custom:'+name in all_references(self.p):raise ValueError('这个音效仍被使用，请先更改相应音效设置')
  self.p['custom_sounds']=[r for r in self.p['custom_sounds'] if r['name']!=name];self.refresh(self.selected)
