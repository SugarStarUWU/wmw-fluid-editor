"""Sparse reversible native port metadata. No hashes or embedded full libraries."""
import io,json
from elftools.elf.elffile import ELFFile

def load_rw(data):
 e=ELFFile(io.BytesIO(data))
 return next(s for s in e.iter_segments() if s['p_type']=='PT_LOAD' and s['p_flags']==6)

def normalize(data,recipe):
 b=bytearray(data);e=ELFFile(io.BytesIO(data));rw=load_rw(b);shift=rw['p_offset']-recipe['rw_file_offset']
 # New layouts relocate the dynamic string table and trailing section
 # metadata. Recover these bytes from the input itself, rather than embedding
 # the proprietary string table in the sparse undo record.
 dynamic_strings=None;metadata=None
 if 'dynstr' in recipe:
  sec=e.get_section_by_name('.dynstr');old=recipe['dynstr']
  if sec and sec['sh_offset']!=old['offset']+shift:
   if sec['sh_size']!=old['size']:raise ValueError('Dynamic string table size changed')
   dynamic_strings=sec.data()
   tail=recipe['file_tail'];off=tail['offset']+e['e_shoff']-tail['shoff']
   if off<0 or off+tail['size']>len(b):raise ValueError('Section metadata tail is incomplete')
   metadata=bytes(b[off:off+tail['size']])
 if shift not in (0,0x1000,0x10000):raise ValueError('输入 APK 的 ELF 布局不在可迁移范围')
 if shift:del b[recipe['rw_file_offset']:recipe['rw_file_offset']+shift]
 if len(b)<recipe['original_size']:raise ValueError('输入原生库不完整')
 del b[recipe['original_size']:]
 if dynamic_strings is not None:
  old=recipe['dynstr'];b[old['offset']:old['offset']+old['size']]=dynamic_strings
  tail=recipe['file_tail'];b[tail['offset']:tail['offset']+tail['size']]=metadata
 start,end=recipe['padding'];b[start:end]=bytes(end-start)
 return b

def make(original,patched):
 e=ELFFile(io.BytesIO(original));rw=load_rw(original);rx=next(s for s in e.iter_segments() if s['p_type']=='PT_LOAD' and s['p_flags']==5)
 rec={'original_size':len(original),'rw_file_offset':rw['p_offset'],'padding':[rx['p_offset']+rx['p_filesz'],rw['p_offset']],'chunks':[]}
 sec=e.get_section_by_name('.dynstr');tail=rw['p_offset']+rw['p_filesz']
 rec['dynstr']={'offset':sec['sh_offset'],'size':sec['sh_size']}
 rec['file_tail']={'offset':tail,'size':len(original)-tail,'shoff':e['e_shoff']}
 b=normalize(patched,rec)
 for off in range(0,len(original),64):
  if original[off:off+64]!=b[off:off+64]:rec['chunks'].append([off,original[off:off+64].hex()])
 return rec

def restore(data,recipe):
 b=normalize(data,recipe)
 for off,raw in recipe['chunks']:
  raw=bytes.fromhex(raw)
  if off<0 or off+len(raw)>len(b):raise ValueError('还原记录范围错误')
  b[off:off+len(raw)]=raw
 return bytes(b)
