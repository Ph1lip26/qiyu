"""Output a per-test CSV, a human summary and misses; keep generated QA local."""
import json,csv,statistics,sys
from pathlib import Path
from collections import defaultdict
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
lines=['# Qiyu Bench v1 · 栖语 2.3.0','','Apple M5 · 16 GiB。现有 Qwen3.5 4B 4bit 与 9B Uncensored 4bit，每组 300 个合成用例。','', '每项按预设答案或程序断言判定。短答忽略部分标点、空格，单位、表达方式或附加说明仍可能判错。长文和记忆验证代号，文件变更使用独立样例目录，权限项直接检查路径校验器。','', '总分衡量本机应用在这套题上的表现。题目有模板变体，包含确定性程序、工具和模型共同完成的测试，不能用作通用模型排名。数量关系规则在首轮后改过，复测用了同一批题。','','|模型与类别|通过|题数|首字中位秒|任务中位秒|有模型统计的请求|','|---|---:|---:|---:|---:|---:|']
def median(xs):
 return round(statistics.median(xs),3) if xs else '—'
with (out/'逐题结果.csv').open('w',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow('模型 类别 序号 通过 题目 预期 输出 首字秒 完成秒 解码速度 MLX峰值GB 复用token 输入token 回执数'.split())
 miss=[]
 for label,path in zip(['4B','9B'],sys.argv[2:]):
  data=[json.loads(x) for x in Path(path).read_text().splitlines()]
  assert len(data)==len({(x['category'],x['id']) for x in data})==300
  groups=defaultdict(list)
  for x in data:
   c=x['category'];groups[c].append(x);d=x.get('done',{})
   w.writerow([label,c,x['id']+1,int(x['ok']),x['q'],x['expected'],x['result'],x.get('first'),x.get('wall'),d.get('speed'),d.get('peak'),d.get('cached'),d.get('inputs'),len(d.get('receipts',[]))])
   if not x['ok']:miss.append(f"- {label} · {c} {x['id']+1}　{x['q']}　标准答案「{x['expected']}」　实际「{x['result'][:130]}」")
  groups['合计']=data
  for key,xs in groups.items():
   hits=sum(x['ok'] for x in xs)
   n=sum(bool(x.get('done',{}).get('inputs')) for x in xs)
   lines.append('|'+ '|'.join(map(str,[label+' '+key,hits,len(xs),median([x['first'] for x in xs if x.get('first')!=None]),median([x['wall'] for x in xs if x.get('wall')!=None]),n]))+'|')
lines+=['','## 失败样例','']+miss
(out/'评测报告.md').write_text('\n'.join(lines)+'\n')
