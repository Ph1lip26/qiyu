const {test}=require('node:test'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core'),path=require('node:path'),{pathToFileURL}=require('node:url')
test('知识库预览、拒绝、确认、记录折叠、草稿和上下文隔离',async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM})
 try{
 const p=await browser.newPage({viewport:{width:900,height:715},offline:true})
 const errors=[];p.on('pageerror',e=>errors.push(e.message))
 await p.addInitScript(()=>{
  window.sent=[]
  window.webkit={messageHandlers:{native:{postMessage(d){
   if(d.op==='init')receive({event:'init',state:{},builtins:['Qwen3.5-4B-4bit']})
   if(['ask','decision'].includes(d.op))window.sent.push(d)
   if(d.op==='save')window.saved=JSON.parse(JSON.stringify(d.state))
  }}}}
 })
 p.setDefaultTimeout(3000)
 await p.goto(pathToFileURL(path.join(__dirname,'../Resources/index.html')).href)
 for(const ok of [false,true]){
  await p.click('#kb');await p.fill('#kbq','样例');await p.selectOption('#kbmode','append')
  await p.fill('#kbjob','私有任务');await p.click('#kbgo')
  assert.equal(await p.evaluate(()=>sent.at(-1).agent.query),'样例')
  await p.evaluate(()=>{receive({event:'trace',text:'已读取'});receive({event:'proposal',path:'样例.md',key:'token',diff:'-原文\n+<img src=ab>'})})
  assert.equal(await p.locator('.diff img').count(),0)
  if(ok)await p.click('.approval .primary');else await p.keyboard.press('Escape')
  assert.equal(await p.evaluate(()=>sent.at(-1).approve),ok)
  await p.evaluate(()=>{receive({event:'delta',text:'私有结果'});receive({event:'done'})})
  assert.equal(await p.locator('.trace-box').last().evaluate(n=>n.open),false)
 }
 await p.fill('#prompt','一句话');await p.press('#prompt','Enter')
 assert.equal(await p.evaluate(()=>sent.at(-1).messages.length),1)
 await p.evaluate(()=>{receive({event:'draft',text:'草稿ABC'});receive({event:'status',text:'核对中'})})
 assert.equal(await p.locator('.trace-box').last().evaluate(n=>n.open),true)
 await p.evaluate(()=>{receive({event:'delta',text:'最终答案'});receive({event:'done'})})
 assert.equal(await p.locator('.answer').last().innerText(),'最终答案')
 await p.locator('.trace-summary').last().click()
 assert.match(await p.locator('.draftTrace').innerText(),/草稿ABC/)
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
})
