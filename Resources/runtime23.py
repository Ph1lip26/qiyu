"""Bounded local dispatch. All mutating executors retain their own approval gates."""
import re,os,json,subprocess,sys,time,select
from pathlib import Path
from functools import lru_cache
from collections import defaultdict
TOOLS={'audit':'资料核验与原文取证','index':'分类建索引','list':'列出文件','agent':'查目录、检索和读取','meaning':'语义检索','find':'全文检索','write':'确认后创建或修改并回读','python':'确认后隔离运行 Python','file':'确认后运行脚本','web':'确认后搜索网页','page':'确认后读网页','compare':'比较网页','route':'智能分流','orca':'确认后外部协作'}
def available(r):
 return [v for k,v in TOOLS.items() if k not in ('index','write','file') or r.get('hasFolder')]
def dispatch(r,emit,generate):
 from desk import execute
 from online import online
 from agent import task
 a=r['agent'];kind=a.get('kind')
 if a['mode']!='desk':return task(r,emit,generate)
 if kind not in TOOLS:raise ValueError('工具未注册')
 emit('trace',text='工具 · '+TOOLS[kind])
 if kind in ('web','page','compare','route','orca'):return online(a,emit,generate)
 return execute(r,emit,generate)
def choose(r,rt,root):
 text=(r.get('agent') or {}).get('job') or (r.get('messages') or [{}])[-1].get('content','')
 heavy=r.get('careful') or r.get('thinking') or len(text)>1600 or re.search('推导|编程|代码|多步|综合|对比|分析|证明|复核|为什么',text)
 sizes=['9B','4B'] if heavy else ['4B','9B']
 if not heavy and rt and rt[0].startswith('Qwen3.5'):return rt[0]
 for size in sizes:
  key='Qwen3.5-'+size+('-Uncensored' if size=='9B' else '')+'-4bit'
  if (root/'models'/key/'verified.local').is_file():return key
 return 'Qwen3.5-4B-4bit'
def summary(messages,query):
 # Score in linear time even for very long attachments. Dedupe boilerplate.
 def terms(t):
  return set(re.findall(r'[a-z0-9_]{2,}',t.lower())+re.findall(r'(?=([一-鿿]{2}))',t))
 wanted=terms(query[-2000:])
 facts={};pin=None
 for i,m in enumerate(messages):
  user=m['role']=='user'
  if '【附件结束】' in m['content'] and not user:continue
  text=m['content'].rsplit('【附件结束】',1)[-1]
  if len(text)>2300:text=text[:850]+'。'+text[-1450:]
  for line in re.split('[。；\n]',text):
   line=line.strip()
   if not line or line in ('收到','好的','明白','谢谢'):continue
   fixed=user and re.search('目标|约束|禁止|不得|必须|决定|改为|确认|待办|下一步|编号|代号',line)
   score=min(16,len(terms(line)&wanted)*2)+4*user+8*bool(fixed)+2*bool(re.search(r'[0-9]|/|\.md',line))
   key=('用户' if user else '助手')+'：'+(line if len(line)<150 else line[:75]+'…'+line[-70:])
   facts[key]=(score,i,key)
   if fixed and pin is None:pin=key
 ranked=sorted(facts.values(),reverse=True)
 chosen=ranked[:7]
 if pin and facts[pin] not in chosen:chosen.append(facts[pin])
 return '\n'.join(x[2] for x in sorted(chosen,key=lambda x:x[1]))[:1250]
def verify_text(text):
 if re.search(r'(?:我|文件|已经|成功|^|\s)已(?:经)?(?:为你|帮你|成功)?(?:创建|写入|保存|新建|修改|删除|上传|发送|运行|执行|更新|读取|打开)',text):
  return '当前没有操作回执，无法确认执行。请通过工作台选择目标并核验。'
 return text
@lru_cache(maxsize=256)
def meta(path,content):
 headings=[];aliases=[];links=[];lines=[]
 for n,line in enumerate(content.splitlines(),1):
  h=re.match(r'^(#{1,6})\s+(.+)',line)
  if h:
   headings=headings[:len(h[1])-1]+[h[2].strip()]
  if n<=20 and re.match('^(aliases?|别名)[:：]',line):aliases+=re.split('[,，]',re.split('[:：]',line,1)[1].strip(' []'))
  links.extend(re.findall(r'\[\[([^#|\]]+)',line))
  if line.strip():lines.append((n,line[:240],' / '.join(headings)))
 return aliases,links,lines
def enrich(q,docs,hits):
 byname=defaultdict(list);nodes={};extra=[]
 for path,body in docs.items():
  names,links,lines=meta(path,body)
  nodes[path]=(links,lines)
  for key in [Path(path).stem,*names]:
   key=key.strip().strip(chr(34)+chr(39)).casefold()
   if key:byname[key].append(path)
 seeds={p for k,ps in byname.items() if k in q.casefold() for p in ps}
 related=set()
 for p in seeds | {h['path'] for h in hits[:2]}:
  for key in nodes[p][0]:related.update(byname.get(Path(key).stem.casefold(),[]))
 for p in sorted(seeds|related):
  lines=nodes[p][1]
  if not lines:continue
  n,text,section=next((row for row in lines if not row[1].startswith(('#','---','alias','别名'))),lines[0])
  extra.append(dict(path=p,line=n,text=text,score=3 if p in seeds else 1))
 result=[];seen=set()
 for h in hits[:4]+extra+hits[4:]:
  k=h['path'],h['line']
  if k in seen:continue
  seen.add(k)
  title=next((z for n,_,z in nodes[k[0]][1] if n==k[1]),'')
  result.append(dict(h,section=title))
 return result[:10]
def contradictions(rows):
 fields=defaultdict(set)
 for row in rows:
  m=re.search(r'([一-鿿A-Za-z]{2,16})\s*[:：=]\s*([^，。；\n]{1,48})',row['text'])
  if m:fields[m[1]].add(m[2].strip())
 conflicts=[k for k,v in fields.items() if len(v)>1]
 return ('同名字段有不同记录，请核对日期和来源：'+'、'.join(conflicts)+'\n\n') if conflicts else ''

def exact_quantity(text):
 """Solve unambiguous unit and relative-quantity questions without guessing."""
 if len(text)>240:return
 units={'天':86400,'周':604800,'小时':3600,'分钟':60,'秒':1}
 match=re.fullmatch(r'(?:(?:请|综合分析|并|只回答一个数字|只给数字|[，, ])+)?([0-9]{1,6}|[一二三四五六七八九十两])(天|周|小时|分钟|秒)(?:等于|是|有|换算成|合)(?:几|多少)(天|周|小时|分钟|秒)[？?。]?',text)
 if match:
  value,u,v=match.groups()
  n=int(value) if value.isdigit() else '零一二三四五六七八九十'.index(value.replace('两','二'))
  return f'{n*units[u]/units[v]:g}'
 # Only accept a connected, consistent set of literal age constraints.
 if '岁' not in text:return
 parts=re.split('[，。；,;？?]',text)
 facts={};edges=[];target=None
 for part in parts:
  part=part.strip()
  if not part or re.fullmatch('只(?:给|回答|输出)(?:阿拉伯)?数字',part):continue
  pair=re.fullmatch(r'([一-鿿A-Z]{1,3})比([一-鿿A-Z]{1,3})(大|小)([0-9]{1,3})岁',part)
  base=re.fullmatch(r'([一-鿿A-Z]{1,3})([0-9]{1,3})岁',part)
  question=re.fullmatch(r'([一-鿿A-Z]{1,3}?)(?:几|多少)岁',part)
  if pair:
   a,b,sign,n=pair.groups();delta=int(n)*(1 if sign=='大' else -1)
   edges.extend([(b,a,delta),(a,b,-delta)])
  elif base:
   if base[1] in facts:return
   facts[base[1]]=int(base[2])
  elif question and target is None:target=question[1]
  else:return
 for _ in range(len(edges)+1):
  for a,b,n in edges:
   if a not in facts:continue
   if b in facts and facts[b]!=facts[a]+n:return
   facts[b]=facts[a]+n
 if target in facts and all(0<=n<=130 for n in facts.values()):return str(facts[target])
