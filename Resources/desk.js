let projectPath=''
function projectChanged(path){
 projectPath=path
 if($('wsRoot')){$('wsScope').value=path?'folder':'vault';$('wsScope').onchange()}
}
const recipes={'资料对照':'比较来源中的一致点、冲突和缺口。逐项给出依据。','进度梳理':'按已完成、计划、待核实分组，保留原始日期。','代码审阅':'先找关键实现，再按影响排列具体问题，指出复现条件及建议。'}
function deskPanel(){
 if(blocked()||locked)return
 if(chosen().port||queue().length||attach)return toast('请选内置模型并处理完队列和附件')
 dialog('工作台 · 默认本机')
 body.innerHTML='<div id="ws"><div class="row"><select id="wsScope"><option value="vault">知识库 · 只读</option><option value="folder">项目文件夹</option></select><button id="wsPick">选择文件夹</button><button id="wsForget">撤销授权</button></div><small id="wsRoot"></small><label>任务类型</label><select id="wsKind"><option value="audit">资料核验 · 原文与行号</option><option value="agent">Agent · 自主查阅</option><option value="route">智能分流 · 4B / 9B / Orca</option><option value="web">联网搜索</option><option value="compare">多来源正文对照</option><option value="page">读取公开网页</option><option value="orca">Orca · 文本派单</option><option value="list">列出可读文件</option><option value="index">分类生成 Markdown 索引</option><option value="find">全文检索</option><option value="meaning">语义检索 · 句向量与扩词</option><option value="write">创建或修改文件</option><option value="python">受控终端 · Python 代码</option><option value="file">受控终端 · 单文件脚本或测试</option></select><input id="wsTarget" placeholder="目标相对路径，如 summary.md"><textarea id="wsJob" rows="4"></textarea><small id="wsInfo"></small><div id="wsExtra"><label>Skills · 只提供指令，不增加工具权限</label><select id="wsRecipe"></select><details><summary>编辑技能与项目记忆</summary><input id="wsName" maxlength="40" placeholder="新技能名称"><textarea id="wsSkill" maxlength="1200" rows="3" placeholder="输入或粘贴技能说明"></textarea><div class="row"><button id="wsSave">保存技能</button><button id="wsRemove">删除自定义技能</button></div><label>当前范围的长期记忆 · 跨会话保存在本机</label><textarea id="wsMemo" maxlength="1000" rows="3" placeholder="已确认的项目决定、偏好或进度"></textarea><button id="wsRemember">保存记忆（清空后保存可移除）</button></details></div><div class="row"><span class="space"></span><button class="primary" id="wsGo">开始</button></div></div>'
 const scope=$('wsScope'),kind=$('wsKind'),target=$('wsTarget'),job=$('wsJob'),skill=$('wsRecipe'),memo=$('wsMemo'),go=$('wsGo')
 const key=()=>scope.value==='vault'?'vault':projectPath
 scope.value=projectPath?'folder':'vault'
 job.value=ask.value
 if(!temp){
  const field=el('textarea');field.value=state.personal||'';field.rows=2;field.maxLength=900
  $('ws').querySelector('details').append(el('label','','本机聊天记忆 · 清空后保存可移除'),field,button('更新聊天记忆',()=>{state.personal=field.value.trim();save();toast('已更新')}))
 }
 function options(name=''){
  skill.replaceChildren(new Option('不使用技能',''))
  for(const n of Object.keys({...recipes,...state.skills}))skill.add(new Option(n,n))
  skill.value=name;skill.onchange()
 }
 skill.onchange=()=>{$('wsRemove').textContent='删除自定义技能';$('wsName').value=skill.value;$('wsSkill').value=recipes[skill.value]||state.skills?.[skill.value]||'';$('wsRemove').disabled=!Object.hasOwn(state.skills||{},skill.value)}
 options()
 $('wsPick').onclick=()=>native({op:'project'})
 $('wsForget').onclick=()=>native({op:'forgetProject'})
 $('wsSave').onclick=()=>{
  const n=$('wsName').value.trim(),s=$('wsSkill').value.trim()
  if(!n||!s||n in recipes||n==='prototype')return toast('请填写新的技能名称和说明')
  state.skills={...state.skills,[n]:s};save();options(n);toast('技能已保存')
 }
 $('wsRemove').onclick=()=>{if($('wsRemove').textContent!=='确认删除'){ $('wsRemove').textContent='确认删除';return }delete state.skills[skill.value];save();options();$('wsRemove').textContent='删除自定义技能'}
 $('wsRemember').onclick=()=>{if(!key()||temp)return;state.memories??={};if(memo.value.trim())state.memories[key()]=memo.value.trim();else delete state.memories[key()];save();toast('项目记忆已更新')}
 function sync(){
  const k=kind.value,folder=scope.value==='folder',external=['web','page','route','orca','compare'].includes(k)
  scope.parentElement.hidden=external
  $('wsRoot').hidden=external
  $('wsRoot').textContent=k==='python'?'仅处理输入的代码':folder?projectPath||'请先选择具体项目目录':'处理文件、输出文件 · 本机 Markdown'
  $('wsForget').hidden=!projectPath
  target.hidden=k!=='write'
  $('wsExtra').hidden=!['agent','write'].includes(k)
  job.placeholder=({audit:'例如：核对“验收状态”，列出不同记录和依据',list:'点运行查看所有可读路径',index:'输入新文件名，如 资料索引.md',compare:'每行一个公开 HTTPS 链接，2–3 个不同域名',route:'简单任务留在本机，复杂任务确认后交 Orca',web:'输入搜索关键词',page:'https://docs.python.org/3/',orca:'输入可交给外部执行池的文字',file:'输入相对路径，例如 tests/test_calc.py',python:'print(6 * 7)',agent:'要核对什么？可写明文件名。',write:'描述目标内容，确认差异后写入'})[k]||'输入关键词'
  $('wsInfo').textContent=external?'只处理此输入框，不附带附件、项目、技能或历史。外发前需确认。':({audit:'只读查阅。用引号圈出检索词或字段名。合计时请明确字段名，逐项核对来源。',index:'按名称和正文关键词分类，仅创建顶层新索引，需确认。',file:'仅运行选定脚本的快照，不加载项目依赖。',python:'仅 Python 标准库，不能访问项目文件或联网。',write:'已有文件局部修改，长文请指定“原文”改成“新文”。新文件仅限顶层。',agent:'最多 7 轮只读查阅，长文取节选。'})[k]||'按需读取，最多 1500 个文件、24 MiB。'
  if(!folder&&['file','write','index'].includes(k))$('wsInfo').textContent='请先选择项目文件夹。'
  go.disabled=(!job.value.trim()&&k!=='list')||(!external&&folder&&!projectPath&&k!=='python')||(['file','write','index'].includes(k)&&!folder)||(k==='write'&&!target.value.trim())
 }
 scope.onchange=()=>{memo.value=temp?'':state.memories?.[key()]||'';memo.disabled=$('wsRemember').disabled=!!temp||!key();sync()}
 kind.onchange=job.oninput=target.oninput=sync;scope.onchange()
 go.onclick=()=>{
  if(go.disabled||blocked())return
  const agent={temporary:!!temp,smart:kind.value==='route',mode:'desk',kind:kind.value,scope:scope.value,query:key(),job:kind.value==='list'?'列出文件':job.value,target:target.value,skill:$('wsSkill').value,memory:temp?'':memo.value}
  if(job.resumePlan&&job.value===job.resumeText){agent.plan=job.resumePlan;agent.reads=job.reads||[];agent.named=job.named||[]}
  const external=['web','page','route','orca','compare'].includes(kind.value)
  if(external){for(const key of ['scope','target','memory','skill','query'])delete agent[key]}
  modal.close()
  if(job.value===ask.value){ask.value='';stash()}
  submit({text:'工作台 · '+kind.selectedOptions[0].text+' · '+(external?'独立任务':kind.value==='python'?'Python':key())+'\n'+(kind.value==='write'?target.value+'\n':'')+job.value,agent,careful:false})
 }
}
$('desk').onclick=deskPanel

function chatFile(text){
 if(/不要|禁止|不用|别改|取消/.test(text))return
 if(text.length>1200||/^(?:能否|可以|你能|你会|如何|怎么|是否|能不能)|吗[?？]?$/.test(text))return
 if(/^(请|帮我|请帮我)?(列出|查看|显示)(当前|项目|授权|这个|所有|的|文件夹|目录|里|下|中|可读|\s)*(文件|文件列表|目录结构)[。！! ]*$/.test(text))
  return {mode:'desk',scope:'folder',query:projectPath,kind:'list',job:text,temporary:!!temp}
 if(/^(?:请|帮我|请帮我)?(?:在|从|根据)(?:当前|已授权的?)?(?:项目|文件夹|目录)(?:中|里|内)?(?:查证|核实|核验|核对|查找)/.test(text))
  return {mode:'desk',scope:'folder',query:projectPath,kind:'audit',job:text,temporary:!!temp}
 const names=[...text.matchAll(/(?:^|[\s，、和与及「“"《]|读取|对比|比较|查阅|查看|核对)([a-zA-Z0-9_.\-一-鿿/]+\.(?:md|txt|csv|json|py|swift|js|css|html|ts|toml|ya?ml))(?=$|[^a-zA-Z0-9_.-])/gi)].map(m=>m[1].replace(/^(请帮我|帮我|请)?(读取|查看|对比|比较|核对|查阅)/,''))
 if(names.length>1&&/写入|修改|编辑|替换|删除|新建|创建|改为|改成/.test(text))return {ambiguous:true}
 if(names.length>1&&/比较|对比|核对|查阅|读取|查看/.test(text)&&!/写入|修改|编辑|替换|删除|新建/.test(text))
  return {mode:'desk',scope:'folder',query:projectPath,kind:'agent',job:text,named:names,temporary:!!temp}
 const hit=text.match(/(?:^|[\s“「"《]|读取|打开|查看|读一下|修改|新建|创建|编辑|把|写入|查)([\w.\-\u4e00-\u9fa5/]+\.(?:md|txt|py|csv|json|js|css|html|swift|ts|toml|ya?ml))(?=[^a-zA-Z0-9_.-]|$)/i)
 if(!hit||!/(读取|打开|查看|读一下|修改|新建|创建|编辑|写入|改为|改成|替换|查)/.test(text))return
 const target=hit[1].replace(/^(?:请帮我|帮我|请)?(?:读取|打开|查看|读一下|修改|新建|创建|编辑|把|写入|查)\s*/,'')
 const write=/修改|新建|创建|编辑|写入|改为|改成|替换/.test(text)
 return {mode:'desk',scope:'folder',query:projectPath,target,kind:write?'write':'agent',job:text,createOnly:/新建|创建/.test(text),existingOnly:write&&!/新建|创建/.test(text),temporary:!!temp}
}
function condensed(messages){
 let older=messages.slice(0,-13)
 if(!older.length)return ''
 let facts=older.filter(m=>m.role==='user').map(m=>m.content.split('【附件结束】').at(-1).trim()).filter(Boolean)
 const key=facts.filter(s=>/决定|确认|记住|改为|目标|约定|偏好|下一步|我叫|编号|计划/.test(s))
 return [...new Set([facts[0],...key.slice(-5),...facts.slice(-2)])].filter(Boolean).map(s=>s.slice(0,145)).join('\n')
}
function resumeDesk(task){
 if(blocked())return
 deskPanel()
 if(!$('wsJob'))return
 $('wsKind').value=task.kind;$('wsJob').value=task.job;$('wsTarget').value=task.target||''
 if(task.plan){$('wsJob').named=task.named||[];$('wsJob').reads=task.reads||[];$('wsJob').resumePlan=task.plan;$('wsJob').resumeText=task.job}
 $('wsScope').value=task.scope==='folder'?'folder':'vault'
 $('wsScope').onchange()
 if(task.scope==='folder'&&projectPath!==task.query){$('wsGo').disabled=true;toast('请重新选择原项目并核对任务')}
 else toast('已恢复任务参数。请核对后重新执行，操作不会自动重放。')
}
function memoryCandidate(text){
 dialog('确认记忆 · 仅保存在本机')
 const input=el('textarea');input.value=text;input.rows=4;input.style.width='100%'
 body.append(el('p','','供今后的本机聊天使用，可在设置中管理。'),input,button('确认保存',()=>{
  if(!input.value.trim())return
  remember(input.value.trim())
 },'primary'))
}
