'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const seo=require('./seo.cjs'),root=path.resolve(__dirname,'..');
const read=p=>fs.readFileSync(path.join(root,p),'utf8');
const records=fs.readdirSync(path.join(root,'articles')).filter(id=>/^[ag][a-z0-9]{6,63}$/.test(id)).map(id=>JSON.parse(read('articles/'+id+'/record.json')));
const unescape=s=>s.replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&');
const meta=(s,key)=>unescape(s.match(new RegExp('<meta (?:name|property)="'+key+'" content="([^"]*)"'))?.[1]||'');
test('every permanent briefing has accurate crawlable SEO and attribution',()=>{
  const titles=new Set();
  for(const rec of records){
    const i=rec.item,url=seo.DOMAIN+'/articles/'+i.id+'/',s=read('articles/'+i.id+'/index.html');
    const title=unescape(s.match(/<title>([^<]+)<\/title>/)?.[1]||'');assert.ok(title);assert.ok(!titles.has(title),'duplicate title '+title);titles.add(title);
    assert.ok(meta(s,'description'));assert.ok(s.includes('<link rel="canonical" href="'+url+'">'));
    assert.equal(meta(s,'og:url'),url);assert.equal(meta(s,'og:type'),'article');assert.equal(meta(s,'twitter:card'),'summary_large_image');assert.match(meta(s,'og:image'),/^https:\/\//);
    assert.ok(!/noindex/i.test(meta(s,'robots')));assert.match(s,/By <a rel="author" href="\/about\/">East Anglia Brief/);
    const schemas=[...s.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map(m=>JSON.parse(m[1]));
    const a=schemas.find(x=>x['@type']==='NewsArticle');assert.ok(a);assert.equal(a.url,url);assert.equal(a.headline,i.title);assert.equal(a.isAccessibleForFree,true);
    assert.equal(a.publisher.name,'East Anglia Brief');assert.equal(a.author.url,seo.DOMAIN+'/about/');assert.deepEqual(a.datePublished,seo.published(i)||undefined);
    if(!i.image)assert.ok(!a.image,'do not present a publisher logo as the news image');
  }
});
test('all articles can be reached through ordinary HTML links without JavaScript',()=>{
  const visited=new Set(),queue=['/'];
  while(queue.length){const url=queue.shift();if(visited.has(url))continue;visited.add(url);
    const filename=url==='/'?'index.html':url.slice(1)+(url.endsWith('/')?'index.html':'');
    if(!fs.existsSync(path.join(root,filename)))continue;
    const html=read(filename);
    for(const m of html.matchAll(/<a\b[^>]*href="([^"]+)"/g)){
      const target=new URL(unescape(m[1]),seo.DOMAIN+url);if(target.origin!==seo.DOMAIN||target.search)continue;
      if(target.pathname.endsWith('/')||target.pathname.endsWith('.html'))queue.push(target.pathname);
    }
  }
  for(const r of records)assert.ok(visited.has('/articles/'+r.item.id+'/'),'orphaned article '+r.item.id);
  for(const url of ['/about/','/contact/','/editorial-policy/'])assert.ok(visited.has(url));
});
test('regular sitemap index covers every article including undated legacy records',()=>{
  const index=read('sitemap.xml');let urls='';
  for(const m of index.matchAll(/<loc>https:\/\/eastangliabrief\.co\.uk\/([^<]+)<\/loc>/g))urls+=read(unescape(m[1]));
  for(const r of records)assert.ok(urls.includes('/articles/'+r.item.id+'/'));
  for(const p of ['/about/','/contact/','/editorial-policy/'])assert.ok(urls.includes(p));
  assert.match(read('robots.txt'),/Sitemap: https:\/\/eastangliabrief.co.uk\/news-sitemap.xml/);
});
test('news sitemap is limited to known original site publication times within 48 hours',()=>{
  const base={id:'afixture000',title:'Flood plans & access <review>',editorial:{policy:'eab-manual-1'}};
  const now='2026-11-30T12:00:00Z';
  const rows=[{...base,published_at:'2026-11-30T11:00:00Z'},{...base,id:'afixture001',published_at:'2026-11-27T12:00:00Z'},{...base,id:'afixture002',published_at:'2026-12-01T00:00:00Z'},{...base,id:'afixture003',editorial:undefined,published_at:'2026-11-30T11:00:00Z'}];
  const result=seo.newsSitemaps(rows,now),s=result.files.get('news-sitemap.xml');assert.equal(result.count,1);assert.match(s,/news:publication_date>2026-11-30T11:00:00Z/);assert.match(s,/Flood plans &amp; access &lt;review&gt;/);
  const empty=seo.newsSitemaps(rows,'2026-12-05T00:00:00Z');assert.equal(empty.count,0);assert.ok(!empty.files.get('news-sitemap.xml').includes('<url>'));
});
test('news sitemaps split after 1000 articles and preserve every recent URL',()=>{
  const rows=Array.from({length:1001},(_,n)=>({id:'afixture'+n,title:'Fixture '+n,site_published_at:'2026-11-30T11:00:00Z'}));
  const r=seo.newsSitemaps(rows,'2026-11-30T12:00:00Z');assert.equal(r.count,1001);assert.match(r.files.get('news-sitemap.xml'),/<sitemapindex/);
  let count=0;for(const [p,s] of r.files)if(p!=='news-sitemap.xml'){const n=(s.match(/<news:news>/g)||[]).length;assert.ok(n<=1000);count+=n;}assert.equal(count,1001);
});
test('JSON-LD and meta text cannot break out of script or HTML contexts',()=>{
  const i={id:'afixture000',title:'</script><script>alert(1)</script>',summary:'" onload="bad',categories:['community'],url:'https://example.org/'};
  const h=seo.head(i.title,'/articles/'+i.id+'/',i.summary,{item:i});assert.equal((h.match(/<script/g)||[]).length,3);assert.equal((h.match(/<script defer src="\/assets\/analytics(?:-config)?\.js(?:\?v=20261130-11)?"><\/script>/g)||[]).length,2);
  const body=h.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1];assert.equal(JSON.parse(body).headline,i.title);
});
test('published news files are well-formed and match their recorded generation clock',()=>{
  const state=JSON.parse(read('data/seo-state.json')),expected=seo.newsSitemaps(records,state.as_of);
  assert.equal(state.recent_articles,expected.count);for(const [p,s] of expected.files)assert.equal(read(p),s);
});
