import json,sys,subprocess as sp,os,time
from pathlib import Path
P=Path(__file__).resolve().parent
model=next((Path(os.environ['Q_RUNTIME'])/'models').glob('Qwen3.5-'+sys.argv[2]+'B*')).name
proc=sp.Popen([sys.executable,'-Bu',sys.argv[1]+'/worker.py'],stdin=-1,stdout=-1,text=True)
cases=json.loads((P/'independent.json').read_text())
for i,case in enumerate(cases):
 q=case['q']
 start=time.monotonic()
 print(json.dumps(dict(model=model,session='independent'+str(i),messages=[dict(role='user',content=q)],op='ask')),file=proc.stdin,flush=True)
 ans=''
 for line in proc.stdout:
  d=json.loads(line)
  if d['event']=='delta':ans+=d['text']
  if d['event']=='error':raise Exception(d)
  if d['event']=='done':break
 print(json.dumps(dict(**case,result=ans,ok=' '.join(ans.split())==' '.join(case['a'].split()),elapsed=round(time.monotonic()-start,3),tokens=d.get('inputs')),ensure_ascii=False),flush=True)
proc.stdin.close();proc.wait(10)
