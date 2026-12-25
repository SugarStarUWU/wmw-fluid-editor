"""v51 native Oil contact, consumption, mud protection and reaction audio.

0x34/0x35 are native bools. 0x36 is per-tick contact, 0x37 is a one-move budget
for local layering. Both are original alignment padding before history +0x38.
Creation and density reset initialize both; no external pointer registry.

For mixed pairs Oil=5 is the second particle. Lava marks the OIL particle,
which is converted once to Steam after native callbacks; Lava is untouched.
World's existing Water->Poison sizzle timer (channel 3) is refreshed only when
an Oil->Steam conversion succeeds. Original mute, loop and resource code runs.
"""

CONTACT = 0x36
MOVED = 0x37
SOUND_PENDING = {64:0x3d340,32:0x3d260}


def patch_oil_interactions(p):
    if p.bits == 64:
        p.grow_rx_padding()
        patch64(p)
    else:
        patch32(p)
    from oil_layering import patch_layering
    patch_layering(p)


def patch64(p):
    for va in [0x3c2568,0x3c279c]:
        p.ins(va,'strh w11, [x8, #0x34]','str w11,[x8,#0x34]',
              'retain both native bools and initialize transient padding bytes on creation')

    reset = p.thunk('oil_reset_sound_pending', '''mov w8,#0xd340
movk w8,#3,lsl #16
str wzr,[x19,x8]
mov x0,x19
b 0x3c3398''')
    p.ins(0x3c3394,'mov x0, x19',f'b {reset}',
          'initialize per-instance sound event before every density/contact update')
    clear=p.thunk('oil_clear_frame_contact', '''sturh wzr,[x14,#-0x42]
str xzr,[x14],#0x90
b 0x3c39c0''')
    p.ins(0x3c39bc,'str xzr, [x14], #0x90',f'b {clear}',
          'clear contact +0x36 and movement budget +0x37 every density pass')

    pair=p.thunk('oil_pair_rules', '''cmp w20,#5
b.ne normal
cbz w24,steam
cmp w24,#2
b.eq contact
cmp w24,#4
b.ne normal
contact:
ldr x8,[sp,#0xc8]
ldr s0,[x8]
fcmp s13,s0
b.ge normal
mov x8,x14
cmp w24,#4
b.ne mark
mov w9,#0x90
madd x8,x19,x9,x27
mark:
mov w9,#1
strb w9,[x8,#0x36]
normal:
ldur x8,[x29,#-0xd0]
b 0x3c3c9c
steam:
mov x25,x26
mov w26,#0xf0
b 0x3c3f80''')
    p.ins(0x3c3c98,'ldur x8, [x29, #-0xd0]',f'b {pair}',
          'Steam passes through Oil; Mud pauses drying; Lava marks neighboring Oil for consumption')

    thermal=p.thunk('oil_skip_implicit_thermal_reaction', '''cmp w9,#5
b.eq oil
cbz w8,old_steam
b 0x3c3ea8
old_steam:
b 0x3c3ea0
oil:
b 0x3c3f7c''')
    p.ins(0x3c3e9c,'cbnz w8, #0x3c3ea8',f'b {thermal}',
          'keep original non-Oil heat rules; prevent Oil from indirectly converting Lava')
    dry=p.thunk('oil_preserve_mud_dryness', '''cmp x9,#2
b.ne original
ldrb w0,[x17,#0x36]
cbz w0,original
b 0x3c4438
original:
ldr s2,[x15]
b 0x3c4424''')
    p.ins(0x3c4420,'ldr s2, [x15]',f'b {dry}',
          'pause natural drying only for Mud particles touching Oil this tick')

    consume=p.thunk('oil_consumed_to_steam_after_collisions', '''stp x19,x20,[sp,#-0x40]!
stp x21,x30,[sp,#0x10]
mov x19,x0
bl 0x1168f0
ldr x8,[x19]
ldr x20,[x8,#0x590]
mov w21,#0
next:
ldr w8,[x20,#0x2c]
cbz w8,done
ldr w8,[x20,#0x28]
cmp w21,w8
b.hi done
ldr x8,[x20]
mov w9,#0x90
umaddl x8,w21,w9,x8
ldrb w10,[x8,#0x34]
cbz w10,advance
ldrb w9,[x8,#0x36]
cbz w9,advance
ldr x9,[x19]
ldr x9,[x9,#0xe0]
ldp w11,w12,[x9,#0x2c]
cmp w11,w12
b.hs done
strb wzr,[x8,#0x36]
mov w8,#5
stp w8,w21,[sp,#0x20]
str w10,[sp,#0x28]
mov x0,x19
mov w1,#0
add x2,sp,#0x20
bl 0x126680
tbnz w0,#31,advance
mov w8,#0xd340
movk w8,#3,lsl #16
mov w9,#1
str w9,[x19,x8]
advance:
add w21,w21,#1
b next
done:
ldp x21,x30,[sp,#0x10]
ldp x19,x20,[sp],#0x40
ret''')
    p.ins(0x3c33d4,'bl #0x1168f0',f'bl {consume}',
          'consume only each Lava-contact Oil particle; keep Lava; request sound on successful Steam creation')

    sound=p.thunk('oil_refresh_native_sizzle', '''stp x19,x30,[sp,#-0x10]!
bl 0x115c70
ldr x8,[x19,#0x488]
mov w9,#0xd340
movk w9,#3,lsl #16
ldr w8,[x8,x9]
cbz w8,done
ldr x8,[x19,#0x7e8]
ldr x9,[x19,#0x7f0]
sub x9,x9,x8
cmp x9,#0x10
b.lo done
mov w9,#0x3f400000
str w9,[x8,#0xc]
done:
ldp x19,x30,[sp],#0x10
ret''')
    p.ins(0x3fe714,'bl #0x115c70',f'bl {sound}',
          'refresh native Water-to-Poison sizzle channel 3 for 0.75s when Oil is consumed')


def patch32(p):
    for va in [0x44ade0,0x44b038]:
        p.ins(va,'strh r1, [r0, #0x34]','str r1,[r0,#0x34]',
              'retain both native bools and initialize transient padding bytes on creation')
    reset=p.thunk('oil_reset_sound_pending', '''movw r0,#0xd260
movt r0,#3
mov r1,#0
str r1,[r4,r0]
mov r0,r4
b 0x44bc3c''')
    p.ins(0x44bc38,'mov r0, r4',f'b {reset}',
          'initialize per-instance sound event before every density/contact update')
    clear=p.thunk('oil_clear_frame_contact', '''strh r2,[r6,#-0x42]
str r2,[r6]
b 0x44c238''')
    p.ins(0x44c234,'str r2, [r6]',f'b {clear}',
          'clear contact +0x36 and movement budget +0x37 every density pass')

    pair=p.thunk('oil_pair_rules', '''ldr r0,[r5]
cmp r0,#5
bne normal
cmp r12,#0
beq steam
cmp r12,#2
beq contact
cmp r12,#4
bne normal
contact:
ldr r0,[sp,#0x80]
vldr s0,[r0]
vcmpe.f32 s28,s0
vmrs apsr_nzcv,fpscr
bge normal
cmp r12,#4
moveq r1,r8
movne r1,r4
mov r0,#1
strb r0,[r1,#0x36]
normal:
ldr r0,[sp,#0x9c]
b 0x44c5b8
steam:
ldr r10,[sp,#0x84]
ldr r6,[sp,#0x98]
b 0x44c8f4''')
    p.ins(0x44c5b4,'ldr r0, [sp, #0x9c]',f'b {pair}',
          'Steam passes through Oil; Mud pauses drying; Lava marks neighboring Oil for consumption')

    thermal=p.thunk('oil_skip_implicit_thermal_reaction', '''cmp r7,#5
beq oil
cmp r0,#0
bne original
b 0x44c81c
original:
b 0x44c824
oil:
b 0x44c8f4''')
    p.ins(0x44c814,'cmp r0, #0',f'b {thermal}',
          'keep original non-Oil heat rules; prevent Oil from indirectly converting Lava')
    dry=p.thunk('oil_preserve_mud_dryness', '''cmp r1,#2
bne original
ldrb r6,[r4,#-0x4e]
cmp r6,#0
bne skip
original:
vldr s4,[r2]
b 0x44ce20
skip:
b 0x44ce3c''')
    p.ins(0x44ce1c,'vldr s4, [r2]',f'b {dry}',
          'pause natural drying only for Mud particles touching Oil this tick')

    consume=p.thunk('oil_consumed_to_steam_after_collisions', '''push {r4-r8,lr}
sub sp,sp,#0x10
mov r4,r0
bl 0xddaa0
ldr r0,[r4]
ldr r5,[r0,#0x4a8]
mov r6,#0
next:
ldr r0,[r5,#0x18]
cmp r0,#0
beq done
ldr r0,[r5,#0x14]
cmp r6,r0
bhi done
ldr r7,[r5]
add r0,r6,r6,lsl #3
add r7,r7,r0,lsl #4
ldrb r8,[r7,#0x34]
cmp r8,#0
beq advance
ldrb r0,[r7,#0x36]
cmp r0,#0
beq advance
ldr r0,[r4]
ldr r0,[r0,#0xc0]
ldr r1,[r0,#0x18]
ldr r0,[r0,#0x1c]
cmp r1,r0
bhs done
mov r0,#0
strb r0,[r7,#0x36]
mov r0,#5
str r0,[sp]
str r6,[sp,#4]
str r8,[sp,#8]
mov r0,r4
mov r1,#0
mov r2,sp
bl 0xddac4
cmp r0,#0
blt advance
movw r0,#0xd260
movt r0,#3
mov r1,#1
str r1,[r4,r0]
advance:
add r6,r6,#1
b next
done:
add sp,sp,#0x10
pop {r4-r8,pc}''')
    p.ins(0x44bc7c,'bl #0xddaa0',f'bl {consume}',
          'consume only each Lava-contact Oil particle; keep Lava; request sound on successful Steam creation')

    sound=p.thunk('oil_refresh_native_sizzle', '''push {r4,lr}
bl 0xde910
ldr r0,[r10,#0x3c8]
movw r1,#0xd260
movt r1,#3
ldr r0,[r0,r1]
cmp r0,#0
beq done
ldr r0,[r10,#0x5d0]
ldr r1,[r10,#0x5d4]
sub r1,r1,r0
cmp r1,#0x10
blo done
mov r1,#0x3f400000
str r1,[r0,#0xc]
done:
pop {r4,pc}''')
    p.ins(0x48d980,'bl #0xde910',f'bl {sound}',
          'refresh native Water-to-Poison sizzle channel 3 for 0.75s when Oil is consumed')
