let temp=null,reading=false,docRequest,saveTimer,undoTimer,focusBack,quickMode=false
function stash(){
 const d={text:ask.value,file:attach}
 if(curr())curr().draft=d
 else state.homeDraft=d
}
function draft(){stash();resize();clearTimeout(saveTimer);if(!temp){save();saveTimer=setTimeout(sidebar,300)}}
function restoreDraft(){const d=curr()?curr().draft:state.homeDraft;ask.value=d?.text||'';attach=d?.file||null;resize()}
function temporary(){
 if(blocked())return
 if(temp){pick(state.active);return}
 stash();save();_qi=-1
 temp={id:crypto.randomUUID(),title:'临时对话',msg:[]};restoreDraft();render();ask.focus()
}
function quick(text){
 if(busy||reading||scan||modal.open)return toast('当前任务尚未结束')
 if(!temp)temporary()
 if(text){ask.value+=(ask.value?'\n':'')+text;draft()}
 native({op:'compact'});quickMode=true;document.body.classList.add('quick');ask.focus()
}
function startUI(){
 for(const c of state.chats){if(c.pending?.length)c.paused=true;recover(c)}
 restoreDraft();$('temporary').onclick=temporary
 setTheme(state.theme||'auto')
 if(!test)native({op:'ready',hot:!!state.hot})
}
function plain(m){let {versions,position,back,...answer}=m;return answer}
function recover(c){
 let m=c.msg.at(-1)
 if(!m?.error||!m.versions?.length)return
 let v=m.versions.slice(),i=Math.min(m.back||0,v.length-1)
 c.msg[c.msg.length-1]={...v.splice(i,1)[0],versions:v,position:i}
}
function cycle(dir){
 if(blocked())return
 const c=curr(),m=c.msg.at(-1),v=m.versions.slice()
 v.splice(m.position,0,plain(m))
 let i=(m.position+dir+v.length)%v.length
 c.msg[c.msg.length-1]={...v.splice(i,1)[0],versions:v,position:i}
 render();save()
}
function rerun(careful,model){
 if(blocked())return
 if(queue().length)return toast('请先处理暂停的队列')
 if(model)choose(state.models.indexOf(model))
 let c=curr(),prev=c.msg.pop()
 run(c,careful,prev.error?null:prev)
}
function copyMD(c,i){native({op:'copy',text:exportText(c,'pair',i)});toast('已复制 Markdown')}
function exportDialog(c,mode,i){
 dialog(mode==='handoff'?'整理给 GPT · 仅预览':'Markdown 预览')
 const box=el('textarea','export');box.value=exportText(c,mode,i)
 body.append(box,el('p','','附件只列文件名。请检查内容，确认后自行分享。'),button('复制',()=>{native({op:'copy',text:box.value});modal.close();toast('已复制')}),button('存为 .md',()=>{native({op:'export',text:box.value});modal.close()},'primary'))
}
function preview(text){dialog('附件原文');body.append(el('pre','excerpt',text))}
function offerUndo(c){
 clearTimeout(undoTimer);const b=$('undo');b.hidden=false
 b.onclick=()=>{if(!state.chats.includes(c))state.chats.unshift(c);sidebar();save();b.hidden=true;b.onclick=null}
 undoTimer=setTimeout(()=>{b.hidden=true;b.onclick=null},10000)
}
function searchable(m){return [m.text,m.file?.name,m.file?.text].join(' ').toLowerCase()}
let findIndex=0
function findIn(q){
 $('findbar').hidden=false;$('findtext').value=q;findIndex=0
 $('findtext').focus();if(q)findNext()
}
function findNext(){
 document.querySelectorAll('.match').forEach(a=>a.classList.remove('match'))
 let q=$('findtext').value.trim().toLowerCase(),a=[...$('thread').children].filter((_,i)=>q&&searchable(curr().msg[i]).includes(q))
 let i=findIndex++%a.length
 $('hits').textContent=a.length?(i+1)+' / '+a.length:'无结果'
 if(a.length){a[i].classList.add('match');a[i].scrollIntoView({block:'center'})}
}
function setTheme(v){document.documentElement.dataset.theme=v}
function extraPrefs(){
 const div=el('div')
 div.innerHTML='<label>外观</label><select id="theme"><option value="auto">跟随系统</option><option value="dark">深色</option><option value="light">浅色</option></select><label>个人指令 · 仅内置模型，最多 400 字</label><textarea id="instruction" maxlength="400" rows="3" placeholder="例如，先给结论，再列依据。"></textarea><label><input type="checkbox" id="hot"> ⌥ 空格打开快捷提问（运行时）</label><p>选中文字可用系统服务「用栖语提问」。Esc 返回，临时对话不保存。</p>'
 body.prepend(div);prefs23()
 $('theme').value=state.theme||'auto';$('theme').onchange=e=>{setTheme(state.theme=e.target.value);save()}
 $('instruction').value=state.instruction??'用中文，先给结论，对比优先用表格。区分事实、计划和建议。专业计算列出公式、单位。用户另有格式要求时优先遵守。'
 if(state.instruction==null)$('instruction').value=''
 $('instruction').placeholder='点击下方按钮可使用精简模板，留空则关闭。'
 $('instruction').oninput=e=>{state.instruction=e.target.value;save()}
 $('instruction').after(button('填入精简模板',()=>{const a=$('instruction');if(a.value&&!confirmReplace(a))return;a.value='用中文，先给结论，对比优先用表格。区分事实、计划和建议。专业计算列出公式、单位。用户另有格式要求时优先遵守。';a.dispatchEvent(new Event('input'))}))
 $('hot').checked=!!state.hot;$('hot').onchange=e=>{state.hot=e.target.checked;save();native({op:'hot',hot:state.hot})}
}
function confirmReplace(){toast('请先清空已有指令');return false}
function pieces(){return attach?.items||(attach?[attach]:[])}
function pack(list){attach=list.length?{items:list,name:list.map(a=>a.name).join('、'),text:list.map(a=>'【'+a.name+'】\n'+a.text).join('\n')}:null;draft()}
function paintFiles(){
 const node=$('attachment');node.replaceChildren()
 pieces().forEach((a,i)=>node.append(button(a.name+' · '+a.text.length+' 字',()=>preview(a.text)),button('×',()=>pack(pieces().filter((_,j)=>j!==i)))))
}
function docDone(d){if(docRequest){docRequest(d);docRequest=null}}
async function files(list){
 if(reading||locked||!list.length)return
 const owner=curr(),dest=state.active;reading=true
 try{
 for(const f of Array.from(list)){
 if(pieces().length>=5){toast('一次最多 5 份附件');break}
 if(f.size>8388608){toast('每个文件最多 8 MB');continue}
 const ext=f.name.split('.').pop().toLowerCase()
 let item
 const image=['png','jpg','jpeg','webp'].includes(ext)
 if(image&&chosen().port){toast('图片请选本机内置模型');continue}
 if(image||['pdf','docx','xlsx'].includes(ext)){
 const bytes=await new Promise((resolve,reject)=>{const r=new FileReader();r.onerror=reject;r.onload=()=>resolve(r.result.split(',')[1]);r.readAsDataURL(f)})
 const result=await new Promise(resolve=>{docRequest=resolve;native({op:image?'image':ext,name:f.name,bytes})})
 if(result.cancel)continue
 item={name:result.name,text:result.text||(image?'图片 · 无文字层':'')}
 if(image){item.picture=true;pictures.set(item,bytes)}
 }else if('txt md csv json py swift js ts log html css yaml yml'.split(' ').includes(ext))item={name:f.name,text:await f.text()}
 else{toast('不支持此文件类型');continue}
 if(curr()!==owner||dest!==state.active){toast('对话已切换，请重新添加文件');break}
 if(!item.text?.trim()){toast('未提取到文字，扫描件请先识别');continue}
 if(item.text.length+(attach?.text.length||0)+item.name.length+6+ask.value.length>Math.max(14000,state.context||8192)){toast('总长超过 14000 字，请缩小范围');continue}
 pack([...pieces(),item])
 }
 }catch{toast('附件读取失败')}finally{reading=false;ask.focus()}
}
window.addEventListener('DOMContentLoaded',()=>{
 const undo=el('button','','已删除 · 撤销');undo.id='undo';undo.hidden=true;document.body.append(undo)
 $('findnext').onclick=findNext;$('findtext').oninput=()=>{findIndex=0;findNext()};$('findtext').onkeydown=e=>{if(e.key==='Enter')findNext()}
 $('findclose').onclick=()=>{$('findbar').hidden=true;document.querySelectorAll('.match').forEach(n=>n.classList.remove('match'))}
 let snippet=''
 document.addEventListener('mouseup',e=>{
 if(e.target.closest('#quote'))return
 const sel=getSelection();snippet=sel.toString().trim()
 const btn=$('quote');btn.hidden=!snippet||!$('thread').contains(sel.anchorNode)
 if(!btn.hidden){btn.style.left=Math.min(innerWidth-100,e.clientX)+'px';btn.style.top=Math.max(0,e.clientY-44)+'px'}
 })
 $('quote').onclick=()=>{ask.value+=(ask.value?'\n':'')+snippet.split('\n').map(l=>'> '+l).join('\n')+'\n';draft();$('quote').hidden=true;ask.focus()}
 window.addEventListener('keydown',e=>{
 if(modal.open||e.isComposing)return
 if(e.key==='Escape'){
 if(!$('findbar').hidden)return $('findclose').click()
 if(quickMode&&!busy&&!reading){quickMode=false;document.body.classList.remove('quick');if(temp)temporary();native({op:'back'})}
 }
 })
 window.addEventListener('pagehide',()=>{if(!temp){stash();save()}})
})
