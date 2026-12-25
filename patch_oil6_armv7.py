"""ARM EABI port of the six-fluid patch; all hook sites are ARM-state code."""
from elf_patch import align


class Asm32:
    def __init__(self,p):
        self.p=p;self.va=p.code_va+align(len(p.code));self.lines=[]
    def emit(self,text):
        self.lines.append(text)
    def address(self,reg,target):
        prefix='\n'.join(self.lines)
        pos=self.va+(len(self.p.asm(self.va,prefix)) if prefix else 0)
        delta=(target-(pos+16))&0xffffffff
        self.emit(f'movw {reg},#{delta&0xffff}\nmovt {reg},#{delta>>16}\nadd {reg},pc,{reg}')
    def source(self):return '\n'.join(self.lines)


def gold32(p=None):
    if p is not None and getattr(p,"config",None):
        from fluid_config import desc_overrides
        return desc_overrides(32,p.config)
    return '''mov r2,#5
str r2,[r0]
movw r12,#0xbeff
movt r12,#0xff00
'''+'\n'.join(f'str r12,[r0,#{o}]' for o in range(0x1c,0x44,4))


def patch32(p,desc):
    def i(va,old,new,why):p.ins(va,old,new,why)
    a=Asm32(p)
    a.emit('push {r0-r5,r12,lr}\nvpush {d0-d7}')
    a.address('r4',desc)
    a.emit(f'add r0,r4,#0x3c0\nadd r1,r4,#0xc0\nbl {p.symbol("_ZN21WaterConceptConstants16FluidDescriptionC2ERKS0_")}')
    a.emit('add r0,r4,#0x3c0\n'+gold32(p))
    # The displaced load is a PC-relative literal containing the destructor's
    # relative address. Reload its VALUE, leaving the original add-PC intact.
    literal=int.from_bytes(p.data[p.offset(0xf8cf8):p.offset(0xf8cf8)+4],'little')
    a.emit(f'vpop {{d0-d7}}\npop {{r0-r5,r12,lr}}\nmovw r0,#{literal&0xffff}\nmovt r0,#{literal>>16}\nb 0xf7d00')
    thunk=p.thunk('construct_global_oil',a.source())
    i(0xf7cfc,'ldr r0, [pc, #0xff4]',f'b {thunk}','native copy construction of sixth global description before atexit registration')
    i(0xf485c,'mov r5, #0x300','mov r5,#0x3c0','static description destructor visits all six records')
    a=Asm32(p)
    a.emit('push {r0-r4,r6,r12,lr}\nvpush {d0-d7}')
    a.address('r5',desc)
    a.emit(f'add r0,r5,#0x3c0\nadd r1,r5,#0xc0\nbl {p.symbol("_ZN21WaterConceptConstants16FluidDescriptionaSERKS0_")}')
    a.emit('add r0,r5,#0x3c0\n'+gold32(p))
    a.emit('vpop {d0-d7}\npop {r0-r4,r6,r12,lr}\nb 0x4489dc')
    thunk=p.thunk('refresh_oil_resources',a.source())
    i(0x4489d8,'ldr r5, [pc, r0]',f'b {thunk}','slot 5 refresh through native SharedPtr-aware copy assignment')
    i(0x448658,'mov r1, #5','mov r1,#6','six vector<Fluid> records')
    i(0x448af0,'cmp r7, #5','cmp r7,#6','six independently owned FluidParticleSet objects')
    # Keep the original Steam-only branch. Oil, like Water, has zero damping.
    for va,r in [(0x448b04,'r0'),(0x448b14,'r1'),(0x4493ec,'r0'),(0x449400,'r1')]:
        i(va,f'mov {r}, #0x64',f'mov {r},#0x90','allocate/zero all 36 collision pointers')
    for va,old,new in [
        (0x44ec3c,'add r1, r1, r1, lsl #2','add r1,r1,r1,lsl #1'),
        (0x44ec44,'add r1, r1, r2','add r1,r2,r1,lsl #1'),
        (0x44b1f8,'add r0, r5, r5, lsl #2','add r0,r5,r5,lsl #1'),
        (0x44b200,'add r0, r0, r4','add r0,r4,r0,lsl #1'),
        (0x44b210,'add r0, r4, r4, lsl #2','add r0,r4,r4,lsl #1'),
        (0x44b214,'add r0, r0, r5','add r0,r5,r0,lsl #1')]:
        i(va,old,new,'collision read/symmetric write uses 6*a+b')
    i(0x44c780,'add r3, r0, r0, lsl #2','add r3,r0,r0,lsl #1','density solver inline collision lookup: 3*a')
    i(0x44c7b0,'add r3, r3, r7','add r3,r7,r3,lsl #1','density solver inline collision lookup: 6*a+b')
    i(0x496e9c,'movw r0, #0xd200','movw r0,#0xd270','Fluids allocation includes render counts and Oil sound flag')
    migrate_counts32(p)
    for va,r,old,new in [(0x4490ec,'r0',0x32,0x3c),(0x449128,'r1',0x3e8,0x4b0),
                          (0x449160,'r1',0x64,0x78),(0x4492d0,'r1',0x64,0x78),
                          (0x44e230,'r1',0x64,0x78),(0x44e5a0,'r1',0x64,0x78)]:
        i(va,f'mov {r}, #{old:#x}',f'mov {r},#{new}', 'CPU/GPU vertex capacity for six types; preserve particle geometry')
    for va,old,new,why in [
        (0x4858e0,'mov r0, #5','mov r0,#6','source capability flags allocation'),
        (0x4858ec,'mov r0, #5','mov r0,#6','fluid presence flags allocation'),
        (0x4858f8,'mov r0, #5','mov r0,#6','converter capability flags allocation'),
        (0x488b94,'cmp r6, #5','cmp r6,#6','reset all six world flags'),
        (0x49d80c,'cmp r3, #5','cmp r3,#6','enumerate converter outputs'),
        (0x49dd80,'cmp r8, #4','cmp r8,#5','accept Oil in metadata fluid-type validity bound'),
        (0x492338,'cmp r1, #5','cmp r1,#6','terrain/interactive object collisions for type 5'),
        (0x493398,'cmp r5, #5','cmp r5,#6','particle lifetime/freeze enumeration'),
        (0x4ae220,'cmp sb, #5','cmp r9,#6','bomb force enumeration'),
        (0x469e1c,'cmp r6, #5','cmp r6,#6','GameState diagnostic enumeration'),
        (0x46cb8c,'cmp r3, #3','cmp r3,#4','hasOrCanProduce all-type flag scan'),
        (0x46cc00,'cmp r4, #4','cmp r4,#5','hasOrCanProduce converter scan'),
        (0x46cc8c,'cmp r0, #0x3e8','cmp r0,#0x4b0','hasOrCanProduce sums six Fluid records')]:
        i(va,old,new,why)
    # Only the converter's DISPLAY helper aliases Oil to Water's existing icon;
    # its output list keeps ID 5, so particle creation/conversion keeps Oil.
    thunk=p.thunk('converter_oil_icon', '''cmp r2,#5
moveq r2,#1
cmp r2,#1
b 0x4c408c''')
    i(0x4c4088,'cmp r2, #1',f'b {thunk}','safe converter icon lookup for Oil; native fluid identity remains 5')


def migrate_counts32(p):
    # sizeof(Fluids) grows 0x3d200 -> 0x3d260. The old embedded 2x5
    # counters at 0x3cfcc/0x3cff4 move to 0x3d200/0x3d230.
    pairs=[
        (0x448b38,'r0','r7',0x3cc,0x448b40,'r0'),
        (0x449140,'r0','sb',0x3cc,0x449148,'r0'),
        (0x44d4d4,'r1','r7',0x3cc,0x44d4dc,'r6'),
        (0x44d6f8,'r0','r7',0x3cc,0x44d700,'r5'),
        (0x44d8a4,'r0','r7',0x3cc,0x44d8ac,'r0'),
        (0x44d8b4,'r0','r7',0x3f4,0x44d8bc,'r6'),
        (0x44deb8,'r0','r1',0x3f4,0x44debc,'r0'),
        (0x44dec4,'r0','r1',0x3cc,0x44dec8,'r0'),
        (0x44e298,'r0','r7',0x3f4,0x44e2a0,'r0'),
        (0x44e2a8,'r0','r7',0x3cc,0x44e2b0,'r0')]
    for va,r,base,off,va2,dst in pairs:
        new=0x200 if off==0x3cc else 0x230
        p.ins(va,f'add {r}, {base}, #{off:#x}',f'add {r},{base},#{new}', 'render count array moves to object tail')
        p.ins(va2,f'add {dst}, {r}, #0x3cc00',f'add {dst},{r},#0x3d000','render count array high offset')
    for va in [0x448b3c,0x449144]:
        p.ins(va,'mov r1, #0x50','mov r1,#0x60','initialize both 2x6 count arrays')
    # Each pair changes 5*buffer*4 to 3*buffer*8 (24-byte row).
    pairs=[(0x44d514,'r1','r1','r6'),(0x44d548,'r0','r0','r6'),
           (0x44d730,'r1','r1','r5'),(0x44d764,'r0','r0','r5'),
           (0x44d8e8,'r1','r1','r6'),(0x44d930,'r0','r0','r6'),
           (0x44df6c,'r2','r2','r7'),(0x44dfd0,'r1','r1','r7'),
           (0x44e064,'r2','r2','r7'),(0x44e0d4,'r0','r1','r7'),
           (0x44e0ec,'r0','r0','r2'),(0x44e104,'r0','r0','r1'),
           (0x44e15c,'r1','r1','r6'),(0x44e1c0,'r0','r1','r6'),
           (0x44e3b0,'r1','r1','r3'),(0x44e490,'r0','r0','r1'),
           (0x44e4a4,'r0','r0','r1'),(0x44e544,'r1','r1','r2')]
    for va,dst,src,base in pairs:
        p.ins(va,f'add {dst}, {src}, {src}, lsl #2',f'add {dst},{src},{src},lsl #1','six count words per buffer, part 1')
        dst2='r2' if va==0x44d8e8 else dst
        p.ins(va+4,f'add {dst2}, {base}, {dst}, lsl #2',f'add {dst2},{base},{dst},lsl #3','six count words per buffer, part 2')
    p.ins(0x44d914,'add r1, r2, r1, lsl #2','add r1,r2,r1,lsl #3','reuse 3*buffer index for pass A count')
