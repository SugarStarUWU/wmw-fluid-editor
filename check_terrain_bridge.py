"""Execute new ARM bridges with the helper stubbed; no Android game claim.
Usage: python native/tests/check_terrain_bridge.py fixture.apk [report.json]
The fixture needs at least one configured ground reaction and both ABIs.
"""
from pathlib import Path
import io,json,struct,sys,zipfile
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_CODE
from unicorn import arm_const as ar,arm64_const as aa

apk=Path(sys.argv[1]);record=json.loads(apk.with_suffix('.build.json').read_text(encoding='utf-8'));results=[]
for abi in ['arm64-v8a','armeabi-v7a']:
 bits=64 if abi.startswith('arm64') else 32;ptr=bits//8
 source=record['native'][abi]['source'];meta=source['layout']['ground_runtime'];cfg=int(meta['config'],0)
 with zipfile.ZipFile(apk) as z:e=ELFFile(io.BytesIO(z.read('lib/'+abi+'/libwmw.so')))
 u=Uc(UC_ARCH_ARM64 if bits==64 else UC_ARCH_ARM,UC_MODE_ARM)
 u.mem_map(0,0x1000000);u.mem_map(0x20000000,0x1000000)
 for seg in e.iter_segments():
  if seg['p_type']=='PT_LOAD':u.mem_write(seg['p_vaddr'],seg.data())
 if bits==64:u.reg_write(aa.UC_ARM64_REG_CPACR_EL1,3<<20)
 else:u.reg_write(ar.UC_ARM_REG_C1_C0_2,0xf00000);u.reg_write(ar.UC_ARM_REG_FPEXC,0x40000000)
 regs=[getattr(aa,'UC_ARM64_REG_X'+str(i)) for i in range(31)] if bits==64 else [getattr(ar,'UC_ARM_REG_R'+str(i)) for i in range(13)]+[ar.UC_ARM_REG_LR]
 simd=[getattr(aa,'UC_ARM64_REG_Q'+str(i)) for i in range(32)] if bits==64 else [getattr(ar,'UC_ARM_REG_D'+str(i)) for i in range(32)]
 SP=aa.UC_ARM64_REG_SP if bits==64 else ar.UC_ARM_REG_SP;PC=aa.UC_ARM64_REG_PC if bits==64 else ar.UC_ARM_REG_PC;LR=aa.UC_ARM64_REG_LR if bits==64 else ar.UC_ARM_REG_LR
 W,EDGE,STACK,FP=0x20000000,0x20200000,0x20ff0000,0x20fe0000
 gate=0x402094 if bits==64 else 0x491b30;done=0x40280c if bits==64 else 0x49230c
 entry=int(source['thunks']['confirmed_native_terrain_contact']['va'],0)
 helper=int(meta['exports']['soil_surface_contact'],0)
 def get(a,n=ptr):return int.from_bytes(u.mem_read(a,n),'little')
 def put(a,v,n=ptr):u.mem_write(a,int(v).to_bytes(n,'little'))
 for handled in [0,1]:
  expected=[0x10000+i*17 for i in range(len(regs))]
  for r,v in zip(regs,expected):u.reg_write(r,v)
  for i,r in enumerate(simd):u.reg_write(r,0x3f8000003f800000)
  if bits==64:
   for i,v in [(19,W),(23,EDGE),(29,FP)]:u.reg_write(regs[i],v);expected[i]=v
   put(FP-0xb0,5,4);put(FP-0xac,0,4);put(STACK+0x110,0xabcdef);expected[9]=0xabcdef if not handled else expected[9]
  else:
   for i,v in [(9,W),(8,EDGE),(11,FP)]:u.reg_write(regs[i],v);expected[i]=v
   put(FP-0x80,5,4);put(FP-0x7c,0,4)
  u.reg_write(SP,STACK);seen=[]
  def hook(uc,address,size,unused):
   if address in [gate+4,done]:seen.append(address);uc.emu_stop();return
   if address!=helper:return
   args=[u.reg_read(r) for r in regs[:6 if bits==64 else 4]]
   if bits==32:args += [get(u.reg_read(SP)),get(u.reg_read(SP)+4)]
   assert args[:5]==[W,5,0,EDGE,cfg],args
   assert get(args[5])==int(meta['api'][0],0)
   # Simulate caller-saved register destruction by a conforming C callee.
   for i in range(19 if bits==64 else 4):u.reg_write(regs[i],0xd00d+i)
   if bits==32:u.reg_write(regs[12],0xd00d)
   for i in (list(range(8))+list(range(16,32)) if bits==64 else list(range(8))+list(range(16,32))):u.reg_write(simd[i],0)
   u.reg_write(regs[0],handled);u.reg_write(PC,u.reg_read(LR))
  hh=u.hook_add(UC_HOOK_CODE,hook)
  u.emu_start(entry,0xffffff,count=100000);u.hook_del(hh)
  assert seen==[done if handled else gate+4],seen
  assert u.reg_read(SP)==STACK
  for r,v in zip(regs,expected):assert u.reg_read(r)==v,(abi,r,hex(u.reg_read(r)),hex(v))
  for i in range(32 if bits==64 else 16):assert u.reg_read(simd[i])==0x3f8000003f800000,(abi,i)
 results.append({'abi':abi,'scope':'compiled bridge, C helper stubbed; no Android gameplay','checks':['six helper arguments including API stack','handled and native fallback branches','stack and GPR restoration','all live caller-saved SIMD restored','gate follows native signed-distance contact confirmation']})
report={'native_terrain_bridges':results,'hash_validation':False,'android_gameplay':False}
if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
