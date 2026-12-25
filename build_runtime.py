"""Build our own relocation-free code blobs; no game library is an input.
Usage: python native/build_runtime.py C:/path/to/zig.exe
The APK builder uses the shipped blobs and does not require a C compiler.
"""
from pathlib import Path
import subprocess,sys,io,json
from elftools.elf.elffile import ELFFile
root=Path(__file__).resolve().parent
compiler=sys.argv[1]
for abi,target in [('arm64-v8a','aarch64-linux-musl'),('armeabi-v7a','arm-linux-musleabi')]:
 out=root/(abi+'.elf')
 cmd=[compiler,'cc','-target',target,'-O2','-ffreestanding','-fno-math-errno','-fPIC','-fvisibility=hidden','-fno-stack-protector','-fno-unwind-tables','-fno-asynchronous-unwind-tables','-fno-sanitize=all','-nostdlib','-shared','-Wl,-Bsymbolic,--no-undefined,--build-id=none,-e,soil_tick',str(root/'ground_runtime.c'),'-o',str(out)]
 if abi=='armeabi-v7a':cmd[5:5]=['-mcpu=cortex_a8','-marm','-mfpu=neon','-mfloat-abi=softfp']
 subprocess.run(cmd,check=True)
 e=ELFFile(io.BytesIO(out.read_bytes()))
 for s in e.iter_sections():
  if s['sh_type'] in ['SHT_REL','SHT_RELA'] and s['sh_size']:
   raise RuntimeError('Runtime relocations are forbidden: '+s.name)
 sections=[s for s in e.iter_sections() if s.name in ['.text','.rodata'] and s['sh_size']]
 # A64 ADRP references remain position independent only under page-aligned
 # moves. Include the first page offset and require the patcher to align blobs.
 start=min(s['sh_addr'] for s in sections)&~4095;end=max(s['sh_addr']+s['sh_size'] for s in sections);blob=bytearray(end-start)
 for s in sections:blob[s['sh_addr']-start:s['sh_addr']-start+s['sh_size']]=s.data()
 symbols={s.name:s['st_value']-start for s in e.get_section_by_name('.symtab').iter_symbols() if s.name in ['soil_tick','soil_surface_contact','soil_contact','soil_seed','soil_redraw','soil_release','soil_prepare','soil_pair','soil_support','soil_clear_cell','soil_protect_cell','soil_rebuild_begin','soil_rebuild_end','soil_paint','soil_mesh_begin','soil_mesh_end','soil_mesh_region','soil_debug_stats']}
 (root/(abi+'.bin')).write_bytes(blob)
 (root/(abi+'.json')).write_text(json.dumps({'abi':abi,'size':len(blob),'alignment':4096,'exports':symbols,'relocations':0,'ABI':'AAPCS64' if abi=='arm64-v8a' else 'AAPCS32 softfp ARM mode'},indent=2),encoding='utf-8')
 print(abi,len(blob),symbols)

