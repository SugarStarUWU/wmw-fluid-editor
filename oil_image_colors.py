"""Extend only PNG fluid seeding; do not enlarge the terrain material enum.

Gold enters the existing Water sampling path (grid x%3 == y%3). At the
addParticle call site it selects Oil=5 and reads Oil's own description.
Other pixels continue through the unmodified thirteen-color classifier.
"""

def patch_image_colors(p):
    from fluid_config import rgba_value
    rgb=(rgba_value(p.config['png_color']) & 0xffffff) if getattr(p,'config',None) else 0xbeff
    rgb64=f'mov w10,#{rgb&65535}\nmovk w10,#{rgb>>16},lsl #16'
    rgb32=f'movw lr,#{rgb&65535}\nmovt lr,#{rgb>>16}'
    if p.bits == 64:
        color=p.thunk('png_fluid_color_dispatch', '''ldr w9,[sp,#0x78]
and w9,w9,#0xffffff
mov w10,#0xbeff
cmp w9,w10
b.ne purple
b 0x40724c
purple:
mov w10,#0x1927
movk w10,#0x87,lsl #16
cmp w9,w10
b.ne original
mov w9,#8
str w9,[sp,#0x90]
b 0x406f64
original:
bl 0x11f9c0
b 0x406f64'''.replace('mov w10,#0xbeff',rgb64))
        p.ins(0x406f60,'bl #0x11f9c0',f'b {color}',
              'PNG RGB FFBE00 -> Oil seeding; 271987 -> poison palette entry 8')
        spawn=p.thunk('png_oil_particle_type', '''mov w1,#1
ldr w9,[sp,#0x78]
and w9,w9,#0xffffff
mov w10,#0xbeff
cmp w9,w10
b.ne done
mov w1,#5
ldr s8,[x22,#0x4e8]
ldr s1,[x22,#0x524]
done:
b 0x4072b4'''.replace('mov w10,#0xbeff',rgb64))
        p.ins(0x4072b0,'mov w1, #1',f'b {spawn}',
              'PNG Oil uses native fluid 5 and Oil description mass/bounce')
        sites={'classification':'0x406f60','sampling':'0x40724c','fluid_argument':'0x4072b0'}
    else:
        color=p.thunk('png_fluid_color_dispatch', '''ldr r12,[sp,#0x64]
bic r12,r12,#0xff000000
movw lr,#0xbeff
cmp r12,lr
bne purple
mov r6,#0
b 0x497488
purple:
movw lr,#0x1927
movt lr,#0x87
cmp r12,lr
bne original
mov r12,#8
str r12,[sp,#0x70]
b 0x4972c0
original:
bl 0xdeb80
b 0x4972c0'''.replace('movw lr,#0xbeff',rgb32))
        p.ins(0x4972bc,'bl #0xdeb80',f'b {color}',
              'PNG RGB FFBE00 -> Oil seeding; 271987 -> poison palette entry 8')
        spawn=p.thunk('png_oil_particle_type', '''mov r1,#1
ldr r12,[sp,#0x64]
bic r12,r12,#0xff000000
movw lr,#0xbeff
cmp r12,lr
bne done
mov r1,#5
ldr lr,[sp,#0x18]
add lr,lr,#0x300
ldr r2,[lr,#0x12c]
vldr s0,[lr,#0x168]
done:
b 0x4974f8'''.replace('movw lr,#0xbeff',rgb32))
        p.ins(0x4974f4,'mov r1, #1',f'b {spawn}',
              'PNG Oil uses native fluid 5 and Oil description mass/bounce')
        sites={'classification':'0x4972bc','sampling':'0x497488','fluid_argument':'0x4974f4'}
    return {'Oil':{'rgb':p.config['png_color'] if getattr(p,'config',None) else '#FFBE00','fluid_id':5},
            'Water':{'rgb':'#2B21FE','fluid_id':1},
            'ContaminatedWater':{'rgb':'#8B1987','extra_rgb':'#271987','fluid_id':3},
            'scope':'World::createGridFromFileDataCallback, all PNG levels',
            'terrain_material_count':13,'sampling':'original grid x%3 == y%3',
            'particle_parameters':'own FluidDescription mass/bounce',
            'hook_sites_va':sites,'runtime':'not run'}
