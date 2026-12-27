import subprocess,sys,json
for key in ['Qwen3.5-4B-4bit','Qwen3.5-9B-Uncensored-4bit']:
 with subprocess.Popen([sys.executable,'-Bu',sys.argv[1]],stdin=-1,stdout=-1,text=True) as p:
  p.stdin.write(json.dumps(dict(op='ask',model=key,messages=[dict(role='user',content='17乘以23等于多少？只输出数字。')],thinking=True))+'\n');p.stdin.flush()
  a='';n=0
  for l in p.stdout:
   d=json.loads(l);ev=d['event']
   if ev=='thought':n+=len(d['text'])
   if ev=='delta':a+=d['text']
   if ev=='error':raise Exception(d)
   if ev=='done':break
  print(key,n,len(a),a.strip()=='391',flush=True)
  assert n and a.strip()=='391'
  p.stdin.close()
