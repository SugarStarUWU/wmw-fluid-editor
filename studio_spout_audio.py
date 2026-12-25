"""Emit selected sounds only after a Spout successfully adds a real particle."""
def emit(p):
 if not p.spout_events:return
 table=p.thunk('spout_audio_events','.byte '+','.join(str(p.spout_events.get(i,0)) for i in range(p.n)))
 if p.bits==64:
  site=0x43d570;target=0x11d760
  src=f'''stp x19,x30,[sp,#-0x30]!
stp x0,x1,[sp,#0x10]
str x2,[sp,#0x20]
bl {target}
str w0,[sp,#0x28]
cmp w0,#0
b.lt done
ldp x0,x1,[sp,#0x10]
cmp w1,#{p.n}
b.hs done
@addr x8,{table}
ldrb w1,[x8,x1]
ldr x2,[sp,#0x20]
bl {p.enqueue}
done:
ldr w0,[sp,#0x28]
ldp x19,x30,[sp],#0x30
ret'''
 else:
  site=0x4d33b0;target=0xdfba0
  src=f'''push {{r4-r8,lr}}
sub sp,sp,#0x20
mov r4,r0
mov r5,r1
mov r6,r3
ldr r7,[sp,#56]
str r7,[sp]
ldr r7,[sp,#60]
str r7,[sp,#4]
ldr r7,[sp,#64]
str r7,[sp,#8]
bl {target}
mov r7,r0
cmp r7,#0
blt done
cmp r5,#{p.n}
bhs done
mov r0,r4
@addr r1,{table}
ldrb r1,[r1,r5]
mov r2,r6
bl {p.enqueue}
done:
mov r0,r7
add sp,sp,#0x20
pop {{r4-r8,pc}}'''
 hook=p.thunk('spout_sound_after_successful_emission',src)
 p.ins(site,f'bl #{hex(target)}',f'bl {hook}','queue selected per-fluid spray sound only after successful Spout emission')
