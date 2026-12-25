"""Shared smooth contour geometry for soil images and borders."""
import struct
from studio_world import first
from studio_ground import plt

def emit(p,entry,ground_cfg):
 soils=p.project['soils'];allmask=sum(1<<i for i,s in enumerate(soils) if s['texture_png']);rockmask=sum(1<<i for i,s in enumerate(soils) if s['texture_png'] and s['material']=='Rock');mask=allmask&~rockmask
 if not allmask:return
 raw=struct.pack('<4I',p.land_base,len(soils),mask,0)+b''.join(struct.pack('<i',0 if s['texture_mapping']=='level' else s['tile_cells']) for s in soils)+bytes((16-len(soils))*4)
 raw+=b''.join(bytes.fromhex(s['border_color'][1:])+b'\xff' for s in soils)+bytes((16-len(soils))*4)
 cfg=p.thunk('soil_paint_configuration','.byte '+','.join(map(str,raw)))
 rockraw=bytearray(raw);struct.pack_into('<I',rockraw,8,rockmask)
 rock_cfg=p.thunk('rock_paint_configuration','.byte '+','.join(map(str,rockraw))) if rockmask else None
 lines=[]
 for i,s in list(enumerate(soils))+[(16,{'texture_png':True})]:
  if not s['texture_png']:continue
  path='/Textures/Mods/soil_edge.png' if i==16 else '/Textures/Mods/soil_'+str(i)+'.png'
  literal=p.thunk('soil_texture_path_'+str(i),'.asciz "'+path+'"')
  if p.bits==64:lines += [f'cmp w1,#{i}',f'b.ne next_{i}','mov x8,x0',f'@addr x1,{literal}',f'b {p.texture_load}',f'next_{i}:']
  else:lines += [f'cmp r1,#{i}',f'bne next_{i}',f'@addr r1,{literal}',f'b {p.texture_load}',f'next_{i}:']
 lines += ['ret' if p.bits==64 else 'bx lr']
 load=p.thunk('load_soil_texture_sharedptr','\n'.join(lines))
 drop=0x11aaa0 if p.bits==64 else 0xd8868
 tri=p.symbol('_ZN7Walaber11SpriteBatch9drawVertsENS_9SharedPtrINS_7TextureEEEjbPKNS_7Vector2ES6_PKNS_5ColorENS_20VertexColorBlendModeE')
 if p.bits==64:
  src=f"""stp x19,x30,[sp,#-0x30]!
ldp x9,x10,[x1]
stp x9,x10,[sp,#0x10]
cbz x9,ready
ldr w8,[x10]
add w8,w8,#1
str w8,[x10]
ready:
add x1,sp,#0x10
mov x6,x5
mov x5,x4
mov x4,x3
mov w3,#0
mov w7,#0
bl {tri}
add x0,sp,#0x10
bl {drop}
ldp x19,x30,[sp],#0x30
ret"""
 else:
  src=f"""push {{r4-r8,lr}}
sub sp,sp,#0x20
mov r4,r3
mov r5,r2
ldr r6,[sp,#56]
ldr r7,[sp,#60]
str r4,[sp]
str r6,[sp,#4]
str r7,[sp,#8]
mov r8,#0
str r8,[sp,#12]
ldm r1,{{r2,r3}}
str r2,[sp,#16]
str r3,[sp,#20]
cmp r2,#0
ldrne r1,[r3]
addne r1,r1,#1
strne r1,[r3]
add r1,sp,#16
mov r2,r5
mov r3,#0
bl {tri}
add r0,sp,#16
bl {drop}
add sp,sp,#0x20
pop {{r4-r8,pc}}"""
 draw=p.thunk('draw_soil_native_vertices',src)
 flush=p.symbol('_ZN7Walaber11SpriteBatch5flushEv');start=p.symbol('_ZN7Walaber11SpriteBatch5startENS0_9BatchModeE')
 api=[load,drop,draw,plt(p,'calloc'),plt(p,'free'),flush,start]
 addr=0;old=''
 if p.bits==64:
  store='\n'.join(f'@addr x8,{fn}\nstr x8,[sp,#{0x20+8*i}]' for i,fn in enumerate(api))
  src=f"""stp x19,x20,[sp,#-0x80]!
str x30,[sp,#0x10]
mov x19,x0
mov x20,x1
mov x0,x20
bl {flush}
mov x0,x20
mov w1,#3
bl {start}
{store}
mov x0,x19
mov x1,x20
@addr x2,{cfg}
add x3,sp,#0x20
bl {entry['soil_paint']}
mov x0,x20
bl {flush}
mov x0,x20
mov w1,#3
bl {start}
mov x0,x19
mov x1,x20
ldr x30,[sp,#0x10]
ldp x19,x20,[sp],#0x80
{'ret' if p.bits==64 else 'bx lr'}"""
 else:
  store='\n'.join(f'@addr r12,{fn}\nstr r12,[sp,#{4*i}]' for i,fn in enumerate(api))
  src=f"""push {{r4-r6,lr}}
sub sp,sp,#0x20
mov r4,r0
mov r5,r1
mov r0,r5
bl {flush}
mov r0,r5
mov r1,#3
bl {start}
{store}
mov r0,r4
mov r1,r5
@addr r2,{cfg}
mov r3,sp
bl {entry['soil_paint']}
mov r0,r5
bl {flush}
mov r0,r5
mov r1,#3
bl {start}
mov r0,r4
mov r1,r5
add sp,sp,#0x20
pop {{r4-r6,lr}}
{'ret' if p.bits==64 else 'bx lr'}"""
 paint=p.thunk('paint_custom_soil_below_native_grid',src)
 rock_paint=p.thunk('paint_custom_rock_above_native_grid',src.replace(f'@addr {"x2" if p.bits==64 else "r2"},{cfg}',f'@addr {"x2" if p.bits==64 else "r2"},{rock_cfg}')) if rockmask else None
 from patch_oil6 import save64,restore64
 if p.bits==64:
  site=0x404434;target=0x11b4b0
  bridge=f"{save64()}\nmov x0,x20\nmov x1,x19\nbl {paint}\n{restore64()}\nb {target}"
 else:
  site=0x494020;target=0xdeae4
  bridge=f"push {{r0-r12,lr}}\nvpush {{d0-d7}}\nmov r0,r5\nmov r1,sl\nbl {paint}\nvpop {{d0-d7}}\npop {{r0-r12,lr}}\nb {target}"
 if rockmask:
  if p.bits==64:
   before=f'{save64()}\nmov x0,x20\nmov x1,x19\nbl {paint}\n{restore64()}'
   after=f'{save64()}\nmov x0,x20\nmov x1,x19\nbl {rock_paint}\n{restore64()}'
   bridge=f'stp x29,x30,[sp,#-16]!\n{before}\nbl {target}\n{after}\nldp x29,x30,[sp],#16\nret'
  else:
   before=f'push {{r0-r12,lr}}\nvpush {{d0-d7}}\nmov r0,r5\nmov r1,sl\nbl {paint}\nvpop {{d0-d7}}\npop {{r0-r12,lr}}'
   after=f'push {{r0-r12,lr}}\nvpush {{d0-d7}}\nmov r0,r5\nmov r1,sl\nbl {rock_paint}\nvpop {{d0-d7}}\npop {{r0-r12,lr}}'
   bridge=f'push {{r4,lr}}\n{before}\nbl {target}\n{after}\npop {{r4,pc}}'
 hook=p.thunk('soil_before_native_rock_and_dirt',bridge);p.ins(site,f'bl #{hex(target)}',f'bl {hook}','paint custom soil below native rock fills and outlines, preserving original grid draw arguments')
 p.ground_record['textures']={'config':hex(cfg),'api':[hex(x) for x in api],'draw_vertices':hex(draw),'mask':allmask,'dirt_mask':mask,'rock_mask':rockmask,'rock_config':hex(rock_cfg) if rock_cfg else None,'rock_paint':hex(rock_paint) if rock_paint else None,'tiling':'contour triangles clipped at texture tile boundaries; signed grid dimensions handled; UVs always in 0..1','ownership':'per-Fluids 32x32-cell caches; only edited profiles and local halo invalidated; all buffers released with Fluids','geometry':'local partition contour scan; global density samples match across partition boundaries; native Dirt seam overlap; cached positions, UVs and colors','layer_bridge':hex(hook),'paint':hex(paint),'grid_call':hex(site),'edge_half_width_cells':0.45,'border_colors':[s['border_color'] for s in soils],'paint_config_bytes':144,'render_order':['all soil borders','flush/start','all soil PNG fills','flush/start','native rock and dirt'],'contour_samples_per_cell':4,'antialias_fringe_cells':0.099,'max_vertices_per_call':12285,'draw_mode':'GL_TRIANGLE_STRIP; each independent triangle encoded as A,A,B,C,C; native endpoint duplication disabled'}
 p.ground_record['textures'].update(texture_mapping=[s['texture_mapping'] for s in soils],tiling='level: one image across signed world grid bounds; repeat: tile-clipped UVs',render_order=['custom Dirt','native terrain','custom Rock'] if rockmask else ['custom Dirt','native terrain'])
 # Material geometry and collision geometry have separate native entry points.
 # Hide custom textured Dirt only during the render polygon construction call.
 addr=p.symbol('_ZN12WaterConcept5World21createPolygonsForGridERSt6vectorIN7Walaber19PositionTextureVertESaIS3_EERS1_INS2_17PositionColorVertESaIS7_EENS_8GridCellEN21WaterConceptConstants12MaterialTypeE')
 old=first(p,addr);body=p.thunk('native_ground_polygons_original',old+f'\nb {addr+4}')
 from patch_oil6 import save64,restore64
 if p.bits==64:
  src=f'''stp x19,x20,[sp,#-32]!
str x30,[sp,#16]
mov x19,x0
mov x20,x3
{save64()}
mov w1,w4
mov x2,x20
@addr x3,{ground_cfg}
bl {entry['soil_mesh_region']}
{restore64()}
bl {body}
mov x0,x19
mov w1,#0
mov x2,x20
@addr x3,{ground_cfg}
bl {entry['soil_mesh_region']}
ldr x30,[sp,#16]
ldp x19,x20,[sp],#32
ret'''
 else:
  src=f'''push {{r4-r6,lr}}
mov r4,r0
mov r5,r3
ldr r6,[sp,#16]
sub sp,sp,#16
str r6,[sp]
ldr r12,[sp,#36]
str r12,[sp,#4]
push {{r0-r3,r12,lr}}
vpush {{d0-d7}}
sub sp,sp,#8
mov r0,r4
ldr r1,[sp,#100]
mov r2,r5
mov r3,r6
@addr r12,{ground_cfg}
str r12,[sp]
bl {entry['soil_mesh_region']}
add sp,sp,#8
vpop {{d0-d7}}
pop {{r0-r3,r12,lr}}
bl {body}
sub sp,sp,#8
mov r0,r4
mov r1,#0
mov r2,r5
mov r3,r6
@addr r12,{ground_cfg}
str r12,[sp]
bl {entry['soil_mesh_region']}
add sp,sp,#8
add sp,sp,#16
pop {{r4-r6,pc}}'''
 hook=p.thunk('custom_soil_without_native_dirt_border',src);p.ins(addr,old,f'b {hook}','suppress original Dirt fill and border for textured soil during mesh generation; restore physical grid synchronously')
