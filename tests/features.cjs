// Offline UI tests. node --test tests/queue.cjs with Playwright and Chromium.
const {test}=require('node:test'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
test('queue editing, attachments, math, version selection, search and handoff',async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM})
 try{
 const p=await browser.newPage({viewport:{width:1110,height:760},offline:true})
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 await p.addInitScript(()=>{
  window.sent=[];window.stops=0
  window.webkit={messageHandlers:{native:{postMessage(d){
   if(d.op==='init')receive({event:'init',state:{},builtins:['Qwen3.5-4B-4bit','Qwen3.5-4B-Uncensored-4bit','Qwen3.5-9B-Uncensored-4bit']})
   if(d.op==='stop')window.stops++
   if(d.op==='ask')window.sent.push(d)
   if(d.op==='save')window.saved=JSON.parse(JSON.stringify(d.state))
  }}}}
 })
 p.setDefaultTimeout(2500)
 await p.goto(pathToFileURL(path.join(__dirname,'../Resources/index.html')).href)
 const capture=async name=>{if(process.env.SCREENSHOTS)await p.screenshot({path:path.join(process.env.SCREENSHOTS,name+'.png')})}
 await capture('home')
 const enter=async text=>{await p.fill('#prompt',text);await p.press('#prompt','Enter')}
 const done=()=>p.evaluate(()=>{receive({event:'delta',text:'结果为 **42**。'});receive({event:'done',seconds:1,tokens:8,first:.25,memory:2.5,peak:3,speed:40})})

 await enter('一');await enter('二');await p.fill('#prompt','草稿')
 await p.getByText('编辑',{exact:true}).click()
 await p.fill('.qedit','改成三');await p.getByText('保存',{exact:true}).click()
 await done();assert.equal(await p.evaluate(()=>sent.length),1)
 await p.getByText('继续',{exact:true}).click()
 assert.equal(await p.evaluate(()=>sent.at(-1).messages.at(-1).content),'改成三')
 await p.evaluate(()=>{receive({event:'delta',text:'$a=\\frac{1}{2}$'});receive({event:'done'})})
 assert.equal(await p.locator('.math .katex').count(),1)
 await p.getByText('换模型',{exact:true}).click();await p.locator('#menu button').first().click();await done()
 await p.getByText('‹',{exact:true}).click()
 assert.equal(await p.locator('.math').count(),1)
 await p.setInputFiles('#file',['A','B'].map(name=>({name:name+'.txt',mimeType:'text/plain',buffer:Buffer.from('文本'+name)})))
 await p.waitForFunction(()=>document.querySelector('#attachment').textContent.includes('B.txt'))
 await p.press('#prompt','Enter');await done()
 assert.ok(await p.evaluate(()=>sent.at(-1).messages.at(-1).content.includes('文本A')))
 await p.fill('#search','文本B');await p.locator('.hrow button').first().click()
 assert.equal(await p.locator('.match').count(),1)
 assert.equal(await p.evaluate(()=>exportText(curr(),'handoff').includes('文本B')),false)
 await p.evaluate(()=>receive({event:'quick',text:'选中'}))
 assert.equal(await p.inputValue('#prompt'),'选中')
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
})
