"""Exact PNG color -> independent native fluid ID, keeping 13 terrain materials."""
from studio_config import BASE

def patch(p):
 fs=p.project['fluids'][5:]
 soils=p.project['soils']
 if not fs and not soils:return
 if p.bits==64:
  lines=['ldr w9,[sp,#0x78]','and w9,w9,#0xffffff']
  for soil in soils:
   rgb=int.from_bytes(bytes.fromhex(soil['png_color'][1:]),'little');lines += [f'mov w10,#{rgb&65535}',f'movk w10,#{rgb>>16},lsl #16','cmp w9,w10',('b.eq rock' if soil['material']=='Rock' else 'b.eq soil')]
  for f in fs:
   rgb=int.from_bytes(bytes.fromhex(f['png_color'][1:]),'little')
   lines += [f'mov w10,#{rgb&65535}',f'movk w10,#{rgb>>16},lsl #16','cmp w9,w10','b.eq custom']
  lines += ['mov w10,#0x1927','movk w10,#0x87,lsl #16','cmp w9,w10','b.ne original','mov w9,#8','str w9,[sp,#0x90]','b 0x406f64','soil:','mov w9,#1','str w9,[sp,#0x90]','b 0x406f64','rock:','mov w9,#3','str w9,[sp,#0x90]','b 0x406f64','original:','bl 0x11f9c0','b 0x406f64','custom:','b 0x40724c']
  dispatch=p.thunk('png_color_dispatch','\n'.join(lines));p.ins(0x406f60,'bl #0x11f9c0',f'b {dispatch}','custom PNG RGB seeding')
  lines=['mov w1,#1','ldr w9,[sp,#0x78]','and w9,w9,#0xffffff']
  for idx,f in enumerate(fs,5):
   rgb=int.from_bytes(bytes.fromhex(f['png_color'][1:]),'little');lines += [f'mov w10,#{rgb&65535}',f'movk w10,#{rgb>>16},lsl #16','cmp w9,w10',f'b.ne next_{idx}',f'mov w1,#{idx}','b material',f'next_{idx}:']
  lines += ['b done','material:','mov w10,#0xe0','umaddl x10,w1,w10,x22','ldr s8,[x10,#0x88]','ldr s1,[x10,#0xc4]','done:','b 0x4072b4']
  spawn=p.thunk('png_native_particle_type','\n'.join(lines));p.ins(0x4072b0,'mov w1, #1',f'b {spawn}','native particle ID and own description parameters')
 else:
  lines=['ldr r12,[sp,#0x64]','bic r12,r12,#0xff000000']
  for soil in soils:
   rgb=int.from_bytes(bytes.fromhex(soil['png_color'][1:]),'little');lines += [f'movw lr,#{rgb&65535}',f'movt lr,#{rgb>>16}','cmp r12,lr',('beq rock' if soil['material']=='Rock' else 'beq soil')]
  for f in fs:
   rgb=int.from_bytes(bytes.fromhex(f['png_color'][1:]),'little');lines += [f'movw lr,#{rgb&65535}',f'movt lr,#{rgb>>16}','cmp r12,lr','beq custom']
  lines += ['movw lr,#0x1927','movt lr,#0x87','cmp r12,lr','bne original','mov r12,#8','str r12,[sp,#0x70]','b 0x4972c0','soil:','mov r12,#1','str r12,[sp,#0x70]','b 0x4972c0','rock:','mov r12,#3','str r12,[sp,#0x70]','b 0x4972c0','original:','bl 0xdeb80','b 0x4972c0','custom:','mov r6,#0','b 0x497488']
  dispatch=p.thunk('png_color_dispatch','\n'.join(lines));p.ins(0x4972bc,'bl #0xdeb80',f'b {dispatch}','custom PNG RGB seeding')
  lines=['mov r1,#1','ldr r12,[sp,#0x64]','bic r12,r12,#0xff000000']
  for idx,f in enumerate(fs,5):
   rgb=int.from_bytes(bytes.fromhex(f['png_color'][1:]),'little');lines += [f'movw lr,#{rgb&65535}',f'movt lr,#{rgb>>16}','cmp r12,lr',f'bne next_{idx}',f'mov r1,#{idx}','b material',f'next_{idx}:']
  lines += ['b done','material:','ldr lr,[sp,#0x18]','mov r3,#0xc0','mla lr,r1,r3,lr','ldr r2,[lr,#0x6c]','vldr s0,[lr,#0xa8]','done:','b 0x4974f8']
  spawn=p.thunk('png_native_particle_type','\n'.join(lines));p.ins(0x4974f4,'mov r1, #1',f'b {spawn}','native particle ID and own description parameters')
