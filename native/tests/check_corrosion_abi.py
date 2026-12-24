from pathlib import Path
import json,io,zipfile,struct,sys
from elftools.elf.elffile import ELFFile
from unicorn import *
from unicorn import arm_const as ar,arm64_const as aa
base=Path(sys.argv[1]).with_suffix('')
root=Path(__file__).resolve().parents[2]
record=json.loads(base.with_suffix('.build.json').read_text(encoding='utf-8'));results=[]
for abi in ['arm64-v8a','armeabi-v7a']:
 bits=64 if abi.startswith('arm64') else 32;ptr=bits//8
 source=record['native'][abi]['source'];m=source['layout']['ground_runtime'];entry={k:int(v,0) for k,v in m['exports'].items()};cfg=int(m['config'],0)
 with zipfile.ZipFile(base.with_suffix('.apk')) as z:e=ELFFile(io.BytesIO(z.read('lib/'+abi+'/libwmw.so')))
 u=Uc(UC_ARCH_ARM64 if bits==64 else UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x1000000);u.mem_map(0x20000000,0x1000000)
 for seg in e.iter_segments():
  if seg['p_type']=='PT_LOAD':u.mem_write(seg['p_vaddr'],seg.data())
 regs=[getattr(aa,'UC_ARM64_REG_X'+str(i)) for i in range(31)] if bits==64 else [getattr(ar,'UC_ARM_REG_R'+str(i)) for i in range(13)]
 SP=aa.UC_ARM64_REG_SP if bits==64 else ar.UC_ARM_REG_SP;LR=aa.UC_ARM64_REG_LR if bits==64 else ar.UC_ARM_REG_LR;PC=aa.UC_ARM64_REG_PC if bits==64 else ar.UC_ARM_REG_PC
 if bits==64:u.reg_write(aa.UC_ARM64_REG_CPACR_EL1,3<<20)
 else:u.reg_write(ar.UC_ARM_REG_C1_C0_2,0xf00000);u.reg_write(ar.UC_ARM_REG_FPEXC,0x40000000)
 def put(a,v,n=ptr):u.mem_write(a,int(v).to_bytes(n,'little'))
 def get(a,n=ptr):return int.from_bytes(u.mem_read(a,n),'little')
 def reg(i):return u.reg_read(regs[i])
 W,F,G,D,T,Q,EXIT=0x20000000,0x20100000,0x20200000,0x20300000,0x20400000,0x20500000,0xffff00
 put(W+(0x488 if bits==64 else 0x3c8),F);put(W+(0x10 if bits==64 else 0xc),G);put(G,128,4);put(G+4,96,4);put(G+8,D)
 land=F+int(m['land_header_offset'],0);put(land,T);put(land+(8 if bits==64 else 4),128,4);put(land+(12 if bits==64 else 8),96,4);put(land+(16 if bits==64 else 12),G)
 depth=land+(60 if bits==64 else 36)
 def cell(x,y):return D+(y*128+x)*28
 def tag(x,y):return T+y*128+x
 put(cell(32,32)+20,3,1);put(tag(32,32),3,1);put(cell(110,80)+20,3,1);put(tag(110,80),3,1)
 assert get(cfg+1304,4)==5
 meshbody=int(source['thunks']['native_ground_polygons_original']['va'],0)
 colbody=int(source['thunks']['native_collision_rebuild_body']['va'],0);seen=[]
 def code_hook(uc,a,size,unused):
  if a==EXIT:uc.emu_stop();return
  if a==meshbody:
   assert (reg(0),reg(1),reg(2))==(W,0x20600000,0x20700000)
   if bits==64:assert (reg(3),reg(4))==(1|(1<<32),3)
   else:assert (reg(3),get(u.reg_read(SP),4),get(u.reg_read(SP)+4,4))==(1,1,3)
   assert get(cell(32,32)+20,1)==0 and get(tag(32,32),1)==131
   assert get(cell(110,80)+20,1)==3 and get(tag(110,80),1)==3
   seen.append('render arguments intact; local Rock hidden; distant Rock intact');u.reg_write(PC,u.reg_read(LR));return
  if a==colbody:
   assert get(depth,4)==1
   if bits==64:assert (reg(0),reg(1),reg(2))==(W,2|(3<<32),8|(9<<32))
   else:assert (reg(0),reg(1),reg(2),reg(3),get(u.reg_read(SP),4))==(W,2,3,8,9)
   seen.append('native collision arguments intact; scope active');u.reg_write(PC,u.reg_read(LR));return
 u.hook_add(UC_HOOK_CODE,code_hook)
 def call(a,args):
  stack=0x20fff000;u.reg_write(SP,stack);u.reg_write(LR,EXIT)
  for i,v in enumerate(args[:8 if bits==64 else 4]):u.reg_write(regs[i],v)
  for i,v in enumerate(args[8 if bits==64 else 4:]):put(stack+i*ptr,v)
  u.emu_start(a,EXIT+4,count=1000000);assert u.reg_read(PC)==EXIT;assert u.reg_read(SP)==stack;return reg(0)
 call(int(source['thunks']['custom_soil_without_native_dirt_border']['va'],0),[W,0x20600000,0x20700000,1|(1<<32),3] if bits==64 else [W,0x20600000,0x20700000,1,1,3])
 assert get(cell(32,32)+20,1)==3 and get(tag(32,32),1)==3
 assert all((v&128)==0 for v in u.mem_read(T,128*96))
 call(int(source['thunks']['scoped_native_collision_smoothing']['va'],0),[W,2|(3<<32),8|(9<<32)] if bits==64 else [W,2,3,8,9]);assert get(depth,4)==0
 put(Q,32,4);put(Q+4,32,4);assert call(entry['soil_protect_cell'],[W,Q,cfg])==1
 call(entry['soil_rebuild_begin'],[W,cfg]);put(cell(32,32)+20,0,1)
 call(entry['soil_redraw'],[W,32|(32<<32),cfg] if bits==64 else [W,32,32,cfg])
 call(entry['soil_rebuild_end'],[W,cfg]);assert get(tag(32,32),1)==0 and get(cell(32,32)+20,1)==0
 results.append({'abi':abi,'scope':'local compiled ARM bridge/C execution; original polygon and collision bodies stubbed; no Android gameplay claim','checks':seen+['render restores all hidden cells','stack restored','Rock scope ends at depth zero','native smoothing deletion persists']})
out=root/'evidence/corrosion_091_abi.json';out.write_text(json.dumps(results,indent=2),encoding='utf-8');print(json.dumps(results,indent=2))

