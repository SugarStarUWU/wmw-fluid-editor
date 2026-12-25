"""Local density ordering after native integration, before World consumes grid.

Use the engine's bounded 0x34-byte pressure-pair records, not an O(N^2) scan.
Each particle moves at most once per tick (padding byte +0x37). Exchange ONLY
position, previous position, velocity and draw history; IDs, mass, temperature,
dryness, active flags and particle counts remain attached to their native type.
The exchanged positions are existing occupied sites, separated by <h with
horizontal distance <h/2. Reindex the native grid after any exchanges.
"""


def patch_layering(p):
    if p.bits == 64:
        patch64(p)
    else:
        patch32(p)


def patch64(p):
    sort = p.thunk('oil_local_density_ordering', '''stp x19,x20,[sp,#-0x30]!
stp x21,x22,[sp,#0x10]
str x30,[sp,#0x20]
mov x19,x0
mov w22,#0
mov w8,#0xcf24
movk w8,#3,lsl #16
ldr w21,[x19,x8]
cbz w21,done
add x20,x19,#0x24
mov w8,#0xd2b8
movk w8,#3,lsl #16
ldr s7,[x19,x8]
fmul s7,s7,s7
next:
ldr w8,[x20]
cmp w8,#1
b.eq candidate
cmp w8,#3
b.ne advance
candidate:
ldr w9,[x20,#0xc]
cmp w9,#5
b.ne advance
ldr x9,[x19]
mov w12,#0xf0
smaddl x10,w8,w12,x9
ldr x10,[x10,#0xe0]
ldr w12,[x20,#4]
ldr w13,[x10,#0x28]
cmp w12,w13
b.hi advance
ldr x10,[x10]
mov w13,#0x90
umaddl x10,w12,w13,x10
ldr x11,[x9,#0x590]
ldr w12,[x20,#0x10]
ldr w14,[x11,#0x28]
cmp w12,w14
b.hi advance
ldr x11,[x11]
umaddl x11,w12,w13,x11
ldrb w12,[x10,#0x34]
cbz w12,advance
ldrb w12,[x11,#0x34]
cbz w12,advance
ldrb w12,[x10,#0x37]
cbnz w12,advance
ldrb w12,[x11,#0x37]
cbnz w12,advance
ldr s0,[x10,#4]
ldr s1,[x11,#4]
cmp w8,#1
b.ne poison
fcmp s0,s1
b.le advance
b geometry
poison:
fcmp s0,s1
b.ge advance
geometry:
ldr d0,[x10]
ldr d1,[x11]
fsub v2.2s,v0.2s,v1.2s
fmul v3.2s,v2.2s,v2.2s
faddp s3,v3.2s
fcmp s3,s7
b.hs advance
fmov s4,#0.25
fmul s4,s7,s4
fmul s5,s2,s2
fcmp s5,s4
b.hs advance
ldr q0,[x10]
ldr q1,[x11]
str q1,[x10]
str q0,[x11]
ldr d0,[x10,#0x10]
ldr d1,[x11,#0x10]
str d1,[x10,#0x10]
str d0,[x11,#0x10]
add x12,x10,#0x38
add x13,x11,#0x38
mov w14,#4
history:
ldr q0,[x12]
ldr q1,[x13]
str q1,[x12],#0x10
str q0,[x13],#0x10
subs w14,w14,#1
b.ne history
mov w12,#1
strb w12,[x10,#0x37]
strb w12,[x11,#0x37]
mov w22,#1
advance:
add x20,x20,#0x34
subs w21,w21,#1
b.ne next
done:
cbz w22,restore
mov x0,x19
bl 0x118360
restore:
ldr x30,[sp,#0x20]
ldp x21,x22,[sp,#0x10]
ldp x19,x20,[sp],#0x30
ret''')
    finish = p.thunk('oil_order_after_integration', f'''mov x0,x19
bl {sort}
ldr x8,[x22,#0x28]
b 0x3c3538''')
    p.ins(0x3c3534,'ldr x8, [x22, #0x28]',f'b {finish}',
          'correct local Water/Oil/Poison vertical order after integration and refresh native spatial grid')


def patch32(p):
    sort = p.thunk('oil_local_density_ordering', '''push {r4-r10,lr}
mov r4,r0
mov r7,#0
movw r0,#0xcf18
movt r0,#3
ldr r6,[r4,r0]
cmp r6,#0
beq done
add r5,r4,#0x18
movw r0,#0xd1e4
movt r0,#3
add r0,r4,r0
vldr s14,[r0]
vmul.f32 s14,s14,s14
next:
ldr r8,[r5]
cmp r8,#1
beq candidate
cmp r8,#3
bne advance
candidate:
ldr r0,[r5,#0xc]
cmp r0,#5
bne advance
ldr r0,[r4]
mov r1,#0xc8
mla r1,r8,r1,r0
ldr r1,[r1,#0xc0]
ldr r2,[r5,#4]
ldr r3,[r1,#0x14]
cmp r2,r3
bhi advance
ldr r9,[r1]
add r2,r2,r2,lsl #3
add r9,r9,r2,lsl #4
ldr r1,[r0,#0x4a8]
ldr r2,[r5,#0x10]
ldr r3,[r1,#0x14]
cmp r2,r3
bhi advance
ldr r10,[r1]
add r2,r2,r2,lsl #3
add r10,r10,r2,lsl #4
ldrb r0,[r9,#0x34]
cmp r0,#0
beq advance
ldrb r0,[r10,#0x34]
cmp r0,#0
beq advance
ldrb r0,[r9,#0x37]
cmp r0,#0
bne advance
ldrb r0,[r10,#0x37]
cmp r0,#0
bne advance
vldr s0,[r9,#4]
vldr s2,[r10,#4]
cmp r8,#1
bne poison
vcmpe.f32 s0,s2
vmrs apsr_nzcv,fpscr
ble advance
b geometry
poison:
vcmpe.f32 s0,s2
vmrs apsr_nzcv,fpscr
bge advance
geometry:
vldr s0,[r9]
vldr s2,[r10]
vsub.f32 s0,s0,s2
vldr s2,[r9,#4]
vldr s4,[r10,#4]
vsub.f32 s2,s2,s4
vmul.f32 s4,s0,s0
vmul.f32 s6,s2,s2
vadd.f32 s6,s6,s4
vcmpe.f32 s6,s14
vmrs apsr_nzcv,fpscr
bhs advance
vmov.f32 s6,#0.25
vmul.f32 s6,s14,s6
vcmpe.f32 s4,s6
vmrs apsr_nzcv,fpscr
bhs advance
mov r0,#0
motion:
ldr r1,[r9,r0]
ldr r2,[r10,r0]
str r2,[r9,r0]
str r1,[r10,r0]
add r0,r0,#4
cmp r0,#0x18
blo motion
mov r0,#0x38
history:
ldr r1,[r9,r0]
ldr r2,[r10,r0]
str r2,[r9,r0]
str r1,[r10,r0]
add r0,r0,#4
cmp r0,#0x78
blo history
mov r0,#1
strb r0,[r9,#0x37]
strb r0,[r10,#0x37]
mov r7,#1
advance:
add r5,r5,#0x34
subs r6,r6,#1
bne next
done:
cmp r7,#0
beq restore
mov r0,r4
bl 0xdda58
restore:
pop {r4-r10,pc}''')
    # Preserve the VALUE of the original PC-relative GOT displacement. Its
    # following add-PC load stays at the original PC, just as in v47 startup.
    off=p.offset(0x44be24)
    literal=int.from_bytes(p.data[off:off+4],'little')
    finish = p.thunk('oil_order_after_integration',f'''mov r0,r4
bl {sort}
movw r0,#{literal&0xffff}
movt r0,#{literal>>16}
b 0x44bdf8''')
    p.ins(0x44bdf4,'ldr r0, [pc, #0x28]',f'b {finish}',
          'correct local Water/Oil/Poison vertical order after integration and refresh native spatial grid')
