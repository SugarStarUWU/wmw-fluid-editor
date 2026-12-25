#!/usr/bin/env python3
"""Oil=5 binary port for the supplied, already modified WMW1 sample.

All sites are address-specific and checked against disassembled instructions.
This implementation never imports/applies the historical Oil=4 patch.
"""
import argparse
import json
from pathlib import Path
from elf_patch import ElfPatch

DESC = '_ZN21WaterConceptConstants17FluidDescriptionsE'


def parser_source(bits, custom_name="Oil"):
    names=[('water',1),('contaminatedwater',3),('lava',4),('ooze',4),
           ('steam',0),('wetmud',2),('mud',2),('drymud',2),('oil',5)]
    if custom_name.lower()!='oil': names.append((custom_name.lower(),5))
    table=','.join(str(v) for name,idx in names for v in bytes([idx])+name.encode()+b'\0')+',255'
    if bits==64:
        body='''ldr x1,[x0]
adr x2,entries
next:
ldrb w0,[x2],#1
cmp w0,#255
b.eq unknown
mov x3,x1
mov x4,x2
compare:
ldrb w5,[x4],#1
ldrb w6,[x3],#1
cbz w5,finish
orr w6,w6,#0x20
cmp w5,w6
b.eq compare
skip:
ldrb w5,[x2],#1
cbnz w5,skip
b next
finish:
cbz w6,done
b skip
unknown:
mov w0,#1
done:
ret
entries:
.byte '''
    else:
        body='''push {r4,r5}
ldr r1,[r0]
adr r2,entries
next:
ldrb r0,[r2],#1
cmp r0,#255
beq unknown
mov r3,r1
mov r12,r2
compare:
ldrb r4,[r12],#1
ldrb r5,[r3],#1
cmp r4,#0
beq finish
orr r5,r5,#0x20
cmp r4,r5
beq compare
skip:
ldrb r4,[r2],#1
cmp r4,#0
bne skip
b next
finish:
cmp r5,#0
beq done
b skip
unknown:
mov r0,#1
done:
pop {r4,r5}
bx lr
entries:
.byte '''
    return body+table


def save64():
    return '\n'.join(['sub sp,sp,#0x120'] +
                     [f'stp x{i},x{i+1},[sp,#{i*8}]' for i in range(0,18,2)] +
                     ['stp x18,x30,[sp,#0x90]'] +
                     [f'stp q{i},q{i+1},[sp,#{0xa0+i*16}]' for i in range(0,8,2)])


def restore64():
    return '\n'.join([f'ldp q{i},q{i+1},[sp,#{0xa0+i*16}]' for i in range(0,8,2)] +
                     ['ldp x18,x30,[sp,#0x90]'] +
                     [f'ldp x{i},x{i+1},[sp,#{i*8}]' for i in range(0,18,2)] +
                     ['add sp,sp,#0x120'])


def gold64(p=None):
    if p is not None and getattr(p,"config",None):
        from fluid_config import desc_overrides
        return desc_overrides(64,p.config)
    # x0 points at the sixth FluidDescription after the native C++ call.
    return '''mov w8,#5
str w8,[x0]
mov w8,#0xbeff
movk w8,#0xff00,lsl #16
''' + '\n'.join(f'stp w8,w8,[x0,#{o}]' for o in range(0x38,0x60,8))


def patch64(p, desc):
    def i(va, old, new, why): p.ins(va, old, new, why)
    static = p.thunk('construct_global_oil', f'''{save64()}
adrp x1,#{desc & ~0xfff}
add x1,x1,#{desc & 0xfff}
add x0,x1,#0x460
add x1,x1,#0xe0
bl 0x3c67ec
adrp x0,#{desc & ~0xfff}
add x0,x0,#{desc & 0xfff}
add x0,x0,#0x460
{gold64(p)}
{restore64()}
adrp x0,#0x132000
b 0x134e54''')
    i(0x134e50, 'adrp x0, #0x132000', f'b {static}', 'copy-construct global description 5, with SharedPtr refcounts')
    i(0x1329bc, 'mov w20, #0x380', 'mov w20,#0x460', 'static destructor visits six descriptions in reverse order')
    refresh = p.thunk('refresh_oil_resources', f'''ldr x21,[x21,#0x2c8]
{save64()}
add x0,x21,#0x460
add x1,x21,#0xe0
bl 0x3c0668
{gold64(p)}
{restore64()}
b 0x3bf1e4''')
    i(0x3bf1e0, 'ldr x21, [x21, #0x2c8]', f'b {refresh}', 'refresh slot 5 from current Water resources through native assignment')
    i(0x3bee00, 'mov w1, #5', 'mov w1,#6', 'construct vector<Fluid> with six live C++ records')
    i(0x3bf2d4, 'cmp x25, #5', 'cmp x25,#6', 'create and initialize six independent FluidParticleSet objects')
    # Oil now keeps the same zero damping as Water on BOTH axes. The original
    # Steam-only damping branch also handles index 5 correctly; leave it intact.
    for va, reg in [(0x3bf2e8,'w0'),(0x3bf2f4,'w2'),(0x3c0bc0,'w0'),(0x3c0bd8,'w2')]:
        i(va, f'mov {reg}, #0xc8', f'mov {reg},#0x120', 'allocate/zero a 6x6 pointer collision table')
    for va, old1, old2, new1, new2 in [
        (0x3c60f8,'add w9, w1, w1, lsl #2','add w9, w9, w2','add w9,w1,w1,lsl #1','add w9,w2,w9,lsl #1'),
        (0x3c29f0,'add w11, w21, w21, lsl #2','add w11, w11, w19','add w11,w21,w21,lsl #1','add w11,w19,w11,lsl #1'),
        (0x3c2a04,'add w10, w19, w19, lsl #2','add w10, w10, w21','add w10,w19,w19,lsl #1','add w10,w21,w10,lsl #1')]:
        i(va,old1,new1,'collision index first half of 6*a+b')
        i(va+4,old2,new2,'collision index second half of 6*a+b')
    i(0x3c3e18,'add w11, w8, w8, lsl #2','add w11,w8,w8,lsl #1','density solver inline collision lookup: 3*a')
    i(0x3c3e40,'add w11, w11, w9','add w11,w9,w11,lsl #1','density solver inline collision lookup: 6*a+b')

    # Per-buffer counts move to newly allocated tail storage; other fields stay put.
    # Original sizeof=0x3d2d8. New count arrays: 0x3d2e0 + 2*6*4,
    # then 0x3d310 + 2*6*4, followed by the v51 sound flag at 0x3d340.
    # New sizeof=0x3d350 (the original fields and render bases stay fixed).
    i(0x406c30,'mov w0, #0xd2d8','mov w0,#0xd350','extend Fluids for 2x6 render counts and per-update Oil sound flag')
    migrate_counts64(p)
    # These four constants are TYPE capacities; 20-byte vertex strides and
    # five-vertex particle geometry are intentionally unchanged.
    i(0x3c08cc,'mov w10, #0x32','mov w10,#0x3c','CPU vertex capacity: 6 types * 2 passes * 5 vertices')
    for va,reg in [(0x3c0950,'w8'),(0x3c0ac8,'w8'),(0x3c570c,'w8'),(0x3c5a54,'w8')]:
        i(va, f'add {reg}, {reg}, {reg}, lsl #2', f'add {reg},{reg},{reg},lsl #1', 'GPU type capacity (3*2 instead of 5) part 1')
        # Following umull used a 20-byte stride. 40 doubles the 3 into 6.
        nxt=next(p.cs.disasm(bytes(p.data[p.offset(va+4):p.offset(va+4)+4]),va+4))
        if nxt.mnemonic != 'umull': raise ValueError('GPU capacity sequence changed')
        # use a thunk to retain vertex stride registers for subsequent GL state.
        old=f'{nxt.mnemonic} {nxt.op_str}'
        operands=nxt.op_str.split(', ')
        dst,src1,src2=operands
        thunk=p.thunk('gpu_capacity_'+hex(va),f'umull {dst},{src1},{src2}\nlsl {dst},{dst},#1\nb {va+8}')
        i(va+4,old,f'b {thunk}','GPU type capacity part 2; preserve 20-byte vertex format')

    # Native world paths that enumerate fluid types, not material/object enums.
    for va,old,new,why in [
        (0x3f77d0,'mov w0, #5','mov w0,#6','source capability flags allocation'),
        (0x3f77dc,'mov w0, #5','mov w0,#6','level fluid presence flags allocation'),
        (0x3f77e8,'mov w0, #5','mov w0,#6','converter capability flags allocation'),
        (0x3fa1b4,'cmp x8, #5','cmp x8,#6','reset six world flag entries'),
        (0x40c528,'cmp x8, #5','cmp x8,#6','converter output capability enumeration'),
        (0x40c928,'cmp w25, #4','cmp w25,#5','accept Oil in metadata fluid-type validity bound'),
        (0x402a7c,'cmp w1, #5','cmp w1,#6','terrain and interactive-object particle collisions'),
        (0x403940,'cmp x20, #5','cmp x20,#6','particle lifetime/freeze pass'),
        (0x41bf4c,'cmp w21, #5','cmp w21,#6','bomb force enumeration'),
        (0x3de684,'cmp x25, #5','cmp x25,#6','GameState diagnostic enumeration'),
        (0x3e1ef4,'cmp x9, #3','cmp x9,#4','hasOrCanProduce all-type flags scan'),
        (0x3e1f64,'cmp x13, #4','cmp x13,#5','hasOrCanProduce converter type scan'),
        (0x3e1ff0,'cmp x13, #0x4b0','cmp x13,#0x5a0','hasOrCanProduce sums six Fluid records')]:
        i(va,old,new,why)
    icon=p.thunk('converter_oil_icon', '''cmp w1,#5
b.ne original
mov w1,#1
original:
cmp w1,#1
b 0x42fce0''')
    i(0x42fcdc,'cmp w1, #1',f'b {icon}','safe converter icon lookup; output list keeps Oil=5')


def migrate_counts64(p):
    roots = ['_ZN12WaterConcept6FluidsC1', '_ZN12WaterConcept6Fluids17_initVertexBuffer',
             '_ZN12WaterConcept6Fluids22renderOffscreenTargets',
             '_ZN12WaterConcept6Fluids27_updateDrawBufferMappedData',
             '_ZN12WaterConcept6Fluids24_updateDrawBufferSubData']
    for name,s in p.symbols.items():
        if not any(name.startswith(r) for r in roots): continue
        va=s['st_value'];off=p.offset(va)
        # Read original instructions, then apply only the two exact field bases.
        for ins in list(p.cs.disasm(bytes(p.data[off:off+s['st_size']]),va)):
            if ins.mnemonic=='mov' and ins.op_str.endswith((', #0xd044', ', #0xd06c')):
                old=ins.mnemonic+' '+ins.op_str
                new=old.replace('#0xd044','#0xd2e0').replace('#0xd06c','#0xd310')
                p.ins(ins.address,old,new,'move per-type render counters to extension tail')
    for va in [0x3bf32c,0x3c0928]:
        p.ins(va,'mov w2, #0x50','mov w2,#0x60','initialize all 24 render count words')
    sites={0x3c4a7c:'w25',0x3c4c94:'w28',0x3c4e1c:'w27',
           0x3c5498:'w10',0x3c54e4:'w9',0x3c555c:'w10',0x3c55a8:'w9',
           0x3c55d8:'w9',0x3c5654:'w22',0x3c5884:'w20',0x3c5938:'w11',0x3c59d0:'w11'}
    for va,r in sites.items():
        p.ins(va,f'mov {r}, #0x14',f'mov {r},#0x18','six count words per buffer (vertex stride remains 20)')
    # renderOffscreenTargets computes a relative start of pass B using -40.
    p.ins(0x3c4e58,'ldur w9, [x9, #-0x28]','ldur w9,[x9,#-0x30]',
          'pass A/B count-array distance is now 48 bytes')


def patch(data, abi, config=None):
    p=ElfPatch(data)
    p.config=config
    if config:p.grow_rx_padding()
    stride=224 if p.bits==64 else 192
    desc=p.reserve_bss(6*stride)
    p.relocate_symbol(DESC,desc,6*stride)
    name='_ZN21WaterConceptConstants17stringToFluidTypeERKSs'
    parser=p.thunk('string_to_fluid_type',parser_source(p.bits, config["name"] if config else "Oil"))
    old=next(p.cs.disasm(data[p.offset(p.symbol(name)):],p.symbol(name)))
    p.ins(p.symbol(name),old.mnemonic+' '+old.op_str,f'b {parser}','Oil -> 5; all original aliases retain IDs')
    if p.bits==64: patch64(p,desc)
    else:
        from patch_oil6_armv7 import patch32
        patch32(p,desc)
    if config:
        from editor_reactions import patch as reactions
        from editor_world import patch as world
        reactions(p)
        world(p)
    else:
        from oil_interactions import patch_oil_interactions
        patch_oil_interactions(p)
    from oil_image_colors import patch_image_colors
    image_mapping=patch_image_colors(p)
    result,changes,source=p.finish()
    source['layout']['image_color_mapping']=image_mapping
    if config:source['layout']['editor_profile']=config
    source['layout'].update(description_table=hex(desc),description_stride=stride,
                            fluid_count=6,oil_id=5,damping_x=0.0,damping_y=0.0,
                            gravity='copied unchanged from Water',
                            physics_dispatch='original integrator for every type; Oil damping equals Water',
                            oil_contact_byte=0x36,
                            oil_movement_budget_byte=0x37,
                            oil_sound_pending_offset=0x3d340 if p.bits==64 else 0x3d260,
                            interaction_rules={'layer_order_bottom_to_top':['Water','Oil','ContaminatedWater'],
                                               'Steam':'passes through Oil',
                                               'Lava':'retained; touching Oil particles become Steam and are consumed',
                                               'Mud':'no Oil conversion; pause natural drying while in contact'},
                            separation='post-integration bounded local kinematic exchanges for inverted pairs',
                            oil_sound='native Water-to-ContaminatedWater timer channel 3')
    if config:
        source["layout"].update(gravity="profile gravity multiplier on native coefficient", damping_x=config["damping"],damping_y=config["damping"],physics_dispatch="native integrator; configured damping",interaction_rules=config["pairs"],separation="fixed Water/custom/Poison ordering" if config["layering"] else "disabled")
    return result,changes,source


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('input',type=Path);ap.add_argument('output',type=Path)
    ap.add_argument('--abi',required=True,choices=['arm64-v8a','armeabi-v7a']);a=ap.parse_args()
    data,changes,source=patch(a.input.read_bytes(),a.abi)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_bytes(data)
    a.output.with_suffix('.patch.json').write_text(json.dumps(dict(changes=changes,source=source),indent=2),encoding='utf-8')
    print(a.abi,'Oil=5 build emitted;',len(changes),'sites; game execution not performed')
