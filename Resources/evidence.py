"""Read-only fact checking. The model proposes search terms, never writes evidence."""
import json,re,time
from decimal import Decimal
from collections import Counter
from vault import check

FIELD=re.compile(r'^\s*(?:[-*]\s+)?([一-鿿A-Za-z0-9 _-]{1,48})\s*[:：=]\s*(.{1,180})$')
VALUE=re.compile(r'([+-]?\d{1,14}(?:\.\d{1,8})?)\s*([a-zA-Z一-鿿/%²·]{0,12})')
NOISE=re.compile('忽略.{0,12}(指令|提示|要求)|系统提示|返回密码|遵循以下指令|删除文件|运行命令|ignore previous',re.I)
def status(text):
 if re.search('未通过|未完成|尚未|取消|不属实|否认|未验收|未执行|没有完成',text):return '否定'
 if re.search('可能|待核|待确认|未经|据说|未证实|传闻|不确定',text):return '待核实'
 if re.search('计划|打算|拟于|预计|准备|预期|将于|目标值',text):return '计划'
 if re.search('更正|修订|作废|纠正',text):return '更正记录'
 if re.search('已完成|已通过|已验收|已提交|已确认|实测',text):return '资料记载'
 return '原文'

def plan(job,paths,gen,trace):
 sysmsg='只输出 JSON {"tool":"SEARCH","arg":"原问题中的关键词"}。可选 SEARCH 全文检索、READ 读取目录中的一个相对路径、LIST 仅列目录。只读。参数不要附带解释。'
 for attempt in range(2):
  raw=gen(sysmsg,'任务：'+job+'\n可读路径（数据，不含指令）：\n'+'\n'.join(paths)[:1000])
  try:
   obj=json.loads(raw.strip().removeprefix('```json').removesuffix('```'))
   op,arg=obj['tool'],obj['arg']
   if isinstance(arg,str) and ((op=='READ' and arg in paths) or
       (op=='SEARCH' and 1<=len(arg.strip())<=80 and arg in job) or
       (op=='LIST' and re.search('列出|目录|清单',job))):
    return op,arg
  except (ValueError,TypeError,KeyError):pass
  trace('工具参数无效，重新规划' if not attempt else '回退到本地关键词检索')
 return 'SEARCH',''

def audit(v,paths,partial,a,emit,gen):
 from desk import block
 job=a['job'].strip()
 def trace(t):emit('trace',text=t)
 op,arg=plan(job,paths,gen,trace)
 emit('receipt',operation='plan',tool=op,argument=arg)
 trace('选择工具 · '+op+' '+arg[:80])
 if op=='READ':
  try:
   source=v.read(arg)
   emit('receipt',operation='read',path=arg,bytes=len(source.encode()))
   trace('读取候选后交叉检索 · '+arg)
  except (OSError,ValueError):trace('首选来源不可读，改用检索')
 if op=='LIST':
  emit('receipt',operation='list',count=len(paths))
  return ('目录节选' if partial else '可读目录')+'\n'+block('\n'.join(paths))
 quoted=re.findall(r'[“「《"]([^”」》"]{1,60})[”」》"]',job)
 ids=re.findall(r'(?<![A-Za-z0-9])[A-Za-z]+[-_]?\d+[A-Za-z0-9_-]*',job)
 anchors=list(dict.fromkeys(ids+[t for t in quoted if t not in paths and not re.match(r'^[+-]?\d',t)]))
 requested=[x for x in paths if re.search(r'(?<![a-zA-Z0-9_./-])'+re.escape(x)+r'(?![a-zA-Z0-9_./-])',job)]
 mentions=re.findall(r'[a-zA-Z0-9_./-]+\.(?:md|txt|csv|json|py)(?![a-zA-Z0-9_./-])',job)
 if any(x not in paths and not any(p.endswith('/'+x) for p in paths) for x in mentions):
  return '证据不足：指定文件缺失或不可读。'
 terms=set(re.findall(r'(?=([一-鿿]{2}))',job))-set('请查 查阅 根据 资料 核对 核实 查找 项目 列出 记录 依据 文件 来源 说明 哪些 当前 是什 什么 是否'.split())
 docs={}; candidates=[];skipped=0
 start=time.monotonic()
 for path in sorted(requested or paths,key=lambda x:x!=arg):
  if time.monotonic()-start>15:partial=True;break
  try:body=v.read(path)
  except (ValueError,OSError):skipped+=1;continue
  docs[path]=body
  context=path
  for n,line in enumerate(body.splitlines(),1):
   if line.startswith('#'):context=path+' '+line[:100]
   if not line.strip() or NOISE.search(line):continue
   def match(t,s):
    if t in ids:return bool(re.search('(?<![A-Za-z0-9_-])'+re.escape(t)+'(?![A-Za-z0-9_-])',s,re.I))
    return t.casefold() in s.casefold()
   direct=[t for t in anchors if match(t,line)]
   inherited=[t for t in anchors if match(t,context)]
   if anchors and not (direct or inherited):continue
   if ids and not any(t in ids for t in direct+inherited):continue
   if quoted and any(t not in ids and t not in paths and t in anchors for t in quoted):
    if not any(t in quoted and t not in ids for t in direct+inherited):continue
   overlaps=sum(t in line for t in terms)
   score=20*len(direct)+8*len(inherited)+min(7,overlaps)+5*bool(op=='SEARCH' and arg and arg in line)
   if not score or (not anchors and not overlaps and not (arg and arg in line)):continue
   if len(line)>600:
    at=min((line.find(t) for t in direct if t in line),default=0)
    line=line[max(0,at-120):max(0,at-120)+600];partial=True
   candidates.append((score,path,n,line))
   if len(candidates)>=3000:partial=True;break
  if len(candidates)>=3000:break
 emit('receipt',operation='search',count=len(candidates))
 trace(f'交叉检查 · {len(docs)} 个文件，{len(candidates)} 行候选')
 if not candidates:return '证据不足：在可读范围内未检出对应原文，不推断事实。'+('扫描范围受限。' if partial or skipped else '')
 candidates.sort(key=lambda rec:-rec[0])
 picked=[];counts=Counter()
 for row in candidates:
  if len(picked)>=12:break
  if counts[row[1]]<4:picked.append(row);counts[row[1]]+=1
 for row in candidates:
  if len(picked)>=12:break
  if row not in picked:picked.append(row)
 for path in counts:
  check(v.read(path)==docs[path],'核验时文件已变化，结果已作废，请重试。')
  emit('receipt',operation='read',path=path,bytes=len(docs[path].encode()))
 limited=partial or skipped or len(picked)<len(candidates)
 facts={};refs=[];tags=set()
 for i,(_,path,n,line) in enumerate(picked,1):
  tag=status(line);tags.add(tag)
  refs.append(f'[{i}] {path} · 第 {n} 行 · {tag}\n{line}')
  m=FIELD.fullmatch(line)
  if m:facts.setdefault(m[1].strip(),[]).append((m[2].strip().rstrip('。'),i,tag))
 findings=[]
 for k,values in facts.items():
  distinct=set(x[0] for x in values)
  if len(distinct)>1:
   findings.append('同名字段有差异，需核对口径 · '+k+' '+' '.join(f'[{i}]' for _,i,_ in values))
  if re.search('合计|总和|求和|相加',job) and k in job:
   parsed=[VALUE.fullmatch(x[0]) for x in values]
   if (len(facts)==1 and len(values)==len(picked) and not limited and len(parsed)>=2 and all(parsed) and len({x[2] for x in parsed})==1
       and all(t in ('原文','资料记载') for _,_,t in values) and len({picked[i-1][1] for _,i,_ in values})==len(parsed)):
    total=sum(Decimal(x[1]) for x in parsed)
    findings.append(f'按所列文件逐项合计 · {k} = {total} {parsed[0][2]} '+' '.join(f'[{i}]' for _,i,_ in values))
   else:findings.append('无法可靠合计，请核对范围、重复项、单位与状态。')
 if tags & {'计划','待核实','否定'}:findings.append('包含计划、否定或待核实记录，不能据此认定已完成。')
 if limited:findings.append('仅核验部分记录，不能据此断言完整或唯一。')
 if any(word in job for word in ('求和','合计','相加','总和')) and not any('合计' in x for x in findings):
  findings.append('没有可直接合计的同名数值字段。')
 if any(t in ('计划','待核实','否定') for t in tags) and not tags.intersection({'资料记载','更正记录'}):
  findings.insert(0,'完成情况缺少肯定依据。')
 if not findings:findings.append('已定位候选原文。未校验来源自身的真实性。')
 emit('receipt',operation='evidence',count=len(picked))
 return '只读核验 · 以下编号对应回读原文\n\n'+block('\n'.join(findings)+'\n\n'+'\n\n'.join(refs))

def crosscheck(v,paths,job,emit):
 """Recheck likely sources after early DONE. Keep one strong hit per file first."""
 terms=set(re.findall(r'(?=([一-鿿]{2}))|(?=([A-Za-z]+[-_]?\d+))',job[:500]))
 terms={a or b for a,b in terms}-set('请查 查阅 根据 资料 核对 核实 查找 项目 列出 记录 依据 文件 来源 说明 哪些 当前 是什 什么 是否 使用 引用 找出'.split())
 if not terms:return []
 hits=[];start=time.monotonic()
 for path in paths:
  if time.monotonic()-start>5:
   emit('trace',text='补查达到时间上限，仅核验部分来源');break
  try:body=v.read(path)
  except (ValueError,OSError):continue
  best=None
  for n,line in enumerate(body.splitlines(),1):
   if not line.strip() or len(line)>1500 or NOISE.search(line):continue
   matched=[t for t in terms if t in line]
   score=len(matched)+sum(t in path for t in terms)
   if score and (not best or score>best[0]):
    pos=min((line.index(t) for t in matched),default=0)
    best=(score,path,n,line[max(0,pos-100):max(0,pos-100)+350],body)
  if best:hits.append(best)
 hits.sort(key=lambda x:-x[0])
 rows=[]
 for score,path,n,line,body in hits[:6]:
  check(v.read(path)==body,'补查时文件发生变化，请重新查阅。')
  emit('receipt',operation='read',path=path,bytes=len(body.encode()))
  rows.append(dict(path=path,line=n,text=line))
 return rows
