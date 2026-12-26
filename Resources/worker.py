import os,sys,json,time,select,signal,http.client,traceback,pathlib,resource
Q=pathlib.Path(os.environ['Q_RUNTIME'])
ALLOWED={'Qwen3.5-4B-4bit','Qwen3.5-4B-6bit','gemma-4-e4b-it-4bit'}
origin=os.getppid()
def emit(kind,**data):
 print(json.dumps(dict(event=kind,**data),ensure_ascii=False),flush=True)
def local(request):
 global rt
 key=request.get('model','Qwen3.5-4B-4bit')
 if key not in ALLOWED:raise ValueError('不支持此模型')
 folder=Q/'models'/key
 if not (folder/'verified.local').is_file():raise ValueError('未找到本地模型，请运行「安装运行环境.command」。')
 start=time.monotonic()
 if rt is None or rt[0]!=key:
  emit('status',text='正在加载 '+key)
  import gc
  from mlx_lm import load
  import mlx.core as mx
  rt=None
  gc.collect()
  mx.clear_cache()
  model,tok=load(str(folder),trust_remote_code=False)
  rt=(key,model,tok)
 _,model,tok=rt
 import mlx.core as mx
 from mlx_lm import stream_generate
 from mlx_lm.sample_utils import make_sampler
 messages=request['messages'][:]
 careful=bool(request.get('careful')) and key.startswith('Qwen3.5')
 emit('status',text='正在阅读上下文')
 def encode(think):
  return tok.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,enable_thinking=think)
 ids=encode(False)
 while len(ids)>8192:
  if len(messages)<=2:raise ValueError('本条消息过长，请缩短文字或分段发送文件。')
  messages=messages[2:]
  ids=encode(False)
 if len(messages)<len(request['messages']):emit('short')
 emit('loaded',used=len(ids))
 mx.reset_peak_memory()
 def stream(prompt,n):
  return stream_generate(model,tok,prompt=prompt,max_tokens=n,sampler=make_sampler(temp=0),prefill_step_size=256)
 spent=0
 if careful:
  emit('status',text='正在拟答')
  draft=[]
  check=messages+[{'role':'user','content':'独立作答并给出一份简短可验证的参考解，校对数值、转移的正负号和总量，逻辑题逐项验算真假，原文没有证据的事项标为未知。只列结论和核对所需的公式或数据，不超过 150 字。'}]
  q=tok.apply_chat_template(check,tokenize=True,add_generation_prompt=True,enable_thinking=False)
  if len(q)<=8192:
   for c in stream(q,384):
    draft.append(c.text)
    if c.generation_tokens%64==0:emit('status',text=f'正在拟答 · {c.generation_tokens} token')
   spent=c.generation_tokens
   emit('status',text='正在核对原题')
   instruction='核对以上参考答案。只按原问题要求的格式给出最终答案，纠正错误，不要额外解释。原问题：'+messages[-1]['content']
   ids=tok.apply_chat_template(messages+[{'role':'assistant','content':''.join(draft)},{'role':'user','content':instruction}],
    tokenize=True,add_generation_prompt=True,enable_thinking=False)
  else:
   ids=q
  if len(ids)>8192:
   emit('status',text='上下文较长，改为直接回答')
   ids=encode(False)
   spent=0
 first=None
 update=0
 for c in stream(ids,1536):
  now=time.monotonic()
  if c.text:
   if first is None:first=now
   emit('delta',text=c.text)
  if first and now-update>=.4:
   emit('progress',tokens=c.generation_tokens,speed=round((c.generation_tokens-1)/max(.05,now-first),1),memory=round(mx.get_active_memory()/1e9,2))
   update=now
 end=time.monotonic()
 speed=(c.generation_tokens-1)/max(.01,end-first) if first and c.generation_tokens>3 else 0
 emit('done',seconds=round(end-start,2),first=round(first-start,2) if first else None,tokens=c.generation_tokens,thought=spent,speed=round(speed,1),length=c.finish_reason=='length',memory=round(mx.get_active_memory()/1e9,2),peak=round(mx.get_peak_memory()/1e9,2))
def other(r):
 port=int(r['port'])
 if not 1024<=port<=65535:raise ValueError('请填写 1024 到 65535 之间的端口号。')
 conn=http.client.HTTPConnection('127.0.0.1',port,timeout=6 if r['op']=='list' else 300)
 try:
  if r['op']=='list':
   conn.request('GET','/v1/models')
   response=conn.getresponse()
   if response.status!=200:raise ValueError('没有获取到模型列表，请检查端口和本机服务。')
   items=json.loads(response.read(2000000))['data']
   emit('models',models=[x['id'] for x in items if isinstance(x.get('id'),str) and len(x['id'])<=250 and not x['id'].endswith((':cloud','-cloud'))])
   return
  emit('status',text='正在连接本机服务')
  body=dict(model=r['model'],messages=r['messages'],stream=True,max_tokens=1536)
  conn.request('POST','/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json'})
  response=conn.getresponse()
  if response.status!=200:raise ValueError('本机模型请求失败（HTTP %d），请检查模型名称和上下文长度。'%response.status)
  limited=False
  if 'application/json' in response.getheader('Content-Type',''):
   choice=json.loads(response.read(4000000))['choices'][0]
   limited=choice.get('finish_reason')=='length'
   emit('delta',text=choice['message']['content'] or '')
  else:
   for line in response:
    if not line.startswith(b'data:'):continue
    payload=line[5:].strip()
    if payload==b'[DONE]':break
    data=json.loads(payload)
    if data.get('error'):raise ValueError('本机服务返回错误。')
    for c in data.get('choices',[]):
     limited=limited or c.get('finish_reason')=='length'
     s=c.get('delta',{}).get('content')
     if s:emit('delta',text=s)
  emit('done',length=limited)
 finally:conn.close()
rt=None
until=None
idle=300
last=time.monotonic()
while os.getppid()==origin:
 if rt is not None and time.monotonic()-last>=idle:
  emit('idle');break
 if not select.select([sys.stdin],[],[],1)[0]:continue
 line=sys.stdin.readline()
 if not line:break
 try:
  r=json.loads(line)
  idle=max(1,min(3600,int(r.get('idle',300))))
  if r['op']=='timer':continue
  if r.get('port'):other(r)
  else:local(r)
  last=time.monotonic()
 except Exception as e:
  if isinstance(e,(ConnectionError,TimeoutError)):msg='本机服务未响应，请确认已启动相应服务并检查端口。'
  elif isinstance(e,ValueError):msg=str(e)[:200]
  else:msg='模型运行失败：'+type(e).__name__+' '+str(e)[:140]
  emit('error',text=msg)
  break
