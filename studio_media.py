"""Pack portable PNGs and clone native objects/sprites without replacing originals."""
import base64,copy,io,xml.etree.ElementTree as E
from PIL import Image,ImageChops
STYLES={'normal':'star','steam':'star_steam','poison':'star_poison','allie':'star','baby':'star_baby','mega':'star_mega','bunny':'star_bunny'}

def xml(r):
 E.indent(r,space='  ');return b'<?xml version="1.0" encoding="utf-8"?>\n'+E.tostring(r,encoding='utf-8')+b'\n'

def png(data):
 if isinstance(data,str):data=base64.b64decode(data,validate=True)
 if len(data)>8*1024*1024:raise ValueError('PNG超过8MB')
 with Image.open(io.BytesIO(data)) as im:
  if im.format!='PNG' or max(im.size)>2048:raise ValueError('请选择不大于2048像素的PNG')
  im.load();im=im.convert('RGBA')
  # Alpha-zero RGB must not leak through linear filtering or native effects.
  im.putdata([(r,g,b,a) if a else (0,0,0,0) for r,g,b,a in im.getdata()])
  return bytes_png(im)

def frame(z,atlas,name):
 direct='assets/Textures/'+name
 if direct in z.namelist():return Image.open(io.BytesIO(z.read(direct))).convert('RGBA')
 r=E.fromstring(z.read('assets'+atlas));entry=next((i for i in r.iter('Image') if i.get('name')==name),None)
 if entry is None:raise ValueError('找不到官方图片 '+name)
 sheet=Image.open(io.BytesIO(z.read('assets'+r.get('file')))).convert('RGBA');x,y,w,h=map(int,entry.get('rect').split());im=sheet.crop((x,y,x+w,y+h))
 ow,oh=map(int,entry.get('size',f'{w} {h}').split());ox,oy=map(int,entry.get('offset','0 0').split());canvas=Image.new('RGBA',(ow,oh));canvas.paste(im,(ox,oy));return canvas

def bytes_png(im):
 b=io.BytesIO();im.save(b,format='PNG');return b.getvalue()

def terrain_png(data):
 # Terrain drawVerts samples the full 0..1 texture domain without a sprite's
 # atlas UV rectangle. Native loading pads NPOT images to power-of-two sizes;
 # resample the tile to fill that storage instead of exposing padded pixels.
 raw=png(data)
 with Image.open(io.BytesIO(raw)) as im:
  w,h=im.size;target=(1<<(w-1).bit_length(),1<<(h-1).bit_length())
  if target==im.size:return raw
  return bytes_png(im.convert('RGBA').resize(target,Image.Resampling.LANCZOS))

def sprite_atlas(assets,path):
 # SpriteAnimation::loadFromXML unconditionally constructs atlas as std::string.
 # Give each imported frame an actual atlas; keep the parent texture key distinct.
 data=assets[path]
 with Image.open(io.BytesIO(data)) as im:
  im=im.convert('RGBA');w,h=im.size
  tw=1<<(w-1).bit_length();th=1<<(h-1).bit_length()
  backing=Image.new('RGBA',(tw,th));backing.paste(im,(0,0))
 stem=path.rsplit('/',1)[-1].rsplit('.',1)[0]
 backing_path='/Textures/Mods/'+stem+'_atlas.png'
 frame_name=stem+'_frame.png';atlas_path='/Textures/Mods/'+stem+'.imagelist'
 assets['assets'+backing_path]=bytes_png(backing)
 r=E.Element('ImageList',imgSize=f'{tw} {th}',file=backing_path,textureBasePath='/Textures/Mods/')
 E.SubElement(r,'Image',name=frame_name,offset='0 0',size=f'{w} {h}',rect=f'0 0 {w} {h}')
 assets['assets'+atlas_path]=xml(r)
 return atlas_path,frame_name

def charge_frames(assets,z,sprite,d):
 # FillTexture is a scrolling RGBA interpolation ramp, not an artwork slot.
 # Bake artwork into charge states instead; the draw hook selects by real charge.
 def body(key,anim):
  if d[key]:return Image.open(io.BytesIO(png(d[key]))).convert('RGBA')
  a=sprite.find(f"Animation[@name='{anim}']")
  return frame(z,a.get('atlas'),a.find('Frame').get('name'))
 empty=body('empty_png','DUCK_EMPTY');full=body('full_png','DUCK_FULL')
 w,h=empty.size;scale=min(1.,128/max(w,h));w=max(1,round(w*scale));h=max(1,round(h*scale))
 empty=empty.resize((w,h),Image.Resampling.LANCZOS);full=full.resize((w,h),Image.Resampling.LANCZOS)
 art=Image.open(io.BytesIO(png(d['fill_png']))).convert('RGBA').resize((w,h),Image.Resampling.LANCZOS)
 # Retain the body's alpha silhouette and dark outline/detail strokes.
 alpha=ImageChops.multiply(empty.getchannel('A'),art.getchannel('A'))
 detail=Image.new('L',(w,h));detail.putdata([min(255,max(0,(max(r,g,b)-48)*4)) for r,g,b,a in empty.getdata()])
 alpha=ImageChops.multiply(alpha,detail)
 tw=1<<(w*8-1).bit_length();th=1<<(h*9-1).bit_length();sheet=Image.new('RGBA',(tw,th))
 name=d['name'];base=f'/Textures/Mods/duck_{name}_charge';atlas=base+'.imagelist'
 r=E.Element('ImageList',imgSize=f'{tw} {th}',file=base+'_atlas.png',textureBasePath='/Textures/Mods/')
 for k in range(65):
  out=empty.copy()
  if k==64:out=full
  elif k:
   reveal=Image.new('L',(w,h));cut=h-round(h*k/64);reveal.paste(255,(0,cut,w,h))
   out=Image.composite(art,empty,ImageChops.multiply(alpha,reveal));out.putalpha(empty.getchannel('A'))
  x=(k%8)*w;y=(k//8)*h;sheet.paste(out,(x,y));fr=f'duck_{name}_charge_{k:02d}.png'
  E.SubElement(r,'Image',name=fr,offset='0 0',size=f'{w} {h}',rect=f'{x} {y} {w} {h}')
  a=E.SubElement(sprite,'Animation',name=f'WMW_CHARGE_{k:02d}',textureBasePath='/Textures/Mods/',atlas=atlas,fps='1',playbackMode='ONCE',loopCount='1')
  E.SubElement(a,'Frame',name=fr)
 assets['assets'+base+'_atlas.png']=bytes_png(sheet);assets['assets'+atlas]=xml(r)

def duck_glow_sprites(assets,z,sprites,d):
 # Keep both native background sprite slots: StarSeed addresses them by index.
 setting=d['glow']
 if setting=='auto' and d['fill_png']:
  with Image.open(io.BytesIO(png(d['fill_png']))) as im:
   im=im.convert('RGBA');im.thumbnail((64,64),Image.Resampling.LANCZOS)
   pixels=list(im.getdata());weight=sum(a for r,g,b,a in pixels)
   color=tuple(round(sum(p[k]*p[3] for p in pixels)/weight) if weight else 0 for k in range(3))
 for slot,spr in enumerate(sprites):
  file=spr.get('filename','').lower()
  if 'outline' in file and (d['empty_png'] or d['full_png']):
   # Runtime writes sprite color/alpha; use a blank texture to reliably hide
   # the original outline when the imported body already carries its outline.
   mode='off'
  elif any(k in file for k in ['glow','ray']):
   mode=setting
   if mode=='native' or (mode=='auto' and not d['fill_png']):continue
  else:continue
  sprite=E.fromstring(z.read('assets'+spr.get('filename')));images=[];refs=[]
  for a in sprite.findall('Animation'):
   atlas=a.get('atlas')
   for fr in a.findall('Frame'):
    im=frame(z,atlas,fr.get('name'))
    if mode=='off':im=Image.new('RGBA',im.size)
    else:
     im.putdata([tuple(round(c*max(r,g,b)/255) for c in color)+(alpha,) for r,g,b,alpha in im.getdata()])
    images.append(im);refs.append((a,fr))
  if not images:continue
  w=max(im.width for im in images);h=max(im.height for im in images)
  cols=max(1,int(len(images)**.5));rows=(len(images)+cols-1)//cols
  tw=1<<(w*cols-1).bit_length();th=1<<(h*rows-1).bit_length()
  if max(tw,th)>2048:raise ValueError('鸭子光晕图集超过2048像素')
  sheet=Image.new('RGBA',(tw,th));stem=f'duck_{d["name"]}_fx_{slot}';base='/Textures/Mods/'+stem
  atlas=base+'.imagelist';r=E.Element('ImageList',imgSize=f'{tw} {th}',file=base+'_atlas.png',textureBasePath='/Textures/Mods/')
  for i,(im,(a,fr)) in enumerate(zip(images,refs)):
   x=(i%cols)*w;y=(i//cols)*h;sheet.paste(im,(x,y));name=f'{stem}_frame_{i}.png'
   E.SubElement(r,'Image',name=name,offset='0 0',size=f'{im.width} {im.height}',rect=f'{x} {y} {im.width} {im.height}')
   a.set('atlas',atlas);a.set('textureBasePath','/Textures/Mods/');fr.set('name',name)
  assets['assets'+base+'_atlas.png']=bytes_png(sheet);assets['assets'+atlas]=xml(r)
  path=f'/Sprites/Mods/{stem}.sprite';assets['assets'+path]=xml(sprite);spr.set('filename',path)

def collect(p,z,level):
 assets={}
 for i,s in enumerate(p['soils']):
  if s['texture_png']:assets[f'assets/Textures/Mods/soil_{i}.png']=terrain_png(s['texture_png'])
 if any(s['texture_png'] for s in p['soils']):assets['assets/Textures/Mods/soil_edge.png']=bytes_png(Image.new('RGBA',(2,2),(255,255,255,255)))
 for i,f in enumerate(p['fluids']):
  for k,suffix in [('icon_png','icon'),('particle_png','particle'),('valve_png','valve')]:
   if f[k]:assets[f'assets/Textures/Mods/fluid_{i}_{suffix}.png']=png(f[k])
  if f['valve_color'] and not f['valve_png']:
   im=frame(z,'/Textures/objects.imagelist','Spout_VALVE_GENERIC.png');color=tuple(bytes.fromhex(f['valve_color'][1:]));pixels=[]
   for r,g,b,a in im.getdata():
    # Colorize bright valve fill, keep dark mechanical outline readable.
    light=max(r,g,b)/255;pixels.append(tuple(int(c*light) for c in color)+(a,) if max(r,g,b)>75 else (r,g,b,a))
   im.putdata(pixels);assets[f'assets/Textures/Mods/fluid_{i}_valve.png']=bytes_png(im)
 for index,d in enumerate(p['ducks'],1):
  name=d['name'];base='/Objects/'+STYLES[d['style']]+'.hs';r=E.fromstring(z.read('assets'+base));normal=E.fromstring(z.read('assets/Objects/star.hs'))
  if d['style']=='allie':
   for spr in r.findall('Sprites/Sprite'):
    file=spr.get('filename','')
    if file=='/Sprites/star_seed.sprite':spr.set('filename','/Sprites/star_seed_allie.sprite')
    elif file=='/Sprites/star_seed_outline.sprite':spr.set('filename','/Sprites/star_seed_allie_outline.sprite')
  # Keep normal duck gameplay/shape; only inherit selected official sprite set.
  normal.find('Sprites').clear()
  for s in r.findall('Sprites/Sprite'):normal.find('Sprites').append(copy.deepcopy(s))
  ss=normal.findall('Sprites/Sprite');body=next(s for s in ss if not any(k in s.get('filename','') for k in ['glow','ray','outline']))
  duck_glow_sprites(assets,z,ss,d)
  sprite=E.fromstring(z.read('assets'+body.get('filename')))
  official={a.get('name'):a for a in sprite.findall('Animation')}
  if d['fill_png']:charge_frames(assets,z,sprite,d)
  for key,anim in [('empty_png','DUCK_EMPTY'),('full_png','DUCK_FULL')]:
   if not d[key]:continue
   path=f'assets/Textures/Mods/duck_{name}_{key}.png';assets[path]=png(d[key]);a=official.get(anim)
   if a is None:a=E.SubElement(sprite,'Animation',name=anim);official[anim]=a
   atlas,frame_name=sprite_atlas(assets,path)
   a.attrib.update(textureBasePath='/Textures/Mods/',fps='1',playbackMode='ONCE',loopCount='1',atlas=atlas)
   for child in list(a):a.remove(child)
   E.SubElement(a,'Frame',name=frame_name)
  assets[f'assets/Sprites/Mods/duck_{name}.sprite']=xml(sprite);body.set('filename',f'/Sprites/Mods/duck_{name}.sprite')
  if d['empty_png'] or d['full_png']:
   for s in ss:
    if 'outline' in s.get('filename',''):s.set('visible','false')
  for key,anim in [('hud_empty_png','DUCK_EMPTY'),('hud_full_png','DUCK_FULL')]:
   path=f'assets/Textures/Mods/duck_{name}_{key}.png'
   if d[key]:assets[path]=png(d[key])
   else:
    body_key='empty_png' if anim=='DUCK_EMPTY' else 'full_png'
    if d[body_key]:assets[path]=assets[f'assets/Textures/Mods/duck_{name}_{body_key}.png']
    else:
     a=official[anim];fr=a.find('Frame');file=fr.get('name');assets[path]=bytes_png(frame(z,a.get('atlas','/Textures/duckies.imagelist'),file))
  props=normal.find('DefaultProperties');props.clear()
  for k,v in [('Type','star'),('PlatinumType','normal'),('AllowedFluid','Water'),('IgnoredFluid','none'),('CutRadius','3.15'),('CutsRock','1'),('WMWDuckProfile',str(index))]:E.SubElement(props,'Property',name=k,value=v)
  # Keep the native ramp for ordinary ducks; custom fill uses baked charge states.
  normal.set('wmw_base','/Objects/star.hs');normal.set('wmw_duck',name);assets[f'assets/Objects/Mods/duck_{name}.hs']=xml(normal)
 r=E.fromstring(level);original_level=E.tostring(r)
 for place in p['duck_placements']:
  obj=next((o for o in r.findall('Object') if o.get('name')==place['object']),None)
  if obj is None:obj=E.SubElement(r,'Object',name=place['object']);E.SubElement(obj,'AbsoluteLocation');E.SubElement(obj,'Properties')
  obj.find('AbsoluteLocation').set('value',f"{place['x']} {place['y']}")
  props=obj.find('Properties');prop=props.find("Property[@name='Filename']")
  if prop is None:prop=E.SubElement(props,'Property',name='Filename')
  prop.set('value','/Objects/Mods/duck_'+place['profile']+'.hs')
 for obj in r.findall('Object'):
  props=obj.find('Properties')
  if props is None:continue
  def get(k):
   x=props.find(f"Property[@name='{k}']");return x.get('value') if x is not None else None
  def setp(k,v):
   x=props.find(f"Property[@name='{k}']")
   if x is None:x=E.SubElement(props,'Property',name=k)
   x.set('value',v)
  filename=get('Filename');inherited=None
  if filename and filename.startswith('/Objects/Mods/'):
   data=assets.get('assets'+filename)
   if data is None:
    try:data=z.read('assets'+filename)
    except KeyError:continue
   orig=E.fromstring(data);inherited=orig.get('wmw_duck');filename=orig.get('wmw_base',filename);setp('Filename',filename)
   if inherited:setp('WMWDuckProfile','0')
  d=next((d for d in p['ducks'] if obj.get('name') in d['objects'] or d['name']==inherited),None)
  if d:
   setp('Filename',f"/Objects/Mods/duck_{d['name']}.hs");setp('Type','star');setp('AllowedFluid','Water');setp('IgnoredFluid','none');setp('WMWDuckProfile',str(p['ducks'].index(d)+1));continue
  name=get('FluidType');name=next((v for k,v in p['renames'].items() if k.lower()==str(name).lower()),name)
  index=next((i for i,f in enumerate(p['fluids']) if f['name'].lower()==str(name).lower()),None)
  if index is None or f'assets/Textures/Mods/fluid_{index}_valve.png' not in assets or not filename:continue
  try:hs=E.fromstring(z.read('assets'+filename))
  except KeyError:continue
  found=False
  for j,spr in enumerate(hs.findall('Sprites/Sprite')):
   if 'valve' not in spr.get('filename','').lower():continue
   sprite=E.fromstring(z.read('assets'+spr.get('filename')))
   atlas,frame_name=sprite_atlas(assets,f'assets/Textures/Mods/fluid_{index}_valve.png')
   for a in sprite.findall('Animation'):
    a.set('atlas',atlas);a.set('textureBasePath','/Textures/Mods/')
    for f in a.findall('Frame'):f.set('name',frame_name)
   dest=f'/Sprites/Mods/valve_{index}_{j}.sprite';assets['assets'+dest]=xml(sprite);spr.set('filename',dest);found=True
  if found:
   dest=f'/Objects/Mods/spout_{index}_{obj.get("name")}.hs';hs.set('wmw_base',filename);assets['assets'+dest]=xml(hs);setp('Filename',dest)
 count=sum(1 for obj in r.findall('Object') if obj.find("Properties/Property[@name='Type'][@value='star']") is not None)
 if p['duck_placements'] and count>10:raise ValueError('当前原生HUD最多10只鸭子，请减少新增数量')
 if E.tostring(r)!=original_level:assets['assets/Levels/first_dig.xml']=xml(r)
 # Reset the initial widgets; per-object native HUD updates select actual goal art.
 root=E.fromstring(z.read('assets/Data/SN_Game.xml'))
 for widget in root.findall('Widget'):
  if widget.get('id','').isdigit() and 600<=int(widget.get('id'))<=609:widget.set('texBGName','ducky_duck_empty_hud.png')
 assets['assets/Data/SN_Game.xml']=xml(root)
 return assets
