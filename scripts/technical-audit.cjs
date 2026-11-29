const {chromium}=require('playwright');
const fs=require('fs');
const dir='audit-results';fs.mkdirSync(dir,{recursive:true});
(async()=>{
const report={browser:[],links:[],publication:null};let failures=0;
const browser=await chromium.launch({headless:true});
const base='http://127.0.0.1:8000/';
try{
for(const [name,width,height] of [['mobile',390,844],['tablet',768,1024],['desktop',1440,900]]){
for(const theme of ['light','dark']){
const page=await browser.newPage({viewport:{width,height},colorScheme:theme});
const errors=[];page.on('pageerror',e=>errors.push(e.message));
await page.goto(base);await page.waitForSelector('.story');
const first=await page.locator('.story h4 a').first().getAttribute('href'); if(!/^#article\/[^/]+\/a[a-z0-9]+$/.test(first))throw Error('Unstable article URL');
for(const route of ['all','norwich','great-yarmouth','kings-lynn','lowestoft','ipswich','bury','latest','sources','politics','business','events','popular','weather','travel',first.slice(1)]){
await page.goto(base+'#'+route);await page.waitForTimeout(250); if(route==='weather')await page.waitForFunction(()=>!document.querySelector('.weather-view [role=status]')?.textContent.includes('Loading'),{},{timeout:20000}).catch(()=>{});
const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2);
const populated=await page.locator('#panel').innerText();
report.browser.push({name,theme,route,overflow,populated:!!populated,errors:[...errors]});
if(overflow||!populated||errors.length)failures++;
if(['all','weather',first.slice(1)].includes(route))await page.screenshot({path:dir+'/'+name+'-'+theme+'-'+route.replaceAll('/','-')+'.png',fullPage:true});
}
await page.goto(base);const timing=await page.evaluate(()=>{const n=performance.getEntriesByType('navigation')[0];return {domContentLoaded:n.domContentLoadedEventEnd,load:n.loadEventEnd};});report.browser.push({name,theme,timing});await page.close();
}}
const data=JSON.parse(fs.readFileSync('data/news.json','utf8'));
const urls=[...new Set(data.cities.flatMap(c=>[...c.sources.map(s=>s.url),...c.items.map(i=>i.url)]))];
for(let i=0;i<urls.length;i+=8)await Promise.all(urls.slice(i,i+8).map(async url=>{try{const r=await fetch(url,{signal:AbortSignal.timeout(12000),headers:{'User-Agent':'Mozilla/5.0'}});report.links.push({url,status:r.status,ok:r.ok});await r.body?.cancel();}catch(e){report.links.push({url,error:e.message});}}));
const page=await browser.newPage();try{const r=await page.goto('https://scarab0793.github.io/eastangliabrief/',{timeout:30000});await page.waitForSelector('.story',{timeout:15000});report.publication={status:r.status(),title:await page.title(),stableLinks:await page.locator('.story h4 a').first().getAttribute('href'),timing:await page.evaluate(()=>performance.getEntriesByType('navigation')[0].toJSON())};if(!r.ok())failures++;}catch(e){report.publication={error:e.message};failures++;}await page.close();
}finally{await browser.close();fs.writeFileSync(dir+'/report.json',JSON.stringify(report,null,2));console.log(JSON.stringify({browserChecks:report.browser.length,linkChecks:report.links.length,linkFailures:report.links.filter(x=>!x.ok).length,publication:report.publication,failures}));}
if(failures)process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1;});
