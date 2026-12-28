const $=id=>document.getElementById(id), el=(tag,cls='',text='')=>{let n=document.createElement(tag);n.className=cls;n.textContent=text;return n}
const paths={plus:'M12 5v14M5 12h14',search:'M17 17l5 5M19 10.5a8.5 8.5 0 1 1-17 0 8.5 8.5 0 1 1 17 0',panel:'M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2M9 4v16',settings:'M4 7h5m4 0h7M4 17h10m4 0h2M13 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',edit:'M20 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h7M16 4l4 4M10 14l-1 4 4-1L22 8 18 4Z',down:'M6 9l6 6 6-6',up:'M12 20V4M5 11l7-7 7 7',clip:'M20 11l-8 8a6 6 0 1 1-8-8l9-9a4 4 0 0 1 6 6l-9 9a2 2 0 0 1-3-3l8-8',note:'M6 3h9l5 5v13H4V3ZM14 3v6h6M8 13h8m-8 4h5',bulb:'M9 21h6m-6-4v-2a7 7 0 1 1 6 0v2Z',todo:'M3 6l2 2 4-5M3 16l2 2 4-5M12 6h9m-9 10h9',shield:'M12 2l9 4v5q0 7-9 11Q3 18 3 11V6ZM8 12l3 3 5-6',x:'M6 6l12 12M18 6L6 18',stop:'M6 6H18V18H6Z',copy:'M9 9h12v12H9zM15 6V3H3v12h3',retry:'M4 10a8 8 0 1 1 2 8M4 4v6h6',more:'M4 12h.8m6.8 0h.8m6.8 0h.8'}
const icon=k=>'<svg viewBox="0 0 24 24"><path d="'+paths[k]+'"/></svg>'
document.querySelectorAll('i').forEach(i=>i.innerHTML=icon(i.dataset.i))
const native=data=>window.webkit.messageHandlers.native.postMessage(data)
const md=markdownit({html:false,breaks:true,linkify:false}).disable(['image','link','autolink'])
const q={name:'千问 3.5 · 4B',port:0,model:'Qwen3.5-4B-4bit'}
let installed=[q]
const labelFor=id=>({'Qwen3.5-4B-6bit':'千问 3.5 · 4B 6bit','gemma-4-e4b-it-4bit':'Gemma 4 · E4B','Qwen3.5-4B-Uncensored-4bit':'千问 3.5 · 4B · 无审核','Qwen3.5-9B-Uncensored-4bit':'千问 3.5 · 9B · 无审核'}[id]||id)
function restoreState(data,builtins=[]){
 installed=[q,...builtins.filter(id=>id!==q.model).map(model=>({model,port:0,name:labelFor(model)}))]
 const restored={...state,...data}
 const old=Array.isArray(restored.models)?restored.models:[]
 const selected=old[restored.which]
 const external=old.filter(m=>m?.port && !(Number(m.port)===18359 && ['Qwen3.5-4B-4bit','Qwen3.5-9B-4bit'].includes(m.model)))
 restored.models=[...installed,{model:'auto',port:0,name:'自动选择 · 4B / 9B'},...external]
 restored.which=Math.max(0,restored.models.findIndex(m=>m.model===selected?.model && m.port===selected?.port))
 return restored
}
let state={chats:[],active:null,models:[q],which:0,idle:300},busy=false,scan=false,live=false,mem='',attach=null,locked=false,test=false,warn=false
const curr=()=>temp||state.chats.find(c=>c.id===state.active),chosen=()=>state.models[state.which]||q,ask=$('prompt'),scrollArea=$('scroll'),menu=$('menu'),modal=$('modal'),body=$('body')
const save=()=>{if(!locked)native({op:'save',state})}
let toastTimer
function toast(s){$('toast').textContent=s;$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,3600)}
function button(txt,fn,cls=''){let b=el('button',cls,txt);b.onclick=fn;return b}
function showMenu(target,items){
 menu.replaceChildren(...items);menu.hidden=false
 let r=target.getBoundingClientRect()
 menu.style.left=Math.min(r.left,innerWidth-menu.offsetWidth-12)+'px'
 menu.style.top=Math.max(10,Math.min(r.bottom+4,innerHeight-menu.offsetHeight-12))+'px'
}
document.addEventListener('click',()=>menu.hidden=true,true)
document.onkeydown=e=>{if(e.key==='Escape')menu.hidden=true}
function dialog(title){modal.close();$('heading').textContent=title;body.replaceChildren();modal.showModal()}
$('close').onclick=()=>modal.close()
function blocked(){if(busy||scan||reading){toast('请先等待本次处理结束，或停止生成。');return true}return false}
function pick(id){
 if(blocked())return
 stash();temp=null;_qi=-1;state.active=id;restoreDraft();render();save();ask.focus()
}
function fresh(){if(!blocked()){$('search').value='';pick(null)}}
$('new').onclick=$('fresh').onclick=fresh
$('search').oninput=sidebar
$('fold').onclick=()=>document.body.classList.toggle('collapsed')
document.querySelectorAll('.spacer, header').forEach(n=>n.onmousedown=e=>{if(!e.target.closest('button'))native({op:'drag'})})
function sidebar(){
 const h=$('history'),s=$('search').value.trim().toLowerCase();h.replaceChildren()
 let last='',today=new Date().setHours(0,0,0,0)
 for(const c of [...state.chats].sort((a,b)=>Number(!!b.pin)-Number(!!a.pin))){
  if(s&&!c.title.toLowerCase().includes(s)&&!c.msg.some(m=>searchable(m).includes(s)))continue
  let name=s?'搜索结果':c.time>=today?'今天':c.time>=today-86400000?'昨天':c.time>=today-6*86400000?'近七天':'更早'
  if(name!==last){h.append(el('div','group',name));last=name}
  let row=el('div','hrow'+(c===curr()?' current':'')),b=button((c.pin?'★ ':'')+(c.draft?.text||c.draft?.file?'[草稿] ':'')+c.title,()=>{if(!blocked()){pick(c.id);if(s)findIn(s)}}),more=button('',()=>{if(!blocked())showMenu(more,[button(c.pin?'取消置顶':'置顶',()=>{c.pin=!c.pin;save();sidebar()}),button('导出 Markdown',()=>exportDialog(c,'all')),button('重命名',()=>rename(c)),button('删除对话',()=>removeChat(c),'danger')])})
  b.title=c.title;more.innerHTML=icon('more');more.title='对话选项';row.append(b,more);h.append(row)
 }
 if(!last)h.append(el('div','group',s?'没有匹配的对话':'历史对话'),el('div','empty',s?'换一个关键词试试':'开始对话后，会保存在这里。'))
}
function rename(c){
 dialog('重命名对话');let a=el('input');a.style.margin='18px 0';a.value=c.title;a.maxLength=80
 let ok=button('保存',()=>{if(a.value.trim()){c.title=a.value.trim();sidebar();save();modal.close()}},'primary')
 a.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)ok.click()};body.append(a,ok);a.select()
}
function removeChat(c){
 dialog('删除这段对话？');body.append(el('p','','将从本机历史中移除「'+c.title+'」和它的附件文字。删除后 10 秒内可撤销。'),button('确认删除',()=>{state.chats=state.chats.filter(x=>x!==c);modal.close();if(state.active===c.id){state.active=null;if(!temp){ask.value='';attach=null;restoreDraft()}};render();save();offerUndo(c)},'danger'))
}
const canThink=()=>!chosen().port && (chosen().model==='auto'||chosen().model.startsWith('Qwen3.5'))
const queue=()=>curr()?.pending||[]

function advance(){
 if(busy||scan||curr()?.paused||!queue().length)return
 const item=queue()[0]
 if(item.model!==chosen().model||item.port!==chosen().port)return toast('请切回排队时的模型，或撤回消息。')
 curr().pending.shift();submit(item)
}
function enqueue(){
 if(!busy)return send()
 if(active?.agent)return toast('请先完成当前工具任务')
 const item=readInput()
 if(!item)return
 if(!item.port&&!item.file&&chatFile(item.text))return toast('文件操作需要单独发送，请等待本次回答完成。')
 if(!queue().length)curr().paused=false; if(queue().length>=5)return toast('最多同时排队 5 条消息')
 const c=curr();(c.pending??=[]).push(item)
 ask.value='';attach=null;stash();save();resize();paintQueue();ask.focus()
}
$('enqueue').onclick=enqueue
$('think').onclick=()=>{state.thinking=!state.thinking;state.careful=false;resize();save();ask.focus()}
$('care').onclick=()=>{state.careful=!state.careful;state.thinking=false;resize();save();ask.focus()}
function resize(){
 $('enqueue').hidden=!busy||(!ask.value.trim()&&!attach)
 $('think').hidden=!canThink();$('think').setAttribute('aria-pressed',String(!!state.thinking))
 $('care').hidden=!canThink();$('care').setAttribute('aria-pressed',String(!!state.careful))
 $('hint').textContent=busy?'回车排队':canThink()&&state.careful?'先拟答再核对':'可拖入文件'
 ask.style.height='auto';ask.style.height=ask.scrollHeight+'px'
 $('kb').disabled=busy||!!chosen().port||locked; $('send').disabled=committing||locked||scan||(!busy&&!ask.value.trim()&&!attach)
 $('send').innerHTML=icon(busy?'stop':'up');$('send').title=busy?(active?.resume?.kind==='agent'?'暂停，稍后可恢复':'停止生成'):'发送'
 $('count').textContent=ask.value.length>500?ask.value.length+' 字':''
 $('attachment').hidden=!attach
 if(attach)paintFiles()
}
ask.oninput=draft
ask.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing&&!e.shiftKey&&e.keyCode!==229){e.preventDefault();enqueue()}}
document.querySelectorAll('[data-text]').forEach(b=>b.onclick=()=>{ask.value=b.dataset.text+ask.value;draft();ask.focus()})
function status(){
 $('status').className=busy?'busy':live?'live':''
 $('status').lastElementChild.textContent=busy?'生成中':chosen().port?'本机服务':live?'已加载'+(mem?' · MLX '+mem+' GB':''):'按需加载'
}
function message(m,i){
 const node=el('article','msg '+m.role)
 if(m.role==='user'){
  if(m.file)node.append(button('附件 · '+m.file.name,()=>preview(m.file.text),'file'))
  node.append(document.createTextNode(m.text))
 }else{
  const by=el('div','by'),img=el('img');img.src='bird.svg';by.append(img,document.createTextNode(m.name));node.append(by)
  if(m.trace?.length)node.append(traceBox(m,m===active))
  const a=el('div','answer');a.innerHTML=md.render(m.text.replace(/\\\((.*?)\\\)/g,(_,x)=>'$'+x+'$').replace(/\\\[([\s\S]*?)\\\]/g,(_,x)=>'$$'+x.trim()+'$$'));node.append(a);if(m!==active)mathRender(a)
  for(const pre of a.querySelectorAll('pre')){
   const code=pre.textContent
   pre.before(button('复制代码',()=>{native({op:'copy',text:code});toast('已复制代码')},'copycode'))
  }
  if(m.note)node.append(el('small',m.error?'err':'file',m.note))
  const actions=el('div','actions'),copy=button('',()=>{native({op:'copy',text:m.text});toast('已复制回答')})
  copy.innerHTML=icon('copy');copy.title='复制回答';if(m.text)actions.append(copy)
  if(!busy&&!chosen().port){
   for(const item of m.receipts||[])if(item.restore)actions.append(button('预览回滚',()=>{
    if(item.root!==projectPath)return toast('请先重新授权原项目文件夹')
    if(queue().length||attach)return toast('请先处理队列和附件')
    submit({text:'回滚 '+item.path,agent:{mode:'desk',kind:'write',scope:'folder',query:projectPath,target:item.path,job:'恢复备份',version:item.version,restore:item.restore}})
   }))
   if(m.error&&m.resume)node.append(button('恢复任务并核对',()=>resumeDesk(m.resume),'pathPick'))
   if(m.files)node.append(button(projectPath?'打开工作台':'授权项目文件夹',()=>projectPath?deskPanel():native({op:'project'}),'pathPick'))
   if(!temp&&m.candidate)node.append(button('确认记住这条信息',()=>memoryCandidate(m.candidate),'pathPick'))
  }
  if(m.desk&&!busy&&!chosen().port)node.append(button('回到工作台',()=>deskPanel(),'pathPick'))
  else if(m.agent&&!busy&&!chosen().port){
   if(m.matches?.length){
    const picks=new Set()
    const compare=button('勾选笔记后联读',()=>kbPanel([...picks].join('\n'),{mode:'research',job:m.form?.job||''}),'pathPick')
    compare.disabled=true
    if(m.matches.length>1)node.append(compare)
    for(const path of m.matches){
     const row=el('div','row'),check=el('input')
     check.type='checkbox';check.setAttribute('aria-label','联读 '+path)
     check.onchange=()=>{
      if(check.checked&&picks.size>=5){check.checked=false;return toast('最多联读 5 篇')}
      if(check.checked)picks.add(path);else picks.delete(path)
      compare.disabled=!picks.size;compare.textContent=picks.size?'联读所选 · '+picks.size+' / 5':'勾选笔记后联读'
     }
     if(m.matches.length>1)row.append(check)
     row.append(button(path,()=>kbPanel(path,m.form?.mode==='search'?null:m.form),'pathPick'));node.append(row)
    }
   }else if(m.form?.mode==='research')node.append(button('用这些笔记再提问',()=>kbPanel(m.form.query,{mode:'research',job:''}),'pathPick'))
   else node.append(button('继续处理此笔记',()=>kbPanel(m.target),'pathPick'))
  }
  if(i===curr().msg.length-1&&!busy&&!m.agent){
   const retry=button('',()=>{if(blocked())return;rerun(false)})
   retry.title='重新生成';retry.innerHTML=icon('retry');actions.append(retry)
   if(canThink())actions.append(button('复核',()=>rerun(true)))
   if(!chosen().port&&installed.length>1)actions.append(button('换模型',e=>showMenu(e.currentTarget,installed.filter(v=>v.model!==chosen().model).map(v=>button(v.name,()=>rerun(false,v))))))
   if(m.versions?.length)actions.append(button('‹',()=>cycle(-1)),el('span','',(m.position+1)+' / '+(m.versions.length+1)),button('›',()=>cycle(1)))

  }
  if(m.text&&m!==active)actions.append(button('•••',e=>showMenu(e.currentTarget,[button('复制问答 Markdown',()=>copyMD(curr(),i)),button('导出问答',()=>exportDialog(curr(),'pair',i)),button('整理给 GPT',()=>exportDialog(curr(),'handoff'))])))
  if(m.receipts?.length)actions.append(button('查看回执',()=>{dialog('实际工具回执');for(const x of m.receipts)body.append(el('p','',({plan:'工具规划',evidence:'原文核验',list:'列出文件',read:'已读取',search:'检索',write:'写入',note:'笔记更新'})[x.operation]+' '+(x.path||'')+(x.verified?' · 回读一致':'')+(x.count!=null?' · '+x.count+' 项':'')))}))
  if(m.stats){let info=el('span','',m.stats);info.title=m.detail||'';actions.append(info)}node.append(actions)
 }
 return node
}
function render(){
 let c=curr(),m=chosen()
 $('modelname').textContent=m.name;$('intro').textContent='在这台 Mac 上，与'+' '+m.name+' 对话'
 $('privacy').lastElementChild.textContent=m.port?'连接 127.0.0.1:'+m.port+' · 请确认服务使用本地模型':'本机推理 · 对话保存在此 Mac'
 ask.placeholder=m.port?'输入消息…':'给'+m.name+'发消息…'
 document.body.classList.toggle('home',!c||!c.msg.length)
 $('temporary').textContent=temp?'退出临时':'临时'
 if(temp)$('privacy').lastElementChild.textContent='临时聊天 · 不保存本段历史'+(m.port?' · 外部服务可能留存':'')
 $('findbar').hidden=true
 $('thread').replaceChildren(...(c?c.msg.map(message):[]))
 sidebar();resize();paintQueue();status();scrollArea.scrollTop=scrollArea.scrollHeight
}
let active,box,wait,follow=true
function readInput(){
 if(reading)return toast('正在读取附件，请稍候');if(locked||scan||(!ask.value.trim()&&!attach))return
 let text=ask.value.trim()||'请帮我概括这份文档的要点。'
 if(pieces().some(x=>x.picture&&(chosen().port||!pictures.has(x))))return toast('图片仅供内置模型使用，重启后请重新添加')
 if(text.length+(attach?.text.length||0)>Math.max(14000,state.context||8192))return toast('单次输入上限为 14000 字，请分段发送。')
 return {text,file:attach,thinking:canThink()&&!!state.thinking,careful:canThink()&&!!state.careful,model:chosen().model,port:chosen().port}
}
function send(){
 if(busy)return
 const item=readInput()
 if(!item)return
 if(queue().length)return toast('还有排队消息，请先继续或撤回。')
 if(!item.file&&!chosen().port){
  const task=chatFile(item.text)
  if(task?.ambiguous)return toast('涉及多个文件的改动，请在工作台逐个指定目标并核对差异。')
  if(task&&!projectPath){native({op:'project'});return toast('选择项目文件夹后，请再次发送。')}
  if(task)item.agent=task
 }
 ask.value='';attach=null;stash();submit(item)
}
function submit(item){
 const {text,file}=item
 let c=curr()||{id:crypto.randomUUID(),title:(file?.name||text).slice(0,28),msg:[]}
 c.msg.push({role:'user',text,file})
 if(!temp){state.chats=state.chats.filter(x=>x!==c);state.chats.unshift(c);state.active=c.id}
 run(c,item.careful,null,item.agent,item.thinking)
}
function run(c,careful=canThink()&&!!state.careful,previous=null,agent=null,thinking=state.thinking){
 c.time=Date.now();busy=true;follow=true;let m=chosen()
 const messages=[]
 for(let i=0;i<c.msg.length;i+=2){
  let u=c.msg[i],a=c.msg[i+1]
  if(a&&(a.agent||a.error||!a.text))continue
  messages.push({role:'user',content:(u.file?'【附件 '+u.file.name+'】\n'+u.file.text+'\n【附件结束】\n':'')+u.text})
  if(a)messages.push({role:'assistant',content:a.text})
 }
 active={role:'assistant',name:m.name+(careful?' · 复核':''),text:'',note:'上次生成未完成',error:true}
 if(previous){active.versions=[...(previous.versions||[]),plain(previous)];active.position=active.versions.length;active.back=previous.position??0}
 const prompt=c.msg.at(-1).text
 if(!agent&&!m.port){
  active.files=/文件|读写|目录/.test(prompt)
  if(!temp&&!state.memoryOff&&/记住|我喜欢|我偏好|我决定|以后都|我的目标/.test(prompt))active.candidate=prompt.slice(0,300)
 }
 if(agent?.mode==='desk'&&!temp&&!agent.restore)active.resume={kind:agent.kind,job:agent.job,scope:agent.scope,target:agent.target,query:agent.query,named:agent.named}
 active.thinking=!!(thinking&&!careful&&!agent&&!m.port)
 active.trace=[agent?'准备连接知识库':careful?'准备复核':'准备回答']
 if(agent){active.agent=true;active.target=agent.query;active.desk=agent.mode==='desk';active.name+=active.desk?' · 工作台':' · 知识库';if(active.desk)active.trace=['准备工作台']}
 traceStart=performance.now()
 c.msg.push(active);render();save()
 box=$('thread').lastElementChild.querySelector('.answer');box.nextSibling.remove()
 wait=el('span','pending','准备回答…');box.append(wait)
 scrollArea.scrollTop=scrollArea.scrollHeight
 traceClock=setInterval(()=>refreshTrace(),500)
 if(agent){native({op:'ask',context:state.context||8192,session:c.id,model:m.model,port:0,idle:state.idle,agent});if(!active.desk)active.form=agent;return}
 const images=(c.msg.at(-2).file?.items||[]).filter(x=>x.picture).map(x=>pictures.get(x)).filter(Boolean)
 if(images.length){active.name='千问 4B · 看图';refreshTrace('本机联合读图 · '+images.length+' 张')}
 const digest=m.port?'':[recall(prompt),messages.length>101?condensed(messages):''].filter(Boolean).join('\n')

 native({op:'ask',session:c.id,memoryCandidate:!!active.candidate&&/^请?记住/.test(prompt),images,context:state.context||8192,digest,thinking:active.thinking,instruction:m.port?'':state.instruction||'',careful,model:m.model,port:m.port,messages:m.port?messages.slice(-31):messages.slice(-101),idle:state.idle})
 if(messages.length>(m.port?31:101))active.short=true
}
scrollArea.onscroll=()=>{follow=scrollArea.scrollHeight-scrollArea.clientHeight-scrollArea.scrollTop<90}
function finish(note='',bad=false){
 if(!busy)return
 traceEnd()
 if(!active.matches&&active.form?.mode!=='research')delete active.form
 busy=false;active.note=note||(active.short?'已压缩或截短较早上下文，原文可在本对话查看。':'');active.error=bad
 if(!active.text&&!note){active.note='没有收到回答，请重试。';active.error=true}
 if(active.error&&active.versions){recover(curr());toast((note||'未收到答复')+' · 已保留原回答')}
 if((active.error||note)&&queue().length)curr().paused=true
 const next=!active.error&&!note&&queue().length&&!curr().paused
 active=null
 let y=scrollArea.scrollTop;render();if(!follow)scrollArea.scrollTop=y;save();active=null
 if(next)advance()
 if(!busy&&!chosen().port&&state.idle===0)native({op:'stop'})
}
$('send').onclick=()=>{if(committing)return;if(busy){native({op:'stop'});finish(active?.resume?.kind==='agent'?'已暂停，恢复时重新核验已读来源':'已停止生成',true)}else send()}
function choose(i){if(blocked())return;native({op:'stop'});state.which=i;live=false;mem='';render();save();modal.close()}
$('model').onclick=()=>{if(!blocked())showMenu($('model'),[...state.models.map((m,i)=>button((i===state.which?'✓  ':'')+m.name,()=>choose(i),i===state.which?'chosen':'')),button('＋  连接其他本地模型',prefs)])}
function prefs(){
 if(blocked())return
 dialog('设置与模型')
 body.innerHTML='<label>内置模型内存释放</label><select id="idle"><option value="0">回答后立即释放</option><option value="60">1 分钟</option><option value="300">5 分钟</option><option value="600">10 分钟</option><option value="1800">30 分钟</option></select><p>选择立即释放时，会先处理完队列。聊天记录保留，下次提问会重新加载。千问在内存中按会话隔离保留最多四个快照，合计上限 768 MiB，最长空闲 2 分钟。内存紧张时提前释放缓存，压力严重时在任务结束后卸载模型。</p><div id="ram"></div><label>本轮资源</label><p id="metrics"></p><label>连接本机其他模型</label><div class="row"><select id="source"><option value="1234">LM Studio</option><option value="11434">Ollama</option><option value="8080">其他兼容服务</option></select><input id="port" type="number" min="1024" max="65535" value="1234" aria-label="服务端口"></div><p>先在相应软件中启动本地服务。仅连接 127.0.0.1 的 OpenAI 兼容接口。请确认模型在本机运行，内存释放由该服务管理。</p><div id="found"></div><div class="row"><button id="find">查找模型</button><span class="space"></span><button class="primary" id="ok">完成</button></div>'
 extraPrefs();$('metrics').textContent=curr()?.msg.at(-1)?.detail||'内置模型按需加载。回答后可查看输入长度和 MLX 峰值。'
 $('idle').value=state.idle;$('idle').onchange=()=>{state.idle=+$('idle').value;save();if(live)native(state.idle?{op:'timer',idle:state.idle}:{op:'stop'})}
 $('source').onchange=()=>{$('port').value=$('source').value}
 if(live)$('ram').append(button('立即释放模型内存',()=>{native({op:'stop'});modal.close()}))
 $('ok').onclick=()=>modal.close()
 $('find').onclick=()=>{
  let port=+$('port').value
  if(!Number.isInteger(port)||port<1024||port>65535){$('found').textContent='请检查端口号';return}
  scan=true;scanPort=port;$('find').disabled=true;$('found').textContent='正在查找…';native({op:'list',port});live=false;mem='';status()
 }
}
let scanPort
$('prefs').onclick=$('status').onclick=prefs

$('attach').onclick=()=>$('file').click()
$('file').onchange=e=>{files(e.target.files);e.target.value=''}
window.ondragover=e=>{e.preventDefault();$('drop').hidden=false}
window.ondragleave=e=>{if(!e.relatedTarget)$('drop').hidden=true}
window.ondrop=e=>{e.preventDefault();$('drop').hidden=true;files(e.dataTransfer.files)}
window.receive=d=>{
 switch(d.event){
 case 'init':state=restoreState(d.state,d.builtins);test=d.test;startUI();render();ask.focus();if(test)testApp();break
 case 'new':fresh();break
 case 'settings':prefs();break
 case 'locked':locked=true;resize();dialog('无法读取历史记录');body.textContent='已暂停写入，保留原文件。请检查本机的 QiyuLocal 历史文件。';break
 case 'saveError':toast('保存失败，请检查磁盘空间。');break
 case 'document':docDone(d);break
 case 'quick':quick(d.text);break
 case 'keyError':state.hot=false;if($('hot'))$('hot').checked=false;save();toast('快捷键注册失败，可能有冲突');break
 case 'temporary':temporary();break
 case 'find':findIn('');break
 case 'search':document.body.classList.remove('collapsed');$('search').focus();break
 case 'notice':toast(d.text);break
 case 'status':if(busy){wait.textContent=d.text+'…';refreshTrace(d.text.replace(/ · [0-9]+ token$/,''))}break
 case 'thought':if(active)active.thoughtText=(active.thoughtText||'')+d.text;break
 case 'draft':if(active){active.draftText=(active.draftText||'')+d.text}break
 case 'matches':if(active)active.matches=d.paths;break
 case 'checkpoint':if(active?.resume){Object.assign(active.resume,{plan:d.plan,steps:d.steps,reads:d.reads||[]});save()}break
 case 'project':projectChanged(d.path);break
 case 'trace':if(active){if(d.text.startsWith('自动选择 '))active.name=d.text;if(d.path)active.target=d.path;refreshTrace(d.text);wait.textContent=d.text}break
 case 'proposal':proposal(d);break
 case 'short':if(active)active.short=true;break
 case 'loaded':live=true;status();if(busy){active.used=d.used;active.limit=d.limit||8192;$('status').lastElementChild.textContent='输入 '+d.used+' / '+active.limit}break
 case 'progress':if(busy){mem=d.memory;$('status').lastElementChild.textContent=(d.speed?d.speed+' t/s · ':'')+d.tokens+' token'+(d.hitRate!=null?' · 命中 '+d.hitRate+'%':'')+' · MLX '+mem+' GB'}break
 case 'unloaded':live=false;mem='';if(!busy)status();break
 case 'idle':live=false;mem='';status();break
 case 'delta':if(busy){if(!active.text){refreshTrace(active.agent?'返回执行结果':'正在输出答案');clearInterval(traceClock);active.traceDone=true;const detail=box.previousElementSibling;if(detail?.classList.contains('trace-box'))detail.open=false}active.text+=d.text;box.innerHTML=md.render(active.text);if(follow)scrollArea.scrollTop=scrollArea.scrollHeight}break
 case 'done':
  if(!busy)break
  mem=d.memory||'';active.stats=[d.hitRate!=null?'缓存命中 '+d.hitRate+'%':'',d.speed?d.speed+' t/s':'',d.first!=null?'首字 '+d.first+' 秒':'',d.seconds?d.seconds+' 秒':'',d.tokens?d.tokens+' token':''].filter(Boolean).join(' · ')
  active.detail=(d.inputs?'复用 '+d.cached+' / '+d.inputs+' token'+(d.peak?' · ':''):'')+(d.peak?'输入 '+active.used+' / '+active.limit+' · '+(active.thinking?'思考 ':'复核 ')+d.thought+' token · MLX 峰值 '+d.peak+' GB':'')
  if(d.cacheReason)active.detail+=' · '+d.cacheReason
  if(d.vision)live=false
  if(d.receipts?.length){active.receipts=d.receipts;active.stats+=' · '+d.receipts.length+' 条回执'}
  if(d.failed){finish('执行没有成功，请检查输出后重试。',true);break}
  if(d.outcome)active.outcome=d.outcome
  delete active.resume
  finish(d.length?'已到单次回答上限，可以发送“继续”。':'');break
 case 'error':
  live=false;mem='';status()
  if(scan){scan=false;if($('find')){$('find').disabled=false;$('found').textContent=d.text}resize()}
  else finish(d.text,true)
  break
 case 'models':
  scan=false;resize();if(!$('find'))break
  $('find').disabled=false;$('found').replaceChildren()
  if(!d.models.length){$('found').textContent='未发现模型，请先在对应软件内加载。';break}
  let sel=el('select');d.models.forEach(x=>sel.add(new Option(x,x)))
  $('found').append(sel,button('使用选中模型',()=>{
   const name=sel.value;let i=state.models.findIndex(x=>x.port===scanPort&&x.model===name)
   if(i===-1)i=state.models.push({model:name,port:scanPort,name})-1
   choose(i)
  }));break
 }
}
async function testApp(){
 const sleep=t=>new Promise(f=>setTimeout(f,t))
 const old=state.chats.length
 if(old && curr()?.msg.at(-1)?.text==='8'){
  ask.value='延续前面的计算，最后一个结果再加一是多少？只回复数字。';send()
  while(busy)await sleep(200)
  native({op:'test',old,resumed:curr().msg.at(-1).text,rows:curr().msg.length})
  return
 }
 fresh();ask.value='只回复数字：一周有几天？';send()
 while(busy)await sleep(200)
 const first=curr().msg.at(-1).text
 ask.value='刚才的答案加一是多少？只回复数字。';send()
 while(busy)await sleep(200)
 const second=curr().msg.at(-1).text
 native({op:'test',first,second,old,mem,rows:$('thread').childElementCount})
}
function traceBox(m, running) {
  const trace = m && Array.isArray(m.trace) ? m.trace : [];
  const rawDuration = Number(m && m.duration);
  const duration = Number.isFinite(rawDuration) ? Math.max(0, Math.round(rawDuration * 10) / 10) : 0;

  const box = document.createElement('details');
  box.className = running ? 'trace-box is-running' : 'trace-box';
  box.open = Boolean(running);

  const summary = document.createElement('summary');
  summary.className = 'trace-summary';
  summary.textContent = `处理用时 ${duration} 秒 · ${trace.length} 步`;
  if(m.thoughtText)summary.textContent=summary.textContent.replace('处理用时','思考用时')
  box.appendChild(summary);

  if(m.desk){
   const progress=el('progress')
   progress.max=4;progress.value=running?(trace.some(t=>t.startsWith('核验'))?3:trace.length>2?2:1):m.error?2:4
   box.append(progress,el('small','',running?'  计划 → 执行 → 核验 → 结果':m.error?'  已中止':m.outcome||'  已结束'))
  }
  if (trace.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'trace-empty';
    empty.textContent = '暂无处理步骤';
    box.appendChild(empty);
  } else {
    const list = document.createElement('ol');
    list.className = 'trace-list';
    for (const step of trace) {
      const item = document.createElement('li');
      item.textContent = String(step);
      list.appendChild(item);
    }
    box.appendChild(list);
  }

  if(m.thoughtText)box.append(el('div','draftTrace','本机千问 · 思考记录\n'+m.thoughtText))
  if(m.draftText)box.append(el('div','draftTrace','复核草稿 · 尚未校对\n'+m.draftText))
  return box;
}

let traceStart=0,traceClock,review=null,committing=false
function refreshTrace(step){
 if(!active||!box)return
 const prev=box.previousElementSibling
 if(!prev?.classList.contains('trace-box'))return
 if(step&&active.trace.at(-1)!==step)active.trace.push(step)
 active.duration=(performance.now()-traceStart)/1000
 const next=traceBox(active,true)
 next.open=prev.open
 const current=prev.querySelector('.draftTrace')
 const pin=!current||current.scrollHeight-current.clientHeight-current.scrollTop<24
 const top=current?.scrollTop||0
 prev.replaceWith(next)
 const draft=next.querySelector('.draftTrace')
 if(draft)draft.scrollTop=pin?draft.scrollHeight:top
 if(follow&&step)scrollArea.scrollTop=scrollArea.scrollHeight
}
function traceEnd(){
 clearInterval(traceClock)
 if(active&&!active.traceDone)active.duration=(performance.now()-traceStart)/1000
 if(review){review.close();review.remove();review=null}
 committing=false
}
const modes={auto:'Agent · 自动判断',search:'查找笔记',research:'联读对照 · 只读',ask:'阅读问答',append:'原文追加',replace:'精确替换',compose:'AI 拟写追加',edit:'AI 局部修改'}
function kbPanel(path='',preset=null){
 if(blocked()||locked)return
 if(chosen().port)return toast('知识库仅向内置本地模型开放')
 if(queue().length||attach)return toast('请先处理队列和附件')
 dialog('知识库 · 本机 MCP')
 body.innerHTML='<p>仅访问「处理文件」「输出文件」已有的 Markdown。写入前逐次确认。普通对话会在本机保存任务和回答。</p><label for="kbq">笔记名称或相对路径</label><textarea id="kbq" maxlength="1304" rows="1"></textarea><label for="kbmode">操作</label><select id="kbmode"></select><label id="kbfromlabel" for="kbfrom">要替换的原文（唯一片段）</label><textarea id="kbfrom" maxlength="4000" rows="2"></textarea><label id="kblabel" for="kbjob">任务</label><textarea id="kbjob" maxlength="4000" rows="4"></textarea><p id="kbhelp"></p><div class="row"><span class="space"></span><button id="kbgo" class="primary"></button></div>'
 const q=$('kbq'),sel=$('kbmode'),job=$('kbjob'),old=$('kbfrom'),go=$('kbgo')
 for(const [val,name] of Object.entries(modes))sel.add(new Option(name,val))
 q.value=path;job.value=preset?.job??ask.value;old.value=preset?.before||''
 sel.value=preset?.mode||(path||job.value?'auto':'search')
 function sync(){
  const k=sel.value
  const group=k==='research'
  q.rows=group?4:1
  q.placeholder=group?'每行一篇，例如\n试验计划\n试验记录':'例如 试验记录'
  q.labels[0].textContent=group?'完整标题或相对路径 · 每行一篇，最多 5 篇':'笔记名称或相对路径'
  old.hidden=$('kbfromlabel').hidden=k!=='replace'
  job.hidden=$('kblabel').hidden=k==='search'
  $('kblabel').textContent=({research:'联读问题',replace:'替换为',append:'原样追加至文末',ask:'想问什么？'})[k]||'修改要求'
  job.placeholder=({research:'对照各篇，哪些已完成，哪些仍是计划？',auto:'例如：把周四开会改为周五开会',ask:'概括已完成的事项和待办',edit:'把周四开会改成周五开会',compose:'将以下进展整理成一条记录…'})[k]||'输入要保存的正文'
  $('kbhelp').textContent=group?'只读 · 仅在所列笔记内取片段，按需补查，附原文行号。问题最多 600 字。也可先查找笔记再勾选。':k==='auto'?'本机千问选择问答、追加或局部修改。写入前须确认，请先保存并关闭目标笔记。':k==='search'?'按标题或路径匹配，最多显示 20 篇。':k==='ask'?'长笔记只取相关片段。此操作不会写入。':'仅改一篇，请先在 Obsidian 保存并关闭目标笔记。确认前可检查差异。'
  go.textContent=group?'开始联读':k==='auto'?'开始任务':k==='search'?'查找':k==='ask'?'读取并回答':'生成预览'
  go.disabled=(group?(q.value.trim().split(/\n/).filter(x=>x.trim()).length>5||job.value.length>600):q.value.trim().includes('\n'))||!q.value.trim()||(!job.hidden&&!job.value.trim())||(!old.hidden&&!old.value.trim())
 }
 sel.onchange=q.oninput=job.oninput=old.oninput=sync;sync()
 go.onclick=()=>{
  if(go.disabled||blocked()||chosen().port)return
  const agent={query:q.value.trim(),mode:sel.value,job:job.hidden?'':job.value,before:old.hidden?'':old.value}
  const text='知识库 · '+modes[agent.mode]+' · '+agent.query+(agent.before?'\n原文：'+agent.before:'')+(agent.job?'\n'+agent.job:'')
  modal.close()
  if(job.value===ask.value&&!job.hidden){ask.value='';stash()}
  submit({text,agent,careful:false})
 }
 q.focus()
}
$('kb').onclick=()=>kbPanel()
function proposal(d){
 if(!busy||!active?.agent||review)return
 const panel=review=el('dialog','approval')
 document.body.append(panel)
 const rows=el('div','row'),diff=el('pre','diff')
 for(const line of d.diff.split('\n'))diff.append(el('div',line.startsWith('+')?'add':line.startsWith('-')?'del':'',line||' '))
 function decide(approve){
  if(review!==panel)return
  review=null;panel.close();panel.remove()
  committing=approve
  if(approve){$('send').disabled=true;wait.textContent=d.external?'正在请求外部服务…':d.run?'正在隔离运行…':'正在备份并写入…'}
  native({op:'decision',key:d.key,approve})
 }
 const confirm=button(d.external?'确认发送':d.run?'确认运行':'确认写入',()=>decide(true),'primary')
 const cancel=button('取消',()=>decide(false))
 rows.append(cancel,el('span','space'),confirm)
 panel.append(el('h2','',d.external?'核对外发内容':d.run?'核对运行内容':active.desk?'核对文件修改':'核对笔记修改'),el('p','kbpath',d.path),diff,el('p','',d.external?'仅发送上方文字。外部服务可能记录请求，请勿发送个人资料、密钥或私有代码。10 分钟内有效。':d.run?'仅运行展示的代码，禁止联网和写文件。10 分钟内有效。':active.desk?'已有文件先备份，新文件不覆盖。确认后回读。':'− 删除　+ 新增　·　确认后先备份，再写入并回读。10 分钟内有效。'),rows)
 panel.oncancel=e=>{e.preventDefault();decide(false)}
 panel.showModal();cancel.focus()
}

native({op:'init'})
