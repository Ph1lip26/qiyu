// Image pixels stay in memory. Only extracted text is saved with a chat.
const pictures=new WeakMap()
function memoryKey(t){
 return (t.replace(/^(请|记住|我|的|以后|现在|已)+/g,'').split(/是|为|改成|改为|喜欢|偏好|[:：，。]/)[0]||'偏好').slice(0,20)
}
function remember(text){
 const rows=state.facts??=[]
 const key=memoryKey(text),date=new Date().toISOString()
 const similar=rows.filter(x=>x.key===key&&x.enabled&&x.text!==text)
 if(similar.length){
  dialog('记忆可能冲突')
  body.append(el('p','','已有记录：'+similar.map(x=>x.text).join('；')),el('p','','新记录：'+text),
   button('替换并保留旧版',()=>{similar.forEach(x=>x.enabled=false);commit()}),button('同时保留',commit))
 }else commit()
 function commit(){
  if(!rows.some(x=>x.text===text&&x.enabled))rows.unshift({text,key,source:curr()?.title||'手动录入',created:date,updated:date,enabled:true,confirmed:true})
  save();modal.close();toast('已确认保存，可在设置里管理')
 }
}
function recall(q){
 if(temp||state.memoryOff)return ''
 let terms=q.match(/[一-鿿]|[a-z0-9]+/ig)||[]
 const rows=(state.facts||[]).filter(x=>x.enabled&&(!x.until||Date.parse(x.until+'T23:59:59')>=Date.now())&&(!x.chat||x.chat===curr()?.id))
 const score=x=>terms.reduce((n,t)=>n+Number(x.text.includes(t)),0)
 return [state.personal,...rows.sort((a,b)=>score(b)-score(a)).slice(0,6).map(x=>x.text)].filter(Boolean).join('\n').slice(0,1350)
}
function manage(){
 dialog('长期记忆 · 仅本机')
 const legacy=el('textarea');legacy.value=state.personal||'';legacy.maxLength=900
 body.append(button(state.memoryOff?'开启聊天记忆':'暂停聊天记忆',()=>{state.memoryOff=!state.memoryOff;save();manage()}),button('新增记忆',()=>memoryCandidate('')),el('label','','原有聊天记忆'),legacy,button('更新原有记忆',()=>{state.personal=legacy.value;save();manage()}))
 for(const x of state.facts||[]){
  const box=el('textarea'),date=el('input');box.value=x.text;date.type='date';date.value=x.until||''
  const label=x.until&&Date.parse(x.until+'T23:59:59')<Date.now()?'过期':x.enabled?'生效':'停用'
  body.append(el('hr'),el('p','',label+' · 已确认 · '+x.source+' · '+x.updated.slice(0,10)),box,el('label','','有效至（留空长期有效）'),date,
  button('保存编辑',()=>{if(box.value.trim()){x.key=memoryKey(x.text=box.value.trim());x.until=date.value;x.updated=new Date().toISOString();save();manage()}}),
  button(x.enabled?'停用':'启用',()=>{x.enabled=!x.enabled;save();manage()}),
  button(x.chat?'改为全局':'仅当前对话',()=>{if(!x.chat&&!curr())return toast('请先选择对话');x.chat=x.chat?null:curr().id;save();manage()}),
  button('删除',()=>{dialog('删除这条记忆？');body.append(el('p','',x.text),button('确认删除',()=>{state.facts=state.facts.filter(y=>y!==x);save();manage()}))}))
 }
}
function prefs23(){
 const panel=el('div')
 panel.innerHTML='<label>上下文预算 · token</label><select id="budget"><option value="8192">8K · 推荐</option><option value="12288">12K</option><option value="16384">16K</option><option value="32768">32K · 仅 4B，9B 限 16K</option></select><p>长输入会增加等待和内存占用。使用图片时自动调用本机 4B，原图不进入聊天历史。</p>'
 body.prepend(panel)
 $('budget').value=state.context||8192
 $('budget').onchange=e=>{state.context=+e.target.value;save()}
 if(!temp)panel.append(button('管理长期记忆',manage))
}
document.addEventListener('paste',e=>{
 const fs=Array.from(e.clipboardData?.files||[]).filter(f=>f.type.startsWith('image/'))
 if(fs.length&&!modal.open){e.preventDefault();files(fs)}
})
