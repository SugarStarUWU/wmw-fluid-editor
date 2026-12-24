"""HISTORICAL v48-v50 implementation; no longer used by the v51 builder.

Route only native Fluid index 5 through a Water-like vertical integrator.

The original updateParticles remains untouched. Its instruction-for-instruction
clone changes only the vertical velocity damping term. Gravity, forces, dt,
active flags, callbacks, stack checks and native particle layout are retained.
No global pointer registry, extra particle fields or magic damping comparison.
"""
import re
import struct

NAME = '_ZN7Walaber16FluidParticleSet15updateParticlesEf'


def patch_oil_physics(p):
    symbol = p.symbols[NAME]
    start = symbol['st_value']
    end = start + symbol['st_size']
    offset = p.offset(start)
    instructions = list(p.cs.disasm(bytes(p.data[offset:offset+symbol['st_size']]), start))
    if p.bits == 64:
        lines = []
        changed = 0
        for ins in instructions:
            lines += [f'orig_{ins.address:x}:', relocate_local_branch(ins, start, end)]
            if ins.address == 0x351520:
                assert ins.mnemonic+' '+ins.op_str == 'fmul v4.2s, v6.2s, v4.s[0]'
                lines.append('mov v4.s[1],v6.s[1]')
                changed += 1
        assert changed == 1
        clone = p.thunk('oil_vertical_integrator', '\n'.join(lines))
        dispatch = p.thunk('integrate_by_fluid_identity', f'''cmp x21,#5
b.eq oil
b 0x11de40
oil:
b {clone}''')
        p.ins(0x3c3444, 'bl #0x11de40', f'bl {dispatch}',
              'Fluid vector index 5 uses vertical damping 0; original types call original integrator')
    else:
        from patch_oil6_armv7 import Asm32
        a = Asm32(p)
        # The two original literals encode GOT offsets relative to original PCs.
        # Reconstruct their GOT-cell addresses, then emit new ASLR-safe addresses.
        def word(va): return struct.unpack_from('<I',p.data,p.offset(va))[0]
        targets = {0x3cad38: (0x3cad40+word(0x3cae48)) & 0xffffffff,
                   0x3cae30: (0x3cae38+word(0x3cae4c)) & 0xffffffff}
        changed = 0
        for ins in instructions:
            if ins.address >= 0x3cae48: break  # original literal pool, not code
            a.emit(f'orig_{ins.address:x}:')
            if ins.address in (0x3cad2c,0x3cae28):
                a.emit('nop')
            elif ins.address in targets:
                reg = 'r1' if ins.address == 0x3cad38 else 'r0'
                a.address(reg,targets[ins.address])
                a.emit(f'ldr {reg},[{reg}]')
            elif ins.address == 0x3cadc4:
                assert ins.mnemonic+' '+ins.op_str == 'vmla.f32 s10, s12, s1'
                a.emit('vadd.f32 s10,s10,s12')
                changed += 1
            else:
                a.emit(relocate_local_branch(ins,start,0x3cae48))
        assert changed == 1
        clone = p.thunk('oil_vertical_integrator',a.source())
        dispatch = p.thunk('integrate_by_fluid_identity',f'''cmp r5,#5
beq oil
b 0xddaac
oil:
b {clone}''')
        p.ins(0x44bce0,'bl #0xddaac',f'bl {dispatch}',
              'Fluid vector index 5 uses vertical damping 0; original types call original integrator')


def relocate_local_branch(ins,start,end):
    source = ins.mnemonic+' '+ins.op_str
    if ins.mnemonic in ('bl','b','beq','bne','blo','bhs','bhi','bls') or ins.mnemonic.startswith('b.') or ins.mnemonic in ('cbz','cbnz','tbz','tbnz'):
        match = re.search(r'#(0x[0-9a-f]+)$',source)
        if match and start <= int(match[1],16) < end:
            source = source[:match.start()] + f'orig_{int(match[1],16):x}'
    return source
