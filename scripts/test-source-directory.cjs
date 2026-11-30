const assert = require('node:assert/strict');
const fs = require('node:fs');
const { chromium } = require('playwright');
const registry = JSON.parse(fs.readFileSync('data/sources.json','utf8'));
const audit = JSON.parse(fs.readFileSync('data/source-checks.json','utf8'));
const url = 'http://127.0.0.1:8000/';
(async () => {
 const browser=await chromium.launch({headless:true});
 let count=0;
 try{
 for(const width of [390,768,1440]){
 for(const theme of ['light','dark']){
 const page=await browser.newPage({viewport:{width,height:844},colorScheme:theme});
 const errors=[]; page.on('pageerror',e=>errors.push(e.message));
 await page.goto(url+'#sources');
 await page.locator('.registry-card').first().waitFor();
 assert.equal(await page.locator('.registry-card').count(),registry.sources.length);
 await page.getByLabel('Search sources',{exact:true}).fill('University of Suffolk');
 assert.equal(await page.locator('.registry-card').count(),1);
 await page.getByLabel('Search sources',{exact:true}).fill('');
 await page.getByLabel('County',{exact:true}).selectOption('suffolk');
 assert.equal(await page.locator('.registry-card').count(),registry.sources.filter(s=>s.coverage.counties.includes('suffolk')).length);
 await page.getByLabel('Town',{exact:true}).selectOption('lowestoft');
 assert.equal(await page.locator('.registry-card').count(),registry.sources.filter(s=>s.coverage.counties.includes('suffolk')&&s.coverage.towns.includes('lowestoft')).length);
 await page.getByLabel('Source type',{exact:true}).selectOption('health');
 assert.equal(await page.locator('.registry-card').count(),registry.sources.filter(s=>s.coverage.counties.includes('suffolk')&&s.coverage.towns.includes('lowestoft')&&s.group==='health').length);
 await page.getByLabel('Source type',{exact:true}).selectOption('');
 await page.getByLabel('Town',{exact:true}).selectOption('');
 await page.getByLabel('County',{exact:true}).selectOption('');
 await page.getByLabel('Review',{exact:true}).selectOption('identity_confirmed');
 assert.equal(await page.locator('.registry-card').count(),registry.sources.filter(s=>s.review.status==='identity_confirmed').length);
 await page.getByLabel('Review',{exact:true}).selectOption('');
 for(const held of registry.sources.filter(s=>s.collection.mode==='hold')){
  const card=page.locator('.registry-card').filter({has:page.getByRole('heading',{name:held.name,exact:true})});
  assert.equal(await card.count(),1);
  assert.equal(await card.locator('a[href]').count(),0);
 }
 await page.locator('.registry-card details summary').first().click();
 assert.equal(await page.locator('.registry-card details[open]').count(),1);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true,'horizontal overflow at '+width);
 await page.getByLabel('Search sources',{exact:true}).fill('not-a-real-source-123456');
 assert.equal(await page.locator('.registry-card').count(),0);
 assert.equal(await page.getByText('No matching sources.',{exact:true}).count(),1);
 assert.deepEqual(errors,[]);
 await page.close();count++;
 }}
 const page=await browser.newPage();
 await page.route('**/data/source-checks.json',route=>route.fulfill({json:{...audit,registry_edition:'obsolete'}}));
 await page.goto(url+'#sources');await page.locator('.registry-card').first().waitFor();
 assert.equal(await page.locator('.registry-card').first().getByText('Availability: not yet checked',{exact:true}).count(),1);
 await page.close();count++;
 console.log('SOURCE_DIRECTORY_TESTS_PASSED='+count);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
