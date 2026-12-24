"""Per-fluid native object policies and color-indexed Switch behavior."""
from studio_config import BASE,COLORS,POLICIES

def first(p,addr):
 i=next(p.cs.disasm(bytes(p.data[p.offset(addr):p.offset(addr)+4]),addr));return i.mnemonic+' '+i.op_str

def patch(p):
 registry(p)
 from studio_bomb import emit
 emit(p)
 for kind,key in [('Bomb','bomb'),('Switch','switch'),('Spout','pipe'),('WaterBalloon','balloon'),('IcyHot','icyhot')]:objects(p,kind,key)
 damping(p);terrain(p);air(p)

def objects(p,kind,key):
 choices=list(POLICIES[key]);values=[]
 for f in p.project['fluids']:
  if key=='switch':
   values += [choices.index(f['objects'][key] if f['switch_colors'][c]=='inherit' else f['switch_colors'][c]) for c in COLORS]
  else:values.append(choices.index(f['objects'][key]))
 if not any(values):return
 table=p.thunk('object_'+key+'_table','.byte '+','.join(map(str,values)))
 name=f'_ZN12WaterConcept{len(kind)}{kind}19particleHasCollidedEPNS_6FluidsERKNS_19ParticleDescriptionEiRb'
 addr=p.symbol(name);old=first(p,addr);base=p.symbol('_ZN12WaterConcept17InteractiveObject16_handleCollisionEPNS_6FluidsERKNS_19ParticleDescriptionEi')
 if p.bits==64:
  src=['ldr w8,[x2]',f'cmp w8,#{p.n}','b.hs original']
  if key=='pipe':
   mask=sum(1<<[f['name'] for f in p.project['fluids']].index(n) for n in set(p.project['goal_fluids']))
   src += ['ldrb w9,[x0,#0x4ee]','cbz w9,pipe_normal','ldr x9,[x0,#0x4f0]','ldrb w10,[x9]','orr w10,w10,#32','cmp w10,#115','b.ne pipe_normal','ldrb w10,[x9,#1]','cmp w10,#119','b.ne pipe_normal',f'mov w9,#{mask}','lsr w9,w9,w8','tbnz w9,#0,original','pipe_normal:']
  if key=='switch':src+=['stp x0,x1,[sp,#-0x40]!','stp x2,x3,[sp,#0x10]','stp x4,x30,[sp,#0x20]','str w8,[sp,#0x30]',f'bl {p.color_get}','ldr w8,[sp,#0x30]','mov w9,#7','madd w8,w8,w9,w0','ldp x4,x30,[sp,#0x20]','ldp x2,x3,[sp,#0x10]','ldp x0,x1,[sp],#0x40']
  src += [f'@addr x9,{table}','ldrb w8,[x9,x8]','cbz w8,original']
  for i,action in enumerate(choices[1:],1):src += [f'cmp w8,#{i}',f'b.eq {action}']
  src += ['original:',old,f'b {addr+4}']
  for action in choices[1:]:
   src += [action+':']
   if action in ['ignore','block']:
    # Balloon uses Floater's elastic collision, all other objects use base collision.
    collision=p.symbol('_ZN12WaterConcept7Floater16_handleCollisionEPNS_6FluidsERKNS_19ParticleDescriptionEi') if key=='balloon' else base
    src+=['strb wzr,[x4]',f'b {collision}']
   elif action=='absorb':src+=['mov w8,#1','strb w8,[x4]','ret']
   elif action=='feed':
    # Pass the real descriptor to the Steam supply path; its queue produces Water.
    src+=['stp x0,x1,[sp,#-0x20]!','stp x2,x3,[sp,#0x10]'] # preserve args while setting ABI fifth out-flag below
    src+=['ldp x2,x3,[sp,#0x10]','ldp x0,x1,[sp],#0x20']
    # The normal prologue must execute; bypass only its fluid-type condition.
    # A dedicated selector below replaces that condition instead of entry logic.
    src += [f'b {addr}'] # replaced after generating the shared native-body trampoline
   else:
    callee=p.bomb_instant if action=='instant' else p.symbol( '_ZN12WaterConcept12WaterBalloon5doPopENS0_26WaterBalloonCallbackReasonE' if action=='pop' else '_ZN12WaterConcept6Switch9_setStateEb')
    flag=1 if action=='pop' else 0;argument=2 if action=='pop' else 1 if action=='on' else 0
    src+=['stp x0,x1,[sp,#-0x30]!','stp x2,x3,[sp,#0x10]','stp x4,x30,[sp,#0x20]',*([] if action=='instant' else [f'mov w1,#{argument}']),f'bl {callee}','ldp x4,x30,[sp,#0x20]','ldp x2,x3,[sp,#0x10]','ldp x0,x1,[sp],#0x30',f'mov w8,#{flag}','strb w8,[x4]']
    src+=['ret'] if action=='pop' else [f'b {base}']
 else:
  src=['ldr r12,[r2]',f'cmp r12,#{p.n}','bhs original']
  if key=='pipe':
   mask=sum(1<<[f['name'] for f in p.project['fluids']].index(n) for n in set(p.project['goal_fluids']))
   src += ['push {r4,lr}','ldrb r4,[r0,#0x386]','cmp r4,#0','beq pipe_other','ldr r4,[r0,#0x388]','ldrb lr,[r4]','orr lr,lr,#32','cmp lr,#115','bne pipe_other','ldrb r4,[r4,#1]','cmp r4,#119','bne pipe_other',f'movw r4,#{mask}','lsr r4,r4,r12','tst r4,#1','pop {r4,lr}','bne original','b pipe_normal','pipe_other:','pop {r4,lr}','pipe_normal:']
  if key=='switch':src+=['push {r0-r4,lr}',f'bl {p.color_get}','ldr r2,[sp,#8]','ldr r12,[r2]','mov r1,#7','mla r12,r12,r1,r0','pop {r0-r4,lr}']
  src += ['push {r4,lr}',f'@addr r4,{table}','ldrb r12,[r4,r12]','pop {r4,lr}','cmp r12,#0','beq original']
  for i,action in enumerate(choices[1:],1):src += [f'cmp r12,#{i}',f'beq {action}']
  src += ['original:',old,f'b {addr+4}']
  for action in choices[1:]:
   src += [action+':']
   if action in ['ignore','block','absorb']:
    collision=p.symbol('_ZN12WaterConcept7Floater16_handleCollisionEPNS_6FluidsERKNS_19ParticleDescriptionEi') if key=='balloon' else base
    flag=1 if action=='absorb' else 0
    src += ['push {r4,lr}','ldr r4,[sp,#8]',f'mov r12,#{flag}','strb r12,[r4]']
    src += ['pop {r4,pc}'] if action=='absorb' else ['pop {r4,lr}',f'b {collision}']
   elif action=='feed':src += [f'b {addr}']
   else:
    callee=p.bomb_instant if action=='instant' else p.symbol( '_ZN12WaterConcept12WaterBalloon5doPopENS0_26WaterBalloonCallbackReasonE' if action=='pop' else '_ZN12WaterConcept6Switch9_setStateEb')
    flag=1 if action=='pop' else 0;argument=2 if action=='pop' else 1 if action=='on' else 0
    src+=['push {r0-r4,lr}','ldr r4,[sp,#0x18]',f'mov r12,#{flag}','strb r12,[r4]',*([] if action=='instant' else [f'mov r1,#{argument}']),f'bl {callee}','pop {r0-r4,lr}']
    src += ['bx lr'] if action=='pop' else [f'b {base}']
 # Feed must not recurse through the policy wrapper.
 body=p.thunk(key+'_original_entry',old+f'\nb {addr+4}')
 src=[x.replace(f'b {addr}',f'b {body}') if x==f'b {addr}' else x for x in src]
 hook=p.thunk('policy_'+key,'\n'.join(src));p.ins(addr,old,f'b {hook}','per-fluid '+key+' policy')
 if key=='icyhot' and 'feed' in [f['objects'][key] for f in p.project['fluids']]:
  feed=[int(f['objects'][key]=='feed') for f in p.project['fluids']];tab=p.thunk('icyhot_feed_types','.byte '+','.join(map(str,feed)))
  if p.bits==64:
   code=f'''cmp w8,#0
b.eq yes
@addr x9,{tab}
ldrb w9,[x9,x8]
cbz w9,no
yes:
b 0x430f00
no:
b 0x430ee8''';site=0x430ee4;expected='cbz w8, #0x430f00'
  else:
   code=f'''cmp r0,#0
beq yes
@addr r1,{tab}
ldrb r1,[r1,r0]
cmp r1,#0
bne yes
b 0x4c53ac
yes:
b 0x4c53e4''';site=0x4c53a4;expected='cmp r0, #0'
  thunk=p.thunk('icyhot_feed_dispatch',code);p.ins(site,expected,f'b {thunk}','configured custom types supply IcyHot without changing particle identity')

def registry(p):
 # Sparse pointer -> color index table. Tombstones preserve probing, destructor removes keys.
 for mode in ['get','delete','set']:
  if p.bits==64:
   lines=[f'@addr x10,{p.colors}','lsr x9,x0,#4','and x9,x9,#4095','mov w11,#4096','probe:','add x12,x10,x9,lsl #4','ldr x13,[x12]','cmp x13,x0','b.eq found']
   if mode=='set':lines+=['cmp x13,#1','b.ls found']
   else:lines+=['cbz x13,unknown']
   lines+=['add x9,x9,#1','and x9,x9,#4095','subs w11,w11,#1','b.ne probe','unknown:']
   if mode=='get':lines+=['mov w0,#0']
   lines+=['ret','found:']
   if mode=='get':lines+=['ldrb w0,[x12,#8]']
   elif mode=='set':lines+=['str x0,[x12]','strb w1,[x12,#8]']
   else:lines+=['mov x13,#1','str x13,[x12]']
   lines+=['ret']
  else:
   lines=['push {r4,lr}',f'@addr r2,{p.colors}','lsr r3,r0,#4','ubfx r3,r3,#0,#12','mov r12,#4096','probe:','add r4,r2,r3,lsl #3','ldr lr,[r4]','cmp lr,r0','beq found']
   if mode=='set':lines+=['cmp lr,#1','bls found']
   else:lines+=['cmp lr,#0','beq unknown']
   lines+=['add r3,r3,#1','ubfx r3,r3,#0,#12','subs r12,r12,#1','bne probe','unknown:']
   if mode=='get':lines+=['mov r0,#0']
   lines+=['pop {r4,pc}','found:']
   if mode=='get':lines+=['ldrb r0,[r4,#4]']
   elif mode=='set':lines+=['str r0,[r4]','strb r1,[r4,#4]']
   else:lines+=['mov lr,#1','str lr,[r4]']
   lines+=['pop {r4,pc}']
  if mode=='set':
   # Remove an existing binding before claiming a tombstone: this prevents
   # duplicate keys when a property refresh follows deletion of a colliding key.
   prefix=[f'stp x0,x1,[sp,#-0x20]!','str x30,[sp,#0x10]',f'bl {p.color_delete}','ldr x30,[sp,#0x10]','ldp x0,x1,[sp],#0x20'] if p.bits==64 else ['push {r0,r1,r4,lr}',f'bl {p.color_delete}','pop {r0,r1,r4,lr}']
   lines=prefix+lines
  setattr(p,'color_'+mode,p.thunk('switch_color_'+mode,'\n'.join(lines)))
 addr=p.symbol('_ZN12WaterConcept6Switch13setPropertiesERKN7Walaber12PropertyListE');old=first(p,addr);tramp=p.thunk('switch_properties_original',old+f'\nb {addr+4}')
 asint=p.symbol('_ZNK7Walaber8Property5asIntEv')
 if p.bits==64:
  src=f'''stp x19,x20,[sp,#-0x40]!
stp x21,x30,[sp,#0x10]
mov x19,x0
mov x20,x1
bl {tramp}
add x0,sp,#0x20
adr x1,color_key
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
cmp w0,#7
b.hs done
mov w1,w0
mov x0,x19
bl {p.color_set}
done:
ldp x21,x30,[sp,#0x10]
ldp x19,x20,[sp],#0x40
ret
color_key:
.asciz "WMWColorIndex"'''
 else:
  src=f'''push {{r4-r8,lr}}
sub sp,sp,#8
mov r4,r0
mov r5,r1
bl {tramp}
mov r0,sp
adr r1,color_key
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
cmp r0,#7
bhs done
mov r1,r0
mov r0,r4
bl {p.color_set}
done:
add sp,sp,#8
pop {{r4-r8,pc}}
color_key:
.asciz "WMWColorIndex"'''
 hook=p.thunk('switch_read_color_property',src);p.ins(addr,old,f'b {hook}','native PropertyList color index after normal property merge')
 addr=p.symbol('_ZN12WaterConcept6SwitchD1Ev');old=first(p,addr)
 if p.bits==64:src=f'stp x0,x30,[sp,#-16]!\nbl {p.color_delete}\nldp x0,x30,[sp],#16\n{old}\nb {addr+4}'
 else:src=f'push {{r0,lr}}\nbl {p.color_delete}\npop {{r0,lr}}\n{old}\nb {addr+4}'
 hook=p.thunk('switch_remove_color_binding',src);p.ins(addr,old,f'b {hook}','release POD color registry slot when Switch is destroyed')

def damping(p):
 vals=[int.from_bytes(__import__('struct').pack('<f',f['damping']),'little') for f in p.project['fluids']]
 tab=p.thunk('damping_values','.word '+','.join(map(str,vals)))
 if p.bits==64:code=f'@addr x8,{tab}\nldr w8,[x8,x25,lsl #2]\nstr w8,[x22,#0x34]\nadd x0,sp,#0xa8\nb 0x3bf280';site=0x3bf27c;old='add x0, sp, #0xa8'
 else:code=f'@addr r0,{tab}\nldr r0,[r0,r7,lsl #2]\nstr r0,[r6,#0x20]\nadd r0,sp,#0x50\nb 0x448a88';site=0x448a84;old='add r0, sp, #0x50'
 hook=p.thunk('fluid_damping_init',code);p.ins(site,old,f'b {hook}','initialize each fluid integrator from its own damping value')

def terrain(p):
 from studio_terrain import patch
 patch(p)

def air(p):
 vals=[int(f['objects'][k]=='ignore') for f in p.project['fluids'] for k in ['vacuum','fan']]
 if not any(vals):return
 table=p.thunk('air_force_values','.byte '+','.join(map(str,vals)))
 if p.bits==64:
  code=f'''ldr w8,[x19]
ldrb w9,[x20,#0x2bd]
add w8,w9,w8,lsl #1
@addr x9,{table}
ldrb w8,[x9,x8]
cbnz w8,ignore
b 0x439e54
ignore:
ret'''
  hook=p.thunk('air_force_policy',code)
  for addr in [0x439cec,0x439d48]:p.ins(addr,'bl #0x11c190',f'bl {hook}','per-fluid fan and suction gates at known particle descriptor call sites')
 else:
  for site,normal,skip,old in [(0x4cf0d0,0x4cf0d4,0x4cf220,'add r1, r1, r1, lsl #3'),(0x4cf14c,0x4cf150,0x4cf150,'bl #0xdf0fc')]:
   call=old if site==0x4cf0d0 else 'bl 0xdf0fc'
   src=f'''ldr r12,[r5]
ldrb r3,[r4,#0x20d]
add r12,r3,r12,lsl #1
@addr r2,{table}
ldrb r12,[r2,r12]
cmp r12,#0
bne ignore
{call}
b {normal}
ignore:
b {skip}'''
   hook=p.thunk('air_force_policy_'+hex(site),src);p.ins(site,old,f'b {hook}','per-fluid fan and suction gates')
