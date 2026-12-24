"""Terrain policies: native map removal + collision rebuild + bounded particle rewind."""
from studio_config import BASE
from patch_oil6 import save64,restore64

def patch(p):
 values=[]
 for i,f in enumerate(p.project['fluids']):
  for key in ['algae','coal']:values += [['engine','block','pass','erase','rock'].index(f['materials'][key]),p.terrain_events.get((i,key),0)]
 values_tab=tab=p.thunk('terrain_policy_values','.byte '+','.join(map(str,values)))
 if p.bits==64:
  src=f'''cmp w9,#5
b.eq material
cmp w9,#6
b.ne original
material:
ldur w10,[x29,#-0xb0]
sub w11,w9,#5
add w10,w11,w10,lsl #1
@addr x11,{tab}
add x11,x11,x10,lsl #1
ldrb w10,[x11]
cbz w10,original
cmp w10,#1
b.eq block
cmp w10,#2
b.eq through
ldrb w12,[x11,#1]
cmp w10,#4
b.ne erase_cell
cmp w9,#5
b.eq native_harden
mov w10,#1
b manual_cell
erase_cell:
mov w10,#0
manual_cell:
stp x10,x12,[sp,#-32]!
str x30,[sp,#16]
mov x0,x19
sub x1,x29,#0xc0
bl 0x416820
ldr x10,[sp]
cbz w10,sound
mov w10,#3
strb w10,[x23,#0x14]
mov x0,x19
ldur x1,[x29,#-0xc0]
bl 0x4166a0
ldp w1,w2,[x29,#-0xc0]
mov w3,w1
mov w4,w2
sub w1,w1,#1
sub w2,w2,#1
bfi x1,x2,#32,#32
add w2,w3,#1
add w4,w4,#1
bfi x2,x4,#32,#32
mov x0,x19
bl 0x416c7c
sound:
ldr w1,[sp,#8]
ldr x0,[x19,#0x488]
bl particle
bl {p.enqueue}
ldr x30,[sp,#16]
add sp,sp,#32
b through
native_harden:
{save64()}
ldr x0,[x19,#0x488]
mov w1,w12
bl particle
bl {p.enqueue}
{restore64()}
ldr w26,[sp,#0x104]
sxtw x25,w8
fmov s11,#2.0
mov x0,x19
ldur x1,[x29,#-0xc0]
bl 0x4166a0
b 0x40134c
block:
ldr x0,[x19,#0x488]
stp x30,xzr,[sp,#-16]!
bl particle
ldr s0,[x2]
ldr s1,[x2,#4]
ldr s2,[x2,#8]
ldr s3,[x2,#12]
fsub s4,s0,s2
fsub s5,s1,s3
fabs s4,s4
fabs s5,s5
fcmp s4,s5
b.gt stop_x
str s3,[x2,#4]
str wzr,[x2,#0x14]
str wzr,[x2,#0x1c]
b blocked
stop_x:
str s2,[x2]
str wzr,[x2,#0x10]
str wzr,[x2,#0x18]
blocked:
ldr x30,[sp],#16
b through
particle:
ldr x2,[x0]
ldur w8,[x29,#-0xb0]
mov w9,#0xf0
umaddl x2,w8,w9,x2
ldr x2,[x2,#0xe0]
ldr x2,[x2]
ldur w8,[x29,#-0xac]
mov w9,#0x90
umaddl x2,w8,w9,x2
ret
through:
b 0x40280c
original:
cmp w9,#6
b 0x401304''';site=0x401300;old='cmp w9, #6'
 else:
  # +16 is a temporary frame only within the custom action; fp remains fixed.
  src=f'''cmp r0,#5
beq material
cmp r0,#6
bne original
material:
ldr r12,[fp,#-0x80]
sub r3,r0,#5
add r12,r3,r12,lsl #1
push {{r4,lr}}
@addr r4,{tab}
add r4,r4,r12,lsl #1
ldrb r12,[r4]
ldrb r3,[r4,#1]
pop {{r4,lr}}
cmp r12,#0
beq original
cmp r12,#1
beq block
cmp r12,#2
beq through
cmp r12,#4
bne manual_cell
cmp r0,#5
beq native_harden
manual_cell:
push {{r4,r5,r6,lr}}
mov r4,#0
cmp r12,#4
moveq r4,#3
mov r5,r3
cmp r0,#6
addeq r0,sb,#0x390
addne r0,sb,#0x378
sub r1,fp,#0x90
ldrb r2,[r8,#0x14]
cmp r2,#6
beq coal
bl 0xde9c4
b changed
coal:
bl 0xde9ac
changed:
strb r4,[r8,#0x14]
mov r0,#0
strb r0,[r8,#0x16]
strh r0,[r8,#0x18]
strb r0,[r8,#0x1a]
mov r0,sb
ldr r1,[fp,#-0x90]
ldr r2,[fp,#-0x8c]
bl 0xde9b8
cmp r4,#0
beq sound
ldr r1,[fp,#-0x90]
ldr r2,[fp,#-0x8c]
add r3,r1,#1
add r12,r2,#1
sub r1,r1,#1
sub r2,r2,#1
sub sp,sp,#8
str r12,[sp]
mov r0,sb
bl 0x4a8a88
add sp,sp,#8
sound:
ldr r0,[sb,#0x3c8]
mov r1,r5
bl particle
bl {p.enqueue}
pop {{r4,r5,r6,lr}}
b through
native_harden:
push {{r0-r3,r12,lr}}
mov r1,r3
ldr r0,[sb,#0x3c8]
bl particle
bl {p.enqueue}
pop {{r0-r3,r12,lr}}
mov r0,sb
ldr r1,[fp,#-0x90]
ldr r2,[fp,#-0x8c]
bl 0xde9b8
b 0x490f4c
block:
push {{r0-r3,r12,lr}}
ldr r0,[sb,#0x3c8]
bl particle
vldr s0,[r2]
vldr s2,[r2,#4]
vldr s4,[r2,#8]
vldr s6,[r2,#12]
vsub.f32 s8,s0,s4
vsub.f32 s10,s2,s6
vabs.f32 s8,s8
vabs.f32 s10,s10
vcmpe.f32 s8,s10
vmrs apsr_nzcv,fpscr
bgt stop_x
vstr s6,[r2,#4]
mov r3,#0
str r3,[r2,#0x14]
str r3,[r2,#0x1c]
b blocked
stop_x:
vstr s4,[r2]
mov r3,#0
str r3,[r2,#0x10]
str r3,[r2,#0x18]
blocked:
pop {{r0-r3,r12,lr}}
b through
particle:
ldr r2,[r0]
ldr r3,[fp,#-0x80]
mov r12,#0xc8
mla r2,r3,r12,r2
ldr r2,[r2,#0xc0]
ldr r2,[r2]
ldr r3,[fp,#-0x7c]
mov r12,#0x90
mla r2,r3,r12,r2
bx lr
through:
b 0x49230c
original:
cmp r0,#6
b 0x490f10''';site=0x490f0c;old='cmp r0, #6'
 hook=p.thunk('terrain_contact_policies',src);p.ins(site,old,f'b {hook}','terrain policy with native collision rebuild, physical blocking and contact audio')
 # The particle's native ID is kept in its source descriptor. Only map the
 # material-reaction classification after native particle consumption.
 tab=p.thunk('terrain_native_classification','.byte '+','.join(str(4 if f['materials']['algae']=='rock' else BASE.index(f['physics_base'])) for f in p.project['fluids']))
 if p.bits==64:
  src=f'ldur w8,[x29,#-0xb0]\n@addr x10,{tab}\nldrb w8,[x10,x8]\nb 0x40135c';site=0x401358;old='ldur w8, [x29, #-0xb0]'
 else:
  src=f'ldr r0,[fp,#-0x80]\n@addr r1,{tab}\nldrb r0,[r1,r0]\nb 0x490f5c';site=0x490f58;old='ldr r0, [fp, #-0x80]'
 hook=p.thunk('custom_native_algae_reaction',src);p.ins(site,old,f'b {hook}','dispatch original algae growth/death/hardening by selected physics base, without changing source ID')

 # Native Lava's radial hardening and mesh refresh stay in the original body.
 # For explicit rock policies use the selected queued sound once, while the
 # engine/default policy retains its original looping sound-timer update.
 if p.bits==64:
  code=f'''ldur w8,[x29,#-0xb0]
@addr x9,{tab}
ldrb w8,[x9,x8]
cmp w8,#4
b.ne original
@addr x9,{values_tab}
ldur w8,[x29,#-0xb0]
lsl w8,w8,#2
ldrb w8,[x9,x8]
cmp w8,#4
b.ne original
strb w24,[x19,#0x595]
b 0x4014b0
original:
ldr x8,[x19,#0x7b8]
b 0x401484''';site=0x401480;old='ldr x8, [x19, #0x7b8]'
 else:
  code=f'''ldr r0,[fp,#-0x80]
@addr r1,{values_tab}
lsl r0,r0,#2
ldrb r0,[r1,r0]
cmp r0,#4
bne original
mov r0,#1
strb r0,[sb,#0x461]
b 0x4910a8
original:
ldr r0,[sb,#0x5ac]
b 0x491070''';site=0x49106c;old='ldr r0, [sb, #0x5ac]'
 hook=p.thunk('native_algae_harden_sound_policy',code);p.ins(site,old,f'b {hook}','keep native radial hardening, dirty flag and effect particles; explicit rock sound uses the selected contact event')
