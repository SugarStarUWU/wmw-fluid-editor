"""Bounded per-Fluids event queue. No particle pointers survive the density pass."""
import struct
from elf_patch import align
from studio_custom_audio import merged_catalog

def layout(p):
 p.event_base=align(p.size);p.event_region=800;p.size=align(p.event_base+p.event_region)
 cat=merged_catalog(p.project);sounds={r['key']:r['alias'] for r in cat};p.effect_defs=[];p.effect_keys=set();p.effect_pairs=[0]*(p.n*p.n);p.grace=[0]*(p.n*p.n);p.terrain_events={};p.stable_lava=[0]*(p.n*p.n);p.drying_events={};p.ground_events={};p.spout_events={}
 def event(sound,explode=False,cd=15,volume=1.,visual='none'):
  if sound=='none' and not explode and visual=='none':return 0
  if sound!='none' and sound not in sounds:raise ValueError('音效不在输入 APK 中：'+sound)
  if sound!='none':p.effect_keys.add(sound)
  p.effect_defs.append((0 if sound=='none' else sounds[sound],int(explode),cd,{'none':0,'poof':1,'splash':2}[visual],volume));return len(p.effect_defs)
 names=[f['name'] for f in p.project['fluids']]
 for r in p.project['reactions']:
  a,b=names.index(r['a']),names.index(r['b']);eid=event(r['sound'],r['explode'],r['cooldown'],r['volume'],r['visual']);p.effect_pairs[a*p.n+b]=p.effect_pairs[b*p.n+a]=eid
  for src,result in [(a,r['a_result']),(b,r['b_result'])]:
   if result in names:
    key=src*p.n+names.index(result);p.grace[key]=max(p.grace[key],r['grace'])
    if result=='Lava' and r['stable_lava']:p.stable_lava[key]=64
 for i,f in enumerate(p.project['fluids']):
  for material in ['algae','coal']:
   action=f['materials'][material]
   if action not in ['erase','rock']:continue
   sound=f['terrain_sounds'][action]
   if sound=='auto':sound='group:'+str(31 if action=='erase' and material=='algae' else 32 if action=='rock' else 180)
   p.terrain_events[(i,material)]=event(sound)
  if f['objects']['bomb']=='instant':
   sound=f['terrain_sounds']['bomb'];p.terrain_events[(i,'bomb')]=event('group:61' if sound=='auto' else sound)
 for i,f in enumerate(p.project['fluids']):
  if f['drying']['seconds']:p.drying_events[i]=event(f['drying']['sound'],cd=f['drying']['sound_cooldown'])
 for r in p.project['ground_reactions']:p.ground_events[(names.index(r['fluid']),r['ground'])]=event(r['sound'],cd=r['sound_cooldown'])
 for i,f in enumerate(p.project['fluids']):
  if f['spout_sound'] not in ['auto','none']:p.spout_events[i]=event(f['spout_sound'],cd=f['spout_sound_cooldown'])
 if len(p.effect_defs)>255:raise ValueError('接触效果表超过 255 项')

def base(p,reg,src):
 if p.bits==64:return f'mov w8,#{p.event_base&65535}\nmovk w8,#{p.event_base>>16},lsl #16\nadd {reg},{src},x8'
 return f'movw r12,#{p.event_base&65535}\nmovt r12,#{p.event_base>>16}\nadd {reg},{src},r12'

def emit(p):
 raw=b''.join(struct.pack('<IIBB2xf',*e) for e in p.effect_defs) or bytes(16)
 p.effect_table=p.thunk('contact_effects','.byte '+','.join(map(str,raw)))
 p.effect_pair_table=p.thunk('contact_pair_effect_ids','.byte '+','.join(map(str,p.effect_pairs)))
 p.stable_lava_table=p.thunk('configured_lava_provenance','.byte '+','.join(map(str,p.stable_lava)))
 p.grace_table=p.thunk('product_grace_frames','.byte '+','.join(map(str,p.grace)))
 if p.bits==64:
  src=base(p,'x8','x0')+f'''
cbz w1,done
ldr w12,[x8]
cmp w12,#32
b.hs done
add x9,x8,#16
ldrb w10,[x9,x1]
cbnz w10,done
@addr x11,{p.effect_table}
sub w10,w1,#1
add x11,x11,x10,lsl #4
ldrb w10,[x11,#8]
strb w10,[x9,x1]
add x11,x8,#272
add x11,x11,x12,lsl #4
ldr x9,[x2]
str x9,[x11]
str w1,[x11,#8]
add w12,w12,#1
str w12,[x8]
done:
ret'''
 else:
  # r0 must remain the FlUids pointer until the count update.
  src='push {r4-r6,lr}\n'+base(p,'r4','r0')+f'''
cmp r1,#0
beq done
ldr r5,[r4]
cmp r5,#32
bhs done
add r6,r4,#16
ldrb r12,[r6,r1]
cmp r12,#0
bne done
push {{r0-r3}}
@addr r0,{p.effect_table}
sub r3,r1,#1
add r0,r0,r3,lsl #4
ldrb r0,[r0,#8]
strb r0,[r6,r1]
pop {{r0-r3}}
add r6,r4,#272
add r6,r6,r5,lsl #4
ldr r12,[r2]
str r12,[r6]
ldr r12,[r2,#4]
str r12,[r6,#4]
str r1,[r6,#8]
add r5,r5,#1
str r5,[r4]
done:
pop {{r4-r6,pc}}'''
 p.enqueue=p.thunk('queue_contact_effect',src)
 flush(p);initialize(p)
 from studio_spout_audio import emit as spout_audio
 spout_audio(p)
 # Native poison/Lava blast must include custom types in its kill-radius scan.
 site=0x4157fc if p.bits==64 else 0x4a76e0
 old='cmp w23, #4' if p.bits==64 else 'cmp sb, #4'
 p.ins(site,old,f'cmp {"w23" if p.bits==64 else "r9"},#{p.n-1}','native fluid explosion covers all registered types')

def initialize(p):
 if p.bits==64:
  src='stp x0,x30,[sp,#-16]!\n'+base(p,'x0','x19')+f'\nmov x1,#0\nmov x2,#{p.event_region}\nbl 0x11aaa0\nldp x0,x30,[sp],#16\nmov x0,x19\nb 0x3bf2e4';site=0x3bf2e0;old='mov x0, x19'
 else:
  src='push {r0-r3,r12,lr}\n'+base(p,'r0','r7')+f'\nmov r1,#0\nmov r2,#{p.event_region}\nbl 0xd3510\npop {{r0-r3,r12,lr}}\nmov r0,r7\nb 0x448b00';site=0x448afc;old='mov r0, r7'
 # Use the baseline's actual memset PLT, not a guessed memory helper.
 name='memset';rel=p.elf.get_section_by_name('.rela.plt' if p.bits==64 else '.rel.plt')
 syms=p.elf.get_section_by_name('.dynsym');plt=p.elf.get_section_by_name('.plt');idx=next(i for i,r in enumerate(rel.iter_relocations()) if syms.get_symbol(r['r_info_sym']).name==name)
 target=plt['sh_addr']+(32+idx*16 if p.bits==64 else 20+idx*12)
 src=src.replace('bl 0x11aaa0',f'bl {target}').replace('bl 0xd3510',f'bl {target}')
 hook=p.thunk('initialize_contact_queue',src);p.ins(site,old,f'b {hook}','initialize bounded queue and per-instance cooldown bytes')

def flush(p):
 n=len(p.effect_defs)
 if p.bits==64:
  src=f'''stp x19,x20,[sp,#-0xb0]!
stp x21,x22,[sp,#0x10]
stp x23,x24,[sp,#0x20]
stp x25,x30,[sp,#0x30]
mov x19,x0
ldr x20,[x19,#0x488]
'''+base(p,'x21','x20')+f'''
mov w8,#1
cool:
cmp w8,#{n}
b.hi start
add x9,x21,#16
ldrb w10,[x9,x8]
cbz w10,more
sub w10,w10,#1
strb w10,[x9,x8]
more:
add w8,w8,#1
b cool
start:
ldr w22,[x21]
str wzr,[x21]
mov w23,#0
next:
cmp w23,w22
b.hs done
add x25,x21,#272
add x25,x25,x23,lsl #4
ldr w8,[x25,#8]
sub w8,w8,#1
@addr x24,{p.effect_table}
add x24,x24,x8,lsl #4
ldr w8,[x24,#4]
cbz w8,visual
add x8,sp,#0x60
add x9,x8,#32
stp x8,x9,[sp,#0x40]
str x9,[sp,#0x50]
stp xzr,xzr,[sp,#0x60]
str xzr,[sp,#0x70]
ldr x8,[x25]
str x8,[sp,#0x78]
mov x0,x19
add x1,sp,#0x40
bl 0x41552c
visual:
ldrb w8,[x24,#9]
cbz w8,audio
mov x0,x19
mov x1,x25
cmp w8,#2
b.eq splash
fmov s0,#1.0
bl {p.symbol('_ZN12WaterConcept5World15makeMysteryPoofERKN7Walaber7Vector2Ef')}
b audio
splash:
bl {p.symbol('_ZN12WaterConcept5World21makeMysteryBabySplashERKN7Walaber7Vector2E')}
audio:
ldr w8,[x24]
cbz w8,advance
bl 0x312ef4
ldr w1,[x24]
ldr s0,[x24,#12]
fmov s1,#1.0
bl 0x3176c4
advance:
add w23,w23,#1
b next
done:
ldp x25,x30,[sp,#0x30]
ldp x23,x24,[sp,#0x20]
ldp x21,x22,[sp,#0x10]
ldp x19,x20,[sp],#0xb0
ret'''
 else:
  src='push {r4-r10,lr}\nsub sp,sp,#0x40\nmov r4,r0\nldr r5,[r4,#0x3c8]\n'+base(p,'r6','r5')+f'''
mov r0,#1
cool:
cmp r0,#{n}
bhi start
add r1,r6,#16
ldrb r2,[r1,r0]
cmp r2,#0
subne r2,r2,#1
strbne r2,[r1,r0]
add r0,r0,#1
b cool
start:
ldr r7,[r6]
mov r0,#0
str r0,[r6]
mov r8,#0
next:
cmp r8,r7
bhs done
add r10,r6,#272
add r10,r10,r8,lsl #4
ldr r0,[r10,#8]
sub r0,r0,#1
@addr r9,{p.effect_table}
add r9,r9,r0,lsl #4
ldr r0,[r9,#4]
cmp r0,#0
beq visual
add r0,sp,#16
add r1,r0,#32
str r0,[sp]
str r1,[sp,#4]
str r1,[sp,#8]
mov r0,#0
str r0,[sp,#16]
str r0,[sp,#20]
str r0,[sp,#24]
str r0,[sp,#28]
str r0,[sp,#32]
str r0,[sp,#36]
ldr r0,[r10]
str r0,[sp,#40]
ldr r0,[r10,#4]
str r0,[sp,#44]
mov r0,r4
mov r1,sp
bl 0x4a7404
visual:
ldrb r0,[r9,#9]
cmp r0,#0
beq audio
cmp r0,#2
mov r0,r4
mov r1,r10
beq splash
mov r2,#0x3f800000
bl {p.symbol('_ZN12WaterConcept5World15makeMysteryPoofERKN7Walaber7Vector2Ef')}
b audio
splash:
bl {p.symbol('_ZN12WaterConcept5World21makeMysteryBabySplashERKN7Walaber7Vector2E')}
audio:
ldr r0,[r9]
cmp r0,#0
beq advance
bl 0x384e8c
ldr r1,[r9]
ldr r2,[r9,#12]
mov r3,#0x3f800000
bl 0x389e34
advance:
add r8,r8,#1
b next
done:
add sp,sp,#0x40
pop {{r4-r10,pc}}'''
 p.flush_effects=p.thunk('flush_contact_effects',src)
