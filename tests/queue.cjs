// Offline UI tests. node --test tests/queue.cjs with Playwright and Chromium.
const {test}=require('node:test'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
test('queue, error recovery, retry, review, draft and cancellation',async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM})
 try{
 const p=await browser.newPage({viewport:{width:1110,height:760},offline:true})
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 await p.addInitScript(()=>{
  window.sent=[];window.stops=0
  window.webkit={messageHandlers:{native:{postMessage(d){
   if(d.op==='init')receive({event:'init',state:{},builtins:['Qwen3.5-4B-4bit','gemma-4-e4b-it-4bit']})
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
 await enter('第一条')
 await p.click('#care')
 await enter('第二条')
 await enter('第三条')
 assert.equal(await p.locator('.preview').count(),2)
 await p.evaluate(()=>{receive({event:'loaded',used:39});receive({event:'progress',speed:44,tokens:12,memory:2.42});receive({event:'delta',text:'正在生成第一条回答。'})})
 await capture('queue')
 await p.fill('#prompt','未发送草稿')
 await done()
 assert.equal(await p.inputValue('#prompt'),'未发送草稿')
 assert.deepEqual(await p.evaluate(()=>sent.map(x=>[x.messages.at(-1).content,x.careful])),[['第一条',false],['第二条',true]])
 await p.evaluate(()=>receive({event:'error',text:'模拟错误'}))
 assert.equal(await p.evaluate(()=>sent.length),2)
 await p.locator('#queue button').first().click()
 await done()
 assert.equal(await p.evaluate(()=>sent.at(-1).messages.length),3)
 await enter('测试停止')
 await enter('排队内容')
 await p.click('#send')
 await p.locator('#queue button').last().click()
 assert.equal(await p.inputValue('#prompt'),'排队内容')
 await p.press('#prompt','Shift+Enter')
 assert.equal(await p.evaluate(()=>sent.length),4)
 await p.click('#prefs');await capture('settings');await p.selectOption('#idle','0');await p.click('#close')
 const stops=await p.evaluate(()=>stops)
 await enter('一');await enter('二');await done()
 assert.equal(await p.evaluate(()=>stops),stops)
 await done()
 assert.equal(await p.evaluate(()=>stops),stops+1)
 await p.setViewportSize({width:760,height:540});await p.emulateMedia({colorScheme:'dark'})
 await p.click('#new');await capture('dark')
 await p.click('#model')
 await p.locator('#menu button').nth(1).click()
 assert.equal(await p.locator('#care').isVisible(),false)
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),760)
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
})
