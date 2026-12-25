"""Historical v48-v50 local function check; not applicable to v51.

This does not execute Android, render a frame, or validate complete gameplay.
Unicorn is optional and is not required by the APK build.
"""
import argparse, io, json, struct, zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_S0, UC_ARM64_REG_SP, UC_ARM64_REG_LR, UC_ARM64_REG_CPACR_EL1


def check(apk):
    records = json.loads(apk.with_suffix('.build.json').read_text(encoding='utf-8'))
    if records.get('version_code',0) >= 51:
        raise SystemExit('Not applicable: v51 uses the original integrator and has no cloned Oil integrator.')
    result = {}
    with zipfile.ZipFile(apk) as z:
        for abi, details in records['native'].items():
            data = z.read('lib/'+abi+'/libwmw.so')
            elf = ELFFile(io.BytesIO(data)); is64 = elf.elfclass == 64
            uc = Uc(UC_ARCH_ARM64 if is64 else UC_ARCH_ARM, UC_MODE_ARM)
            uc.mem_map(0,0x1000000)
            for seg in elf.iter_segments():
                if seg['p_type'] == 'PT_LOAD': uc.mem_write(seg['p_vaddr'],seg.data())
            ps,particle,stack,done = 0x900000,0x901000,0xa00000,0xb00000
            uc.mem_write(ps, struct.pack('<Q' if is64 else '<I',particle))
            uc.mem_write(ps+(0x34 if is64 else 0x20),struct.pack('<f',0.2))
            uc.mem_write(particle,struct.pack('<ffff',10,20,9,18))
            uc.mem_write(particle+0x18,struct.pack('<ff',3,-10))
            uc.mem_write(particle+0x2c,struct.pack('<f',1))
            uc.mem_write(particle+0x34,b'\1')
            dt = struct.unpack('<I',struct.pack('<f',0.1))[0]
            if is64:
                uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
                uc.reg_write(UC_ARM64_REG_X0,ps); uc.reg_write(UC_ARM64_REG_S0,dt)
                uc.reg_write(UC_ARM64_REG_SP,stack); uc.reg_write(UC_ARM64_REG_LR,done)
            else:
                uc.reg_write(UC_ARM_REG_C1_C0_2,uc.reg_read(UC_ARM_REG_C1_C0_2)|(0xf<<20))
                uc.reg_write(UC_ARM_REG_FPEXC,1<<30)
                uc.reg_write(UC_ARM_REG_R0,ps); uc.reg_write(UC_ARM_REG_R1,dt)
                uc.reg_write(UC_ARM_REG_SP,stack); uc.reg_write(UC_ARM_REG_LR,done)
            entry = int(details['source']['thunks']['oil_vertical_integrator']['va'],16)
            uc.emu_start(entry,done,count=300)
            actual = struct.unpack('<ff',uc.mem_read(particle,8))
            velocity = struct.unpack('<ff',uc.mem_read(particle+0x10,8))
            assert abs(actual[0]-10.83)<0.0001 and abs(actual[1]-21.9)<0.0001,actual
            assert abs(velocity[0]-8.3)<0.001 and abs(velocity[1]-19)<0.001,velocity
            result[abi] = dict(status='PASS',scope='single new cloned integrator, synthetic one-particle state',
                               position=actual,velocity=velocity,android=False,gameplay=False)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('apk',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args();result=check(args.apk)
    if args.output: args.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
