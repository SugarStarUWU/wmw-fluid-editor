"""Opt-in ARM64 diagnostic call boundaries, with no stack-passed arguments."""
from patch_oil6 import save64,restore64
from studio_ground import plt
def traced(p,name,fn):
 if p.bits!=64 or not p.project.get('debug_ground_trace'):return fn
 if not hasattr(p,'ground_trace_cache'):p.ground_trace_cache={}
 if name in p.ground_trace_cache:return p.ground_trace_cache[name]
 tag=p.thunk('trace_tag_'+name,'.asciz "WMWGround"')
 a=p.thunk('trace_enter_'+name,'.asciz "'+name+' +"')
 b=p.thunk('trace_leave_'+name,'.asciz "'+name+' -"')
 log=plt(p,'__android_log_print')
 def message(fmt):return f'{save64()}\nmov w0,#4\n@addr x1,{tag}\n@addr x2,{fmt}\nbl {log}\n{restore64()}'
 code=message(a)+f'\nstp x19,x30,[sp,#-16]!\nbl {fn}\nldp x19,x30,[sp],#16\n'+message(b)+'\nret'
 result=p.thunk('trace_call_'+name,code);p.ground_trace_cache[name]=result;return result
