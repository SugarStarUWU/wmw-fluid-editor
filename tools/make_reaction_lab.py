"""Add Oil to the user's laboratory without redrawing its material mask.

The original converter asset supplies FluidType5=DryMud as a default. Preserve
that entry explicitly and append Oil at FluidType6 (list position, NOT native ID).
"""
from pathlib import Path
import argparse
import shutil
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/'examples/reaction_lab'


def set_property(obj,name,value):
    props = obj.find('Properties')
    node = props.find(f"Property[@name='{name}']")
    if node is None: node = ET.SubElement(props,'Property',name=name)
    node.set('value',str(value))


def generate(xml_path,png_path):
    DEST.mkdir(parents=True,exist_ok=True)
    originals=DEST/'source'; originals.mkdir(exist_ok=True)
    for src,filename in [(xml_path,'laboratory.xml'),(png_path,'laboratory.png')]:
        target=originals/filename
        if src.resolve()!=target.resolve(): shutil.copyfile(src,target)
    root=ET.parse(xml_path).getroot()
    converters=[]
    for obj in root.findall('Object'):
        props={p.get('name'):p.get('value') for p in obj.findall('Properties/Property')}
        if props.get('Type')=='fluidconverter':
            for index,name in enumerate(['Water','ContaminatedWater','Mud','Lava','Steam','DryMud','Oil']):
                set_property(obj,f'FluidType{index}',name)
            set_property(obj,'StartingFluidType','Oil' if obj.get('name')=='z1' else 'Water')
            converters.append(obj.get('name'))
        elif props.get('Type')=='spout' and 'touch_spout' in props.get('Filename',''):
            set_property(obj,'NumberParticles',-1)
        elif props.get('Filename')=='/Objects/broken_pipe.hs':
            for name,value in [('SpoutType','DrainSpout'),('Goal',1),('GoalPreset','Swampy')]:
                set_property(obj,name,value)
    if set(converters)!={'z1','z2'}: raise ValueError('Expected the supplied two-converter laboratory')
    ET.indent(root,space='  ')
    (DEST/'oil_lab.xml').write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\n'+ET.tostring(root,encoding='utf-8')+b'\n')
    shutil.copyfile(png_path,DEST/'oil_lab.png')
    print('Laboratory imported: z1/z2 include Oil=5; left starts Oil; original terrain and objects retained.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--xml',type=Path,default=DEST/'source/laboratory.xml')
    p.add_argument('--png',type=Path,default=(DEST/'source/oil_lab_user_v54.png' if (DEST/'source/oil_lab_user_v54.png').exists() else DEST/'source/laboratory.png'))
    a=p.parse_args(); generate(a.xml,a.png)
