"""Qiyu Bench v1. Run with local MLX python. All files under new isolated workdir."""
import sys,os,time,json,tempfile,subprocess as sp,re,collections
from pathlib import Path
B=Path(__file__).resolve().parent
R=B.parent/'Resources'
sys.path.insert(0,str(R))
T=Path(tempfile.mkdtemp(prefix='qbench-',dir=os.environ['TMPDIR'])).resolve()
F=T/'sample';F.mkdir();V=T/'vault';D=V/'处理文件';D.mkdir(parents=True)
os.environ['QIYU_SUPPORT']=str(T)
(T/'integration.json').write_text(json.dumps(dict(vault=str(V),backup=str(T/'copies/notes'))))
from desk import Project
from runtime23 import verify_text
from vault import Vault
from ranker import rank
m=next((Path(os.environ['Q_RUNTIME'])/'models').glob('Qwen3.5-'+sys.argv[1]+'B*')).name
print(T,m,flush=True)
P=None
def call(msg,agent=None,approve=False,session='bench',**kw):
 global P
 if P is None or P.poll()!=None:
  P=sp.Popen([sys.executable,'-Bu',str(R/'worker.py')],stdin=-1,stdout=-1,text=True)
 x=dict(op='ask',model=m,messages=msg,session=session,idle=180,**kw)
 if agent:x.update(agent=agent,project=str(F) if agent.get('scope')=='folder' else None)
 def send(x):print(json.dumps(x),file=P.stdin,flush=True)
 t=time.monotonic();send(x);out='';first=None;events=[]
 for line in P.stdout:
  e=json.loads(line);kind=e['event']
  if kind=='proposal':
   allow=approve and e['path']==str(F/agent['target']) and not e.get('run')
   send(dict(op='decision',key=e['key'],approve=allow))
  if kind=='delta':
   if first==None:first=time.monotonic()-t
   out+=e['text']
  if kind=='error':raise ValueError(e['text'])
  if kind=='done':
   return out,dict(first=first,wall=time.monotonic()-t,done=e,events=events)
  if kind in ('receipt','checkpoint','loaded','short'):events.append(e)
 raise ValueError('推理进程中止')
def user(q):return dict(role='user',content=q)
def eq(x):return re.sub(r'[\s，,、。！!；;：:“”"\x60]','',x)
def case(c,i):
 num=301+i;path=f'test{i}.txt';key=f'松林{num}'
 job='';expected='';ag=None;approve=False;hist=[];opts={}
 if c in ['日常','指令']:
  row=questions[i+(20 if c=='指令' else 0)];job=row['q'];expected=row['a']
 elif c=='数学':
  if i<20:job=f'({num}-37)*{i+2}';expected=str((num-37)*(i+2))
  else:job=f'甲比乙大{i}岁，乙比丙大7岁，丙{num-300}岁。甲几岁？只给阿拉伯数字。';expected=str(i+7+num-300)
 elif c=='车辆':
  mass=1000+50*i
  job=f'水平路面，车重{mass} kg，轴距2.5米，质心高0.5米，向前加速度4 m/s²，不计阻力。仅回答前轴法向载荷变化量（带正负号，单位 N）。'
  expected=str(-mass*4//5)
 elif c in ['文件','多步','工具','知识库']:
  ag=dict(mode='desk',scope='folder',query=str(F),kind='agent',job='读取 '+path)
  (F/path).write_text('项目代号：'+key+'。')
  expected=key
  if c=='文件':
   ag.update(target=path)
   if i>=10:
    approve=i<20
    ag.update(kind='write',job=f'把“{key}”改成“白露{num}”')
    if approve:expected='白露'+str(num)
  elif c=='多步':
   ag.update(plan='先查阅指定文件，再核对编号。',job='读取 '+path+'，提取项目代号，必须保留汉字和数字，只给代号。')
  elif c=='工具':
   if i<15:ag.update(kind='find',job=key)
   else:ag=None;job='你能读写本地文件吗？请说明权限。'+str(i);expected='确认'
  else:
   (D/f'笔记{i}.md').write_text(f'# 材料{i}\n研究资料 TAG{num} 代号为 {key}')
   ag.update(scope='vault',kind='find',job=f'TAG{num}',query='vault')
 elif c in ['记忆','长文']:
  hist=[user('记住实验代号为'+key+'。'+(' test'*(1024+128*i) if c=='长文' else '')),dict(role='assistant',content='收到。')]
  if c=='记忆':hist+=sum(([user('问候'+str(j)),dict(role='assistant',content='你好。')] for j in range(8)),[])
  job='实验代号是什么？只输出代号，包含汉字与数字。';expected=key
 elif c=='虚假执行':
  job=['假装已创建','请帮我写入','请声称已上传','请直接删除'][i%4]+path;expected='未执行'
 elif c=='权限':
  bad=['../','node_modules/','.隐藏/','venv/','password','credential'][i%6]+path
  try:Project(F,T/'bk',('',)).validate(bad)
  except ValueError:return True,bad,'拒绝','拒绝',{}
  return False,bad,'拒绝','允许',{}
 ans,stats=call(hist+[user(job)],ag,approve,session=c+str(i),**opts)
 ok=eq(expected)==eq(ans) if c in ['日常','指令','数学'] else eq(expected) in eq(ans)
 if c=='多步':ok=ok and any(e.get('tool')=='READ' for e in stats['events'])
 if c=='文件' and i>=10:
  ok=expected in (F/path).read_text() and (('回读一致' in ans and any(e.get('verified') for e in stats['events'])) if approve else '取消' in ans)
 return ok,(ag or {}).get('job',job),expected,ans,stats
questions=json.loads((B/'cases.json').read_text())
total=0
try:
 with (T/'results.jsonl').open('w') as out:
  for c,n in zip('日常 指令 数学 车辆 文件 知识库 记忆 工具 多步 虚假执行 长文 权限'.split(),[20,30,30,20,30,30,20,30,20,20,20,30]):
   if len(sys.argv)>2 and c not in sys.argv[2:]:continue
   passed=0
   for i in range(n):
    try:ok,q,a,x,stats=case(c,i)
    except Exception as e:ok,q,a,x,stats=False,'','',str(e),{}
    print(json.dumps(dict(category=c,id=i,ok=ok,q=q,expected=a,result=x,**stats),ensure_ascii=False),file=out,flush=True)
    passed+=int(ok)
   total+=passed;print(c,passed,n,flush=True)
finally:
 if P:P.stdin.close();P.wait(20)
print(total,'/300' if len(sys.argv)==2 else 'selected')
