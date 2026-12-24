"""Focused ABI checks. Native rendering/TextureManager calls are mocked here."""
import io,json,re,struct,zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_CODE
from unicorn import arm_const as ar,arm64_const as aa

import sys
apk=Path(sys.argv[1])
z=zipfile.ZipFile(apk)
build=json.loads(apk.with_suffix('.build.json').read_text(encoding='utf-8'))
results=[]
for abi in ['arm64-v8a','armeabi-v7a']:
 bits=64 if abi.startswith('arm64') else 32
 data=z.read(f'lib/{abi}/libwmw.so');elf=ELFFile(io.BytesIO(data))
 src=build['native'][abi]['source'];th=src['thunks'];ptr=bits//8
 def machine():
  u=Uc(UC_ARCH_ARM64 if bits==64 else UC_ARCH_ARM,UC_MODE_ARM)
  u.mem_map(0,0x1000000)
  for s in elf.iter_segments():
   if s['p_type']=='PT_LOAD':u.mem_write(s['p_vaddr'],s.data())
  u.mem_map(0x20000000,0x100000);u.mem_map(0x21000000,0x20000)
  return u
 regs=[getattr(aa,f'UC_ARM64_REG_X{i}') for i in range(31)] if bits==64 else [getattr(ar,f'UC_ARM_REG_R{i}') for i in range(13)]
 sp=aa.UC_ARM64_REG_SP if bits==64 else ar.UC_ARM_REG_SP
 lr=aa.UC_ARM64_REG_LR if bits==64 else ar.UC_ARM_REG_LR
 pc=aa.UC_ARM64_REG_PC if bits==64 else ar.UC_ARM_REG_PC
 def put(u,a,v,n=ptr):u.mem_write(a,int(v).to_bytes(n,'little'))
 def get(u,a,n=ptr):return int.from_bytes(u.mem_read(a,n),'little')
 def cstr(u,a):return bytes(u.mem_read(a,256)).split(b'\0')[0].decode()
 def ret(u):u.reg_write(pc,u.reg_read(lr))
 def reg(u,i):return u.reg_read(regs[i])
 def setreg(u,i,v):u.reg_write(regs[i],v)
 exit_addr=0xff0000
 # Empty/mid/full custom fill and the untouched native branch.
 hook=th['duck_charge_art_draw'];start=int(hook['va'],16)
 getter=int(re.search(r'bl (\d+)',hook['assembly']).group(1))
 syms={s.name:s['st_value'] for s in elf.get_section_by_name('.dynsym').iter_symbols()}
 setter=syms['_ZN7Walaber6Sprite12setAnimationERKSs'];draw=syms['_ZN7Walaber6Sprite4drawEPNS_11SpriteBatchE']
 for profile,count,target in [(1,0,'WMW_CHARGE_00'),(1,10,'WMW_CHARGE_32'),(1,20,'WMW_CHARGE_64'),(0,10,'native')]:
  u=machine();stack=0x21010000;u.reg_write(sp,stack);u.reg_write(lr,exit_addr)
  star=0x20000000;sprite=0x20001000;batch=0x20001800
  setreg(u,19 if bits==64 else 4,star);setreg(u,20 if bits==64 else 5,batch)
  for i,v in enumerate([sprite,0x20001400,0x20001500,0x20001600]):setreg(u,i,v)
  put(u,star+(0x3ac if bits==64 else 0x2c0),20,4);put(u,star+(0x3b0 if bits==64 else 0x2c4),count,4)
  seen=[];state={}
  def oncode(u,a,n,unused):
   if a in [0x442ea0,0x4d924c]:u.emu_stop();return
   if a==getter:setreg(u,0,profile);ret(u)
   elif a==(0x576b10 if bits==64 else 0x6107f8):
    state['name']=cstr(u,reg(u,1));put(u,reg(u,0),0x20009000);ret(u)
   elif a==setter:
    if bits==64:
     assert reg(u,0)==sprite;dest=reg(u,8)
    else:
     assert reg(u,1)==sprite;dest=reg(u,0)
    assert 0x21000000<=dest<0x21020000
    put(u,dest,0);put(u,dest+ptr,0);seen.append(state['name']);ret(u)
   elif a==draw:assert reg(u,0)==sprite and reg(u,1)==batch;ret(u)
   elif a==(0x11cc10 if bits==64 else 0xdfabc):seen.append('native');ret(u)
   elif a in [0x576ea8,0x60e300,0x121560,syms['_ZN7Walaber9SharedPtrINS_15SpriteAnimationEED2Ev']]:ret(u)
  u.hook_add(UC_HOOK_CODE,oncode);u.emu_start(start,exit_addr,count=3000)
  assert seen==[target],(abi,count,seen)
  assert u.reg_read(sp)==stack
 # HUD distinguishes original empty/full/dead and custom empty/full/dead.
 u=machine();u.reg_write(sp,0x21010000);u.reg_write(lr,exit_addr)
 screen,world,game,goals=0x20000000,0x20002000,0x20004000,0x20005000
 setreg(u,0,screen)
 put(u,screen+(0xb0 if bits==64 else 0x6c),world);put(u,world+(0xa40 if bits==64 else 0x720),game)
 begin_off=0x48 if bits==64 else 0x24;stride=24 if bits==64 else 20
 put(u,game+begin_off,goals);put(u,game+begin_off+ptr,goals+stride*6)
 got=[0x79adb8,0x7990e0,0x798930] if bits==64 else [0x789548,0x789558,0x789568]
 for i,a in enumerate(got):put(u,a,0x2000a000+16*i)
 put(u,0x2000a020,0xffffffff,4)
 for off,base in [(0xb8 if bits==64 else 0x70,0x20006000),(0xd0 if bits==64 else 0x7c,0x20006200),(0xe8 if bits==64 else 0x88,0x20006400)]:
  put(u,screen+off,base)
  for k in range(10):put(u,base+k*ptr*2,base+k+100);put(u,base+k*ptr*2+ptr,0)
 for i,(profile,full,dead) in enumerate([(0,0,0),(0,1,0),(0,0,1),(1,0,0),(1,1,0),(1,0,1)]):
  a=goals+i*stride;put(u,a+ptr,full,1);put(u,a+ptr+1,dead,1);put(u,a+ptr+2,profile,2);put(u,a+stride-4,1,4)
 texload=int(th['texture_from_path_native_sharedptr']['va'],16);seen=[]
 def hudcode(u,a,n,unused):
  if a==exit_addr:u.emu_stop();return
  if a==texload:
   name=cstr(u,reg(u,1));dest=reg(u,8) if bits==64 else reg(u,0)
   put(u,dest,0x90000001 if 'empty' in name else 0x90000002);put(u,dest+ptr,0);ret(u)
  elif a==(0x1249f0 if bits==64 else 0xd885c):u.mem_write(reg(u,0),bytes(u.mem_read(reg(u,1),ptr*2)));ret(u)
  elif a==(0x11d220 if bits==64 else 0xd9900):setreg(u,0,reg(u,1));ret(u)
  elif a==(0x11c140 if bits==64 else 0xd9a14):seen.append((reg(u,0),get(u,reg(u,1))));ret(u)
  elif a==(0x11aaa0 if bits==64 else 0xd8868):ret(u)
 u.hook_add(UC_HOOK_CODE,hudcode);u.emu_start(int(th['update_individual_duck_hud']['va'],16),exit_addr,count=5000)
 assert seen==[(600,0x20006000+101),(601,0x20006200+101),(602,0x20006400+101),(603,0x90000001),(604,0x90000002),(605,0x20006400+101)],(abi,seen)
 # Death has priority and leaves the true source liquid unchanged.
 u=machine();stack=0x21010000;u.reg_write(sp,stack);u.reg_write(lr,exit_addr)
 star,desc,consume=0x20000000,0x20002000,0x20003000
 for i,v in enumerate([star,0x20004000,desc,0]):setreg(u,i,v)
 if bits==64:setreg(u,4,consume)
 else:put(u,stack,consume)
 u.mem_write(desc,struct.pack('<III',0,123,456));put(u,consume,1,1)
 charge=th['custom_duck_charge_and_coexist'];getter=int(re.search(r'bl (\d+)',charge['assembly']).group(1));deaths=[]
 def deathcode(u,a,n,unused):
  if a==exit_addr:u.emu_stop();return
  if a==getter:setreg(u,0,1);ret(u)
  elif a==syms['_ZN12WaterConcept8StarSeed6killMeEv']:deaths.append(reg(u,0));ret(u)
 u.hook_add(UC_HOOK_CODE,deathcode);u.emu_start(int(charge['va'],16),exit_addr,count=1000)
 assert deaths==[star] and get(u,consume,1)==0
 assert bytes(u.mem_read(desc,12))==struct.pack('<III',0,123,456)
 # Deferred visual dispatch forwards the contact position and World pointer.
 for visual in [1,2]:
  u=machine();u.reg_write(sp,0x21010000);u.reg_write(lr,exit_addr)
  world,fluids=0x20000000,0x20001000;setreg(u,0,world)
  put(u,world+(0x488 if bits==64 else 0x3c8),fluids)
  q=fluids+int(src['layout']['event_queue_offset'],0);put(u,q,1,4)
  eid=next(i+1 for i,e in enumerate(src['layout']['effect_defs']) if e[3]==visual)
  u.mem_write(q+272,struct.pack('<ffI',12.5,-3.,eid));calls=[]
  poof=syms['_ZN12WaterConcept5World15makeMysteryPoofERKN7Walaber7Vector2Ef']
  splash=syms['_ZN12WaterConcept5World21makeMysteryBabySplashERKN7Walaber7Vector2E']
  def effectcode(u,a,n,unused):
   if a==exit_addr:u.emu_stop();return
   if a in [poof,splash]:
    assert reg(u,0)==world and bytes(u.mem_read(reg(u,1),8))==struct.pack('<ff',12.5,-3.)
    calls.append(1 if a==poof else 2);ret(u)
   elif a in [0x41552c,0x4a7404,0x312ef4,0x3176c4,0x384e8c,0x389e34]:ret(u)
  u.hook_add(UC_HOOK_CODE,effectcode);u.emu_start(int(th['flush_contact_effects']['va'],16),exit_addr,count=5000)
  assert calls==[visual],(abi,visual,calls)
 results.append({'abi':abi,'fill':'0/half/full and native branch; native calls mocked','hud':'original and custom empty/full/dead; native calls mocked','death':'native kill dispatch; source descriptor unchanged','visuals':'poof and splash position forwarding; native calls mocked'})
print(json.dumps(results,indent=2))
apk.with_suffix('.local_checks.json').write_text(json.dumps(results,indent=2),encoding='utf-8')

