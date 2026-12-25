"""Relocation-free C runtime bridges, per-Fluids land ownership and dry rules."""
from pathlib import Path
import json,struct,sys
from patch_oil6 import save64,restore64
from studio_world import first

def enabled(project):
 return bool(any(r[k] in ['@Algae','@Coal'] for r in project['reactions'] for k in ['a_result','b_result']) or project['soils'] or project['ground_reactions'] or any(f['drying']['seconds'] for f in project['fluids']))

def layout(p):
 p.ground_enabled=enabled(p.project)
 if not p.ground_enabled:return
 p.land_base=p.event_base+p.event_region
 p.event_region+=64;p.size+=64

def plt(p,name):
 rel=p.elf.get_section_by_name('.rela.plt' if p.bits==64 else '.rel.plt');syms=p.elf.get_section_by_name('.dynsym')
 idx=next(i for i,r in enumerate(rel.iter_relocations()) if syms.get_symbol(r['r_info_sym']).name==name)
 return p.elf.get_section_by_name('.plt')['sh_addr']+(32+16*idx if p.bits==64 else 20+12*idx)

def runtime(p):
 if not p.ground_enabled:return
 root=(Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1])/'native';abi='arm64-v8a' if p.bits==64 else 'armeabi-v7a'
 meta=json.loads((root/(abi+'.json')).read_text(encoding='utf-8'))
 from elf_patch import align
 padding=-(p.code_va+align(len(p.code)))%meta.get('alignment',16)
 if padding:p.thunk('align_ground_runtime_page',f'.zero {padding}')
 blob=p.thunk('ground_C_runtime','.byte '+','.join(map(str,(root/(abi+'.bin')).read_bytes())))
 entry={k:blob+v for k,v in meta['exports'].items()}
 if p.project.get('debug_ground_trace'):
  from dev_ground_trace import traced
  for name in ['soil_prepare','soil_tick','soil_paint','soil_mesh_begin','soil_mesh_end']:
   entry[name]=traced(p,name,entry[name])
 fs=[f['name'] for f in p.project['fluids']];soils=[s['name'] for s in p.project['soils']]
 closest=p.symbol('_ZN12WaterConcept5World28_getClosestGridCellAlongPathERKNS_8GridCellES3_i')
 if p.project.get('debug_ground_trace'):
  closest=traced(p,'closest',closest)
 cfg_va=p.code_va+align(len(p.code))
 mix_delta=(p.desc+2*p.stride+(0xa8 if p.bits==64 else 0x8c)-cfg_va)&0xffffffff
 raw=bytearray(struct.pack('<4I',p.n,len(soils),p.land_base,sum(1<<i for i,s in enumerate(p.project['soils']) if s['texture_png'])))
 for i in range(12):
  d=p.project['fluids'][i]['drying'] if i<p.n else {'seconds':0,'result':'Water'}
  result=d['result'];kind,target=(1,fs.index(result)) if result in fs else (2,0) if result=='@Dirt' else (4,0) if result=='@Rock' else (5,0) if result=='@Algae' else (6,0) if result=='@Coal' else (3,soils.index(result[5:])+1)
  mask=sum(1<<fs.index(n) for n in set(d.get('moisten_by',[]))) if d['seconds'] else 0
  color=int.from_bytes(bytes.fromhex(d.get('dry_color','#BFA078')[1:]),'little')
  raw+=struct.pack('<fiiIfIII',d['seconds'],kind,target,mask,d.get('still_speed',5.),color,mix_delta,p.drying_events.get(i,0))
 rules=bytearray(12*17*4);rock_rules=bytearray(12*4)
 for r in p.project['ground_reactions']:
  t=fs.index(r['fluid']);s=0 if r['ground'] in ['Dirt','Rock'] else soils.index(r['ground'])+1
  gr=r['ground_result'];act={'keep':1,'erase':2,'rock':3,'pass':5,'dirt':6,'algae':7,'coal':8}.get(gr,4)
  soil=soils.index(gr[5:])+1 if gr.startswith('soil:') else 0
  fluid=0 if r['fluid_result']=='keep' else 255 if r['fluid_result']=='remove' else fs.index(r['fluid_result'])+1
  row=bytes([act,soil,fluid,p.ground_events.get((t,r['ground']),0)])
  if r['ground']=='Rock':rock_rules[t*4:(t+1)*4]=row
  else:rules[(t*17+s)*4:(t*17+s+1)*4]=row
 raw+=rules
 raw+=b''.join(struct.pack('<I',int.from_bytes(bytes.fromhex(s['png_color'][1:]),'little')) for s in p.project['soils'])+bytes((16-len(soils))*4)
 raw+=struct.pack('<i',closest-cfg_va)
 raw+=bytes(3 if s['material']=='Rock' else 1 for s in p.project['soils'])+bytes(16-len(soils))
 raw+=struct.pack('<i',p.enqueue-cfg_va)
 shift_va=p.symbol('_ZN21WaterConceptConstants20VIS_BLOCK_SHIFT_SIZEE')
 shift=struct.unpack_from('<I',p.data,p.offset(shift_va))[0]
 if shift>12:raise ValueError('Unsupported native terrain partition size')
 raw+=struct.pack('<I',shift)
 raw+=rock_rules
 cfg=p.thunk('ground_configuration','.byte '+','.join(map(str,raw)))
 p.ground_entry=entry;p.ground_cfg=cfg;p.ground_blob=blob;p.ground_meta=meta

def emit(p):
 if not p.ground_enabled:return
 entry=p.ground_entry;cfg=p.ground_cfg;blob=p.ground_blob;meta=p.ground_meta
 names=['_ZN12WaterConcept6Fluids25changeParticleToFluidTypeEiRKNS_19ParticleDescriptionE','_ZN12WaterConcept6Fluids14removeParticleERKNS_19ParticleDescriptionE','_ZNK12WaterConcept4Grid13getCellForPosERKN7Walaber7Vector2E','_ZN12WaterConcept5World16_plopOntoGrid3x3EN21WaterConceptConstants12MaterialTypeEii','_ZN12WaterConcept5World10_clearCellERKNS_8GridCellE','_ZN12WaterConcept5World18_flagCellForRedrawENS_8GridCellE','_ZN12WaterConcept5World23_calculateCollisionGridENS_8GridCellES1_']
 algae=p.symbol('_ZN12WaterConcept5World12_addAlgaeDotENS_8GridCellE');coal=p.symbol('_ZN12WaterConcept5World11_addCoalDotENS_8GridCellE')
 decor=p.thunk('initialize_generated_algae_or_coal',f'cmp w2,#5\nb.ne not_algae\nb {algae}\nnot_algae:\ncmp w2,#6\nb.ne done\nb {coal}\ndone:\nret' if p.bits==64 else f'cmp r3,#5\nbeq {algae}\ncmp r3,#6\nbeq {coal}\nbx lr')
 clear=p.thunk('clear_custom_ground_cell',f'@addr x2,{cfg}\nb {entry["soil_clear_cell"]}' if p.bits==64 else f'@addr r2,{cfg}\nb {entry["soil_clear_cell"]}')
 api=[clear if i==4 else p.symbol(n) for i,n in enumerate(names)]+[plt(p,'calloc'),plt(p,'free'),decor]
 if p.project.get('debug_ground_trace'):
  from dev_ground_trace import traced
  for i,name in [(3,'plop'),(6,'rebuild')]:api[i]=traced(p,name,api[i])
 if any(not x for x in api):raise ValueError('Missing ground runtime host function')
 def api64():return '\n'.join(f'@addr x8,{fn}\nstr x8,[sp,#{i*8}]' for i,fn in enumerate(api))
 def api32():return '\n'.join(f'@addr r12,{fn}\nstr r12,[sp,#{8+i*4}]' for i,fn in enumerate(api))
 simd_save='\n'.join(f'stp q{i},q{i+1},[sp,#{(i-16)*16}]' for i in range(16,32,2))
 simd_restore='\n'.join(f'ldp q{i},q{i+1},[sp,#{(i-16)*16}]' for i in range(16,32,2))
 debug=''
 if p.project.get('debug_drying'):
  tag=p.thunk('dry_debug_tag','.asciz "WMWDry"');fmt=p.thunk('dry_debug_format','.asciz "n=%d wet=%d ground=%d move=%d dry=%d..%d delta2=%d missing=%d"');log=plt(p,'__android_log_print')
  if p.bits==64:
   debug=f'''sub sp,sp,#0x40
mov x0,x19
@addr x1,{cfg}
add x2,sp,#0x20
bl {entry['soil_debug_stats']}
ldr w3,[sp,#0x20]
ldr w4,[sp,#0x24]
ldr w5,[sp,#0x28]
ldr w6,[sp,#0x2c]
ldr w7,[sp,#0x30]
ldr w8,[sp,#0x34]
str x8,[sp]
ldr w8,[sp,#0x38]
str x8,[sp,#8]
ldr w8,[sp,#0x3c]
str x8,[sp,#16]
mov w0,#4
@addr x1,{tag}
@addr x2,{fmt}
bl {log}
add sp,sp,#0x40'''
  else:
   debug=f'''sub sp,sp,#0x40
mov r0,r4
@addr r1,{cfg}
add r2,sp,#0x20
bl {entry['soil_debug_stats']}
ldr r3,[sp,#0x20]
ldr r12,[sp,#0x24]
str r12,[sp]
ldr r12,[sp,#0x28]
str r12,[sp,#4]
ldr r12,[sp,#0x2c]
str r12,[sp,#8]
ldr r12,[sp,#0x30]
str r12,[sp,#12]
ldr r12,[sp,#0x34]
str r12,[sp,#16]
ldr r12,[sp,#0x38]
str r12,[sp,#20]
ldr r12,[sp,#0x3c]
str r12,[sp,#24]
mov r0,#4
@addr r1,{tag}
@addr r2,{fmt}
bl {log}
add sp,sp,#0x40'''
 # World::update owns the timestep. Keep native time integration and C calls
 # sequential; conversion runs after all original density/collision traversals.
 addr=p.symbol('_ZN12WaterConcept5World6updateEf');old=first(p,addr);body=p.thunk('ground_world_update_original',old+f'\nb {addr+4}')
 if p.bits==64:
  src=f'''stp x19,x30,[sp,#-0x70]!
mov x19,x0
str s0,[sp,#0x60]
sub sp,sp,#0x50
{api64()}
@addr x1,{cfg}
mov x2,sp
bl {entry['soil_prepare']}
mov x0,x19
ldr s0,[sp,#0xb0]
bl {body}
mov x0,x19
@addr x1,{cfg}
mov x2,sp
ldr s0,[sp,#0xb0]
bl {entry['soil_tick']}
{debug}
add sp,sp,#0x50
ldp x19,x30,[sp],#0x70
ret'''
 else:
  src=f'''push {{r4-r6,lr}}
mov r4,r0
mov r5,r1
sub sp,sp,#0x30
{api32()}
@addr r1,{cfg}
add r2,sp,#8
bl {entry['soil_prepare']}
mov r0,r4
mov r1,r5
bl {body}
mov r0,r4
mov r1,r5
@addr r2,{cfg}
add r3,sp,#8
bl {entry['soil_tick']}
{debug}
add sp,sp,#0x30
pop {{r4-r6,pc}}'''
 hook=p.thunk('drying_after_world_update',src);p.ins(addr,old,f'b {hook}','advance custom drying and commit transformations after original World update')
 # Native Mud commits at this terrain collision gate. Record the same support
 # for custom particles; keep original IDs on the untouched native path.
 site=0x401fe4 if p.bits==64 else 0x491a70
 old=first(p,site)
 if p.bits==64:
  src=f'''{save64()}
mov x2,x1
mov x0,x19
ldur w1,[x29,#-0xb0]
@addr x3,{cfg}
bl {entry['soil_support']}
cmp w0,#0
{restore64()}
b.eq native
fmov s0,wzr
b {site+4}
native:
{old}
b {site+4}'''
 else:
  src=f'''push {{r0-r12,lr}}
vpush {{d0-d7}}
mov r0,sb
ldr r1,[fp,#-0x80]
@addr r3,{cfg}
bl {entry['soil_support']}
cmp r0,#0
vpop {{d0-d7}}
pop {{r0-r12,lr}}
beq native
push {{r0,r1}}
mov r0,#0
vmov s0,r0
pop {{r0,r1}}
b {site+4}
native:
{old}
b {site+4}'''
 hook=p.thunk('native_mud_ground_support',src);p.ins(site,old,f'b {hook}','reuse native Mud terrain collision eligibility; defer only configured custom products')
 # Contact reactions run after the native signed-distance test, separately
 # from Mud support. Preserve live caller-saved SIMD registers as well as GPRs.
 if p.project['ground_reactions']:
  site=0x402094 if p.bits==64 else 0x491b30;old=first(p,site)
  if p.bits==64:
   simd_save='\n'.join(f'stp q{i},q{i+1},[sp,#{(i-16)*16}]' for i in range(16,32,2))
   simd_restore='\n'.join(f'ldp q{i},q{i+1},[sp,#{(i-16)*16}]' for i in range(16,32,2))
   src=f'''{save64()}
sub sp,sp,#0x100
{simd_save}
sub sp,sp,#0x50
{api64()}
mov x0,x19
ldur w1,[x29,#-0xb0]
ldur w2,[x29,#-0xac]
mov x3,x23
@addr x4,{cfg}
mov x5,sp
bl {entry['soil_surface_contact']}
cmp w0,#0
add sp,sp,#0x50
{simd_restore}
add sp,sp,#0x100
{restore64()}
b.eq native
b 0x40280c
native:
{old}
b {site+4}'''
  else:
   src=f'''push {{r0-r12,lr}}
vpush {{d0-d7}}
sub sp,sp,#0x30
{api32()}
mov r0,sb
ldr r1,[fp,#-0x80]
ldr r2,[fp,#-0x7c]
mov r3,r8
@addr r12,{cfg}
str r12,[sp]
add r12,sp,#8
str r12,[sp,#4]
bl {entry['soil_surface_contact']}
cmp r0,#0
add sp,sp,#0x30
vpop {{d0-d7}}
pop {{r0-r12,lr}}
beq native
b 0x49230c
native:
{old}
b {site+4}'''
  hook=p.thunk('confirmed_native_terrain_contact',src)
  p.ins(site,old,f'b {hook}','apply terrain reactions only after native surface contact is confirmed')
 # Allow native collision smoothing to converge before protecting Rock again.
 if any(s['material']=='Rock' for s in p.project['soils']):
  addr=p.symbol('_ZN12WaterConcept5World23_calculateCollisionGridENS_8GridCellES1_');old=first(p,addr)
  body=p.thunk('native_collision_rebuild_body',old+f'\nb {addr+4}')
  if p.bits==64:
   src=f'''stp x19,x30,[sp,#-16]!
mov x19,x0
{save64()}
@addr x1,{cfg}
bl {entry['soil_rebuild_begin']}
{restore64()}
bl {body}
mov x0,x19
@addr x1,{cfg}
bl {entry['soil_rebuild_end']}
ldp x19,x30,[sp],#16
ret'''
  else:
   src=f'''push {{r4,lr}}
sub sp,sp,#8
mov r4,r0
ldr r12,[sp,#16]
str r12,[sp]
push {{r0-r3,r12,lr}}
vpush {{d0-d7}}
@addr r1,{cfg}
bl {entry['soil_rebuild_begin']}
vpop {{d0-d7}}
pop {{r0-r3,r12,lr}}
bl {body}
mov r0,r4
@addr r1,{cfg}
bl {entry['soil_rebuild_end']}
add sp,sp,#8
pop {{r4,pc}}'''
  hook=p.thunk('scoped_native_collision_smoothing',src);p.ins(addr,old,f'b {hook}','scope authorized native collision smoothing so protected Rock does not cause an infinite clear-and-rewind loop')
  p.ground_rebuild_guard=hook
 # Liquid edits use our clear wrapper; native cutters cannot erase custom Rock.
 if any(s['material']=='Rock' for s in p.project['soils']) and '_ZN12WaterConcept5World10_clearCellERKNS_8GridCellE' in p.symbols:
  addr=p.symbol('_ZN12WaterConcept5World10_clearCellERKNS_8GridCellE');old=first(p,addr)
  if p.bits==64:
   src=f'{save64()}\n@addr x2,{cfg}\nbl {entry["soil_protect_cell"]}\ncmp w0,#0\n{restore64()}\nb.eq original\nret\noriginal:\n{old}\nb {addr+4}'
  else:
   src=f'push {{r0-r12,lr}}\nvpush {{d0-d7}}\n@addr r2,{cfg}\nbl {entry["soil_protect_cell"]}\ncmp r0,#0\nvpop {{d0-d7}}\npop {{r0-r12,lr}}\nbeq original\nbx lr\noriginal:\n{old}\nb {addr+4}'
  hook=p.thunk('protect_custom_rock_from_native_clear',src);p.ins(addr,old,f'b {hook}','only authorized custom liquid edits clear protected Rock profiles')
 # The region is zeroed by initialize_contact_queue as part of event_region.
 addr=p.symbol('_ZN12WaterConcept6FluidsD1Ev');old=first(p,addr)
 if p.bits==64:
  src=f'''stp x0,x30,[sp,#-0x60]!
sub sp,sp,#0x50
{api64()}
ldr x0,[sp,#0x50]
@addr x1,{cfg}
mov x2,sp
bl {entry['soil_release']}
add sp,sp,#0x50
ldp x0,x30,[sp],#0x60
{old}
b {addr+4}'''
 else:
  src=f'''push {{r0-r3,r12,lr}}
sub sp,sp,#0x30
{api32()}
ldr r0,[sp,#0x30]
@addr r1,{cfg}
add r2,sp,#8
bl {entry['soil_release']}
add sp,sp,#0x30
pop {{r0-r3,r12,lr}}
{old}
b {addr+4}'''
 hook=p.thunk('release_owned_soil_tags',src);p.ins(addr,old,f'b {hook}','free the per-Fluids soil sidecar before native particle-set destruction')
 if p.project['soils']:
  addr=p.symbol('_ZN12WaterConcept5World18_flagCellForRedrawENS_8GridCellE');old=first(p,addr)
  if p.bits==64:
   src=f'{save64()}\n@addr x2,{cfg}\nbl {entry["soil_redraw"]}\n{restore64()}\n{old}\nb {addr+4}'
  else:
   src=f'push {{r0-r12,lr}}\nvpush {{d0-d7}}\n@addr r3,{cfg}\nbl {entry["soil_redraw"]}\nvpop {{d0-d7}}\npop {{r0-r12,lr}}\n{old}\nb {addr+4}'
  hook=p.thunk('clear_tags_after_digging',src);p.ins(addr,old,f'b {hook}','clear custom terrain identity when native digging or another reaction removes its dirt cell')
  # Pixel finalization retains every original MaterialInfo byte and stores
  # custom identity in the separate array, never in a native cell flag.
  if p.bits==64:
   site=0x407338;old=first(p,site)
   src=f'''{save64()}
sub sp,sp,#0x60
mrs x8,nzcv
str x8,[sp,#0x50]
{api64()}
mov x0,x19
sub x1,x29,#0xc8
ldr w2,[sp,#0x1f8]
@addr x3,{cfg}
mov x4,sp
bl {entry['soil_seed']}
ldr x8,[sp,#0x50]
msr nzcv,x8
add sp,sp,#0x60
{restore64()}
{old}
b {site+4}'''
  else:
   site=0x4976dc;old=first(p,site)
   src=f'''push {{r0-r12,lr}}
vpush {{d0-d7}}
sub sp,sp,#0x38
mrs r12,apsr
str r12,[sp,#0x30]
{api32()}
mov r0,r7
sub r1,fp,#0x88
ldr r2,[sp,#0x114]
@addr r3,{cfg}
add r12,sp,#8
str r12,[sp]
bl {entry['soil_seed']}
ldr r12,[sp,#0x30]
msr apsr_nzcvq,r12
add sp,sp,#0x38
vpop {{d0-d7}}
pop {{r0-r12,lr}}
{old}
b {site+4}'''
  hook=p.thunk('seed_custom_soil_identity',src);p.ins(site,old,f'b {hook}','seed distinct soil profile from level PNG, using native diggable dirt as its physical substrate')
 if p.project['ground_reactions'] or any(f['drying']['seconds'] for f in p.project['fluids'][5:]):
  # Chain the existing coal/algae dispatcher when no dirt rule handles contact.
  site=0x401300 if p.bits==64 else 0x490f0c;old=first(p,site)
  fallback=int(old.split('#')[-1],16)
  if p.bits==64:
   src=f'''cmp w9,#1
b.lo {fallback}
cmp w9,#4
b.hi {fallback}
custom_ground:
{save64()}
sub sp,sp,#0x100
{simd_save}
sub sp,sp,#0x50
{api64()}
mov x0,x19
ldur w1,[x29,#-0xb0]
ldur w2,[x29,#-0xac]
sub x3,x29,#0xc0
@addr x4,{cfg}
mov x5,sp
bl {entry['soil_contact']}
cmp w0,#0
add sp,sp,#0x50
{simd_restore}
add sp,sp,#0x100
{restore64()}
b.eq {fallback}
b 0x40280c'''
  else:
   src=f'''cmp r0,#1
blo {fallback}
cmp r0,#4
bhi {fallback}
custom_ground:
push {{r0-r12,lr}}
vpush {{d0-d7}}
sub sp,sp,#0x30
{api32()}
mov r0,sb
ldr r1,[fp,#-0x80]
ldr r2,[fp,#-0x7c]
sub r3,fp,#0x90
@addr r12,{cfg}
str r12,[sp]
add r12,sp,#8
str r12,[sp,#4]
bl {entry['soil_contact']}
cmp r0,#0
add sp,sp,#0x30
vpop {{d0-d7}}
pop {{r0-r12,lr}}
beq {fallback}
b 0x49230c'''
  hook=p.thunk('per_soil_contact_rules',src);p.ins(site,old,f'b {hook}','apply configured dirt/custom-soil contact results while retaining real native liquid IDs')
 p.ground_record={'blob':hex(blob),'size':meta['size'],'exports':{k:hex(v) for k,v in entry.items()},'config':hex(cfg),'api':[hex(v) for v in api],'land_header_offset':hex(p.land_base),'land_header_bytes':64,'native_rebuild_depth_offset':60 if p.bits==64 else 36,'collision_rebuild_guard':hex(p.ground_rebuild_guard) if hasattr(p,'ground_rebuild_guard') else None,'config_bytes':1356,'native_rock_rules_offset':1308,'native_rock_materials':[2,3,4],'surface_contact_gate':hex(0x402094 if p.bits==64 else 0x491b30),'surface_material_lookup':'project onto native confirmed segment; sample solid-side quarter/three-quarter grid cell; stop at first non-air material','render_shift_offset':1304,'render_cache_tile_cells':32,'contact_updates':'native dirty partitions via _flagCellForRedraw; no synchronous per-contact collision rebuild','enqueue_delta_offset':1300,'profile_materials_offset':1284,'profile_materials':[s['material'] for s in p.project['soils']],'closest_path_delta_offset':1280,'dirt_support':'material contact dispatcher enabled with drying even without ground reaction rules; default/blocking Dirt records particle-local support','tag_storage':'calloc width*height, one profile byte per cell; owned by Fluids','moisture':'per-Fluids reusable DSU; joined by native real particle contacts, reset each World update, released by Fluids destructor','drying_support':'native Mud terrain collision gate supplies support; density neighborhood joins same-type pools; native per-particle dry-rate integration, local native Mud moisture mixing, per-particle terrain collision gates solidification; all other types reset connected wetness','appearance':'32-cell partition contour caches with local three-cell halo invalidation; whole-level and repeated UV mappings preserved; physical materials restored synchronously'}

 from studio_soil_textures import emit as soil_textures
 soil_textures(p,entry,cfg)
