"""Profile-driven pair reactions, sharing the v51 particle lifecycle hooks."""
from fluid_config import TYPE_NAMES,action_code
import oil_interactions as legacy

def patch(p):
    # Reuse the already mapped lifetime/reset/thermal/sound implementation,
    # replacing ONLY pair marking and deferred application source generation.
    original=p.thunk
    def thunk(name,source):
        if name=='oil_pair_rules':source=pair64(p.config) if p.bits==64 else pair32(p.config)
        elif name=='oil_consumed_to_steam_after_collisions':source=apply64() if p.bits==64 else apply32()
        elif name=='oil_preserve_mud_dryness':
            source=source.replace('cbz w0,original','tbz w0,#7,original').replace('cmp r6,#0','tst r6,#0x80')
        return original(name,source)
    p.thunk=thunk
    try:
        if p.bits==64:legacy.patch64(p)
        else:legacy.patch32(p)
    finally:p.thunk=original
    if p.config['layering']:
        from oil_layering import patch_layering
        patch_layering(p)

def table(cfg):
    data=[]
    for name in TYPE_NAMES:
        rule=cfg['pairs'][name]
        a,b=action_code(rule['self']),action_code(rule['other'])
        sound=64 if rule['sound'] else 0
        data += [(a|sound) if a else 0,(b|sound) if b else 0,int(rule['pass']),128 if name=='Mud' and cfg['protect_mud'] else 0]
    return ','.join(map(str,data))

def pair64(cfg):
    return '''cmp w20,#5
b.ne normal
adr x8,rules
add x8,x8,x24,lsl #2
ldr x9,[sp,#0xc8]
ldr s0,[x9]
fcmp s13,s0
b.ge finish
mov w9,#0x90
madd x9,x19,x9,x27
ldrb w10,[x8]
ldrb w11,[x9,#0x36]
tst w11,#15
b.ne other
orr w10,w10,w11
strb w10,[x9,#0x36]
other:
ldrb w10,[x8,#1]
ldrb w11,[x8,#3]
orr w10,w10,w11
ldrb w11,[x14,#0x36]
tst w11,#15
b.ne finish
orr w10,w10,w11
strb w10,[x14,#0x36]
finish:
ldrb w8,[x8,#2]
cbnz w8,through
normal:
ldur x8,[x29,#-0xd0]
b 0x3c3c9c
through:
mov x25,x26
mov w26,#0xf0
b 0x3c3f80
rules:
.byte '''+table(cfg)

def pair32(cfg):
    return '''ldr r0,[r5]
cmp r0,#5
bne normal
adr r1,rules
add r1,r1,r12,lsl #2
ldr r0,[sp,#0x80]
vldr s0,[r0]
vcmpe.f32 s28,s0
vmrs apsr_nzcv,fpscr
bge finish
ldrb r0,[r1]
ldrb r2,[r8,#0x36]
tst r2,#15
bne other
orr r0,r0,r2
strb r0,[r8,#0x36]
other:
ldrb r0,[r1,#1]
ldrb r2,[r1,#3]
orr r0,r0,r2
ldrb r2,[r4,#0x36]
tst r2,#15
bne finish
orr r0,r0,r2
strb r0,[r4,#0x36]
finish:
ldrb r0,[r1,#2]
cmp r0,#0
bne through
normal:
ldr r0,[sp,#0x9c]
b 0x44c5b8
through:
ldr r10,[sp,#0x84]
ldr r6,[sp,#0x98]
b 0x44c8f4
rules:
.byte '''+table(cfg)

def apply64():
    return '''stp x19,x20,[sp,#-0x50]!
stp x21,x22,[sp,#0x10]
stp x23,x30,[sp,#0x20]
mov x19,x0
bl 0x1168f0
mov w22,#0
type_loop:
ldr x8,[x19]
mov w9,#0xf0
madd x8,x22,x9,x8
ldr x20,[x8,#0xe0]
mov w21,#0
next:
ldr w8,[x20,#0x2c]
cbz w8,next_type
ldr w8,[x20,#0x28]
cmp w21,w8
b.hi next_type
ldr x8,[x20]
mov w9,#0x90
umaddl x8,w21,w9,x8
ldrb w10,[x8,#0x34]
cbz w10,advance
ldrb w23,[x8,#0x36]
and w1,w23,#15
cbz w1,advance
strb wzr,[x8,#0x36]
stp w22,w21,[sp,#0x30]
str w10,[sp,#0x38]
mov x0,x19
cmp w1,#7
b.eq remove
sub w1,w1,#1
cmp w1,w22
b.eq advance
ldr x9,[x19]
mov w11,#0xf0
smaddl x9,w1,w11,x9
ldr x9,[x9,#0xe0]
ldp w11,w12,[x9,#0x2c]
cmp w11,w12
b.hs advance
add x2,sp,#0x30
bl 0x126680
tbnz w0,#31,advance
b sound
remove:
add x1,sp,#0x30
bl 0x118300
sound:
tbz w23,#6,advance
mov w8,#0xd340
movk w8,#3,lsl #16
mov w9,#1
str w9,[x19,x8]
advance:
add w21,w21,#1
b next
next_type:
add w22,w22,#1
cmp w22,#6
b.lo type_loop
ldp x23,x30,[sp,#0x20]
ldp x21,x22,[sp,#0x10]
ldp x19,x20,[sp],#0x50
ret'''

def apply32():
    return '''push {r4-r10,lr}
sub sp,sp,#0x10
mov r4,r0
bl 0xddaa0
mov r9,#0
type_loop:
ldr r0,[r4]
mov r1,#0xc8
mla r0,r9,r1,r0
ldr r5,[r0,#0xc0]
mov r6,#0
next:
ldr r0,[r5,#0x18]
cmp r0,#0
beq next_type
ldr r0,[r5,#0x14]
cmp r6,r0
bhi next_type
ldr r7,[r5]
add r0,r6,r6,lsl #3
add r7,r7,r0,lsl #4
ldrb r8,[r7,#0x34]
cmp r8,#0
beq advance
ldrb r10,[r7,#0x36]
ands r1,r10,#15
beq advance
mov r0,#0
strb r0,[r7,#0x36]
str r9,[sp]
str r6,[sp,#4]
str r8,[sp,#8]
mov r0,r4
cmp r1,#7
beq remove
sub r1,r1,#1
cmp r1,r9
beq advance
ldr r2,[r4]
mov r3,#0xc8
mla r2,r1,r3,r2
ldr r2,[r2,#0xc0]
ldr r3,[r2,#0x18]
ldr r2,[r2,#0x1c]
cmp r3,r2
bhs advance
mov r2,sp
bl 0xddac4
cmp r0,#0
blt advance
b sound
remove:
mov r1,sp
bl 0xdda10
sound:
tst r10,#64
beq advance
movw r0,#0xd260
movt r0,#3
mov r1,#1
str r1,[r4,r0]
advance:
add r6,r6,#1
b next
next_type:
add r9,r9,#1
cmp r9,#6
blo type_loop
add sp,sp,#0x10
pop {r4-r10,pc}'''
