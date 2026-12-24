"""N x N pair rules, deferred native conversion and rank-based separation."""
import oil_interactions as legacy
import editor_reactions as old
import oil_layering
from patch_oil6 import save64,restore64
from studio_config import matrix
import studio_mud

def patch(p):
 p.rules=p.thunk('reaction_table','.byte '+','.join(map(str,matrix(p.project))))
 orig=p.thunk
 def emit(name,source):
  if name=='oil_pair_rules':source=pair64(p) if p.bits==64 else pair32(p)
  elif name=='oil_consumed_to_steam_after_collisions':
   source=apply_with_grace(p)
   source=source.replace('cmp w1,#7','cmp w1,#15').replace('cmp r1,#7','cmp r1,#15').replace('cmp w22,#6',f'cmp w22,#{p.n}').replace('cmp r9,#6',f'cmp r9,#{p.n}')
  elif name=='oil_clear_frame_contact':
   source=clear64() if p.bits==64 else clear32()
  elif name=='oil_refresh_native_sizzle':
   source=f'stp x19,x30,[sp,#-16]!\nbl 0x115c70\nmov x0,x19\nbl {p.flush_effects}\nldp x19,x30,[sp],#16\nret' if p.bits==64 else f'push {{r4,lr}}\nbl 0xde910\nmov r0,r10\nbl {p.flush_effects}\npop {{r4,pc}}'
  elif name=='oil_preserve_mud_dryness':source=source.replace('cbz w0,original','tbz w0,#7,original').replace('cmp r6,#0','tst r6,#0x80')
  elif name=='oil_skip_implicit_thermal_reaction':source=thermal(p)
  source=source.replace('#0xd340',f'#{p.sound&65535}').replace('#0xd260',f'#{p.sound&65535}')
  return orig(name.replace('oil_','studio_'),source)
 p.thunk=emit
 try:
  if p.bits==64:legacy.patch64(p)
  else:legacy.patch32(p)
 finally:p.thunk=orig
 # Ownership vector still receives every native CollisionBehavior. Only skip
 # publishing overridden callbacks into the N*N dispatch table.
 if p.bits==64:
  addr=0x3c29e0;original='mov w9, #0xcf70'
  body=f'''@addr x9,{p.rules}
mov w8,#{p.n}
madd w8,w21,w8,w19
add x9,x9,x8,lsl #2
ldrb w8,[x9,#3]
tbnz w8,#4,skip
{original}
b {addr+4}
skip:
b 0x3c2a10'''
 else:
  addr=0x44b1f4;original='movw r1, #0xcf40'
  body=f'''@addr r1,{p.rules}
mov r12,#{p.n}
mla r12,r5,r12,r4
add r1,r1,r12,lsl #2
ldrb r12,[r1,#3]
tst r12,#16
bne skip
{original}
b {addr+4}
skip:
b 0x44b224'''
 hook=p.thunk('configured_collision_callback_filter',body);p.ins(addr,original,f'b {hook}','retain callback ownership; suppress dispatch for explicitly configured pairs')
 callback_grace(p)
 layer(p)

def pair64(p):
 return f'''@addr x8,{p.rules}
mov w9,#{p.n}
madd w9,w24,w9,w20
add x8,x8,x9,lsl #2
mov w9,#0x90
madd x9,x19,x9,x27
{studio_mud.pair64(p,'join')}
ldr x9,[sp,#0xc8]
ldr s0,[x9]
fcmp s13,s0
b.ge finish
mov w9,#0x90
madd x9,x19,x9,x27
{studio_mud.pair64(p)}
ldrb w10,[x9,#0x37]
tst w10,#254
b.ne finish
ldrb w10,[x14,#0x37]
tst w10,#254
b.ne finish
ldrb w10,[x8,#1]
ldrb w11,[x8,#3]
tbz w11,#5,own
orr w10,w10,#128
own:
ldrb w11,[x9,#0x36]
tst w11,#15
b.ne other
orr w10,w10,w11
strb w10,[x9,#0x36]
other:
ldrb w10,[x8]
ldrb w11,[x8,#3]
and w11,w11,#128
orr w10,w10,w11
ldrb w11,[x14,#0x36]
tst w11,#15
b.ne finish
orr w10,w10,w11
strb w10,[x14,#0x36]
{enqueue64(p)}
finish:
ldrb w8,[x8,#2]
cbnz w8,through
ldur x8,[x29,#-0xd0]
b 0x3c3c9c
through:
mov x25,x26
mov w26,#0xf0
b 0x3c3f80'''

def pair32(p):
 return f'''@addr r1,{p.rules}
ldr r0,[r5]
mov r2,#{p.n}
mla r0,r12,r2,r0
add r1,r1,r0,lsl #2
{studio_mud.pair32(p,'join')}
ldr r0,[sp,#0x80]
vldr s0,[r0]
vcmpe.f32 s28,s0
vmrs apsr_nzcv,fpscr
bge finish
{studio_mud.pair32(p)}
ldrb r0,[r4,#0x37]
tst r0,#254
bne finish
ldrb r0,[r8,#0x37]
tst r0,#254
bne finish
ldrb r0,[r1,#1]
ldrb r2,[r1,#3]
tst r2,#32
orrne r0,r0,#128
ldrb r2,[r8,#0x36]
tst r2,#15
bne other
orr r0,r0,r2
strb r0,[r8,#0x36]
other:
ldrb r0,[r1]
ldrb r2,[r1,#3]
and r2,r2,#128
orr r0,r0,r2
ldrb r2,[r4,#0x36]
tst r2,#15
bne finish
orr r0,r0,r2
strb r0,[r4,#0x36]
{enqueue32(p)}
finish:
ldrb r0,[r1,#2]
cmp r0,#0
bne through
ldr r0,[sp,#0x9c]
b 0x44c5b8
through:
ldr r10,[sp,#0x84]
ldr r6,[sp,#0x98]
b 0x44c8f4'''

def thermal(p):
 if p.bits==64:return stable_guard64('w8','w9')+f'''ldur x12,[x29,#-0xd8]
ldrb w12,[x12,#0x37]
tst w12,#254
b.ne skip
mov w12,#0x90
madd x12,x19,x12,x27
ldrb w12,[x12,#0x37]
tst w12,#254
b.ne skip
cmp w9,#5
b.hs skip
@addr x10,{p.rules}
mov w11,#{p.n}
madd w11,w8,w11,w9
add x10,x10,x11,lsl #2
ldrb w11,[x10,#3]
tbnz w11,#4,skip
cbz w8,steam
b 0x3c3ea8
steam:
b 0x3c3ea0
skip:
b 0x3c3f7c'''
 return stable_guard32()+f'''ldrb r1,[r4,#0x37]
tst r1,#254
bne skip
ldrb r1,[r8,#0x37]
tst r1,#254
bne skip
cmp r7,#5
bhs skip
@addr r1,{p.rules}
mov r2,#{p.n}
mla r2,r0,r2,r7
add r1,r1,r2,lsl #2
ldrb r1,[r1,#3]
tst r1,#16
bne skip
cmp r0,#0
bne normal
b 0x44c81c
normal:
b 0x44c824
skip:
b 0x44c8f4'''

def layer(p):
 ranks=[f['layer_rank'] for f in p.project['fluids']]
 if len([r for r in ranks if r is not None])<2:return
 data=[0 if a is None or b is None or a==b else 1 if a<b else 2 for a in ranks for b in ranks]
 addr=p.thunk('layer_rank_pairs','.byte '+','.join(map(str,data)));original=p.thunk
 def emit(name,s):
  if name=='oil_local_density_ordering' and p.bits==64:
   s=s.replace('cmp w8,#1\nb.eq candidate\ncmp w8,#3\nb.ne advance\ncandidate:\nldr w9,[x20,#0xc]\ncmp w9,#5\nb.ne advance',f'ldr w10,[x20,#0xc]\n@addr x9,{addr}\nmov w11,#{p.n}\nmadd w11,w8,w11,w10\nldrb w9,[x9,x11]\ncbz w9,advance')
   s=s.replace('ldr x11,[x9,#0x590]', 'ldr w12,[x20,#0xc]\nmov w14,#0xf0\nsmaddl x11,w12,w14,x9\nldr x11,[x11,#0xe0]')
   s=s.replace('cmp w8,#1\nb.ne poison',f'@addr x9,{addr}\nldr w8,[x20]\nldr w12,[x20,#0xc]\nmov w13,#{p.n}\nmadd w8,w8,w13,w12\nldrb w8,[x9,x8]\ncmp w8,#1\nb.ne poison')
  elif name=='oil_local_density_ordering' and p.bits==32:
   s=s.replace('cmp r8,#1\nbeq candidate\ncmp r8,#3\nbne advance\ncandidate:\nldr r0,[r5,#0xc]\ncmp r0,#5\nbne advance',f'@addr r0,{addr}\nldr r1,[r5,#0xc]\nmov r2,#{p.n}\nmla r1,r8,r2,r1\nldrb r0,[r0,r1]\ncmp r0,#0\nbeq advance')
   s=s.replace('ldr r1,[r0,#0x4a8]','ldr r2,[r5,#0xc]\nmov r1,#0xc8\nmla r1,r2,r1,r0\nldr r1,[r1,#0xc0]')
   s=s.replace('cmp r8,#1\nbne poison',f'@addr r0,{addr}\nldr r1,[r5,#0xc]\nmov r2,#{p.n}\nmla r1,r8,r2,r1\nldrb r0,[r0,r1]\ncmp r0,#1\nbne poison')
  return original(name.replace('oil_','studio_'),s)
 p.thunk=emit
 try:oil_layering.patch_layering(p)
 finally:p.thunk=original


def enqueue64(p):
 return save64()+f'\n@addr x9,{p.effect_pair_table}\nmov w10,#{p.n}\nmadd w10,w24,w10,w20\nldrb w1,[x9,x10]\nmov x0,x26\nmov x2,x14\nbl {p.enqueue}\n'+restore64()

def enqueue32(p):
 return f'push {{r0-r3,r12,lr}}\nldr r0,[sp,#0x9c]\n@addr r1,{p.effect_pair_table}\nldr r2,[fp,#-0x90]\nmov r3,#{p.n}\nmul r2,r2,r3\nldr r3,[r5]\nadd r2,r2,r3\nldrb r1,[r1,r2]\nmov r2,r4\nbl {p.enqueue}\npop {{r0-r3,r12,lr}}'

def clear64():
 return 'ldurb w16,[x14,#-0x41]\nlsr w16,w16,#1\ncbz w16,zero\nsub w16,w16,#1\nzero:\nlsl w16,w16,#1\nsturb w16,[x14,#-0x41]\nldurb w16,[x14,#-0x42]\nand w16,w16,#64\nsturb w16,[x14,#-0x42]\nstr xzr,[x14],#0x90\nb 0x3c39c0'

def clear32():
 return 'push {r0,r1}\nldrb r0,[r6,#-0x41]\nlsr r0,r0,#1\ncmp r0,#0\nsubne r0,r0,#1\nlsl r0,r0,#1\nstrb r0,[r6,#-0x41]\nldrb r0,[r6,#-0x42]\nand r0,r0,#64\nstrb r0,[r6,#-0x42]\npop {r0,r1}\nstr r2,[r6]\nb 0x44c238'

def apply_with_grace(p):
 if p.bits==64:
  s=old.apply64().replace('cbz w1,advance\nstrb wzr','cbz w1,advance\ncmp w1,#13\nb.eq advance\ncmp w1,#14\nb.eq advance\nstrb wzr').replace('add x2,sp,#0x30\nbl 0x126680','str w1,[sp,#0x3c]\nadd x2,sp,#0x30\nbl 0x126680')
  a=s.index('sound:');b=s.index('advance:',a);s=s[:a]+'sound:\nb advance\n'+s[b:]
  extra=f'tbnz w0,#31,advance\nldr w9,[sp,#0x3c]\n@addr x10,{p.grace_table}\nmov w11,#{p.n}\nmadd w11,w22,w11,w9\nldrb w10,[x10,x11]\nlsl w10,w10,#1\nldr x11,[x19]\nmov w12,#0xf0\numaddl x11,w9,w12,x11\nldr x11,[x11,#0xe0]\nldr x11,[x11]\nmov w12,#0x90\numaddl x11,w0,w12,x11\nstrb w10,[x11,#0x37]\n@addr x12,{p.stable_lava_table}\nmov w13,#{p.n}\nmadd w13,w22,w13,w9\nldrb w12,[x12,x13]\nstrb w12,[x11,#0x36]\nb sound'
  return s.replace('tbnz w0,#31,advance\nb sound',extra)
 s=old.apply32().replace('beq advance\nmov r0,#0\nstrb r0','beq advance\ncmp r1,#13\nbeq advance\ncmp r1,#14\nbeq advance\nmov r0,#0\nstrb r0').replace('mov r2,sp\nbl 0xddac4','str r1,[sp,#12]\nmov r2,sp\nbl 0xddac4')
 a=s.index('sound:');b=s.index('advance:',a);s=s[:a]+'sound:\nb advance\n'+s[b:]
 extra=f'cmp r0,#0\nblt advance\nldr r1,[sp,#12]\n@addr r2,{p.grace_table}\nmov r3,#{p.n}\nmla r3,r9,r3,r1\nldrb r2,[r2,r3]\nlsl r2,r2,#1\nldr r3,[r4]\nmov r12,#0xc8\nmla r3,r1,r12,r3\nldr r3,[r3,#0xc0]\nldr r3,[r3]\nmov r12,#0x90\nmla r3,r0,r12,r3\nstrb r2,[r3,#0x37]\n@addr r12,{p.stable_lava_table}\nmov r2,#{p.n}\nmla r2,r9,r2,r1\nldrb r2,[r12,r2]\nstrb r2,[r3,#0x36]\nb sound'
 return s.replace('cmp r0,#0\nblt advance\nb sound',extra)

def callback_grace(p):
 if p.bits==64:
  site=0x3c3e44;oldi='ldr x10, [x10, w11, sxtw #3]'
  s=stable_guard64('w24','w20')+f'ldur x12,[x29,#-0xd8]\nldrb w12,[x12,#0x37]\ntst w12,#254\nb.ne skip\nmov w12,#0x90\nmadd x12,x19,x12,x27\nldrb w12,[x12,#0x37]\ntst w12,#254\nb.ne skip\n{oldi}\nb {site+4}\nskip:\nmov x10,#0\nb {site+4}'
 else:
  site=0x44c7b4;oldi='ldr r2, [r2, r3, lsl #2]'
  s=stable_guard32()+f'ldrb r12,[r4,#0x37]\ntst r12,#254\nbne skip\nldrb r12,[r8,#0x37]\ntst r12,#254\nbne skip\n{oldi}\nb {site+4}\nskip:\nmov r2,#0\nb {site+4}'
 hook=p.thunk('new_product_callback_grace',s);p.ins(site,oldi,f'b {hook}','defer original secondary callbacks for a configured number of product frames')


def stable_guard64(a,b):
 return f'''cmp {a},#4
b.ne stable_other
cmp {b},#3
b.ne stable_done
ldur x12,[x29,#-0xd8]
ldrb w12,[x12,#0x36]
tbnz w12,#6,skip
b stable_done
stable_other:
cmp {a},#3
b.ne stable_done
cmp {b},#4
b.ne stable_done
mov w12,#0x90
madd x12,x19,x12,x27
ldrb w12,[x12,#0x36]
tbnz w12,#6,skip
stable_done:
'''

def stable_guard32():
 return '''ldr r12,[fp,#-0x90]
cmp r12,#4
bne stable_other
ldr r12,[r5]
cmp r12,#3
bne stable_done
ldrb r12,[r4,#0x36]
tst r12,#64
bne skip
b stable_done
stable_other:
cmp r12,#3
bne stable_done
ldr r12,[r5]
cmp r12,#4
bne stable_done
ldrb r12,[r8,#0x36]
tst r12,#64
bne skip
stable_done:
'''
