"""Run synthetic local tasks without supplying tool decisions, plans or target files."""
import json,sys,os,subprocess,tempfile,time
from pathlib import Path
base=Path(tempfile.mkdtemp(dir=os.environ['TMPDIR'])).resolve()
os.environ['QIYU_SUPPORT']=str(base/'support')
model=next((Path(os.environ['Q_RUNTIME'])/'models').glob('Qwen3.5-'+sys.argv[2]+'B*')).name
cases=[
 ('请找出风洞模型使用的试件编号，并引用记录。',{'实验.md':'风洞模型试件编号：KD71','仓库.md':'冷却塔试件编号：KD710'},['KD71','实验.md'],['KD710']),
 ('比较前后两次的胎压，按时间列出两个数值。',{'初测.txt':'最初胎压为210 kPa。','复查.txt':'后一次胎压为235 kPa。'},['210','235','初测.txt','复查.txt'],[]),
 ('项目的当前地点在哪里？旧记录如有变化按更正通知回答。',{'初稿.md':'原地点为北区。','更正通知.md':'当前地点更正为西区。'},['西区','更正通知.md'],[]),
 ('查一下样件发货的物流单号。如无依据请明确说明。',{'备忘录.md':'只记录了样件颜色：红色。'},['没有|未找到|未提供|未记录|无法|无依据|缺少|没有找到|不包含'],[]),
 ('请在资料里找到标定员，再根据人员表查出这位标定员的组号。',{'标定日志.md':'标定员：夏青','人员表.md':'夏青属于 P37 组。方白属于 Q45 组。'},['夏青','P37','人员表.md','标定日志.md'],[]),
 ('查出试验车在两段行程的里程总和，用千米回答，列出依据。',{'行程甲.md':'首段里程 17 千米','行程乙.md':'次段里程 25 千米'},['42','行程甲.md','行程乙.md'],[]),
 ('找出南站的备用电源型号，给出出处。',{'清册.md':'北站备用电源型号：BT93','维护.md':'南站备用电源型号：ZR52'},['ZR52','维护.md'],['BT93']),
 ('列出两批次的试验温度及对应批次。',{'日志A.txt':'青批次试验温度为18度','日志B.txt':'白批次试验温度为31度','杂记.md':'办公室温度27度'},['青','18','白','31','日志A.txt','日志B.txt'],['27度']),
 ('根据资料找出蓝线终点站的站长姓名。',{'线路.md':'蓝线终点站为柳河站','名册.md':'柳河站站长是罗冰，桃园站站长是苏平'},['罗冰','名册.md','线路.md'],['苏平'])]
proc=subprocess.Popen([sys.executable,'-Bu',str(Path(sys.argv[1])/'worker.py')],stdin=-1,stdout=-1,text=True)
try:
 for i,(job,files,want,ban) in enumerate(cases):
  root=base/f'sample{i}';root.mkdir()
  for name,body in files.items():(root/name).write_text(body)
  a=dict(mode='desk',kind='agent',job=job,scope='folder',query=str(root))
  started=time.monotonic()
  print(json.dumps(dict(op='ask',agent=a,project=str(root),session='sample'+str(i),model=model)),file=proc.stdin,flush=True)
  out='';actions=[]
  for line in proc.stdout:
   d=json.loads(line)
   if d['event']=='delta':out+=d['text']
   if d['event'] in ('receipt','checkpoint'):actions.append(d)
   if d['event'] in ('error','proposal'):raise ValueError(d)
   if d['event']=='done':break
  else:raise RuntimeError('worker exited')
  answer,_,refs=out.partition("**只读 · 工具返回来源**")
  ok=all(any(t in (refs if t in files else answer) for t in x.split('|')) for x in want) and all(x not in answer for x in ban) and any(x.get('operation') in ('read','search') for x in actions) and files=={x.name:x.read_text() for x in root.iterdir()}
  print(json.dumps(dict(id=i+1,job=job,ok=ok,answer=out,actions=actions,seconds=round(time.monotonic()-started,3)),ensure_ascii=False),flush=True)
finally:
 proc.stdin.close();proc.wait(timeout=15)
