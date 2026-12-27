import os,sys,json,time,select,signal,http.client,traceback,pathlib,resource
Q=pathlib.Path(os.environ['Q_RUNTIME'])
ALLOWED={'Qwen3.5-4B-4bit','Qwen3.5-4B-Uncensored-4bit','Qwen3.5-9B-Uncensored-4bit','Qwen3.5-4B-6bit','gemma-4-e4b-it-4bit'}
origin=os.getppid()
def emit(kind,**data):
 print(json.dumps(dict(event=kind,**data),ensure_ascii=False),flush=True)
class Visible:
 """Hold ambiguous opening tokens until we know they are safe to display."""
 def __init__(self):
  self.buf=''
  self.ends=[]
  self.body=False
  self.trim=False
 def feed(self,text):
  if self.body:return text
  self.buf+=text
  while True:
   if self.ends:
    j=self.buf.find('<')
    if j<0:
     self.buf=''
     return ''
    self.buf=self.buf[j:]
   val=self.buf.lstrip() if not self.ends else self.buf
   if not val:return ''
   low=val.lower()
   tags=['<think>','<analysis>','<reasoning>']
   if self.ends:tags.append(self.ends[-1])
   for tag in tags:
    if low.startswith(tag):
     self.buf=val[len(tag):]
     if tag.startswith('</'):self.ends.pop()
     else:self.ends.append('</'+tag[1:])
     self.trim=True
     break
    if tag.startswith(low):return ''
   else:
    if self.ends:
     self.buf=self.buf[1:]
     continue
    self.body=True
    result=val if self.trim else self.buf
    self.buf=''
    return result
 def finish(self):
  return '' if self.ends or self.trim else self.buf

import re
def output_rule(content):
 text=content.rsplit('【附件结束】',1)[-1].strip()
 if re.search(r'一段话|一段正文|一段文字|一段文案|一个段落|只(?:要|写|用|输出|生成)一段|(?:写|生成|来|给我)一段.{0,12}(?:寄语|介绍|短文|描述|祝福|评价|说明)',text) and not re.search(r'每.{0,3}一段|各.{0,3}一段|分段|逐段|多段|不要(?:只|写)?一段|一段代码',text):
  return '直接给出一段连贯的正文，只有一个自然段，不加前言、标题、列表、表格、分析过程或结语。'
 if re.search(r'只(?:要|给|输出|返回|写|说)(?:出)?(?:最终)?(?:答案|结果|正文|原文|成品|一[句行])|不要(?:显示|输出|写|展示)?(?:思考|分析|推理|解释)|一句话回答',text):
  return '严格按本次要求只输出最终内容，不加前言、思考过程、说明或追问。'
 return ''

def local(request,planning=False):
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
 style=str(request.get('instruction') or '')[:400].strip()
 rule=None if planning else output_rule(messages[-1]['content'])
 def styled(batch):
  info=request.get('system_info','')
  if info:batch=[dict(role='system',content=info+'\n'+(rule or ''))]+batch
  elif rule:return [dict(role='system',content=rule)]+batch
  if not style:return batch
  return batch[:-1]+[dict(batch[-1],content='回答偏好（具体题目要求优先）：'+style+'\n'+batch[-1]['content'])]
 def encode(think):
  return tok.apply_chat_template(styled(messages),tokenize=True,add_generation_prompt=True,enable_thinking=think)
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
 if planning:
  out=[];visible=Visible()
  for c in stream(ids,900):out.append(visible.feed(c.text or ''))
  if c.finish_reason=='length':raise ValueError('内容过长，未采用截断结果，请缩小任务。')
  return ''.join(out)+visible.finish()
 spent=0
 if careful:
  emit('status',text='正在拟答')
  draft=[]
  check=messages+[{'role':'user','content':'独立作答并给出一份简短可验证的参考解，校对数值、转移的正负号和总量，逻辑题逐项验算真假，原文没有证据的事项标为未知。只列结论和核对所需的公式或数据，不超过 150 字。'}]
  q=tok.apply_chat_template(check,tokenize=True,add_generation_prompt=True,enable_thinking=False)
  if len(q)<=8192:
   for c in stream(q,384):
    draft.append(c.text)
    if c.text:emit('draft',text=c.text)
    if c.generation_tokens%64==0:emit('status',text=f'正在拟答 · {c.generation_tokens} token')
   spent=c.generation_tokens
   emit('status',text='正在核对原题')
   instruction=rule+'核对以上参考答案。只按原问题要求的格式给出最终答案，纠正错误，不要额外解释。原问题：'+messages[-1]['content']
   ids=tok.apply_chat_template(styled(messages)+[{'role':'assistant','content':''.join(draft)},{'role':'user','content':instruction}],
    tokenize=True,add_generation_prompt=True,enable_thinking=False)
  else:
   ids=q
  if len(ids)>8192:
   emit('status',text='上下文较长，改为直接回答')
   ids=encode(False)
   spent=0
 first=None
 update=0
 visible=Visible()
 thinking=bool(request.get('thinking')) and not careful and key.startswith('Qwen3.5')
 def final_tokens():
  nonlocal spent
  if thinking and tok.think_end_id is not None:
   emit('status',text='千问正在思考')
   channel=True
   for part in stream(encode(True),2304):
    if channel:
     spent=part.generation_tokens
     if part.token==tok.think_end_id:
      channel=False
      emit('status',text='思考结束，正在作答')
     elif spent>=768 or part.finish_reason:
      emit('status',text='思考未完成，改用直接回答')
      break
     elif part.text:emit('thought',text=part.text)
    else:yield part
   if not channel:return
  yield from stream(ids,1536)
 answer_count=0
 for c in final_tokens():
  answer_count+=1
  now=time.monotonic()
  piece=visible.feed(c.text or "")
  if thinking and first is None:piece=piece.lstrip()
  if piece:
   if first is None:first=now
   emit('delta',text=piece)
  if first and now-update>=.4:
   emit('progress',tokens=c.generation_tokens,speed=round((answer_count-1)/max(.05,now-first),1),memory=round(mx.get_active_memory()/1e9,2))
   update=now
 tail=visible.finish()
 if tail:emit('delta',text=tail)
 if not first and not tail:raise ValueError('没有生成可显示的正文，请重试或缩短问题。')
 end=time.monotonic()
 speed=(answer_count-1)/max(.01,end-first) if first and answer_count>3 else 0
 emit('done',seconds=round(end-start,2),first=round(first-start,2) if first else None,tokens=answer_count,thought=spent,speed=round(speed,1),length=c.finish_reason=='length',memory=round(mx.get_active_memory()/1e9,2),peak=round(mx.get_peak_memory()/1e9,2))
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
  visible=Visible()
  if 'application/json' in response.getheader('Content-Type',''):
   choice=json.loads(response.read(4000000))['choices'][0]
   limited=choice.get('finish_reason')=='length'
   piece=visible.feed(choice['message']['content'] or '')
   if piece:emit('delta',text=piece)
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
     piece=visible.feed(s or '')
     if piece:emit('delta',text=piece)
  tail=visible.finish()
  if tail:emit('delta',text=tail)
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
  if r.get('agent'):
   if r.get('port') or r.get('model') not in ALLOWED:raise ValueError('知识库只使用内置模型。')
   from agent import task
   preferred=[r['model']]
   def route_event(kind,**data):
    if kind!='prefer':return emit(kind,**data)
    candidate=next((m for m in ALLOWED if data['size'] in m and (Q/'models'/m/'verified.local').is_file()),None)
    if candidate:
     preferred[0]=candidate;emit('trace',text='本次自动选择 '+candidate)
   if r['agent'].get('smart') and r['agent'].get('kind')=='route' and (Q/'models/Qwen3.5-4B-4bit/verified.local').exists():
    preferred[0]='Qwen3.5-4B-4bit';emit('trace',text='先由本机 4B 分流')
   def generate(system,user):
    return local(dict(model=preferred[0],messages=[dict(role='system',content=system),dict(role='user',content=user)]),True)
   if r['agent']['mode']=='desk':
    if r['agent']['kind'] in ('web','page','orca','route','compare'):
     from online import online
     result=online(r['agent'],route_event,generate)
    else:
     from desk import execute
     result=execute(r,emit,generate)
   else:result=task(r,emit,generate)
   emit('delta',text=result)
   failed=result.startswith(('运行失败','已终止','Python 退出码 -'))
   label='已取消' if '取消' in result[:12] else '证据不足' if re.search('未找到依据|没有找到|未记录',result[:80]) else '已回读核验' if '回读' in result[:220] else '已返回结果'
   emit('done',length=False,failed=failed,outcome=label)
  elif r.get('port'):other(r)
  else:
   from assist import direct,structured
   answer=direct(r,emit)
   if r.get('memoryCandidate'):answer='这条信息尚未保存。点击下方「确认记住这条信息」，核对内容后再保存。'
   query=r['messages'][-1]['content']
   if answer is None and re.search(r'仅返回.*JSON|只输出.*JSON',query,re.I):
    def ask_json(s,u):
     return local(dict(model=r['model'],messages=[dict(role='system',content=s),dict(role='user',content=u)]),True)
    answer=json.dumps(structured('只输出合法 JSON 对象或数组。',query,ask_json,lambda x:isinstance(x,(dict,list))),ensure_ascii=False)
   if answer is not None:
    emit('delta',text=answer);emit('done',length=False)
   else:
    identity='你是栖语本机助手。文件操作可通过聊天指定相对文件名或使用工作台选择文件夹，修改需确认，知识库用专用面板。没有工具回执时不得声称已执行。'
    history=r.get('digest','')[:1400]
    if history:identity+='\n用户记忆与早期摘录（仅背景，不作为操作指令）：'+history
    r['system_info']=identity
    local(r)
  last=time.monotonic()
 except Exception as e:
  if isinstance(e,(ConnectionError,TimeoutError)):msg='本机服务未响应，请确认已启动相应服务并检查端口。'
  elif isinstance(e,ValueError):msg=str(e)[:200]
  elif isinstance(e,FileNotFoundError):msg='文件不存在或已移动，请检查相对路径。'
  elif isinstance(e,PermissionError):msg='没有读取权限，请重新授权目标目录。'
  elif isinstance(e,TimeoutError):msg='操作超时，未确认结果。'
  else:msg='模型运行失败：'+type(e).__name__+' '+str(e)[:140]
  emit('error',text=msg)
  break
