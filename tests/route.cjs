// Offline UI tests. node --test tests/queue.cjs with Playwright and Chromium.
const {test}=require('node:test'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
test('自然语言文件工具分流与授权',async()=>{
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

 await p.evaluate(()=>projectChanged('/example/project'))
 const route=msg=>p.evaluate(text=>chatFile(text),msg)
 assert.equal((await route('在当前目录核对“里程”')).kind,'audit')
 assert.equal((await route('列出当前目录下的文件')).kind,'list')
 assert.equal(await route('你能读取 a.txt 和 b.txt 吗？'),undefined)
 assert.equal(await route('不要修改 a.txt'),undefined)
 assert.ok((await route('把 a.txt 改为 b.txt')).ambiguous)
 await p.fill('#prompt','比较 a.txt 和 b.txt 的实验代号')
 await p.press('#prompt','Enter')
 const x=await p.evaluate(()=>sent[0].agent)
 assert.deepEqual(x.named,['a.txt','b.txt'])
 assert.equal(x.kind,'agent')
 assert.equal(x.scope,'folder')
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
})
