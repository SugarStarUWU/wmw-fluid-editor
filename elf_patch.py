"""Address-mapped ELF editor. Original code/data addresses remain fixed.

Fluid Studio relocates dynamic strings into the file-backed RW extension and
uses their former RX space for code. Legacy single-fluid padding remains
available. No added LOAD segments, executable RW overlay or runtime mprotect.
"""
import io
import re
import struct
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM64, CS_ARCH_ARM, CS_MODE_ARM
from keystone import Ks, KS_ARCH_ARM64, KS_ARCH_ARM, KS_MODE_LITTLE_ENDIAN, KS_MODE_ARM


def align(n, a=16):
    return (n + a - 1) & -a


class ElfPatch:
    def __init__(self, data):
        self.elf = ELFFile(io.BytesIO(data))
        self.bits = self.elf.elfclass
        self.data = bytearray(data)
        self.cs = Cs(CS_ARCH_ARM64 if self.bits == 64 else CS_ARCH_ARM, CS_MODE_ARM)
        self.ks = Ks(KS_ARCH_ARM64 if self.bits == 64 else KS_ARCH_ARM,
                     KS_MODE_LITTLE_ENDIAN if self.bits == 64 else KS_MODE_ARM)
        self.changes = []
        self.sources = {}
        self.symbols = {s.name: s for s in self.elf.get_section_by_name('.dynsym').iter_symbols()}
        self.rw_index, self.rw = next((i, s) for i, s in enumerate(self.elf.iter_segments())
                                      if s['p_type'] == 'PT_LOAD' and s['p_flags'] == 6)
        self.bss_end = self.rw['p_vaddr'] + self.rw['p_memsz']
        self.extra_bss = align(self.bss_end)
        self.bss_cursor = self.extra_bss
        self.rx_index, self.rx = next((i, s) for i, s in enumerate(self.elf.iter_segments())
                                      if s['p_type'] == 'PT_LOAD' and s['p_flags'] == 5)
        assert self.rx['p_filesz'] == self.rx['p_memsz']
        self.code_offset = align(self.rx['p_offset'] + self.rx['p_filesz'])
        self.code_va = self.rx['p_vaddr'] + self.code_offset - self.rx['p_offset']
        following_offsets = [s['p_offset'] for s in self.elf.iter_segments()
                             if s['p_filesz'] and s['p_offset'] >= self.code_offset]
        following_offsets += [s['sh_offset'] for s in self.elf.iter_sections()
                              if s['sh_type'] != 'SHT_NOBITS' and s['sh_size']
                              and s['sh_offset'] >= self.code_offset]
        self.code_limit = min(following_offsets)
        self.code_capacity = self.code_limit - self.code_offset
        if any(data[self.code_offset:self.code_limit]):
            raise ValueError('RX extension padding is not zero-filled')
        self.code = bytearray()
        self.tail_shift = 0
        self.tail_arena = False
        self.metadata_arena = False

    def enable_metadata_arena(self):
        """Move only .dynstr, whose consumers all use DT_STRTAB + offsets.

        Its old bytes are inside the ORIGINAL executable PT_LOAD. Reuse that
        space for code without adding/overlapping load segments. Relocated
        strings follow the zero-filled original and extension BSS in RW.
        Existing code, data, relocations and exception-table VAs stay fixed.
        """
        if self.code or self.tail_shift:
            raise ValueError('Select the metadata arena before emitting code')
        section=self.elf.get_section_by_name('.dynstr')
        if not section or section['sh_flags']&4:
            raise ValueError('Expected a non-code dynamic string table')
        self.dynstr_bytes=section.data()
        self.dynstr_section=section
        self.code_offset=align(section['sh_offset'])
        self.code_va=section['sh_addr']+self.code_offset-section['sh_offset']
        self.code_limit=section['sh_offset']+section['sh_size']
        self.code_capacity=self.code_limit-self.code_offset
        if self.code_va+self.code_capacity>self.rx['p_vaddr']+self.rx['p_filesz']:
            raise ValueError('Dynamic strings must be wholly inside original RX')
        self.metadata_arena=True

    def grow_rx_padding(self):
        """Move the file-backed RW tail by its alignment; keep every ELF VA.

        This makes the existing virtual hole usable as RX file padding. Only
        file offsets move: PHDR offsets, section offsets and e_shoff are fixed
        in finish(). No additional executable PT_LOAD is introduced.
        """
        if self.tail_shift: return
        pivot = self.rw['p_offset']
        if self.code_limit != pivot or self.elf['e_phoff'] >= pivot:
            raise ValueError('RW file-tail migration requires this baseline layout')
        if self.elf['e_shoff'] < pivot:
            raise ValueError('unexpected section-header placement')
        self.tail_shift = self.rw['p_align']
        # Keep RX and RW apart even at the library's maximum alignment.
        va_limit = self.rw['p_vaddr'] & -self.rw['p_align']
        file_limit = self.rx['p_offset'] + va_limit - self.rx['p_vaddr']
        self.code_limit = min(pivot+self.tail_shift,file_limit)
        self.code_capacity = self.code_limit - self.code_offset
        if self.code_capacity <= len(self.code):
            raise ValueError('virtual RX hole cannot hold the existing code')

    def enable_tail_arena(self, capacity=0x40000):
        if self.code:raise ValueError('Select the arena before emitting code')
        self.grow_rx_padding()
        if self.rw['p_offset']+self.tail_shift != self.rw['p_vaddr']-self.rx['p_vaddr']+self.rx['p_offset']:
            raise ValueError('RX/RW overlay must share file mapping for this baseline')
        self.tail_arena=True
        file_end_va=self.rx['p_vaddr']+len(self.data)+self.tail_shift-self.rx['p_offset']
        self.code_va=align(max(self.bss_cursor+0x1000,file_end_va),0x10000)
        self.code_offset=self.code_va-self.rx['p_vaddr']+self.rx['p_offset']
        self.code_capacity=capacity;self.code_limit=self.code_offset+capacity

    def offset(self, va):
        for s in self.elf.iter_segments():
            if s['p_type'] == 'PT_LOAD' and s['p_vaddr'] <= va < s['p_vaddr'] + s['p_filesz']:
                return va - s['p_vaddr'] + s['p_offset']
        raise ValueError('VA is not original file-backed memory: ' + hex(va))

    def symbol(self, name):
        return self.symbols[name]['st_value']

    def reserve_bss(self, size):
        va = self.bss_cursor
        self.bss_cursor = align(va + size)
        return va

    def write(self, va, new, purpose):
        off = self.offset(va)
        old = bytes(self.data[off:off + len(new)])
        self.data[off:off + len(new)] = new
        self.changes.append(dict(va=hex(va), file_offset=hex(off), before=old.hex(),
                                 after=new.hex(), purpose=purpose))

    def asm(self, va, source):
        # Keystone silently truncates out-of-range AArch64 CBZ/CBNZ targets.
        # All code emitted here is fixed-width ARM/A64, with labels and optional
        # trailing parser data; reject an unencodable numeric branch up front.
        pc=va
        for statement in re.split(r'[;\n]',source):
            line=statement.strip()
            if not line or line.endswith(':') or line.startswith('//'):
                continue
            if line.startswith('.'):
                break
            mnemonic=line.split()[0].lower()
            operand=line.rsplit(',',1)[-1].split()[-1].lstrip('#')
            try:target=int(operand,0)
            except ValueError:target=None
            width=None
            if self.bits==64:
                if mnemonic in ('b','bl'):width=26
                elif mnemonic.startswith('b.') or mnemonic in ('cbz','cbnz'):width=19
                elif mnemonic in ('tbz','tbnz'):width=14
                bias=0
            else:
                if mnemonic in ('b','bl','beq','bne','blo','bhs','bhi','bls','bgt','bge','blt','ble','bmi','bpl'):
                    width=24
                bias=8
            if width is not None and target is not None:
                delta=target-pc-bias
                if delta%4 or not -(1<<(width+1))<=delta<(1<<(width+1)):
                    raise ValueError(f'branch out of range at {pc:#x}: {line}')
            pc+=4
        return bytes(self.ks.asm(source, addr=va)[0])

    def ins(self, va, expected, source, purpose):
        off = self.offset(va)
        i = next(self.cs.disasm(bytes(self.data[off:off+4]), va))
        actual = i.mnemonic + ' ' + i.op_str
        if actual != expected:
            raise ValueError(f'{va:#x}: expected {expected}, got {actual}')
        new = self.asm(va, source)
        if len(new) != 4:
            raise ValueError('single instruction required')
        self.write(va, new, purpose)

    def thunk(self, name, source):
        while len(self.code) % 16:
            self.code.append(0)
        va = self.code_va + len(self.code)
        raw = self.asm(va, source)
        if len(self.code) + len(raw) > self.code_capacity:
            raise ValueError('RX padding exhausted; explicit ELF layout migration required')
        self.code.extend(raw)
        self.sources[name] = dict(va=hex(va), size=len(raw), assembly=source)
        return va

    def relocate_symbol(self, name, va, size):
        tab = self.elf.get_section_by_name('.dynsym')
        idx = next(i for i, s in enumerate(tab.iter_symbols()) if s.name == name)
        off = tab['sh_offset'] + idx * tab['sh_entsize']
        if self.bits == 64:
            struct.pack_into('<QQ', self.data, off + 8, va, size)
        else:
            struct.pack_into('<II', self.data, off + 4, va, size)
        self.changes.append(dict(symbol=name, old_va=hex(self.symbol(name)), new_va=hex(va),
                                 new_size=size, purpose='dynamic relocation redirects the existing GOT slot'))

    def finish(self):
        if self.metadata_arena:
            return self.finish_metadata_arena()
        ph = self.elf['e_phoff']
        ps = self.elf['e_phentsize']
        new_memsz = self.bss_cursor - self.rw['p_vaddr']
        # Keep section metadata consistent for offline disassemblers as well.
        for idx,section in enumerate(self.elf.iter_sections()):
            if section['sh_type']=='SHT_NOBITS' and section['sh_addr']+section['sh_size']==self.bss_end:
                off=self.elf['e_shoff']+idx*self.elf['e_shentsize']
                struct.pack_into('<Q' if self.bits==64 else '<I',self.data,
                                 off+(32 if self.bits==64 else 20),self.bss_cursor-section['sh_addr'])
        if self.bits == 64:
            struct.pack_into('<Q', self.data, ph + self.rw_index*ps + 40, new_memsz)
            rx_size = self.code_offset + len(self.code) - self.rx['p_offset']
            struct.pack_into('<QQ', self.data, ph + self.rx_index*ps + 32, rx_size, rx_size)
        else:
            struct.pack_into('<I', self.data, ph + self.rw_index*ps + 20, new_memsz)
            rx_size = self.code_offset + len(self.code) - self.rx['p_offset']
            struct.pack_into('<II', self.data, ph + self.rx_index*ps + 16, rx_size, rx_size)
        if not self.tail_arena and self.code_va + len(self.code) > self.rw['p_vaddr']:
            raise ValueError('RX extension overlaps the RW load address')
        if self.tail_shift:
            pivot = self.rw['p_offset']; delta = self.tail_shift
            fmt = '<Q' if self.bits == 64 else '<I'
            for idx,seg in enumerate(self.elf.iter_segments()):
                if seg['p_offset'] >= pivot:
                    struct.pack_into(fmt,self.data,ph+idx*ps+(8 if self.bits==64 else 4),seg['p_offset']+delta)
            for idx,section in enumerate(self.elf.iter_sections()):
                if section['sh_offset'] >= pivot:
                    off=self.elf['e_shoff']+idx*self.elf['e_shentsize']
                    struct.pack_into(fmt,self.data,off+(24 if self.bits==64 else 16),section['sh_offset']+delta)
            struct.pack_into(fmt,self.data,40 if self.bits==64 else 32,self.elf['e_shoff']+delta)
            self.data[pivot:pivot] = bytes(delta)
            for change in self.changes:
                if 'file_offset' in change and int(change['file_offset'],16) >= pivot:
                    change['original_file_offset']=change['file_offset']
                    change['file_offset']=hex(int(change['file_offset'],16)+delta)
        if self.tail_arena:
            if self.bss_cursor>self.code_va:raise ValueError('BSS overlaps tail code')
            if len(self.data)<self.code_offset:self.data.extend(bytes(self.code_offset-len(self.data)))
        self.data[self.code_offset:self.code_offset+len(self.code)] = self.code
        layout = dict(elf_class=self.bits, extension_bss=hex(self.extra_bss),
                      extension_bss_end=hex(self.bss_cursor), code_va=hex(self.code_va),
                      code_file_offset=hex(self.code_offset), code_size=len(self.code),
                      extended_rx_program_header=self.rx_index,
                      code_capacity=self.code_capacity,
                      rw_file_tail_shift=self.tail_shift,
                      rw_file_offset=hex(self.rw['p_offset']+self.tail_shift),
                      code_placement='aligned tail beyond extended RW BSS; original RX extended, same-file RW overlay' if self.tail_arena else 'checked zero padding after original RX; no extra PT_LOAD',
                      scope='generated layout; runtime observations recorded separately', tail_arena=self.tail_arena, rw_overlay='RW PT_LOAD overlays same file mapping; final RW data is non-executable' if self.tail_arena else None)
        return bytes(self.data), self.changes, dict(layout=layout, thunks=self.sources)

    def finish_metadata_arena(self):
        ph=self.elf['e_phoff'];ps=self.elf['e_phentsize']
        tail=self.rw['p_offset']+self.rw['p_filesz']
        strings_va=align(self.bss_cursor)
        strings_off=self.rw['p_offset']+strings_va-self.rw['p_vaddr']
        end=strings_off+len(self.dynstr_bytes)
        delta=end-tail
        if delta<=0 or self.elf['e_shoff']<tail:
            raise ValueError('Unexpected metadata-tail layout')
        # The extra RW file range must contain ZEROES throughout BSS. Move
        # section headers/shstrtab out of that range before extending the file.
        fmt='<Q' if self.bits==64 else '<I'
        for idx,s in enumerate(self.elf.iter_sections()):
            h=self.elf['e_shoff']+idx*self.elf['e_shentsize']
            if s['sh_type']=='SHT_NOBITS' and s['sh_addr']+s['sh_size']==self.bss_end:
                struct.pack_into(fmt,self.data,h+(32 if self.bits==64 else 20),self.bss_cursor-s['sh_addr'])
            if s.name=='.dynstr':
                struct.pack_into(fmt,self.data,h+(16 if self.bits==64 else 12),strings_va)
                struct.pack_into(fmt,self.data,h+(24 if self.bits==64 else 16),strings_off)
            elif s['sh_type']!='SHT_NOBITS' and s['sh_offset']>=tail:
                struct.pack_into(fmt,self.data,h+(24 if self.bits==64 else 16),s['sh_offset']+delta)
        dynamic=self.elf.get_section_by_name('.dynamic')
        stride=16 if self.bits==64 else 8;found=0
        for off in range(dynamic['sh_offset'],dynamic['sh_offset']+dynamic['sh_size'],stride):
            tag=struct.unpack_from(fmt,self.data,off)[0]
            if tag==5: # DT_STRTAB; all string offsets and hash tables stay valid
                struct.pack_into(fmt,self.data,off+stride//2,strings_va);found+=1
        if found!=1:raise ValueError('Expected one DT_STRTAB')
        size=end-self.rw['p_offset']
        h=ph+self.rw_index*ps
        struct.pack_into('<QQ' if self.bits==64 else '<II',self.data,h+(32 if self.bits==64 else 16),size,size)
        struct.pack_into(fmt,self.data,40 if self.bits==64 else 32,self.elf['e_shoff']+delta)
        metadata=bytes(self.data[tail:])
        del self.data[tail:]
        self.data.extend(bytes(end-tail))
        self.data[strings_off:end]=self.dynstr_bytes
        self.data.extend(metadata)
        s=self.dynstr_section
        self.data[s['sh_offset']:s['sh_offset']+s['sh_size']]=bytes(s['sh_size'])
        self.data[self.code_offset:self.code_offset+len(self.code)]=self.code
        layout=dict(elf_class=self.bits,extension_bss=hex(self.extra_bss),extension_bss_end=hex(self.bss_cursor),
                    code_va=hex(self.code_va),code_file_offset=hex(self.code_offset),code_size=len(self.code),
                    code_capacity=self.code_capacity,rw_file_tail_shift=0,rw_file_offset=hex(self.rw['p_offset']),
                    code_placement='original RX dynamic-string space; DT_STRTAB relocated after zero-filled BSS',
                    tail_arena=False,metadata_arena=True,rw_overlay=None,
                    original_rx_size=hex(self.rx['p_filesz']),rx_program_header_unchanged=True,
                    original_dynstr_va=hex(s['sh_addr']),original_dynstr_file_offset=hex(s['sh_offset']),
                    relocated_dynstr_va=hex(strings_va),relocated_dynstr_file_offset=hex(strings_off),
                    dynstr_size=len(self.dynstr_bytes),metadata_tail_delta=delta,
                    scope='layout construction; runtime observations recorded separately')
        return bytes(self.data),self.changes,dict(layout=layout,thunks=self.sources)
