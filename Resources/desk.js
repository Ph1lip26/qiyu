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
 body.innerHTML='<div id="ws"><div class="row"><select id="wsScope"><option value="vault">知识库 · 只读</option><option value="folder">项目文件夹</option></select><button id="wsPick">选择文件夹</button><button id="wsForget">撤销授权</button></div><small id="wsRoot"></small><label>任务类型</label><select id="wsKind"><option value="agent">Agent · 自主查阅</option><option value="route">智能分流 · 本地 / Orca</option><option value="web">联网搜索</option><option value="page">读取公开网页</option><option value="orca">Orca · 文本派单</option><option value="find">全文检索</option><option value="meaning">语义检索 · 扩词与原文判断</option><option value="write">创建或修改文件</option><option value="python">受控终端 · Python 代码</option><option value="file">受控终端 · 单文件脚本或测试</option></select><input id="wsTarget" placeholder="目标相对路径，如 summary.md"><textarea id="wsJob" rows="4"></textarea><small id="wsInfo"></small><div id="wsExtra"><label>Skills · 只提供指令，不增加工具权限</label><select id="wsRecipe"></select><details><summary>编辑技能与项目记忆</summary><input id="wsName" maxlength="40" placeholder="新技能名称"><textarea id="wsSkill" maxlength="1200" rows="3" placeholder="输入或粘贴技能说明"></textarea><div class="row"><button id="wsSave">保存技能</button><button id="wsRemove">删除自定义技能</button></div><label>当前范围的长期记忆 · 跨会话保存在本机</label><textarea id="wsMemo" maxlength="1000" rows="3" placeholder="已确认的项目决定、偏好或进度"></textarea><button id="wsRemember">保存记忆（清空后保存可移除）</button></details></div><div class="row"><span class="space"></span><button class="primary" id="wsGo">开始</button></div></div>'
 const scope=$('wsScope'),kind=$('wsKind'),target=$('wsTarget'),job=$('wsJob'),skill=$('wsRecipe'),memo=$('wsMemo'),go=$('wsGo')
 const key=()=>scope.value==='vault'?'vault':projectPath
 scope.value=projectPath?'folder':'vault'
 job.value=ask.value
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
  const k=kind.value,folder=scope.value==='folder',external=['web','page','route','orca'].includes(k)
  scope.parentElement.hidden=external
  $('wsRoot').hidden=external
  $('wsRoot').textContent=k==='python'?'仅处理输入的代码':folder?projectPath||'请先选择具体项目目录':'处理文件、输出文件 · 本机 Markdown'
  $('wsForget').hidden=!projectPath
  target.hidden=k!=='write'
  $('wsExtra').hidden=!['agent','write'].includes(k)
  job.placeholder=({route:'简单任务留在本机，复杂任务确认后交 Orca',web:'输入搜索关键词',page:'https://docs.python.org/3/',orca:'输入可交给外部执行池的文字',file:'输入相对路径，例如 tests/test_calc.py',python:'print(6 * 7)',agent:'要核对什么？可写明文件名。',write:'描述目标内容，确认差异后写入'})[k]||'输入关键词'
  $('wsInfo').textContent=external?'只处理此输入框，不附带附件、项目、技能或历史。外发前需确认。':({file:'仅运行选定脚本的快照，不加载项目依赖。',python:'仅 Python 标准库，不能访问项目文件或联网。',write:'已有文件最多 3200 字，新文件仅限项目顶层。',agent:'最多 5 轮只读查阅，长文取节选。'})[k]||'按需读取，最多 1500 个文件、24 MiB。'
  if(!folder&&['file','write'].includes(k))$('wsInfo').textContent='请先选择项目文件夹。'
  go.disabled=!job.value.trim()||(!external&&folder&&!projectPath&&k!=='python')||(['file','write'].includes(k)&&!folder)||(k==='write'&&!target.value.trim())
 }
 scope.onchange=()=>{memo.value=temp?'':state.memories?.[key()]||'';memo.disabled=$('wsRemember').disabled=!!temp||!key();sync()}
 kind.onchange=job.oninput=target.oninput=sync;scope.onchange()
 go.onclick=()=>{
  if(go.disabled||blocked())return
  const agent={mode:'desk',kind:kind.value,scope:scope.value,query:key(),job:job.value,target:target.value,skill:$('wsSkill').value,memory:temp?'':memo.value}
  const external=['web','page','route','orca'].includes(kind.value)
  if(external){for(const key of ['scope','target','memory','skill','query'])delete agent[key]}
  modal.close()
  if(job.value===ask.value){ask.value='';stash()}
  submit({text:'工作台 · '+kind.selectedOptions[0].text+' · '+(external?'独立任务':kind.value==='python'?'Python':key())+'\n'+(kind.value==='write'?target.value+'\n':'')+job.value,agent,careful:false})
 }
}
$('desk').onclick=deskPanel
