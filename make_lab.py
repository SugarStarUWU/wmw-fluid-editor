#!/usr/bin/env python3
"""Generate the three-channel native-fluid level and its exact material mask.

This PNG is game grid data, not an illustration. 90x120, white empty cells,
dark gray walls; retain the historical mask's pixel/material convention.
"""
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[1]


def object_node(root,name,x,y,properties):
    obj=ET.SubElement(root,'Object',name=name)
    ET.SubElement(obj,'AbsoluteLocation',value=f'{x} {y}')
    props=ET.SubElement(obj,'Properties')
    for name,value in properties.items():ET.SubElement(props,'Property',name=name,value=str(value))


def main():
    root=ET.Element('Objects')
    for name,fluid,x,idx in [('MOD_WATER_NATIVE_1','Water',-29,0),
                              ('MOD_OIL_NATIVE_5','Oil',0,1),
                              ('MOD_OOZE_NATIVE_4','Ooze',29,2)]:
        object_node(root,name,x,30,dict(Filename='/Objects/touch_spout_oil.hs' if fluid=='Oil' else '/Objects/touch_spout_generic.hs',
                    Type='spout',SpoutType='TouchSpout',Angle=-90,FluidType=fluid,
                    ParticleSpeed=10,NumberParticles=-1,ParticlesPerSecond=20,ValveIndex=idx))
    object_node(root,'MOD_SWAMPY_GOAL_DRAIN',-29,-40,
                dict(Filename='/Objects/broken_pipe.hs',Type='spout',SpoutType='DrainSpout',
                     Goal=1,GoalPreset='Swampy',Angle=0,ConnectedSpout0='SWAMPY_SPOUT',ConnectedSpoutProbability0=1))
    for idx,y in enumerate([15,0,-15],1):
        object_node(root,f'MOD_WATER_DUCK_{idx}',-29,y,dict(Filename='/Objects/star.hs',Type='star',Angle=0))
    room=ET.SubElement(root,'Room');ET.SubElement(room,'AbsoluteLocation',value='0 -32.4')
    ET.SubElement(root,'Properties');ET.indent(root,space='  ')
    (ROOT/'examples/oil_lab.xml').write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\n'
        b'<!-- Left Water=1; center Oil=5; right original Ooze/Lava=4. Explicit goal retained. -->\n'+ET.tostring(root,encoding='utf-8')+b'\n')
    image=Image.new('RGB',(90,120),'white');draw=ImageDraw.Draw(image)
    for left,right in [(0,2),(29,31),(59,61),(87,89)]:draw.rectangle((left,0,right,119),fill=(68,68,68))
    draw.rectangle((0,110,89,119),fill=(68,68,68))
    image.save(ROOT/'examples/oil_lab.png')
    path=ROOT/'examples/touch_spout_oil.hs'
    text=path.read_text(encoding='utf-8').replace('Experimental substitute: Oil aliases native slot 4 (Lava/Ooze).',
                        'Independent sixth native fluid: Oil=5; original Lava/Ooze=4 retained.')
    path.write_text(text,encoding='utf-8')
    print('Generated Water / Oil / original Ooze level; goal drain and 3 ducks retained.')


if __name__=='__main__':main()
