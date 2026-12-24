"""Use the same portable build pipeline from the packaged executable."""
import argparse
import contextlib
import json
import traceback
from pathlib import Path
from studio_config import load,version_name
from studio_shell import java_path
import studio_builder

def main(root):
 ap=argparse.ArgumentParser(description='小顽皮流体工坊 · 一键构建')
 ap.add_argument('--build-apk',type=Path,required=True)
 ap.add_argument('--project',type=Path,required=True)
 ap.add_argument('--output',type=Path,required=True)
 a=ap.parse_args();root=Path(root);out=a.output.resolve();out.parent.mkdir(parents=True,exist_ok=True)
 with out.with_suffix('.log').open('w',encoding='utf-8') as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
  try:
   if out.exists():raise ValueError('输出 APK 已存在，请换一个文件名。')
   p=load(a.project)
   for key in ['level_xml','level_png']:
    if p[key] and not Path(p[key]).is_absolute():p[key]=str((a.project.resolve().parent/p[key]).resolve())
   _,info=studio_builder.read_apk(a.build_apk)
   code=max(137,info['version_code']+1,p['version_code']);p.update(version_code=code,version_name=version_name(code))
   studio_builder.ROOT=root
   studio_builder.pack(argparse.Namespace(apk=a.build_apk,output=out,project=p,tools=root/'build_tools',java=Path(java_path(root))))
   return 0
  except Exception:
   traceback.print_exc();return 1
