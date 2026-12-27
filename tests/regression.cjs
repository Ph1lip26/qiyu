// Offline UI tests. node --test tests/queue.cjs with Playwright and Chromium.
const {test}=require('node:test'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const path=require('node:path')
const {pathToFileURL}=require('node:url')
test('draft, recovery and temporary privacy',async()=>{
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
 await regression(p,assert)
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
})
async function regression(p, assert) {
  const prompt = p.locator('#prompt'), q = p.locator('#queue .preview');
  const t = () => p.evaluate(() => window.sent.map(x => typeof x === 'string' ? x : (x.messages?.at(-1)?.content ?? x.text ?? x.prompt ?? x.message ?? x.content ?? '')));
  const waitSent = n => p.waitForFunction(n => window.sent.length === n, n);
  const finish = (text = '回复') => p.evaluate(async text => { await receive({ event: 'delta', text }); await receive({ event: 'done' }); }, text);
  assert.equal(await p.locator('.hrow').count(), 0);
  await prompt.fill('第一问'); await prompt.press('Enter'); await waitSent(1);
  await prompt.fill('第二问'); await prompt.press('Enter');
  await prompt.fill('第三问'); await prompt.press('Enter');
  await p.waitForFunction(() => document.querySelectorAll('#queue .preview').length === 2);
  const previews = (await q.allInnerTexts()).join('|');
  assert.ok(previews.includes('第二问') && previews.includes('第三问') && (await t()).length === 1);
  await finish();
  await waitSent(2);
  await p.waitForFunction(() => document.querySelectorAll('#queue .preview').length === 1);
  assert.ok((await q.first().innerText()).includes('第三问'));
  await finish(); await waitSent(3);
  assert.deepEqual(await t(), ['第一问', '第二问', '第三问']); assert.equal(await q.count(), 0);
  await finish('第三答复');
  await prompt.fill('待恢复草稿'); await p.click('#new');
  await p.locator('.hrow button').first().click();
  await p.waitForFunction(() => document.querySelector('#prompt').value === '待恢复草稿');
  let n = await p.evaluate(() => window.sent.length);
  await p.locator('[title="重新生成"]').last().click(); await waitSent(n + 1);
  await p.evaluate(async () => { await receive({ event: 'error', text: '失败' }); });
  await p.waitForFunction(() => document.body.innerText.includes('失败') && document.body.innerText.includes('第三答复'));
  assert.ok((await p.locator('body').innerText()).includes('第三答复'));
  await p.click('#temporary'); n = await p.evaluate(() => window.sent.length);
  await prompt.fill('保密词'); await prompt.press('Enter'); await waitSent(n + 1);
  await finish('临时回复'); await p.waitForTimeout(30);
  assert.ok(await p.evaluate(() => JSON.stringify(window.sent).includes('保密词')));
  assert.equal(await p.evaluate(() => JSON.stringify(window.saved ?? '').includes('保密词')), false);
}
