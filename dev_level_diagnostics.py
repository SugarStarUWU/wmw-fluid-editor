"""Opt-in local failure diagnostics; excluded unless _diagnose_level is set."""
from patch_oil6 import save64,restore64
from studio_world import first
from studio_ground import plt

def emit(p):
 if p.bits!=64:return
 log=plt(p,'__android_log_print')
 tag=p.thunk('level_diag_tag','.asciz "WMWLevel"')
 counter=p.reserve_bss(16)
 fmt=p.thunk('level_state_format','.asciz "GS %p flags=%x reason=%d required=%d success=%d source1=%x flags89=%d goals=%d"')
 addr=p.symbol('_ZN12WaterConcept9GameState6updateEf');old=first(p,addr)
 body=p.thunk('level_state_update_body',old+f'\nb {addr+4}')
 src=f'''stp x19,x30,[sp,#-16]!
mov x19,x0
bl {body}
{save64()}
@addr x8,{counter}
ldr w9,[x8]
ldr w10,[x19,#0x88]
ldr w11,[x8,#4]
add w12,w9,#1
str w12,[x8]
str w10,[x8,#4]
cmp w9,#5
b.lo report
cmp w10,w11
b.eq done
report:
mov x3,x19
ldr w4,[x19,#0x88]
ldr w5,[x19,#0x8c]
ldr w6,[x19,#0xe4]
ldr w7,[x19,#0xe8]
ldr x8,[x19,#0x78]
ldr x9,[x8,#0x578]
ldrb w10,[x9,#1]
ldr x9,[x8,#0x570]
ldrb w11,[x9,#1]
orr w10,w10,w11,lsl #8
ldrb w11,[x19,#0x89]
ldp x12,x13,[x19,#0x30]
sub x12,x13,x12
mov x13,#24
udiv x12,x12,x13
sub sp,sp,#0x20
stp x10,x11,[sp]
str x12,[sp,#16]
mov w0,#4
@addr x1,{tag}
@addr x2,{fmt}
bl {log}
add sp,sp,#0x20
done:
{restore64()}
ldp x19,x30,[sp],#16
ret'''
 hook=p.thunk('log_level_state_transitions',src);p.ins(addr,old,f'b {hook}','opt-in level diagnostic state transition logging')
 fmt=p.thunk('object_dtor_format','.asciz "DTOR %p class=%p name88=%s file90=%s"')
 addr=p.symbol('_ZN12WaterConcept17InteractiveObjectD1Ev');old=first(p,addr)
 src=f'''{save64()}
mov x3,x0
ldr x4,[x0]
ldr x5,[x0,#0x88]
ldr x6,[x0,#0x90]
mov w0,#4
@addr x1,{tag}
@addr x2,{fmt}
bl {log}
{restore64()}
{old}
b {addr+4}'''
 hook=p.thunk('log_object_destruction',src);p.ins(addr,old,f'b {hook}','opt-in diagnostic: identify object before native string destruction')
