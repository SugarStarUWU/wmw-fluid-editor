"""Direct native Bomb state-3 event, using the real Bomb and its callback."""
def emit(p):
 table=p.thunk('bomb_contact_sounds','.byte '+','.join(str(p.terrain_events.get((i,'bomb'),0)) for i in range(p.n)))
 if p.bits==64:
  src=f'''stp x19,x20,[sp,#-0x60]!
stp x21,x30,[sp,#0x10]
mov x19,x0
mov x20,x1
ldr w8,[x19,#0x3a0]
cmp w8,#3
b.hs done
ldr w21,[x2]
mov w8,#3
str w8,[x19,#0x3a0]
str x19,[sp,#0x20]
str w8,[sp,#0x28]
add x8,sp,#0x40
bl 0x11bcd0
ldr x8,[sp,#0x40]
str x8,[sp,#0x2c]
ldr w8,[x19,#0x3c8]
str w8,[sp,#0x34]
ldr w8,[x19,#0x3c4]
str w8,[sp,#0x38]
mov x0,x20
@addr x8,{table}
ldrb w1,[x8,x21]
add x2,sp,#0x2c
bl {p.enqueue}
ldr x0,[x19,#0x3b0]
cbz x0,done
ldr x8,[x0]
ldr x8,[x8,#0x10]
add x1,sp,#0x20
blr x8
done:
ldp x21,x30,[sp,#0x10]
ldp x19,x20,[sp],#0x60
ret'''
 else:
  src=f'''push {{r4-r6,lr}}
sub sp,sp,#0x28
mov r4,r0
mov r5,r1
ldr r0,[r4,#0x2b4]
cmp r0,#3
bhs done
ldr r6,[r2]
mov r0,#3
str r0,[r4,#0x2b4]
str r4,[sp]
str r0,[sp,#4]
add r0,sp,#8
mov r1,r4
bl 0xd7974
ldr r0,[r4,#0x2d0]
str r0,[sp,#16]
ldr r0,[r4,#0x2cc]
str r0,[sp,#20]
mov r0,r5
@addr r1,{table}
ldrb r1,[r1,r6]
add r2,sp,#8
bl {p.enqueue}
ldr r0,[r4,#0x2c0]
cmp r0,#0
beq done
ldr r1,[r0]
ldr r2,[r1,#8]
mov r1,sp
blx r2
done:
add sp,sp,#0x28
pop {{r4-r6,pc}}'''
 p.bomb_instant=p.thunk('bomb_instant_native_event',src)
