"""Developer packaging helper: obtain the same unmodified Windows x64 JRE."""
import io
import urllib.request
import zipfile
from pathlib import Path

URL='https://cdn.azul.com/zulu/bin/zulu17.70.113-ca-jre17.0.21.0.3-win_x64.zip'

def main():
 root=Path(__file__).resolve().parents[1]/'runtime/java'
 if root.exists():raise SystemExit('runtime/java exists; preserving the existing runtime.')
 print('Downloading Zulu OpenJDK 17 JRE for Windows x64...')
 with urllib.request.urlopen(URL,timeout=90) as response:
  data=response.read()
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  prefix=z.namelist()[0].split('/')[0]+'/'
  members=[]
  for entry in z.infolist():
   if not entry.filename.startswith(prefix):raise ValueError('Unexpected runtime layout')
   relative=Path(entry.filename[len(prefix):])
   target=(root/relative).resolve()
   if not target.is_relative_to(root.resolve()):raise ValueError('Invalid archive member')
   members.append((entry,target))
  for entry,target in members:
   if entry.is_dir():target.mkdir(parents=True,exist_ok=True)
   else:target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(entry))
 print('Runtime, licenses and upstream source offer:',root)

if __name__=='__main__':main()
