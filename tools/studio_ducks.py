"""Per-object duck accept/coexist masks; goal accounting keeps true particle IDs."""
import struct
from studio_world import first

def bind_property(p):
 addr=p.symbol('_ZN12WaterConcept8StarSeed13setPropertiesERKN7Walaber12PropertyListE');old=first(p,addr);body=p.thunk('duck_properties_original',old+f'\nb {addr+4}');asint=p.symbol('_ZNK7Walaber8Property5asIntEv')
 if p.bits==64:
  src=f'''stp x19,x20,[sp,#-0x40]!
stp x21,x30,[sp,#0x10]
mov x19,x0
mov x20,x1
bl {body}
mov x0,x19
bl {p.color_delete}
add x0,sp,#0x20
adr x1,key
add x2,sp,#0x28
bl 0x576b10
mov x0,x20
add x1,sp,#0x20
bl 0x11f700
mov x21,x0
add x0,sp,#0x20
bl 0x576ea8
cbz x21,done
mov x0,x21
bl {asint}
cmp w0,#{len(p.project['ducks'])}
b.hi done
mov w1,w0
mov x0,x19
bl {p.color_set}
done:
ldp x21,x30,[sp,#0x10]
ldp x19,x20,[sp],#0x40
ret
key:
.asciz "WMWDuckProfile"'''
 else:
  src=f'''push {{r4-r8,lr}}
sub sp,sp,#8
mov r4,r0
mov r5,r1
bl {body}
mov r0,r4
bl {p.color_delete}
mov r0,sp
adr r1,key
add r2,sp,#4
blx 0x6107f8
mov r0,r5
mov r1,sp
bl 0xd5424
mov r6,r0
mov r0,sp
blx 0x60e300
cmp r6,#0
beq done
mov r0,r6
bl {asint}
cmp r0,#{len(p.project['ducks'])}
bhi done
mov r1,r0
mov r0,r4
bl {p.color_set}
done:
add sp,sp,#8
pop {{r4-r8,pc}}
key:
.asciz "WMWDuckProfile"'''
 hook=p.thunk('bind_duck_profile',src);p.ins(addr,old,f'b {hook}','read optional duck profile after native properties')
 addr=p.symbol('_ZN12WaterConcept8StarSeedD1Ev');old=first(p,addr)
 src=f'stp x0,x30,[sp,#-16]!\nbl {p.color_delete}\nldp x0,x30,[sp],#16\n{old}\nb {addr+4}' if p.bits==64 else f'push {{r0,lr}}\nbl {p.color_delete}\npop {{r0,lr}}\n{old}\nb {addr+4}'
 hook=p.thunk('release_duck_profile',src);p.ins(addr,old,f'b {hook}','remove pointer binding before native duck destruction')

def patch(p):
 names=[f['name'] for f in p.project['fluids']]
 if p.project['ducks']:
  bind_property(p)
  mask=lambda ns:sum(1<<names.index(n) for n in set(ns))
  raw=b''.join(struct.pack('<HHBxH',mask(d['accept']),mask(d['coexist']),d['consume'],mask(d['kill'])) for d in p.project['ducks'])
  tab=p.thunk('duck_accept_coexist_masks','.byte '+','.join(map(str,raw)))
  addr=p.symbol('_ZN12WaterConcept8StarSeed19particleHasCollidedEPNS_6FluidsERKNS_19ParticleDescriptionEiRb');old=first(p,addr);body=p.thunk('duck_collision_original',old+f'\nb {addr+4}')
  if p.bits==64:
   src=f'''stp x0,x1,[sp,#-0x40]!
stp x2,x3,[sp,#0x10]
stp x4,x30,[sp,#0x20]
bl {p.color_get}
cbz w0,native
sub w0,w0,#1
@addr x9,{tab}
add x9,x9,x0,lsl #3
ldr x2,[sp,#0x10]
ldr w8,[x2]
mov w10,#1
lsl w10,w10,w8
ldrh w11,[x9,#6]
tst w11,w10
b.ne kill
ldrh w11,[x9]
tst w11,w10
b.ne accept
ldrh w11,[x9,#2]
tst w11,w10
b.eq native
ldr x4,[sp,#0x20]
strb wzr,[x4]
b done
kill:
ldr x0,[sp]
ldr w8,[x0,#0x3a0]
cmp w8,#1
b.eq no_kill
cmp w8,#10
b.eq no_kill
cmp w8,#11
b.eq no_kill
cmp w8,#12
b.eq no_kill
bl {p.symbol('_ZN12WaterConcept8StarSeed6killMeEv')}
no_kill:
ldr x4,[sp,#0x20]
strb wzr,[x4]
b done
accept:
ldrb w8,[x9,#4]
str w8,[sp,#0x3c]
ldr x8,[x2]
str x8,[sp,#0x30]
ldr w8,[x2,#8]
str w8,[sp,#0x38]
ldp x0,x1,[sp]
ldr w8,[x0,#0x474]
str w8,[sp,#0x30]
add x2,sp,#0x30
ldr x3,[sp,#0x18]
ldr x4,[sp,#0x20]
bl {body}
ldr w8,[sp,#0x3c]
cbnz w8,done
ldr x4,[sp,#0x20]
strb wzr,[x4]
done:
ldp x4,x30,[sp,#0x20]
ldp x2,x3,[sp,#0x10]
ldp x0,x1,[sp],#0x40
ret
native:
ldp x4,x30,[sp,#0x20]
ldp x2,x3,[sp,#0x10]
ldp x0,x1,[sp],#0x40
b {body}'''
  else:
   src=f'''push {{r0-r4,lr}}
sub sp,sp,#24
bl {p.color_get}
cmp r0,#0
beq native
sub r0,r0,#1
@addr r1,{tab}
add r1,r1,r0,lsl #3
ldr r2,[sp,#32]
ldr r0,[r2]
mov r3,#1
lsl r3,r3,r0
ldrh r12,[r1,#6]
tst r12,r3
bne kill
ldrh r12,[r1]
tst r12,r3
bne accept
ldrh r12,[r1,#2]
tst r12,r3
beq native
ldr r0,[sp,#48]
mov r1,#0
strb r1,[r0]
b done
kill:
ldr r0,[sp,#24]
ldr r1,[r0,#0x2b4]
cmp r1,#1
beq no_kill
cmp r1,#10
beq no_kill
cmp r1,#11
beq no_kill
cmp r1,#12
beq no_kill
bl {p.symbol('_ZN12WaterConcept8StarSeed6killMeEv')}
no_kill:
ldr r0,[sp,#48]
mov r1,#0
strb r1,[r0]
b done
accept:
ldrb r0,[r1,#4]
str r0,[sp,#16]
ldr r0,[r2]
str r0,[sp,#4]
ldr r0,[r2,#4]
str r0,[sp,#8]
ldr r0,[r2,#8]
str r0,[sp,#12]
ldr r0,[sp,#24]
ldr r1,[sp,#28]
ldr r3,[sp,#36]
ldr r12,[r0,#0x348]
str r12,[sp,#4]
add r2,sp,#4
ldr r12,[sp,#48]
str r12,[sp]
bl {body}
ldr r0,[sp,#16]
cmp r0,#0
bne done
ldr r0,[sp,#48]
mov r1,#0
strb r1,[r0]
done:
add sp,sp,#24
pop {{r0-r4,pc}}
native:
add sp,sp,#24
pop {{r0-r4,lr}}
b {body}'''
  hook=p.thunk('custom_duck_charge_and_coexist',src);p.ins(addr,old,f'b {hook}','local classification descriptor only; outer world keeps the true source particle for consumption')
 goals(p);hud(p);charge_art(p);draw_layers(p)

def goals(p):
 names=[f['name'] for f in p.project['fluids']];mask=sum(1<<names.index(n) for n in set(p.project['goal_fluids']))
 if p.project['goal_fluids']==['Water']:return
 if p.bits==64:
  site=0x3e2664;old='ldr w21, [x20, #8]'
  src=f'''{old}
ldr x16,[x19]
ldr x17,[x19,#8]
sub x17,x17,x16
cmp x17,#4
b.ne done
ldr w17,[x16]
cmp w17,#1
b.ne done
mov w16,#{mask}
lsr w16,w16,w21
tbz w16,#0,rejected
mov w21,#1
b done
rejected:
cmp w21,#1
b.ne done
mov w21,#3
done:
b {site+4}'''
 else:
  site=0x46d374;old='ldm r7, {r1, r6}'
  src=f'''{old}
push {{r0,r1}}
ldr r0,[r4]
ldr r1,[r4,#4]
sub r1,r1,r0
cmp r1,#4
bne done
ldr r1,[r0]
cmp r1,#1
bne done
movw r12,#{mask}
lsr r12,r12,r6
tst r12,#1
moveq r12,#0
movne r6,#1
bne done
cmp r6,#1
moveq r6,#3
done:
pop {{r0,r1}}
b {site+4}'''
 hook=p.thunk('swampy_multiple_accepted_fluids',src);p.ins(site,old,f'b {hook}','map only Swampy goal accounting classification; pipe transports the original fluid ID')


def hud(p):
 from studio_duck_hud import patch
 patch(p)


def charge_art(p):
 mask=sum(1<<(i+1) for i,d in enumerate(p.project['ducks']) if d['fill_png'])
 if not mask:return
 # No object expansion: profile lifetime is managed by bind_property/D1 above.
 # Original StarSeed::draw still owns and releases its temporary mask SharedPtr.
 table=p.thunk('duck_charge_animation_names','\n'.join(f'.asciz "WMW_CHARGE_{k:02d}"\n.balign 16' for k in range(65)))
 setter=p.symbol('_ZN7Walaber6Sprite12setAnimationERKSs')
 draw=p.symbol('_ZN7Walaber6Sprite4drawEPNS_11SpriteBatchE')
 if p.bits==64:
  site=0x442e9c
  src=f'''stp x0,x1,[sp,#-0x50]!
stp x2,x3,[sp,#0x10]
stp x21,x30,[sp,#0x20]
mov x0,x19
bl {p.color_get}
mov w8,#{mask&65535}
movk w8,#{mask>>16},lsl #16
lsr w8,w8,w0
tbz w8,#0,native
ldr w9,[x19,#0x3ac]
ldr w8,[x19,#0x3b0]
mov w10,#64
cmp w9,#0
b.le zero
cmp w8,w9
b.ge full
cmp w8,#0
b.le zero
lsl w8,w8,#6
udiv w10,w8,w9
b chosen
zero:
mov w10,#0
b chosen
full:
mov w10,#64
chosen:
@addr x1,{table}
add x1,x1,x10,lsl #4
add x0,sp,#0x30
add x2,sp,#0x38
bl 0x576b10
ldr x0,[sp]
add x1,sp,#0x30
add x8,sp,#0x40
bl {setter}
add x0,sp,#0x40
bl 0x121560
add x0,sp,#0x30
bl 0x576ea8
ldr x0,[sp]
mov x1,x20
bl {draw}
b done
native:
ldp x0,x1,[sp]
ldp x2,x3,[sp,#0x10]
bl 0x11cc10
done:
ldp x21,x30,[sp,#0x20]
add sp,sp,#0x50
b {site+4}'''
 else:
  site=0x4d9248
  src=f'''push {{r0-r3,r6-r8,lr}}
sub sp,sp,#16
mov r0,r4
bl {p.color_get}
movw r1,#{mask&65535}
movt r1,#{mask>>16}
lsr r1,r1,r0
tst r1,#1
beq native
ldr r1,[r4,#0x2c0]
ldr r0,[r4,#0x2c4]
cmp r1,#0
ble zero
cmp r0,r1
bge full
cmp r0,#0
ble zero
lsl r0,r0,#6
mov r2,#0
divide:
cmp r0,r1
subhs r0,r0,r1
addhs r2,r2,#1
bhs divide
mov r0,r2
b chosen
zero:
mov r0,#0
b chosen
full:
mov r0,#64
chosen:
@addr r1,{table}
add r1,r1,r0,lsl #4
mov r0,sp
add r2,sp,#4
blx 0x6107f8
add r0,sp,#8
ldr r1,[sp,#16]
mov r2,sp
bl {setter}
add r0,sp,#8
bl {p.symbol('_ZN7Walaber9SharedPtrINS_15SpriteAnimationEED2Ev')}
mov r0,sp
blx 0x60e300
ldr r0,[sp,#16]
mov r1,r5
bl {draw}
b done
native:
add r12,sp,#16
ldm r12,{{r0-r3}}
bl 0xdfabc
done:
add sp,sp,#16
pop {{r0-r3,r6-r8,lr}}
b {site+4}'''
 hook=p.thunk('duck_charge_art_draw',src)
 p.ins(site,first(p,site),f'b {hook}','custom fill art selects a clipped charge state; retain native mask ownership and normal duck path')


def draw_layers(p):
 # InteractiveObject::draw submits every sprite, including the body and outline.
 # StarSeed then submits them again. Custom art uses one deliberate body pass.
 custom=sum(1<<(i+1) for i,d in enumerate(p.project['ducks']) if any(d[k] for k in ['empty_png','full_png','fill_png']))
 off=sum(1<<(i+1) for i,d in enumerate(p.project['ducks']) if d['glow']=='off')
 if not (custom or off):return
 bg=p.symbol('_ZN12WaterConcept8StarSeed14_drawBGSpritesEPN7Walaber11SpriteBatchE')
 body=p.symbol('_ZN7Walaber6Sprite4drawEPNS_11SpriteBatchE')
 original=p.symbol('_ZN12WaterConcept17InteractiveObject4drawEPN7Walaber11SpriteBatchEbf')
 if p.bits==64:
  site=0x442df0
  src=f'''stp x0,x1,[sp,#-0x30]!
stp x2,x30,[sp,#0x10]
str s0,[sp,#0x20]
bl {p.color_get}
mov w8,#{(custom|off)&65535}
movk w8,#{(custom|off)>>16},lsl #16
lsr w8,w8,w0
tbz w8,#0,native
mov w8,#{off&65535}
movk w8,#{off>>16},lsl #16
lsr w8,w8,w0
tbnz w8,#0,done
ldp x0,x1,[sp]
bl {bg}
b done
native:
ldp x0,x1,[sp]
ldr x2,[sp,#0x10]
ldr s0,[sp,#0x20]
bl {original}
done:
ldp x2,x30,[sp,#0x10]
ldp x0,x1,[sp],#0x30
b {site+4}'''
 else:
  site=0x4d9194
  src=f'''push {{r0-r4,lr}}
bl {p.color_get}
movw r1,#{(custom|off)&65535}
movt r1,#{(custom|off)>>16}
lsr r1,r1,r0
tst r1,#1
beq native
movw r1,#{off&65535}
movt r1,#{off>>16}
lsr r1,r1,r0
tst r1,#1
bne done
ldm sp,{{r0-r3}}
bl {bg}
b done
native:
ldm sp,{{r0-r3}}
bl {original}
done:
pop {{r0-r4,lr}}
b {site+4}'''
 hook=p.thunk('duck_single_body_pass',src);p.ins(site,first(p,site),f'b {hook}','avoid native all-sprite body prepass; skip background sprites for glow=off')
 # Skip the final native outline draw when custom artwork supplies the outline.
 if custom:
  if p.bits==64:
   site=0x442ebc
   src=f'''stp x0,x1,[sp,#-0x30]!
stp x8,x30,[sp,#0x10]
mov x0,x19
bl {p.color_get}
mov w8,#{custom&65535}
movk w8,#{custom>>16},lsl #16
lsr w8,w8,w0
tbnz w8,#0,done
ldp x0,x1,[sp]
ldr x8,[sp,#0x10]
blr x8
done:
ldp x8,x30,[sp,#0x10]
ldp x0,x1,[sp],#0x30
b {site+4}'''
  else:
   site=0x4d9268
   src=f'''push {{r0-r4,lr}}
mov r0,r4
bl {p.color_get}
movw r1,#{custom&65535}
movt r1,#{custom>>16}
lsr r1,r1,r0
tst r1,#1
bne done
ldm sp,{{r0-r3}}
blx r2
done:
pop {{r0-r4,lr}}
b {site+4}'''
  hook=p.thunk('skip_custom_duck_native_outline',src);p.ins(site,first(p,site),f'b {hook}','custom body carries its own alpha silhouette and outline')
