"""HUD per SecondaryGoal, using padding tags that survive StarSeed destruction.

A64: record 24 bytes, pointer0, success8, failure9, padding10..11, type20.
ARM: record 20 bytes, pointer0, success4, failure5, padding6..7, type16.
The tag is populated after init, not recovered from a collected/deleted object.
"""
from studio_world import first

def patch(p):
 if not p.project['ducks'] or p.project.get('hud_duck')=='native':return
 # Snapshot the profile into BOTH native goal vectors before any object can die.
 if p.bits==64:
  annotate=f'''stp x19,x20,[sp,#-0x30]!
stp x21,x30,[sp,#0x10]
mov x19,x0
mov x21,#0x48
vector:
add x8,x19,x21
ldp x20,x9,[x8]
str x9,[sp,#0x20]
loop:
ldr x9,[sp,#0x20]
cmp x20,x9
b.hs next
ldr x0,[x20]
bl {p.color_get}
strh w0,[x20,#10]
add x20,x20,#24
b loop
next:
add x21,x21,#24
cmp x21,#0x78
b.lo vector
ldp x21,x30,[sp,#0x10]
ldp x19,x20,[sp],#0x30
ret'''
 else:
  annotate=f'''push {{r4-r8,lr}}
mov r4,r0
mov r7,#0x24
vector:
add r0,r4,r7
ldm r0,{{r5,r6}}
loop:
cmp r5,r6
bhs next
ldr r0,[r5]
bl {p.color_get}
strh r0,[r5,#6]
add r5,r5,#20
b loop
next:
add r7,r7,#12
cmp r7,#0x3c
blo vector
pop {{r4-r8,pc}}'''
 tag=p.thunk('tag_secondary_goal_duck_profile',annotate)
 addr=p.symbol('_ZN12WaterConcept9GameState4initENS0_11StatePresetESt6vectorIPNS_5SpoutESaIS4_EES2_IPNS_8StarSeedESaIS8_EE')
 old=first(p,addr);body=p.thunk('hud_goal_init_original',old+f'\nb {addr+4}')
 if p.bits==64:
  src=f'stp x19,x30,[sp,#-16]!\nmov x19,x0\nbl {body}\nmov x0,x19\nbl {tag}\nldp x19,x30,[sp],#16\nret'
 else:
  src=f'push {{r4,lr}}\nmov r4,r0\nbl {body}\nmov r0,r4\nbl {tag}\npop {{r4,pc}}'
 hook=p.thunk('initialize_per_duck_hud_tags',src);p.ins(addr,old,f'b {hook}','snapshot per-object HUD profile in unused SecondaryGoal padding')
 paths=[]
 for d in p.project['ducks']:
  for key in ['hud_empty_png','hud_full_png']:
   path=f'/Textures/Mods/duck_{d["name"]}_{key}.png'
   paths.append(f'.asciz "{path}"\n.zero {96-len(path)-1}')
 table=p.thunk('individual_duck_hud_paths','\n'.join(paths))
 if p.bits==64:
  src=f'''stp x19,x20,[sp,#-0xa0]!
stp x21,x22,[sp,#0x10]
stp x23,x24,[sp,#0x20]
stp x25,x30,[sp,#0x30]
mov x19,x0
ldr x8,[x19,#0xb0]
cbz x8,done
ldr x20,[x8,#0xa40]
cbz x20,done
ldrb w9,[x8,#0xab9]
cbnz w9,alternate
ldrb w9,[x8,#0xaba]
cbnz w9,alternate
@addr x9,0x79adb8
ldr x9,[x9]
ldr w9,[x9]
cmp w9,#3
b.eq alternate
@addr x9,0x7990e0
ldr x9,[x9]
ldrb w9,[x9]
cbz w9,normal
@addr x9,0x798930
ldr x9,[x9]
ldr w9,[x9]
tbnz w9,#31,normal
alternate:
add x8,x20,#0x60
b selected
normal:
add x8,x20,#0x48
selected:
ldp x21,x22,[x8]
mov w23,#0
loop:
cmp x21,x22
b.hs done
cmp w23,#10
b.hs done
ldrb w8,[x21,#9]
cbnz w8,original
ldrh w24,[x21,#10]
cbz w24,original
cmp w24,#{len(p.project['ducks'])}
b.hi original
sub w8,w24,#1
lsl w8,w8,#1
ldrb w9,[x21,#8]
add w8,w8,w9
mov w9,#96
mul w8,w8,w9
@addr x1,{table}
add x1,x1,x8
add x8,sp,#0x40
bl {p.texture_load}
b texture
original:
ldr w9,[x21,#20]
cmp w9,#10
b.hs advance
ldrb w8,[x21,#8]
cbnz w8,full
ldrb w8,[x21,#9]
cbnz w8,failed
ldr x1,[x19,#0xb8]
b copy
full:
ldr x1,[x19,#0xd0]
b copy
failed:
ldr x1,[x19,#0xe8]
copy:
cbz x1,advance
add x1,x1,x9,lsl #4
stp xzr,xzr,[sp,#0x40]
add x0,sp,#0x40
bl 0x1249f0
texture:
ldr x0,[x19,#0x10]
add w1,w23,#600
bl 0x11d220
cbz x0,release
add x1,sp,#0x40
bl 0x11c140
release:
add x0,sp,#0x40
bl 0x11aaa0
advance:
add x21,x21,#24
add w23,w23,#1
b loop
done:
ldp x25,x30,[sp,#0x30]
ldp x23,x24,[sp,#0x20]
ldp x21,x22,[sp,#0x10]
ldp x19,x20,[sp],#0xa0
ret'''
 else:
  src=f'''push {{r4-r10,lr}}
sub sp,sp,#8
mov r4,r0
ldr r0,[r4,#0x6c]
cmp r0,#0
beq done
ldr r5,[r0,#0x720]
cmp r5,#0
beq done
ldrb r1,[r0,#0x761]
cmp r1,#0
bne alternate
ldrb r1,[r0,#0x762]
cmp r1,#0
bne alternate
@addr r1,0x789548
ldr r1,[r1]
ldr r1,[r1]
cmp r1,#3
beq alternate
@addr r1,0x789558
ldr r1,[r1]
ldrb r1,[r1]
cmp r1,#0
beq normal
@addr r1,0x789568
ldr r1,[r1]
ldr r1,[r1]
cmp r1,#0
blt normal
alternate:
add r0,r5,#0x30
b selected
normal:
add r0,r5,#0x24
selected:
ldm r0,{{r6,r7}}
mov r8,#0
loop:
cmp r6,r7
bhs done
cmp r8,#10
bhs done
ldrb r0,[r6,#5]
cmp r0,#0
bne original
ldrh r9,[r6,#6]
cmp r9,#0
beq original
cmp r9,#{len(p.project['ducks'])}
bhi original
sub r1,r9,#1
lsl r1,r1,#1
ldrb r0,[r6,#4]
add r0,r0,r1
mov r1,#96
mul r0,r0,r1
@addr r1,{table}
add r1,r1,r0
mov r0,sp
bl {p.texture_load}
b texture
original:
ldr r2,[r6,#16]
cmp r2,#10
bhs advance
ldrb r0,[r6,#4]
cmp r0,#0
bne full
ldrb r0,[r6,#5]
cmp r0,#0
bne failed
ldr r1,[r4,#0x70]
b copy
full:
ldr r1,[r4,#0x7c]
b copy
failed:
ldr r1,[r4,#0x88]
copy:
cmp r1,#0
beq advance
add r1,r1,r2,lsl #3
mov r0,#0
str r0,[sp]
str r0,[sp,#4]
mov r0,sp
bl 0xd885c
texture:
ldr r0,[r4,#0xc]
add r1,r8,#600
bl 0xd9900
cmp r0,#0
beq release
mov r1,sp
bl 0xd9a14
release:
mov r0,sp
bl 0xd8868
advance:
add r6,r6,#20
add r8,r8,#1
b loop
done:
add sp,sp,#8
pop {{r4-r10,pc}}'''
 update=p.thunk('update_individual_duck_hud',src)
 addr=p.symbol('_ZN12WaterConcept16Screen_WaterTest6updateEfb');old=first(p,addr)
 body=p.thunk('individual_hud_screen_update_original',old+f'\nb {addr+4}')
 if p.bits==64:
  src=f'stp x19,x30,[sp,#-32]!\nmov x19,x0\nbl {body}\nstr x0,[sp,#16]\nmov x0,x19\nbl {update}\nldr x0,[sp,#16]\nldp x19,x30,[sp],#32\nret'
 else:
  src=f'push {{r4-r6,lr}}\nmov r4,r0\nbl {body}\nmov r5,r0\nmov r0,r4\nbl {update}\nmov r0,r5\npop {{r4-r6,pc}}'
 hook=p.thunk('per_object_duck_hud_after_update',src);p.ins(addr,old,f'b {hook}','refresh each HUD slot from its live SecondaryGoal state and saved profile')
