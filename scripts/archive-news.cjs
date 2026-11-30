'use strict';
const seo=require('./seo.cjs');
// Pure incremental archive writer shared by migration, CI and load tests.
function archiveBuild(io,snapshot,taxonomy,opts={}){
  const LIMIT=300,PAGE=100,DOMAIN="https://eastangliabrief.co.uk",VERSION=1,MONTHS=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"],LONG=["January","February","March","April","May","June","July","August","September","October","November","December"];
  const writes=new Map(),read=path=>writes.has(path)?writes.get(path):io.read(path),json=path=>{const t=read(path);return t==null?null:JSON.parse(t);},put=(path,text)=>{if(read(path)!==text)writes.set(path,text);},putJson=(p,x)=>put(p,JSON.stringify(x,null,2)+"\n");
  const ensure=(ok,reason)=>{if(!ok)throw Error(reason);};
  const esc=x=>String(x??"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  const url=x=>typeof x==="string"&&/^https:\/\/[a-z0-9.-]+(?::443)?(?:[/?#][^\s<>"']*)?$/i.test(x)?x:null;
  const canon=x=>{const m=String(x??"").match(/^https:\/\/([a-z0-9.-]+)(?::443)?([^?#]*)/i);return m?"https://"+m[1].toLowerCase()+m[2].replace(/\/+$/,""):null;};
  const validId=x=>typeof x==="string"&&/^[ag][a-z0-9]{6,63}$/.test(x);
  const shard=key=>{let h=2166136261;for(const ch of key)h=Math.imul(h^ch.codePointAt(0),16777619)>>>0;return (h&255).toString(16).padStart(2,"0")};
  const keyset=i=>["id:"+i.id,"url:"+canon(i.url),...(i.collector?.content_id?["content:"+i.collector.content_id]:[])];
  const recordPath=id=>"articles/"+id+"/record.json",articlePath=id=>"/articles/"+id+"/",monthPath=m=>m==="undated"?"/archive/undated/":"/archive/"+m.replace("-","/")+"/";
  const htmlPath=p=>p.slice(1)+"index.html";
  const monthTitle=m=>m==="undated"?"Date not recorded":LONG[Number(m.slice(5))-1]+" "+m.slice(0,4);
  const stable=x=>JSON.stringify(x,(_,v)=>v&&typeof v==="object"&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
  const cmp=(a,b)=>b.sort-a.sort||a.id.localeCompare(b.id);
  const labels=Object.fromEntries(taxonomy.sections.map(s=>[s.id,s.title])),cities=new Map(snapshot.cities.map(c=>[c.id,c]));
  const oldCatalog=json("data/archive/catalog.json"),initial=!oldCatalog;
  const legacy=opts.legacyImport;
  ensure(initial?!snapshot.archive_version:snapshot.archive_version===VERSION&&(snapshot.archive_total===oldCatalog.total||legacy&&snapshot.archive_total===legacy.snapshotTotal),"archive catalog and current snapshot mismatch");
  const catalog=oldCatalog||{schema_version:VERSION,total:0,months:{},shards:[]};
  ensure(catalog.schema_version===VERSION&&catalog.total===Object.values(catalog.months).reduce((n,m)=>n+m.count,0),"invalid archive catalog");
  const ref=Date.parse(snapshot.updated),refYear=Number(String(snapshot.updated).match(/\b20\d{2}\b/)?.[0]);
  ensure(Number.isFinite(ref)&&refYear>=2000&&refYear<=2100,"missing snapshot date");
  const sh=new Map(),months=new Map(),changed=new Set(),current=[],seen=new Set();
  function bucket(k){const s=shard(k);if(!sh.has(s)){const p="data/archive/identity/"+s+".json",x=json(p);ensure(x||!catalog.shards.includes(s),"missing identity shard "+s);sh.set(s,x||{});}return sh.get(s);}
  function month(m){if(!months.has(m)){const p="data/archive/months/"+m+".json",x=json(p);ensure(x||!catalog.months[m],"missing archive month "+m);ensure(!x||Array.isArray(x.entries)&&x.entries.length===catalog.months[m]?.count,"archive month count mismatch");months.set(m,x?.entries||[]);}return months.get(m);}
  function date(i){
    if(i.published_at){const t=Date.parse(i.published_at);ensure(Number.isFinite(t)&&/^\d{4}-\d\d-\d\dT/.test(i.published_at),"invalid publication date");return {month:new Date(t).toISOString().slice(0,7),sort:t,label:new Date(t).toISOString().slice(0,10),verified:true};}
    const m=String(i.when||"").match(/^(\d{1,2}) ([A-Z][a-z]{2})$/);
    if(m&&MONTHS.includes(m[2])){const mo=MONTHS.indexOf(m[2]),day=Number(m[1]);let year=refYear,t=Date.UTC(year,mo,day);if(t>ref+2*86400000){year--;t=Date.UTC(year,mo,day);}if(new Date(t).getUTCMonth()===mo&&new Date(t).getUTCDate()===day)return {month:new Date(t).toISOString().slice(0,7),sort:t,label:"Recorded date: "+day+" "+m[2]+" "+year+" (unverified)",verified:false};}
    return {month:"undated",sort:0,label:"Publication date not recorded",verified:false};
  }
  function shell(title,path,body,description="",key="",item=null){
    return '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'+seo.head(title,path,description,{item})+'<link rel="stylesheet" href="/assets/site.css"><link rel="icon" href="/assets/brand-mark.svg"><link rel="manifest" href="/manifest.json"><script defer src="/assets/permanent.js"></script></head><body'+(key?' data-read-key="'+esc(key)+'"':'')+'><div class="wrap"><header class="mast"><a class="brand-home" href="/#all" aria-label="East Anglia Brief home"><img class="brand-mark" src="/assets/brand-mark.svg" width="64" height="64" alt=""><span class="archive-brand">East Anglia Brief</span></a><p class="motto">Your region. Your stories.</p></header><nav class="archive-nav" aria-label="Site navigation"><a href="/#latest">Latest News</a><a href="/#norfolk">Norfolk</a><a href="/#suffolk">Suffolk</a><a href="/archive/">Archive</a><button id="theme" type="button">Change theme</button></nav><main id="panel" class="panel">'+body+'</main><footer><a href="/#sources">Our sources</a><a href="/feed.xml">RSS feed</a><a href="/about/">About</a><a href="/editorial-policy/">Editorial policy</a><a href="/contact/">Contact and corrections</a><span>East Anglia Brief</span></footer></div></body></html>\n';
  }
  function article(rec){
    const i=rec.item,c=cities.get(rec.town),path=articlePath(i.id);
    const county=i.coverage?.scope==='county'&&i.coverage.counties?.length===1?i.coverage.counties[0]:null;
    const place=county?county[0].toUpperCase()+county.slice(1):c.name,back=county||rec.town;
    const category=i.categories.map(k=>'<a class="section-tag" href="/#'+esc(k)+'">'+esc(labels[k])+'</a>').join(" ");
    const src=(i.sources?.length?i.sources:[{label:i.source,url:i.url}]).filter(s=>url(s.url)).map(s=>'<p><a href="'+esc(s.url)+'" target="_blank" rel="noopener noreferrer">'+esc(s.label||"Original source")+'</a></p>').join("");
    const dt=rec.date.verified?(seo.published(i)?'':'Source announcement: ')+'<time datetime="'+esc(i.published_at)+'">'+esc(rec.date.label)+'</time>':esc(rec.date.label);
    const publication=seo.published(i),byline='<p class="article-byline">By <a rel="author" href="/about/">East Anglia Brief</a></p>',pubLabel=publication?'<p class="article-publication">Published <time datetime="'+esc(publication)+'">'+esc(new Date(publication).toLocaleString('en-GB',{timeZone:'Europe/London',dateStyle:'long',timeStyle:'short'}))+' (London time)</time></p>':'';
    const image=i.image&&i.imageLicence&&i.imageCredit&&url(i.image)?'<figure class="article-figure"><img src="'+esc(i.image)+'" alt="'+esc(i.imageAlt||"")+'"><figcaption>'+esc(i.imageCredit+" · "+i.imageLicence)+'</figcaption></figure>':'';
    const share=[["Facebook","https://www.facebook.com/sharer/sharer.php?u="],["WhatsApp","https://wa.me/?text="],["X","https://twitter.com/intent/tweet?url="]].map(([name,u])=>'<a href="'+esc(u+encodeURIComponent(DOMAIN+path))+'" target="_blank" rel="noopener noreferrer">Share on '+name+'</a>').join("");
    const related=(i.related_articles||[]).filter(validId).map(id=>{const other=current.find(x=>x.id===id)?.item||json(recordPath(id))?.item||snapshot.cities.flatMap(c=>c.items).find(x=>x.id===id);return other?'<p><a href="'+articlePath(id)+'">'+esc(other.title)+'</a></p>':'';}).join('');
    const paragraphs=i.body?i.body.split(/\n\s*\n/).map(p=>'<p>'+esc(p)+'</p>').join(''):'';
    return shell(i.title,path,'<article class="article-view"><a class="back-link" href="/#'+esc(back)+'">← '+esc(place)+'</a> · <a href="'+monthPath(rec.date.month)+'">Archive</a><div class="stamp">'+esc(place+(county?' / County-wide':" / "+c.county))+'</div><h1 class="permanent-title">'+esc(i.title)+'</h1><div class="article-meta">'+dt+(i.official?' · official release':'')+(i.paywall?' · subscription source':'')+'</div>'+byline+pubLabel+'<div class="article-tags">'+category+'</div>'+image+(i.summary?'<p class="article-lead">'+esc(i.summary)+'</p>':'')+(i.body?'<div class="article-copy">'+paragraphs+'</div>':'')+(related?'<section class="related-stories"><h2>Related coverage</h2>'+related+'</section>':'')+'<div class="article-sources"><h2>Sources</h2>'+src+(i.attribution?'<p>'+esc(i.attribution)+'</p>':'')+'</div><div class="share">'+share+'</div></article>',i.summary||i.title,i.url,i);
  }
  function urlsXML(paths){return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+paths.map(p=>'<url><loc>'+esc(DOMAIN+p)+'</loc></url>').join("\n")+'\n</urlset>\n';}
  function pagePath(m,n){return monthPath(m)+(n===1?"":"page/"+n+"/");}
  for(const c of snapshot.cities)for(const i of c.items){
    ensure(validId(i.id)&&url(i.url)&&canon(i.url)&&typeof i.title==="string"&&i.title.length&&Array.isArray(i.categories)&&i.categories.length&&new Set(i.categories).size===i.categories.length&&i.categories.every(k=>k!=="latest"&&labels[k])&&i.category===i.categories[0],"invalid archive article "+i.id);
    ensure(!seen.has(i.id),"duplicate current ID");seen.add(i.id);
    let rec=json(recordPath(i.id));
    if(rec){ensure(rec.town===c.id&&stable(rec.item)===stable(i),"permanent record altered "+i.id);for(const k of keyset(i))ensure(bucket(k)[k]===i.id,"identity mismatch "+i.id);ensure(read(htmlPath(articlePath(i.id)))!==null,"missing permanent article page");}
    else{
      const approved=i.editorial?.decision==='approved'&&(i.editorial?.policy==='eab-editorial-1'||['eab-manual-1','eab-regional-facts-1'].includes(i.editorial?.policy)&&/^[a-f0-9]{64}$/.test(i.editorial.evidence_sha256||'')&&Number.isFinite(Date.parse(i.editorial.verified_at))&&Array.isArray(i.editorial.checks)&&i.editorial.checks.length>=5);
      const imported=legacy&&legacy.items[i.id]?.town===c.id&&stable(legacy.items[i.id].item)===stable(i);
      ensure(initial||approved||imported,"new article lacks editorial approval");
      for(const k of keyset(i))ensure(!Object.prototype.hasOwnProperty.call(bucket(k),k),"duplicate historical identity "+i.id);
      rec={schema_version:VERSION,town:c.id,date:date(i),item:i,...(imported?{legacy_import:{commit:legacy.commit,verification:'Existing published snapshot preserved; not retrospectively editorially certified.'}}:{})};putJson(recordPath(i.id),rec);put(htmlPath(articlePath(i.id)),article(rec));
      for(const k of keyset(i)){bucket(k)[k]=i.id;}
      const m=rec.date.month,entry={id:i.id,town:c.id,title:i.title,label:rec.date.label,sort:rec.date.sort,...(i.coverage?.scope==='county'?{county:i.coverage.counties[0]}:{})};
      month(m).push(entry);changed.add(m);catalog.total++;
    }
    current.push({id:i.id,town:c.id,sort:rec.date.sort,label:rec.date.label,item:i});
  }
  for(const [s,obj] of sh){if(Object.keys(obj).length){putJson("data/archive/identity/"+s+".json",obj);if(!catalog.shards.includes(s))catalog.shards.push(s);}}
  catalog.shards.sort();
  if(catalog.render_version!==5){
    for(const m of Object.keys(catalog.months)){
      for(const entry of month(m)){
        const rec=json(recordPath(entry.id));ensure(rec,"missing archive record during template migration");
        put(htmlPath(articlePath(entry.id)),article(rec));
      }
      changed.add(m);
    }
    catalog.render_version=5;
  }
  for(const m of changed){
    const entries=months.get(m).sort(cmp);ensure(new Set(entries.map(e=>e.id)).size===entries.length,"duplicate monthly record");
    const pages=Math.max(1,Math.ceil(entries.length/PAGE)),pageURLs=[];
    putJson("data/archive/months/"+m+".json",{month:m,entries});
    for(let n=1;n<=pages;n++){
      const path=pagePath(m,n);pageURLs.push(path);
      const lis=entries.slice((n-1)*PAGE,n*PAGE).map(e=>'<li><a href="'+articlePath(e.id)+'">'+esc(e.title)+'</a><span>'+esc((e.county?e.county[0].toUpperCase()+e.county.slice(1)+' · County-wide':cities.get(e.town).name)+" · "+e.label)+'</span></li>').join("");
      const pag=(n>1?'<a rel="prev" href="'+pagePath(m,n-1)+'">Previous</a>':'')+'<span>Page '+n+' of '+pages+'</span>'+(n<pages?'<a rel="next" href="'+pagePath(m,n+1)+'">Next</a>':'');
      put(htmlPath(path),shell(monthTitle(m),path,'<h1 class="permanent-title">'+esc(monthTitle(m))+'</h1><p>'+entries.length+' archived stories. Dates without verified publication metadata are labelled.</p><p><a href="/archive/">All archive years</a></p><ol class="archive-list" start="'+((n-1)*PAGE+1)+'">'+lis+'</ol><nav class="archive-nav" aria-label="Archive pages">'+pag+'</nav>'));
    }
    const sitemapPaths=[],allPaths=pageURLs.concat(entries.map(e=>articlePath(e.id)));
    for(let n=0;n<allPaths.length;n+=20000){const path="/archive/sitemap-"+m+"-"+(n/20000+1)+".xml";sitemapPaths.push(path);put(path.slice(1),urlsXML(allPaths.slice(n,n+20000)));}
    catalog.months[m]={count:entries.length,pages,sitemaps:sitemapPaths};
  }
  const keys=Object.keys(catalog.months).sort((a,b)=>a==="undated"?1:b==="undated"?-1:b.localeCompare(a)),years=[...new Set(keys.filter(m=>m!=="undated").map(m=>m.slice(0,4)))];
  const monthLink=m=>'<li><a href="'+monthPath(m)+'">'+esc(monthTitle(m))+'</a><span>'+catalog.months[m].count+' stories</span></li>';
  put("archive/index.html",shell("News archive","/archive/",'<h1 class="permanent-title">News archive</h1><p>'+catalog.total+' permanent stories across Norfolk and Suffolk. Browse by year or month.</p><ul class="archive-list">'+years.map(y=>'<li><a href="/archive/'+y+'/">'+y+'</a><span>'+keys.filter(m=>m.startsWith(y)).reduce((n,m)=>n+catalog.months[m].count,0)+' stories</span></li>').join("")+(catalog.months.undated?monthLink("undated"):"")+'</ul><h2>Months</h2><ul class="archive-list">'+keys.filter(m=>m!=="undated").map(monthLink).join("")+'</ul>'));
  for(const y of years)put("archive/"+y+"/index.html",shell(y+" archive","/archive/"+y+"/",'<h1 class="permanent-title">'+y+' archive</h1><p><a href="/archive/">All years</a></p><ul class="archive-list">'+keys.filter(m=>m.startsWith(y)).map(monthLink).join("")+'</ul>'));
  put("archive/sitemap-static.xml",urlsXML(["/","/about/","/editorial-policy/","/contact/","/privacy/","/briefings/","/archive/",...years.map(y=>"/archive/"+y+"/")]));
  put("sitemap.xml",'<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+["/archive/sitemap-static.xml",...keys.flatMap(m=>catalog.months[m].sitemaps)].map(p=>'<sitemap><loc>'+DOMAIN+p+'</loc></sitemap>').join("\n")+'\n</sitemapindex>\n');
  current.sort(cmp);
  const rss=current.slice(0,50).map(({item:i})=>'<item><title>'+esc(i.title)+'</title><link>'+DOMAIN+articlePath(i.id)+'</link><guid isPermaLink="true">'+DOMAIN+articlePath(i.id)+'</guid><description>'+esc(i.summary||"")+'</description>'+(i.published_at?'<pubDate>'+new Date(i.published_at).toUTCString()+'</pubDate>':'')+i.categories.map(k=>'<category>'+esc(labels[k])+'</category>').join("")+'</item>').join("\n");
  put("feed.xml",'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>East Anglia Brief</title><link>'+DOMAIN+'/</link><description>Local news across Norfolk and Suffolk</description><language>en-gb</language><atom:link href="'+DOMAIN+'/feed.xml" rel="self" type="application/rss+xml"/>\n'+rss+'\n</channel></rss>\n');
  const keep=current.slice(0,LIMIT),ids=new Set(keep.map(e=>e.id));
  const next={...snapshot,archive_version:VERSION,archive_total:catalog.total,archive_limit:LIMIT,archive_dates:Object.fromEntries(keep.map(e=>[e.id,{label:e.label,sort:e.sort}])),cities:snapshot.cities.map(c=>({...c,items:c.items.filter(i=>ids.has(i.id)).sort((a,b)=>cmp({id:a.id,sort:current.find(e=>e.id===a.id).sort},{id:b.id,sort:current.find(e=>e.id===b.id).sort}))}))};
  putJson("data/archive/catalog.json",catalog);putJson("data/news.json",next);
  return {writes,catalog,current:keep.length,added:catalog.total-(oldCatalog?Object.values(oldCatalog.months).reduce((n,m)=>n+m.count,0):0),stats:{total:catalog.total,current:keep.length,months:keys,pages:keys.reduce((n,m)=>n+catalog.months[m].pages,0)}};
}
module.exports={archiveBuild};
if(require.main===module){const fs=require('node:fs'),path=require('node:path'),root=path.resolve(__dirname,'..');const read=p=>{try{return fs.readFileSync(path.join(root,p),'utf8')}catch(e){if(e.code==='ENOENT')return null;throw e}};
  const opts={},importArg=process.argv.find(x=>x.startsWith('--import-existing-snapshot='));
  if(importArg){
    const commit=importArg.split('=')[1];if(!/^[a-f0-9]{40}$/.test(commit))throw Error('Import requires a complete existing commit SHA');
    const saved=JSON.parse(require('node:child_process').execFileSync('git',['show',commit+':data/news.json'],{cwd:root,encoding:'utf8'}));
    opts.legacyImport={commit,snapshotTotal:saved.archive_total,items:Object.fromEntries(saved.cities.flatMap(c=>c.items.map(i=>[i.id,{town:c.id,item:i}])))};
  }
  const result=archiveBuild({read},JSON.parse(read('data/news.json')),JSON.parse(read('data/categories.json')),opts);if(process.argv.includes('--check')){if(result.writes.size)throw Error('Archive is not in sync: '+[...result.writes.keys()].slice(0,8).join(', '));}else{for(const [p,text] of result.writes){const target=path.join(root,p);fs.mkdirSync(path.dirname(target),{recursive:true});fs.writeFileSync(target,text,'utf8');}}if(!process.argv.includes('--check'))console.log('SEO_BUILD '+JSON.stringify(seo.build(root)));console.log('ARCHIVE_SYNC '+JSON.stringify({...result.stats,changed_files:result.writes.size}));}
