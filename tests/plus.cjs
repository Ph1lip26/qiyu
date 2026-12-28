// Offline UI tests. node --test tests/queue.cjs with Playwright and Chromium.
const {test}=require('node:test'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
test('记忆、预算、模型路由与图像隔离',async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM})
 try{
 const p=await browser.newPage({viewport:{width:1110,height:760},offline:true})
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 await p.addInitScript(()=>{
  window.sent=[];window.stops=0
  window.webkit={messageHandlers:{native:{postMessage(d){
   if(d.op==='init')receive({event:'init',state:{},builtins:['Qwen3.5-4B-4bit','Qwen3.5-4B-Uncensored-4bit','Qwen3.5-9B-Uncensored-4bit']})
   if(d.op==='image')receive({event:'document',name:d.name,text:'OCR 732'})
   if(d.op==='stop')window.stops++
   if(d.op==='ask')window.sent.push(d)
   if(d.op==='save')window.saved=JSON.parse(JSON.stringify(d.state))
  }}}}
 })
 p.setDefaultTimeout(2500)
 await p.goto(pathToFileURL(path.join(__dirname,'../Resources/index.html')).href)
 await p.click('#prefs')
 await p.selectOption('#budget','16384')
 await p.getByText('管理长期记忆').click()
 await p.getByText('新增记忆').click()
 await p.locator('#body textarea').fill('我喜欢车辆')
 await p.getByText('确认保存').click()
 assert.equal(await p.evaluate(()=>recall('车辆')),'我喜欢车辆')
 await p.click('#model')
 await p.getByText('自动选择 · 4B / 9B').click()
 await p.setInputFiles('#file',{name:'photo.png',mimeType:'image/png',buffer:Buffer.from('synthetic pixels')})
 await p.waitForFunction(()=>!!attach)
 await p.fill('#prompt','看图')
 await p.press('#prompt','Enter')
 const packet=await p.evaluate(()=>sent[0])
 assert.equal(packet.model,'auto')
 assert.equal(packet.context,16384)
 assert.equal(packet.images.length,1)
 assert.ok(!JSON.stringify(await p.evaluate(()=>saved)).includes(packet.images[0]))
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
})
