"""Local Markdown store and read-only MCP server. The host owns all edits."""
import os,sys,json,re,stat,uuid,time,fcntl,contextlib
from pathlib import Path

import pwd
HOME=Path(pwd.getpwuid(os.getuid()).pw_dir)
SUPPORT=Path(os.environ.get('QIYU_SUPPORT',HOME/'Library/Application Support/QiyuLocal'))
config=SUPPORT/'integration.json'
CONFIG={}
if config.is_file() and not config.is_symlink() and config.stat().st_uid==os.getuid() and not config.stat().st_mode&0o022:
 try:
  data=json.loads(config.read_text())
  if isinstance(data,dict):CONFIG={k:v for k,v in data.items() if isinstance(v,str) and v.startswith('/')}
 except (ValueError,OSError):pass
ROOT=Path(CONFIG.get('vault',SUPPORT/'UnconfiguredVault'))
BACKUP=Path(CONFIG.get('backup',SUPPORT/'Backups/notes'))
AREAS=('处理文件','输出文件')
LIMIT=512*1024
def check(cond,msg):
 if not cond:raise ValueError(msg)

class Vault:
 def __init__(self,root,backup,areas=AREAS):
  self.root,self.backup,self.areas=root,backup,areas

 def validate(self,path):
  parts=path.split('/')
  check(len(parts)>1 and parts[0] in self.areas and path.endswith('.md') and all(x and not x.startswith('.') for x in parts) and not re.search(r'[\x00-\x1f\\]|密码|凭证|密钥|令牌|password|secret|token|credential|api.key',path,re.I),'只允许指定目录中的普通 Markdown 笔记，不能访问隐藏文件、凭证或链接。')
  return parts

 @contextlib.contextmanager
 def opened(self,path):
  parts=self.validate(path)
  check(self.root.resolve(strict=True)==self.root,'知识库路径不匹配')
  flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
  with contextlib.ExitStack() as stack:
   fd=os.open(self.root,flags);stack.callback(os.close,fd)
   for part in parts[:-1]:
    fd=os.open(part,flags,dir_fd=fd);stack.callback(os.close,fd)
   name=parts[-1]
   f=os.open(name,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW,dir_fd=fd)
   src=stack.enter_context(os.fdopen(f,'rb'))
   st=os.fstat(f)
   check(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=LIMIT,'文件过大或不是独立普通文件。')
   yield fd,name,src,st

 def read(self,path):
  with self.opened(path) as (_,__,src,st):
   raw=src.read(LIMIT+1)
   check(len(raw)==st.st_size and b'\x00' not in raw,'文件正在变更或不是文本。')
   return raw.decode('utf8')

 def find(self,query):
  key=query.strip().removesuffix('.md').casefold()
  check(0<len(key)<=260,'请输入笔记名称或关键词。')
  hits=[]
  for area in self.areas:
   base=self.root/area
   if base.is_symlink():continue
   for current,dirs,files in os.walk(base):
    dirs[:]=[s for s in dirs if not s.startswith('.')]
    for name in files:
     if not name.endswith('.md'):continue
     path=str((Path(current)/name).relative_to(self.root))
     if key not in path.casefold():continue
     try:
      with self.opened(path):pass
     except (OSError,ValueError):continue
     score=0 if key==path[:-3].casefold() else 1 if key==name[:-3].casefold() else 2 if key in name.casefold() else 3
     hits.append((score,path))
  return [p for score,p in sorted(hits)[:20]]

 def apply(self,path,old,new):
  check(new.strip() and old!=new and len(new.encode())<=LIMIT and '\x00' not in new,'没有有效更改或超出大小限制。')
  with self.opened(path) as (fd,name,src,st):
   fcntl.flock(src,fcntl.LOCK_EX|fcntl.LOCK_NB)
   check(src.read()==old.encode(),'笔记已被其他程序修改，请重新读取。')
   stamp=time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:12]
   bak=self.backup/stamp/path
   check(self.backup.resolve()==self.backup,'备份路径异常。')
   bak.parent.mkdir(parents=True,exist_ok=False)
   with bak.open('xb') as b:
    os.fchmod(b.fileno(),0o600);b.write(old.encode());b.flush();os.fsync(b.fileno())
   check(bak.read_bytes()==old.encode(),'备份校验失败。')
   tmp='.qiyu-'+stamp
   f=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600,dir_fd=fd)
   try:
    with os.fdopen(f,'wb') as out:
     out.write(new.encode());out.flush();os.fchmod(f,st.st_mode&0o777);os.fsync(f)
    check(self.read(path)==old and os.path.samestat(st,os.stat(name,dir_fd=fd,follow_symlinks=False)),'笔记版本冲突，未覆盖。')
    os.replace(tmp,name,src_dir_fd=fd,dst_dir_fd=fd)
   finally:
    try:os.unlink(tmp,dir_fd=fd)
    except FileNotFoundError:pass
   check(self.read(path)==new,'写后核验未通过，请检查笔记与备份。')
   return str(bak)

TOOLS=[dict(name=name,description=desc,inputSchema=dict(type='object',properties={key:dict(type='string')},required=[key],additionalProperties=False)) for name,key,desc in [('search_notes','query','按笔记名或路径检索前20条'),('read_note','path','读取库内一篇 Markdown')]]
def serve(v):
 ready=False
 for line in sys.stdin:
  req={}
  try:
   req=json.loads(line);m=req['method'];p=req.get('params',{})
   if m=='notifications/initialized':ready=True;continue
   if 'id' not in req:continue
   if m=='initialize':result=dict(protocolVersion='2025-06-18',capabilities={'tools':{}},serverInfo=dict(name='qiyu-notes',version='1.0'))
   elif m=='ping':result={}
   elif not ready:raise ValueError('not initialized')
   elif m=='tools/list':result={'tools':TOOLS}
   elif m=='tools/call':
    fn={'search_notes':v.find,'read_note':v.read}[p['name']]
    try:
     data=fn(**p['arguments'])
     result=dict(content=[dict(type='text',text=data if isinstance(data,str) else json.dumps(data,ensure_ascii=False))])
    except Exception as exc:result=dict(isError=True,content=[dict(type='text',text=str(exc))])
   else:raise KeyError(m)
   reply=dict(result=result)
  except Exception as e:reply=dict(error=dict(code=-32602,message=str(e)))
  print(json.dumps(dict(jsonrpc='2.0',id=req.get('id'),**reply),ensure_ascii=False),flush=True)
if __name__=='__main__':serve(Vault(Path(sys.argv[1]),BACKUP))
