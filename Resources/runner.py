"""Run just one approved Python snapshot. Do not evaluate any supplied code before confinement."""
import ctypes,sys,resource,json,os
source=sys.stdin.read(32001)
if len(source)>32000:sys.exit('代码太长')
lib=ctypes.CDLL('/usr/lib/libsandbox.dylib')
base=sys.base_prefix+'/lib/python%d.%d'%sys.version_info[:2]
policy='(version 1)(deny default)(allow file-read* (subpath '+json.dumps(base)+'))(allow sysctl-read)'
resource.setrlimit(resource.RLIMIT_CPU,(4,5))
resource.setrlimit(resource.RLIMIT_FSIZE,(65536,65536))
resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
if lib.sandbox_init(policy.encode(),0,None)!=0:sys.exit('无法隔离，已取消执行')
sys.argv=['task.py']
exec(compile(source,'task.py','exec'),vars(sys.modules['__main__']))
