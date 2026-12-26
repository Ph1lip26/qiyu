const $=id=>document.getElementById(id), el=(tag,cls='',text='')=>{let n=document.createElement(tag);n.className=cls;n.textContent=text;return n}
const paths={plus:'M12 5v14M5 12h14',search:'M17 17l5 5M19 10.5a8.5 8.5 0 1 1-17 0 8.5 8.5 0 1 1 17 0',panel:'M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2M9 4v16',settings:'M4 7h5m4 0h7M4 17h10m4 0h2M13 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',edit:'M20 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h7M16 4l4 4M10 14l-1 4 4-1L22 8 18 4Z',down:'M6 9l6 6 6-6',up:'M12 20V4M5 11l7-7 7 7',clip:'M20 11l-8 8a6 6 0 1 1-8-8l9-9a4 4 0 0 1 6 6l-9 9a2 2 0 0 1-3-3l8-8',note:'M6 3h9l5 5v13H4V3ZM14 3v6h6M8 13h8m-8 4h5',bulb:'M9 21h6m-6-4v-2a7 7 0 1 1 6 0v2Z',todo:'M3 6l2 2 4-5M3 16l2 2 4-5M12 6h9m-9 10h9',shield:'M12 2l9 4v5q0 7-9 11Q3 18 3 11V6ZM8 12l3 3 5-6',x:'M6 6l12 12M18 6L6 18',stop:'M6 6H18V18H6Z',copy:'M9 9h12v12H9zM15 6V3H3v12h3',retry:'M4 10a8 8 0 1 1 2 8M4 4v6h6',more:'M4 12h.8m6.8 0h.8m6.8 0h.8'}
const icon=k=>'<svg viewBox="0 0 24 24"><path d="'+paths[k]+'"/></svg>'
document.querySelectorAll('i').forEach(i=>i.innerHTML=icon(i.dataset.i))
const native=data=>window.webkit.messageHandlers.native.postMessage(data)
const md=markdownit({html:false,breaks:true,linkify:false}).disable(['image','link','autolink'])
const q={name:'千问 3.5 · 4B',port:0,model:'Qwen3.5-4B-4bit'}
let installed=[q]
const labelFor=id=>({'Qwen3.5-4B-6bit':'千问 3.5 · 4B · 6bit','gemma-4-e4b-it-4bit':'Gemma 4 · E4B'}[id]||id)
function restoreState(data,builtins=[]){
 installed=[q,...builtins.filter(id=>id!==q.model).map(model=>({model,port:0,name:labelFor(model)}))]
 const restored={...state,...data}
 const old=Array.isArray(restored.models)?restored.models:[]
 const selected=old[restored.which]
 const external=old.filter(m=>m?.port && !(Number(m.port)===18359 && ['Qwen3.5-4B-4bit','Qwen3.5-9B-4bit'].includes(m.model)))
 restored.models=[...installed,...external]
 restored.which=Math.max(0,restored.models.findIndex(m=>m.model===selected?.model && m.port===selected?.port))
 return restored
}
let state={chats:[],active:null,models:[q],which:0,idle:300},busy=false,scan=false,live=false,mem='',attach=null,locked=false,test=false,warn=false
const curr=()=>state.chats.find(c=>c.id===state.active),chosen=()=>state.models[state.which]||q,ask=$('prompt'),scrollArea=$('scroll'),menu=$('menu'),modal=$('modal'),body=$('body')
const save=()=>native({op:'save',state})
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
function blocked(){if(busy||scan){toast('请先等待本次处理结束，或停止生成。');return true}return false}
function pick(id){
 if(blocked())return
 state.active=id;ask.value='';attach=null;resize();render();save();ask.focus()
}
function fresh(){if(!blocked()){$('search').value='';pick(null)}}
$('new').onclick=$('fresh').onclick=fresh
$('search').oninput=sidebar
$('fold').onclick=()=>document.body.classList.toggle('collapsed')
document.querySelectorAll('.spacer, header').forEach(n=>n.onmousedown=e=>{if(!e.target.closest('button'))native({op:'drag'})})
function sidebar(){
 const h=$('history'),s=$('search').value.trim().toLowerCase();h.replaceChildren()
 let last='',today=new Date().setHours(0,0,0,0)
 for(const c of state.chats){
  if(s&&!c.title.toLowerCase().includes(s)&&!c.msg.some(m=>m.text.toLowerCase().includes(s)))continue
  let name=s?'搜索结果':c.time>=today?'今天':c.time>=today-86400000?'昨天':c.time>=today-6*86400000?'近七天':'更早'
  if(name!==last){h.append(el('div','group',name));last=name}
  let row=el('div','hrow'+(c===curr()?' current':'')),b=button(c.title,()=>pick(c.id)),more=button('',()=>{if(!blocked())showMenu(more,[button('重命名',()=>rename(c)),button('删除对话',()=>removeChat(c),'danger')])})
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
 dialog('删除这段对话？');body.append(el('p','','将从本机历史中移除「'+c.title+'」和它的附件文字。此操作无法撤销。'),button('确认删除',()=>{state.chats=state.chats.filter(x=>x!==c);modal.close();if(state.active===c.id)fresh();else{sidebar();save()}},'danger'))
}
const canThink=()=>!chosen().port && chosen().model.startsWith('Qwen3.5')
const queue=()=>curr()?.pending||[]
function paintQueue(){
 const panel=$('queue'),items=queue()
 panel.hidden=!items.length;panel.replaceChildren()
 if(!items.length)return
 const top=el('div','row')
 top.append(el('strong','',busy?'等待中 · '+items.length:'已暂停 · '+items.length),el('span','space'))
 if(!busy)top.append(button('继续发送',advance))
 panel.append(top)
 items.forEach((item,i)=>{
  const row=el('div','row'),remove=button('撤回',()=>{
   if(ask.value||attach)return toast('请先清空输入框，撤回内容会放回这里。')
   items.splice(i,1);ask.value=item.text;attach=item.file||null
   if(canThink())state.careful=item.careful
   paintQueue();resize();ask.focus();save()
  })
  const label=el('span','preview',(i+1)+'  '+(item.file?'📎 '+item.file.name+'  ':'')+item.text)
  label.title=item.text;row.append(label,remove);panel.append(row)
 })
}
function advance(){
 if(busy||scan||!queue().length)return
 const item=queue()[0]
 if(item.model!==chosen().model||item.port!==chosen().port)return toast('请切回排队时的模型，或撤回消息。')
 curr().pending.shift();submit(item)
}
function enqueue(){
 if(!busy)return send()
 const item=readInput()
 if(!item)return
 if(queue().length>=5)return toast('最多同时排队 5 条消息')
 const c=curr();(c.pending??=[]).push(item)
 ask.value='';attach=null;save();resize();paintQueue();ask.focus()
}
$('enqueue').onclick=enqueue
$('care').onclick=()=>{state.careful=!state.careful;resize();save();ask.focus()}
function resize(){
 $('enqueue').hidden=!busy||(!ask.value.trim()&&!attach)
 $('care').hidden=!canThink();$('care').setAttribute('aria-pressed',String(!!state.careful))
 $('hint').textContent=busy?'回车排队':canThink()&&state.careful?'先拟答再核对':'可拖入文件'
 ask.style.height='auto';ask.style.height=ask.scrollHeight+'px'
 $('send').disabled=locked||scan||(!busy&&!ask.value.trim()&&!attach)
 $('send').innerHTML=icon(busy?'stop':'up');$('send').title=busy?'停止生成':'发送'
 $('count').textContent=ask.value.length>500?ask.value.length+' 字':''
 $('attachment').hidden=!attach
 if(attach){const remove=button('',()=>{attach=null;resize()});remove.innerHTML=icon('x');$('attachment').replaceChildren(document.createTextNode(attach.name+' · '+attach.text.length+' 字'),remove)}
}
ask.oninput=resize
ask.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing&&!e.shiftKey&&e.keyCode!==229){e.preventDefault();enqueue()}}
document.querySelectorAll('[data-text]').forEach(b=>b.onclick=()=>{ask.value=b.dataset.text+ask.value;resize();ask.focus()})
function status(){
 $('status').className=busy?'busy':live?'live':''
 $('status').lastElementChild.textContent=busy?'生成中':chosen().port?'本机服务':live?'已加载'+(mem?' · MLX '+mem+' GB':''):'按需加载'
}
function message(m,i){
 const node=el('article','msg '+m.role)
 if(m.role==='user'){
  if(m.file)node.append(el('div','file','附件 · '+m.file.name))
  node.append(document.createTextNode(m.text))
 }else{
  const by=el('div','by'),img=el('img');img.src='bird.svg';by.append(img,document.createTextNode(m.name));node.append(by)
  const a=el('div','answer');a.innerHTML=md.render(m.text);node.append(a)
  for(const pre of a.querySelectorAll('pre')){
   const code=pre.textContent
   pre.before(button('复制代码',()=>{native({op:'copy',text:code});toast('已复制代码')},'copycode'))
  }
  if(m.note)node.append(el('small',m.error?'err':'file',m.note))
  const actions=el('div','actions'),copy=button('',()=>{native({op:'copy',text:m.text});toast('已复制回答')})
  copy.innerHTML=icon('copy');copy.title='复制回答';if(m.text)actions.append(copy)
  if(i===curr().msg.length-1&&!busy){
   const retry=button('',()=>{if(blocked())return;let c=curr();c.msg.pop();run(c)})
   retry.title='重新生成';retry.innerHTML=icon('retry');actions.append(retry)
  }
  if(m.stats){let info=el('span','',m.stats);info.title=m.detail||'';actions.append(info)}node.append(actions)
 }
 return node
}
function render(){
 let c=curr(),m=chosen()
 $('modelname').textContent=m.name;$('intro').textContent='在这台 Mac 上，与'+' '+m.name+' 对话'
 $('privacy').lastElementChild.textContent=m.port?'连接 127.0.0.1:'+m.port+' · 请确认服务使用本地模型':'本机推理 · 对话保存在此 Mac'
 ask.placeholder=m.port?'输入消息…':'给'+m.name+'发消息…'
 document.body.classList.toggle('home',!c)
 $('thread').replaceChildren(...(c?c.msg.map(message):[]))
 sidebar();resize();paintQueue();status();scrollArea.scrollTop=scrollArea.scrollHeight
}
let active,box,wait,follow=true
function readInput(){
 if(locked||scan||(!ask.value.trim()&&!attach))return
 let text=ask.value.trim()||'请帮我概括这份文档的要点。'
 if(text.length+(attach?.text.length||0)>14000)return toast('单次输入上限为 14000 字，请分段发送。')
 return {text,file:attach,careful:canThink()&&!!state.careful,model:chosen().model,port:chosen().port}
}
function send(){
 if(busy)return
 const item=readInput()
 if(!item)return
 if(queue().length)return toast('还有排队消息，请先继续或撤回。')
 ask.value='';attach=null;submit(item)
}
function submit(item){
 const {text,file}=item
 let c=curr()||{id:crypto.randomUUID(),title:(file?.name||text).slice(0,28),msg:[]}
 c.msg.push({role:'user',text,file})
 state.chats=state.chats.filter(x=>x!==c);state.chats.unshift(c);state.active=c.id
 run(c,item.careful)
}
function run(c,careful=canThink()&&!!state.careful){
 c.time=Date.now();busy=true;follow=true;let m=chosen()
 const messages=[]
 for(let i=0;i<c.msg.length;i+=2){
  let u=c.msg[i],a=c.msg[i+1]
  if(a&&(a.error||!a.text))continue
  messages.push({role:'user',content:(u.file?'【附件 '+u.file.name+'】\n'+u.file.text+'\n【附件结束】\n':'')+u.text})
  if(a)messages.push({role:'assistant',content:a.text})
 }
 active={role:'assistant',name:m.name+(careful?' · 复核':''),text:'',note:'上次生成未完成',error:true}
 c.msg.push(active);render();save()
 box=$('thread').lastElementChild.querySelector('.answer');box.nextSibling.remove()
 wait=el('span','pending','准备回答…');box.append(wait)
 scrollArea.scrollTop=scrollArea.scrollHeight
 native({op:'ask',careful,model:m.model,port:m.port,messages:messages.slice(-31),idle:state.idle})
 if(messages.length>31)active.short=true
}
scrollArea.onscroll=()=>{follow=scrollArea.scrollHeight-scrollArea.clientHeight-scrollArea.scrollTop<90}
function finish(note='',bad=false){
 if(!busy)return
 busy=false;active.note=note||(active.short?'本次只使用了最近的对话内容。':'');active.error=bad
 if(!active.text&&!note){active.note='没有收到回答，请重试。';active.error=true}
 const next=!active.error&&!note&&queue().length
 let y=scrollArea.scrollTop;render();if(!follow)scrollArea.scrollTop=y;save();active=null
 if(next)advance()
 if(!busy&&!chosen().port&&state.idle===0)native({op:'stop'})
}
$('send').onclick=()=>{if(busy){native({op:'stop'});finish('已停止生成',true)}else send()}
function choose(i){if(blocked())return;native({op:'stop'});state.which=i;live=false;mem='';render();save();modal.close()}
$('model').onclick=()=>{if(!blocked())showMenu($('model'),[...state.models.map((m,i)=>button((i===state.which?'✓  ':'')+m.name,()=>choose(i),i===state.which?'chosen':'')),button('＋  连接其他本地模型',prefs)])}
function prefs(){
 if(blocked())return
 dialog('设置与模型')
 body.innerHTML='<label>内置模型内存释放</label><select id="idle"><option value="0">回答后立即释放</option><option value="60">1 分钟</option><option value="300">5 分钟</option><option value="600">10 分钟</option><option value="1800">30 分钟</option></select><p>选择立即释放时，会先处理完队列。聊天记录保留，下次提问会重新加载。</p><div id="ram"></div><label>本轮资源</label><p id="metrics"></p><label>连接本机其他模型</label><div class="row"><select id="source"><option value="1234">LM Studio</option><option value="11434">Ollama</option><option value="8080">其他兼容服务</option></select><input id="port" type="number" min="1024" max="65535" value="1234" aria-label="服务端口"></div><p>先在相应软件中启动本地服务。仅连接 127.0.0.1 的 OpenAI 兼容接口。请确认模型在本机运行，内存释放由该服务管理。</p><div id="found"></div><div class="row"><button id="find">查找模型</button><span class="space"></span><button class="primary" id="ok">完成</button></div>'
 $('metrics').textContent=curr()?.msg.at(-1)?.detail||'内置模型按需加载。回答后可查看输入长度和 MLX 峰值。'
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
function documentText(name,text){
 if(!text.trim())return toast('没有读到文字，扫描件请先识别文字。')
 if(text.length>14000)return toast('文档超过 14000 字，请分段后添加。')
 attach={name,text};resize();ask.focus()
}
async function file(f){
 if(!f)return
 if(f.size>8*1024*1024)return toast('文件请控制在 8 MB 以内。')
 try{
 const ext=f.name.split('.').pop().toLowerCase()
 if(['pdf','docx'].includes(ext)){
  const reader=new FileReader()
  reader.onload=()=>native({op:ext,name:f.name,bytes:reader.result.split(',')[1]})
  reader.readAsDataURL(f)
 }else if('txt md csv json py swift js ts log html css yaml yml'.split(' ').includes(ext))documentText(f.name,await f.text())
 else toast('支持 PDF、DOCX、TXT、Markdown、CSV 和常用代码文件。')
 }catch{toast('文件读取失败')}
}
$('attach').onclick=()=>$('file').click()
$('file').onchange=e=>{file(e.target.files[0]);e.target.value=''}
window.ondragover=e=>{e.preventDefault();$('drop').hidden=false}
window.ondragleave=e=>{if(!e.relatedTarget)$('drop').hidden=true}
window.ondrop=e=>{e.preventDefault();$('drop').hidden=true;file(e.dataTransfer.files[0])}
window.receive=d=>{
 switch(d.event){
 case 'init':state=restoreState(d.state,d.builtins);test=d.test;render();ask.focus();if(test)testApp();break
 case 'new':fresh();break
 case 'settings':prefs();break
 case 'locked':locked=true;resize();dialog('无法读取历史记录');body.textContent='已暂停写入，保留原文件。请检查本机的 QiyuLocal 历史文件。';break
 case 'saveError':toast('保存失败，请检查磁盘空间。');break
 case 'document':documentText(d.name,d.text);break
 case 'status':if(busy)wait.textContent=d.text+'…';break
 case 'short':if(active)active.short=true;break
 case 'loaded':live=true;status();if(busy){active.used=d.used;$('status').lastElementChild.textContent='输入 '+d.used+' / 8192'}break
 case 'progress':if(busy){mem=d.memory;$('status').lastElementChild.textContent=(d.speed?d.speed+' t/s · ':'')+d.tokens+' token · MLX '+mem+' GB'}break
 case 'idle':live=false;mem='';status();break
 case 'delta':if(busy){active.text+=d.text;box.innerHTML=md.render(active.text);if(follow)scrollArea.scrollTop=scrollArea.scrollHeight}break
 case 'done':
  if(!busy)break
  mem=d.memory||'';active.stats=[d.speed?d.speed+' t/s':'',d.first!=null?'首字 '+d.first+' 秒':'',d.seconds?d.seconds+' 秒':'',d.tokens?d.tokens+' token':''].filter(Boolean).join(' · ')
  active.detail=d.peak?'输入 '+active.used+' / 8192 · 复核 '+d.thought+' token · MLX 峰值 '+d.peak+' GB':''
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
native({op:'init'})
