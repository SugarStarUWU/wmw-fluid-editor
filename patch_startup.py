#!/usr/bin/env python3
"""Keep Android package lookup consistent after cloning a test application.
No classes, method bodies, native declarations or authorization checks are bypassed.
Only the existing ASCII package literal's string_data payload and DEX integrity fields change.
"""
import hashlib,struct,zlib
OLD_PACKAGE='com.Mystery.gua'

def uleb(data,pos):
 value=0;shift=0
 while True:
  b=data[pos];pos+=1;value|=(b&127)<<shift
  if not b&128:return value,pos
  shift+=7
  assert shift<35

def patch_startup_package(data,new_package):
 assert data.startswith(b'dex\n') and data[7]==0
 assert len(new_package)==len(OLD_PACKAGE) and new_package.isascii()
 b=bytearray(data);count,table=struct.unpack_from('<II',b,0x38);matches=[];strings=[]
 for index in range(count):
  off=struct.unpack_from('<I',b,table+index*4)[0];chars,start=uleb(b,off);end=b.index(0,start);raw=bytes(b[start:end]);strings.append(raw)
  if raw==OLD_PACKAGE.encode():matches.append((index,start,end,chars))
 assert len(matches)==1,('package string_data count',len(matches))
 index,start,end,chars=matches[0];assert chars==len(OLD_PACKAGE)
 # The input repack already has an out-of-order modified package literal. Preserve its comparisons,
 # rather than claiming the entire input DEX string table was originally sorted.
 replacement=new_package.encode()
 for neighbor in [index-1,index+1]:
  if 0<=neighbor<count:
   sign=lambda x:(x>strings[neighbor])-(x<strings[neighbor])
   assert sign(replacement)==sign(strings[index]),'Would change adjacent string table ordering'
 b[start:end]=replacement
 b[12:32]=hashlib.sha1(b[32:]).digest();struct.pack_into('<I',b,8,zlib.adler32(b[12:])&0xffffffff)
 assert len(b)==len(data)
 permitted=set(range(8,32))|set(range(start,end));changes=[i for i,(x,y) in enumerate(zip(data,b)) if x!=y]
 assert set(changes)<=permitted
 return bytes(b),{'field':'WMWActivity._activityPackageName','string_index':index,'string_data_payload_offset':hex(start),'old_package':OLD_PACKAGE,'new_package':new_package,'dex_sha1_recalculated':True,'dex_adler32_recalculated':True,'dex_size_unchanged':True,'modified_byte_count':len(changes),'authorization_checks_changed':False}
