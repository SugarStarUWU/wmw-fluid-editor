"""Mud-like moisture on the engine's real particle contact traversal."""
def emit(p):
 fs=p.project['fluids'];names=[f['name'] for f in fs];flags=[]
 for a,fa in enumerate(fs):
  for b,fb in enumerate(fs):
   wet_a=bool(a>=5 and fa['drying']['seconds'] and fb['name'] in fa['drying']['moisten_by'])
   wet_b=bool(b>=5 and fb['drying']['seconds'] and fa['name'] in fb['drying']['moisten_by'])
   flags.append(int(wet_a)|int(wet_b)*2|int(a==b and a>=5 and bool(fa['drying']['seconds']))*4)
 p.moisture_table=p.thunk('mud_contact_moisture_flags','.byte '+','.join(map(str,flags))) if any(flags) else None

def pair64(p,phase='wet'):
 if p.moisture_table is None:return ''
 from patch_oil6 import save64,restore64
 gate='b.ne' if phase=='join' else 'b.eq'
 return (f'''cmp w24,w20
{gate} mud_component_done
@addr x10,{p.moisture_table}
mov w11,#{p.n}
madd w11,w24,w11,w20
ldrb w10,[x10,w11,uxtw]
cbz w10,mud_component_done
{save64()}
mov x4,x9
mov x2,x14
mov x0,x26
mov w1,w24
mov w3,w20
@addr x5,{p.ground_cfg}
bl {p.ground_entry['soil_pair']}
{restore64()}
mud_component_done:''').replace('mud_component_done','mud_'+phase+'_done')


def pair32(p,phase='wet'):
 if p.moisture_table is None:return ''
 gate='bne' if phase=='join' else 'beq'
 return (f'''ldr r0,[r5]
cmp r0,r12
{gate} mud_component_done
push {{r1,lr}}
@addr r1,{p.moisture_table}
ldr r0,[r5]
mov r2,#{p.n}
mla r0,r12,r2,r0
ldrb r0,[r1,r0]
pop {{r1,lr}}
cmp r0,#0
beq mud_component_done
push {{r0-r12,lr}}
vpush {{d0-d7}}
sub sp,sp,#8
str r8,[sp]
@addr r0,{p.ground_cfg}
str r0,[sp,#4]
ldr r0,[sp,#0x104]
mov r1,r12
mov r2,r4
ldr r3,[r5]
bl {p.ground_entry['soil_pair']}
add sp,sp,#8
vpop {{d0-d7}}
pop {{r0-r12,lr}}
mud_component_done:''').replace('mud_component_done','mud_'+phase+'_done')
