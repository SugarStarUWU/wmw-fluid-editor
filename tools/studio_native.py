"""N-fluid port of the known sample. All original IDs 0..4 remain stable."""
import struct
from elf_patch import ElfPatch,align
from patch_oil6 import patch64,migrate_counts64,save64,restore64,parser_source,DESC
from patch_oil6_armv7 import patch32,Asm32
from studio_config import BASE,validate

class Port(ElfPatch):
 def __init__(self,data,project):
  super().__init__(data);self.project=validate(project);self.config=None;self.n=len(self.project['fluids'])
  self.stride=224 if self.bits==64 else 192
  self.desc=self.reserve_bss(self.n*self.stride)
  self.colors=self.reserve_bss(4096*(16 if self.bits==64 else 8))
  self.enable_metadata_arena()
  self.relocate_symbol(DESC,self.desc,self.n*self.stride)
  self.count_a=0x3d2e0 if self.bits==64 else 0x3d200
  self.count_b=self.count_a+8*self.n
  self.sound=self.count_b+8*self.n
  self.size=align(self.sound+4)
  from studio_effects import layout
  layout(self)
  from studio_ground import layout as ground_layout
  ground_layout(self)

 def multiply(self,va,dst,src,value):
  if self.bits==64:
   xr='x16';wr='w16';body=f'str {xr},[sp,#-16]!\nmov {wr},#{value}\nmul {dst},{src},{wr}\nldr {xr},[sp],#16\nb {va+4}'
  else:body=f'push {{r12,lr}}\nmov r12,#{value}\nmul {dst},{src},r12\npop {{r12,lr}}\nb {va+4}'
  return self.thunk('multiply_'+hex(va),body)

 def ins(self,va,expected,source,purpose):
  n=self.n
  # Full N multiplication precedes the original +b / buffer-index addition.
  col64={0x3c60f8:('w9','w1'),0x3c29f0:('w11','w21'),0x3c2a04:('w10','w19'),0x3c3e18:('w11','w8')}
  col32={0x44ec3c:('r1','r1'),0x44b1f8:('r0','r5'),0x44b210:('r0','r4'),0x44c780:('r3','r0')}
  cmap=col64 if self.bits==64 else col32
  if va in cmap:
   dst,src=cmap[va];source=f'b {self.multiply(va,dst,src,n)}'
  if va in [0x3c60fc,0x3c29f4,0x3c2a08,0x3c3e40,0x44ec44,0x44b200,0x44b214,0x44c7b0]:source=expected
  count_sites64=[0x3bee00,0x3bf2d4,0x3f77d0,0x3f77dc,0x3f77e8,0x3fa1b4,0x40c528,0x402a7c,0x403940,0x41bf4c,0x3de684]
  count_sites32=[0x448658,0x448af0,0x4858e0,0x4858ec,0x4858f8,0x488b94,0x49d80c,0x492338,0x493398,0x4ae220,0x469e1c]
  if va in count_sites64+count_sites32:source=source.rsplit('#',1)[0]+str(n)
  for site,v in {0x1329bc:(n-1)*224,0xf485c:(n-1)*192,0x40c928:n-1,0x49dd80:n-1,0x3e1ef4:n-2,0x46cb8c:n-2,0x3e1f64:n-1,0x46cc00:n-1,0x3e1ff0:n*240,0x46cc8c:n*200}.items():
   if va==site:source=source.rsplit('#',1)[0]+str(v)
  if va in [0x3bf2e8,0x3bf2f4,0x3c0bc0,0x3c0bd8,0x448b04,0x448b14,0x4493ec,0x449400]:source=source.rsplit('#',1)[0]+str(n*n*(8 if self.bits==64 else 4))
  if va==0x406c30:source=f'mov w0,#{self.size&65535}'
  if va==0x496e9c:source=f'movw r0,#{self.size&65535}'
  if self.bits==64:
   # Counters remain two passes, N words in each pass.
   if 'move per-type render counters' in purpose:
    source=source.replace('#0xd2e0',f'#{self.count_a&65535}').replace('#0xd310',f'#{self.count_b&65535}')
   if va in [0x3bf32c,0x3c0928]:source=f'mov w2,#{16*n}'
   if 'six count words per buffer' in purpose:source=source.rsplit('#',1)[0]+str(n*4)
   if va==0x3c4e58:source=f'ldur w9,[x9,#-{8*n}]'
   if va==0x3c08cc:source=f'mov w10,#{10*n}'
   if va in [0x3c0950,0x3c0ac8,0x3c570c,0x3c5a54]:
    ins=expected.split(', ');source=f'b {self.multiply(va,ins[0].split()[1],ins[1],n)}'
  else:
   if purpose=='render count array moves to object tail':
    source=source.replace('#560',f'#{self.count_b&0xfff}')
   if va in [0x448b3c,0x449144]:source=f'mov r1,#{16*n}'
   if 'six count words per buffer, part 1' in purpose:
    ins=expected.split(', ');source=f'b {self.multiply(va,ins[0].split()[1],ins[1],n)}'
   if 'six count words per buffer, part 2' in purpose or va==0x44d914:source=expected
   gpu={0x4490ec:('r0',n*10),0x449128:('r1',n*200),0x449160:('r1',n*20),0x4492d0:('r1',n*20),0x44e230:('r1',n*20),0x44e5a0:('r1',n*20)}
   if va in gpu:
    r,v=gpu[va];source=f'movw {r},#{v}'
  if va==0x46cc8c:
   body=f'push {{r12,lr}}\nmovw r12,#{n*200}\ncmp r0,r12\npop {{r12,lr}}\nb {va+4}'
   source=f'b {self.thunk("sum_fluid_records",body)}'
  # Converter UI uses the selected original material icon for each custom ID.
  super().ins(va,expected,source,purpose.replace('six','N').replace('Oil','custom fluid'))

 def thunk(self,name,source):
  if name=='construct_global_oil':source=self.construct(False);name='construct_custom_descriptions'
  elif name=='refresh_oil_resources':source=self.construct(True);name='refresh_custom_descriptions'
  elif name.startswith('gpu_capacity_'):
   source='\n'.join(line for line in source.splitlines() if not line.startswith('lsl '))
  elif name=='converter_oil_icon':
   lines=[]
   for i,f in enumerate(self.project['fluids'][5:],5):
    reg='w1' if self.bits==64 else 'r2';lines += [f'cmp {reg},#{i}',f'{"b.ne" if self.bits==64 else "bne"} next_{i}',f'mov {reg},#{BASE.index(f["icon_base"])}',f'b done',f'next_{i}:']
   reg='w1' if self.bits==64 else 'r2';lines+=['done:',f'cmp {reg},#1',f'b {0x42fce0 if self.bits==64 else 0x4c408c}'];source='\n'.join(lines);name='converter_material_icons'
  va=self.code_va+align(len(self.code));lines=[];pc=va
  for line in source.splitlines():
   if line.startswith('@addr '):
    reg,target=line[6:].split(',');target=int(target,0)
    if self.bits==64:
     add=[f'adrp {reg},#{target&~0xfff}',f'add {reg},{reg},#{target&0xfff}']
    else:
     delta=(target-(pc+16))&0xffffffff;add=[f'movw {reg},#{delta&65535}',f'movt {reg},#{delta>>16}',f'add {reg},pc,{reg}']
    lines+=add;pc+=4*len(add)
   else:
    lines.append(line)
    if line.strip() and not line.endswith(':') and not line.startswith('.'):
     pc+=4
  return super().thunk(name,'\n'.join(lines))

 def construct(self,refresh):
  if self.bits==64:
   lines=['ldr x21,[x21,#0x2c8]'] if refresh else []
   lines += [save64()]
   for idx,f in enumerate(self.project['fluids'][5:],5):
    dst=self.desc+idx*224;src=self.desc+BASE.index(f['material'])*224
    lines += [f'adrp x0,#{dst&~0xfff}',f'add x0,x0,#{dst&0xfff}',f'adrp x1,#{src&~0xfff}',f'add x1,x1,#{src&0xfff}',f'bl {0x3c0668 if refresh else 0x3c67ec}']
    phys=self.desc+BASE.index(f['physics_base'])*224+0x80
    lines += [f'adrp x0,#{(dst+0x80)&~0xfff}',f'add x0,x0,#{(dst+0x80)&0xfff}',f'adrp x1,#{phys&~0xfff}',f'add x1,x1,#{phys&0xfff}','mov w2,#0x5b','bl 0x1254a0',f'adrp x0,#{dst&~0xfff}',f'add x0,x0,#{dst&0xfff}',self.settings(idx,f)]
   if refresh:
    lines += [f'bl {addr}' for addr in self.particle_texture_overrides.values()]
   lines += [restore64()]
   if not refresh:lines+=['adrp x0,#0x132000']
   lines += [f'b {0x3bf1e4 if refresh else 0x134e54}'];return '\n'.join(lines)
  a=Asm32(self)
  saved='r0-r4,r6,r12,lr' if refresh else 'r0-r5,r12,lr'
  a.emit(f'push {{{saved}}}\nvpush {{d0-d7}}')
  for idx,f in enumerate(self.project['fluids'][5:],5):
   dst=self.desc+idx*192;src=self.desc+BASE.index(f['material'])*192
   a.address('r0',dst);a.address('r1',src);a.emit(f'bl {self.symbol("_ZN21WaterConceptConstants16FluidDescriptionaSERKS0_" if refresh else "_ZN21WaterConceptConstants16FluidDescriptionC2ERKS0_")}')
   a.address('r0',dst+0x64);a.address('r1',self.desc+BASE.index(f['physics_base'])*192+0x64);a.emit(f'mov r2,#0x5b\nbl {0xe4c64}')
   a.address('r0',dst);a.emit(self.settings(idx,f))
  if refresh:
   for addr in self.particle_texture_overrides.values():a.emit(f'bl {addr}')
  a.emit(f'vpop {{d0-d7}}\npop {{{saved}}}')
  if refresh:
   a.address('r5',self.desc)
   a.emit('b 0x4489dc')
  else:
   v=int.from_bytes(self.data[self.offset(0xf8cf8):self.offset(0xf8cf8)+4],'little');a.emit(f'movw r0,#{v&65535}\nmovt r0,#{v>>16}\nb 0xf7d00')
  return a.source()

 def settings(self,idx,f):
  lines=[f'mov {"w8" if self.bits==64 else "r2"},#{idx}',f'str {"w8" if self.bits==64 else "r2"},[{"x0" if self.bits==64 else "r0"}]']
  if f['tint']:
   color=int.from_bytes(bytes.fromhex(f['display_color'][1:])+b'\xff','little')
   if self.bits==64:lines += [f'mov w8,#{color&65535}',f'movk w8,#{color>>16},lsl #16']+[f'stp w8,w8,[x0,#{o}]' for o in range(0x38,0x60,8)]
   else:lines += [f'movw r12,#{color&65535}',f'movt r12,#{color>>16}']+[f'str r12,[r0,#{o}]' for o in range(0x1c,0x44,4)]
  for off,v in [(0x84 if self.bits==64 else 0x68,f['gravity']),(0x98 if self.bits==64 else 0x7c,f['viscosity']),(0x9c if self.bits==64 else 0x80,f['viscosity'])]:
   if v==1:continue
   raw=struct.unpack('<I',struct.pack('<f',v))[0]
   if self.bits==64:lines += [f'mov w8,#{raw&65535}',f'movk w8,#{raw>>16},lsl #16','fmov s0,w8',f'ldr s1,[x0,#{off}]','fmul s1,s1,s0',f'str s1,[x0,#{off}]']
   else:lines += [f'movw r12,#{raw&65535}',f'movt r12,#{raw>>16}','vmov s0,r12',f'vldr s2,[r0,#{off}]','vmul.f32 s2,s2,s0',f'vstr s2,[r0,#{off}]']
  if f['drying']['seconds']:
   # Native integration ages particles even in flight; terrain contact gates
   # solidification separately. Keep native per-particle color interpolation.
   rate=struct.unpack('<I',struct.pack('<f',1.0/f['drying']['seconds']))[0]
   color=int.from_bytes(bytes.fromhex(f['drying']['dry_color'][1:]),'little')
   if self.bits==64:
    lines += [f'mov w8,#{rate&65535}',f'movk w8,#{rate>>16},lsl #16','str w8,[x0,#0xa4]']
    for off in [0x48,0x5c]:lines += [f'mov w8,#{color&65535}',f'movk w8,#{color>>16},lsl #16',f'ldrb w9,[x0,#{off+3}]','orr w8,w8,w9,lsl #24',f'str w8,[x0,#{off}]']
   else:
    lines += [f'movw r12,#{rate&65535}',f'movt r12,#{rate>>16}','str r12,[r0,#0x88]']
    for off in [0x2c,0x40]:lines += [f'movw r12,#{color&65535}',f'movt r12,#{color>>16}',f'ldrb r2,[r0,#{off+3}]','orr r12,r12,r2,lsl #24',f'str r12,[r0,#{off}]']
  return '\n'.join(lines)


def patch(data,abi,project):
 p=Port(data,project)
 from studio_textures import emit as textures,converter
 textures(p)
 names=[('steam',0),('water',1),('mud',2),('wetmud',2),('drymud',2),('contaminatedwater',3),('lava',4),('ooze',4)]+[(f['name'].lower(),i) for i,f in enumerate(p.project['fluids'][5:],5)]
 for old,new in p.project['renames'].items():
  if old.lower() not in {n for n,_ in names}:
   names.append((old.lower(),next(i for i,f in enumerate(p.project['fluids']) if f['name']==new)))
 table=','.join(str(v) for name,idx in names for v in bytes([idx])+name.encode()+b'\0')+',255'
 source=parser_source(p.bits).split('.byte ')[0]+'.byte '+table
 if p.bits==64:source=source.replace('orr w6,w6,#0x20','cmp w6,#65\nb.lo folded\ncmp w6,#90\nb.hi folded\norr w6,w6,#0x20\nfolded:')
 else:source=source.replace('orr r5,r5,#0x20','cmp r5,#65\nblo folded\ncmp r5,#90\norrle r5,r5,#0x20\nfolded:')
 parser=p.thunk('fluid_name_parser',source);addr=p.symbol('_ZN21WaterConceptConstants17stringToFluidTypeERKSs');old=next(p.cs.disasm(data[p.offset(addr):p.offset(addr)+4],addr))
 p.ins(addr,old.mnemonic+' '+old.op_str,f'b {parser}','names -> independent native IDs')
 if p.bits==64:patch64(p,p.desc)
 else:patch32(p,p.desc)
 from studio_effects import emit as effects
 effects(p)
 from studio_ground import runtime as ground_runtime
 ground_runtime(p)
 from studio_mud import emit as moisture
 moisture(p)
 from studio_reactions import patch as interactions
 from studio_world import patch as world
 from studio_png import patch as images
 interactions(p);world(p);images(p);converter(p)
 from studio_ducks import patch as ducks
 ducks(p)
 from studio_ground import emit as ground
 ground(p)
 
 result,changes,source=p.finish();source['layout'].update(fluid_count=p.n,description_table=hex(p.desc),description_stride=p.stride,render_count_a=hex(p.count_a),render_count_b=hex(p.count_b),sound_pending=hex(p.sound),instance_size=hex(p.size),event_queue_offset=hex(p.event_base),event_queue_bytes=p.event_region,event_capacity=32,effect_defs=p.effect_defs,effect_keys=sorted(p.effect_keys),lava_provenance='particle+0x36 bit6; configured Lava products only',duck_profiles=len(p.project['ducks']),goal_fluids=p.project['goal_fluids'],color_registry=hex(p.colors),name_mapping={f['name']:i for i,f in enumerate(p.project['fluids'])},project=p.project)
 source['layout']['ground_runtime']=getattr(p,'ground_record',None)
 return result,changes,source
