"""Own PNG textures, returned/assigned through native SharedPtr operations."""
def emit(p):
 manager=p.symbol('_ZN7Walaber14TextureManager10getManagerEv')
 getter=p.symbol('_ZN7Walaber14TextureManager10getTextureERKSsNS_9SharedPtrINS_8CallbackEEENS_11FileManager14PlatformPolicyEb')
 if p.bits==64:
  src=f'''stp x19,x20,[sp,#-0x60]!
str x30,[sp,#0x10]
mov x19,x8
add x0,sp,#0x20
add x2,sp,#0x28
bl 0x576b10
bl {manager}
mov x8,x19
add x1,sp,#0x20
stp xzr,xzr,[sp,#0x30]
add x2,sp,#0x30
mov w3,#0
mov w4,#0
bl {getter}
add x0,sp,#0x30
bl 0x11f8a0
add x0,sp,#0x20
bl 0x576ea8
ldr x30,[sp,#0x10]
ldp x19,x20,[sp],#0x60
ret'''
 else:
  src=f'''push {{r4-r6,lr}}
sub sp,sp,#0x28
mov r4,r0
add r0,sp,#8
add r2,sp,#12
blx 0x6107f8
bl {manager}
mov r1,r0
mov r0,r4
add r2,sp,#8
mov r3,#0
str r3,[sp]
str r3,[sp,#4]
str r3,[sp,#16]
str r3,[sp,#20]
add r3,sp,#16
bl {getter}
add r0,sp,#16
bl 0xd5010
add r0,sp,#8
blx 0x60e300
add sp,sp,#0x28
pop {{r4-r6,pc}}'''
 p.texture_load=p.thunk('texture_from_path_native_sharedptr',src)

 def override(idx,path):
  literal=p.thunk('particle_png_path_'+str(idx),'.asciz "'+path+'"')
  if p.bits==64:
   dst=p.desc+idx*224
   code=f'''stp x19,x30,[sp,#-0x30]!
add x8,sp,#0x10
@addr x1,{literal}
bl {p.texture_load}
'''
   for off in [8,24,40]:code+=f'@addr x0,{dst+off}\nadd x1,sp,#0x10\nbl 0x1249f0\n'
   code+='add x0,sp,#0x10\nbl 0x11aaa0\nldp x19,x30,[sp],#0x30\nret'
  else:
   dst=p.desc+idx*192;code=f'push {{r4,lr}}\nsub sp,sp,#8\nmov r0,sp\n@addr r1,{literal}\nbl {p.texture_load}\n'
   for off in [4,12,20]:code+=f'@addr r0,{dst+off}\nmov r1,sp\nbl 0xd885c\n'
   code+='mov r0,sp\nbl 0xd8868\nadd sp,sp,#8\npop {r4,pc}'
  return p.thunk('set_particle_png_'+str(idx),code)
 p.particle_texture_overrides={i:override(i,f'/Textures/Mods/fluid_{i}_particle.png') for i,f in enumerate(p.project['fluids']) if i>=5 and f['particle_png']}

def converter(p):
 # Original function entry already has the N-type material fallback hook.
 addr=0x42fcdc if p.bits==64 else 0x4c4088
 old=next(p.cs.disasm(bytes(p.data[p.offset(addr):p.offset(addr)+4]),addr))
 ins=old.mnemonic+' '+old.op_str
 # Decode existing generated branch, then use it as the fallback destination.
 fallback=int(old.op_str.lstrip('#'),16) if old.mnemonic=='b' else None
 if fallback is None:raise ValueError('Missing converter material fallback')
 reg='w1' if p.bits==64 else 'r2';lines=[]
 for i,f in enumerate(p.project['fluids']):
  if i<5 or not f['icon_png']:continue
  literal=p.thunk('converter_icon_path_'+str(i),'.asciz "/Textures/Mods/fluid_'+str(i)+'_icon.png"')
  lines += [f'cmp {reg},#{i}',f'{"b.ne" if p.bits==64 else "bne"} next_{i}',f'@addr {"x1" if p.bits==64 else "r1"},{literal}',f'b {p.texture_load}',f'next_{i}:']
 lines += [f'b {fallback}']
 hook=p.thunk('independent_converter_icons','\n'.join(lines));p.ins(addr,ins,f'b {hook}','custom icon PNG independent of particle render material')
