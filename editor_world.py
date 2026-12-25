"""Per-custom-fluid terrain/object policy hooks; all old IDs use original paths."""

def patch(p):
    cfg=p.config
    materials(p,cfg['materials'])
    object_policy(p,'Bomb',cfg['objects']['bomb'])
    object_policy(p,'Switch',cfg['objects']['switch'])
    object_policy(p,'Spout',cfg['objects']['pipe'])
    damping(p,cfg['damping'])

def object_policy(p,kind,action):
    if action=='engine':return
    name=f'_ZN12WaterConcept{len(kind)}{kind}19particleHasCollidedEPNS_6FluidsERKNS_19ParticleDescriptionEiRb'
    addr=p.symbol(name)
    ins=next(p.cs.disasm(bytes(p.data[p.offset(addr):p.offset(addr)+4]),addr))
    old=ins.mnemonic+' '+ins.op_str
    base=0x439c80 if p.bits==64 else p.symbol('_ZN12WaterConcept17InteractiveObject16_handleCollisionEPNS_6FluidsERKNS_19ParticleDescriptionEi')
    if p.bits==64:
        prefix=f'''ldr w8,[x2]
cmp w8,#5
b.eq custom
{old}
b {addr+4}
custom:
'''
        if action=='absorb':body='mov w8,#1\nstrb w8,[x4]\nret'
        elif action in ('instant','off'):
            callee=p.symbol('_ZN12WaterConcept4Bomb12setToExplodeEb' if kind=='Bomb' else '_ZN12WaterConcept6Switch9_setStateEb')
            body=f'''stp x0,x1,[sp,#-0x30]!
stp x2,x3,[sp,#0x10]
stp x4,x30,[sp,#0x20]
mov w1,#0
bl {callee}
ldp x4,x30,[sp,#0x20]
ldp x2,x3,[sp,#0x10]
ldp x0,x1,[sp],#0x30
strb wzr,[x4]
b {base}'''
        else:body=f'strb wzr,[x4]\nb {base}'
    else:
        prefix=f'''ldr r12,[r2]
cmp r12,#5
beq custom
{old}
b {addr+4}
custom:
'''
        if action in ('instant','off'):
            callee=p.symbol('_ZN12WaterConcept4Bomb12setToExplodeEb' if kind=='Bomb' else '_ZN12WaterConcept6Switch9_setStateEb')
            body=f'''push {{r0-r4,lr}}
ldr r4,[sp,#0x18]
mov r12,#0
strb r12,[r4]
mov r1,#0
bl {callee}
pop {{r0-r4,lr}}
b {base}'''
        else:
            flag=1 if action=='absorb' else 0
            tail='pop {r4,pc}' if action=='absorb' else f'pop {{r4,lr}}\nb {base}'
            body=f'''push {{r4,lr}}
ldr r4,[sp,#8]
mov r12,#{flag}
strb r12,[r4]
{tail}'''
    thunk=p.thunk('editor_'+kind.lower()+'_'+action,prefix+body)
    p.ins(addr,old,f'b {thunk}',f'custom ID 5: {kind}={action}; original IDs unchanged')

def damping(p,value):
    if not value:return
    import struct
    raw=struct.unpack('<I',struct.pack('<f',value))[0]
    if p.bits==64:
        source=f'''cmp x25,#5
b.ne resume
mov w8,#{raw&65535}
movk w8,#{raw>>16},lsl #16
str w8,[x22,#0x34]
resume:
add x0,sp,#0xa8
b 0x3bf280'''
        addr=0x3bf27c;old='add x0, sp, #0xa8'
    else:
        source=f'''cmp r7,#5
bne resume
movw r0,#{raw&65535}
movt r0,#{raw>>16}
str r0,[r6,#0x20]
resume:
add r0,sp,#0x50
b 0x448a88'''
        addr=0x448a84;old='add r0, sp, #0x50'
    hook=p.thunk('editor_custom_damping',source)
    p.ins(addr,old,f'b {hook}','set configured custom-type damping; Steam/Water damping remains native')

def materials(p,rules):
    if all(v=='engine' for v in rules.values()):return
    if p.bits==64:
        lines=['ldur w10,[x29,#-0xb0]','cmp w10,#5','b.ne original']
        for material,key in [(6,'coal'),(5,'algae')]:
            if rules[key]!='engine':lines += [f'cmp w9,#{material}',f'b.eq {key}']
        lines += ['original:','cmp w9,#6','b 0x401304']
        for key in ['coal','algae']:
            action=rules[key]
            if action=='engine':continue
            lines += [key+':']
            if action=='block':lines += ['mov w9,#2','b 0x401308']
            elif action=='pass':lines += ['b 0x40280c']
            else:lines += [f'mov w10,#{2 if action=="rock" else 0}','b change']
        if any(v in ['erase','rock'] for v in rules.values()):
            lines += ['change:','stp x10,x30,[sp,#-0x10]!','mov x0,x19','sub x1,x29,#0xc0','bl 0x416820','ldp x10,x30,[sp],#0x10','cbz w10,done','strb w10,[x23,#0x14]','mov w10,#1','strb w10,[x23,#0x16]','mov w10,#3','strb w10,[x23,#0x17]','mov x0,x19','ldur x1,[x29,#-0xc0]','bl 0x4166a0','done:','b 0x40280c']
        addr=0x401300;old='cmp w9, #6'
    else:
        lines=['ldr r12,[fp,#-0x80]','cmp r12,#5','bne original']
        for material,key in [(6,'coal'),(5,'algae')]:
            if rules[key]!='engine':lines += [f'cmp r0,#{material}',f'beq {key}']
        lines += ['original:','cmp r0,#6','b 0x490f10']
        for key in ['coal','algae']:
            action=rules[key]
            if action=='engine':continue
            lines += [key+':']
            if action=='block':lines += ['mov r0,#2','b 0x490f14']
            elif action=='pass':lines += ['b 0x49230c']
            else:lines += [f'mov r12,#{2 if action=="rock" else 0}',f'add r0,sb,#{0x390 if key=="coal" else 0x378}',f'b change_{key}']
        for key in ['coal','algae']:
            if rules[key] not in ['erase','rock']:continue
            lines += [f'change_{key}:','push {r4,lr}','mov r4,r12','sub r1,fp,#0x90',f'bl {0xde9ac if key=="coal" else 0xde9c4}','strb r4,[r8,#0x14]','mov r0,#0','cmp r4,#0','movne r0,#1','strb r0,[r8,#0x16]','mov r0,#3','strb r0,[r8,#0x17]','mov r0,#0','strh r0,[r8,#0x18]','strb r0,[r8,#0x1a]','mov r0,sb','ldr r1,[fp,#-0x90]','ldr r2,[fp,#-0x8c]','bl 0xde9b8','pop {r4,lr}','b 0x49230c']
        addr=0x490f0c;old='cmp r0, #6'
    hook=p.thunk('editor_terrain_policy','\n'.join(lines))
    p.ins(addr,old,f'b {hook}','profile-driven coal/algae contact, native dot-map erasure and redraw')
