const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const root=path.resolve(__dirname,'..');
const cache=path.join(root,'.cache');
const bundledPlaywright=path.join(root,'local-resources','playwright-core');
const {chromium}=require(fs.existsSync(bundledPlaywright) ? bundledPlaywright : path.join(cache,'playwright-core'));
(async()=>{
 const browserPath=process.env.TOKENIZERHUB_BROWSER;
 if(browserPath && !path.isAbsolute(browserPath))throw new Error('TOKENIZERHUB_BROWSER must be an absolute browser executable path');
 const browser=await chromium.launch({headless:true,...(browserPath ? {executablePath:browserPath} : {channel:'chrome'})});
 const context=await browser.newContext({offline:true});const page=await context.newPage();const errors=[],requests=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url());});
 await page.goto(pathToFileURL(path.join(root,'TokenizerHub.html')).href,{timeout:120000});
 await page.waitForSelector('.result-card');
 const rows=JSON.parse(fs.readFileSync(path.join(cache,'offline-fixtures.json'),'utf8'));let failures=[];
 for(let i=0;i<rows.length;i++){
  const row=rows[i];
  const actual=await page.evaluate(async text=>(await (await offlineRequest('/api/count',{body:JSON.stringify({text})})).json()).results,row.text);
  if(row.results){try{require('node:assert/strict').deepEqual(actual,row.results);}catch(e){failures.push({row:i,metadata_mismatch:e.message.slice(0,500)});}}
  for(const item of actual)if(item.status!=='ready'||item.token_count!==row.expected[item.tokenizer_id])failures.push({row:i,id:item.tokenizer_id,expected:row.expected[item.tokenizer_id],actual:item});
  if(i%20===0)console.log('checked',i);
 }
 await page.fill('#text-input','你好，世界！');await page.waitForFunction(()=>document.querySelector('#status').textContent==='已支持 tokenizer 均已完成计算',{timeout:120000});
 await page.click('#clear-selection');if(await page.locator('.result-card:visible').count()!==0)errors.push('clear selection failed');
 await page.click('#select-all');if(await page.locator('.result-card:visible').count()!==15)errors.push('select all failed');
 const sample=fs.readFileSync(path.join(root,'tests','fixtures','cli_prompt.txt'),'utf8');
 await page.fill('#text-input',sample);await page.evaluate(async()=>{clearTimeout(timer);await countTokens();});await page.waitForFunction(()=>document.querySelector('#status').textContent==='已支持 tokenizer 均已完成计算',{timeout:120000});
 await page.screenshot({path:path.join(cache,'new-tokenizers-with-counts.png'),fullPage:true});
 await page.click('#clear-button');if(await page.inputValue('#text-input')!=='')errors.push('clear input failed');
 const broken=await page.locator('img').evaluateAll(imgs=>imgs.filter(i=>!i.complete||!i.naturalWidth).map(i=>i.src.slice(0,50)));
 await page.screenshot({path:path.join(cache,'offline-desktop.png'),fullPage:true});
 await page.setViewportSize({width:390,height:844});await page.screenshot({path:path.join(cache,'offline-mobile.png'),fullPage:true});
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
 const report={fixtures:rows.length,comparisons:rows.length*15,failures,errors,requests,broken,overflow};fs.writeFileSync(path.join(cache,'offline-report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));await browser.close();if(failures.length||errors.length||requests.length||broken.length||overflow)process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1;});

