'use strict';
const DOMAIN='https://eastangliabrief.co.uk',NAME='East Anglia Brief';
const IMAGE=DOMAIN+'/assets/branding/social-share.png';
const esc=x=>String(x??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
const json=x=>JSON.stringify(x).replace(/</g,'\\u003c').replace(/>/g,'\\u003e').replace(/&/g,'\\u0026').replace(/\u2028/g,'\\u2028').replace(/\u2029/g,'\\u2029');
const absolute=x=>typeof x==='string'&&/^https:\/\/[^\s<>"']+$/.test(x)?x:null;
const timestamp=x=>typeof x==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)$/.test(x)&&Number.isFinite(Date.parse(x))?x:null;
function published(item){return timestamp(item.site_published_at)||(['eab-manual-1','eab-regional-facts-1'].includes(item.editorial?.policy)?timestamp(item.published_at):null);}
function organisation(){return {'@type':'Organization','@id':DOMAIN+'/#publisher',name:NAME,url:DOMAIN+'/about/',logo:{'@type':'ImageObject',url:DOMAIN+'/assets/branding/icon-512.png',width:512,height:512},contactPoint:{'@type':'ContactPoint',contactType:'Editorial queries and corrections',url:DOMAIN+'/contact/'}};}
function articleSchema(item){
  const url=DOMAIN+'/articles/'+item.id+'/',date=published(item),modified=timestamp(item.site_modified_at);
  const obj={'@context':'https://schema.org','@type':'NewsArticle','@id':url+'#article',url,mainEntityOfPage:{'@type':'WebPage','@id':url},headline:item.title,description:item.summary||item.title,inLanguage:'en-GB',isAccessibleForFree:true,
    author:{'@type':'Organization',name:NAME,url:DOMAIN+'/about/'},publisher:organisation(),articleSection:item.categories,
    citation:(item.sources?.length?item.sources:[{url:item.url}]).map(s=>absolute(s.url)).filter(Boolean)};
  if(date)obj.datePublished=date;
  if(date&&modified&&Date.parse(modified)>=Date.parse(date))obj.dateModified=modified;
  // The branded social card is not a photograph of the news event.
  if(item.image&&item.imageLicence&&item.imageCredit&&absolute(item.image))obj.image=[item.image];
  return obj;
}
function head(title,path,description,options={}){
  const fullTitle=title===NAME?NAME:title+' | '+NAME;
  const summary=(description||title+' — browse independently written local briefings from Norfolk and Suffolk.').replace(/\s+/g,' ').trim();
  const image=options.item?.image&&options.item.imageLicence&&options.item.imageCredit&&absolute(options.item.image)?options.item.image:IMAGE;
  const graph=options.item?articleSchema(options.item):path==='/'?{'@context':'https://schema.org','@graph':[organisation(),{'@type':'WebSite','@id':DOMAIN+'/#website',url:DOMAIN+'/',name:NAME,inLanguage:'en-GB',publisher:{'@id':DOMAIN+'/#publisher'}}]}:{'@context':'https://schema.org','@type':path==='/about/'?'AboutPage':path==='/contact/'?'ContactPage':'WebPage','@id':DOMAIN+path,url:DOMAIN+path,name:fullTitle,description:summary,inLanguage:'en-GB',publisher:organisation()};
  return '<title>'+esc(fullTitle)+'</title><meta name="description" content="'+esc(summary)+'"><link rel="canonical" href="'+DOMAIN+esc(path)+'">'+
    '<meta name="robots" content="index,follow,max-image-preview:large"><meta property="og:type" content="'+(options.item?'article':'website')+'"><meta property="og:site_name" content="'+NAME+'"><meta property="og:locale" content="en_GB"><meta property="og:title" content="'+esc(title)+'"><meta property="og:description" content="'+esc(summary)+'"><meta property="og:url" content="'+DOMAIN+esc(path)+'"><meta property="og:image" content="'+esc(image)+'"><meta property="og:image:alt" content="'+esc(image===IMAGE?'East Anglia Brief — Norfolk and Suffolk local news':options.item?.imageAlt||options.item?.title||NAME)+'">'+(image===IMAGE?'<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">':'')+
    '<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="'+esc(title)+'"><meta name="twitter:description" content="'+esc(summary)+'"><meta name="twitter:image" content="'+esc(image)+'"><meta name="twitter:image:alt" content="'+esc(image===IMAGE?'East Anglia Brief — Norfolk and Suffolk local news':options.item?.imageAlt||title)+'">'+
    (options.item&&published(options.item)?'<meta property="article:published_time" content="'+esc(published(options.item))+'">':'')+
    '<link rel="alternate" type="application/rss+xml" title="East Anglia Brief RSS" href="/feed.xml"><script type="application/ld+json">'+json(graph)+'</script>';
}
function newsSitemaps(records,now){
  const t=Date.parse(now);if(!Number.isFinite(t))throw Error('News sitemap needs an explicit clock');
  const recent=records.map(r=>r.item||r).filter(i=>published(i)&&Date.parse(published(i))<=t&&Date.parse(published(i))>=t-48*3600000).sort((a,b)=>Date.parse(published(b))-Date.parse(published(a))||a.id.localeCompare(b.id));
  const result=new Map(),pages=Math.max(1,Math.ceil(recent.length/1000));
  for(let n=0;n<pages;n++){
    const file=pages===1?'news-sitemap.xml':'news/sitemap-'+(n+1)+'.xml';
    const body=recent.slice(n*1000,(n+1)*1000).map(i=>'<url><loc>'+DOMAIN+'/articles/'+esc(i.id)+'/</loc><news:news><news:publication><news:name>'+NAME+'</news:name><news:language>en</news:language></news:publication><news:publication_date>'+esc(published(i))+'</news:publication_date><news:title>'+esc(i.title)+'</news:title></news:news></url>').join('\n');
    result.set(file,'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n'+body+'\n</urlset>\n');
  }
  if(pages>1)result.set('news-sitemap.xml','<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+[...result.keys()].map(p=>'<sitemap><loc>'+DOMAIN+'/'+p+'</loc></sitemap>').join('\n')+'\n</sitemapindex>\n');
  return {files:result,count:recent.length};
}
function publicPage(title,path,description,body){return '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+head(title,path,description)+'<link rel="stylesheet" href="/assets/site.css"><link rel="icon" href="/assets/brand-mark.svg"></head><body><div class="wrap"><header class="mast"><a class="brand-home" href="/"><span class="archive-brand">East Anglia Brief</span></a><p class="motto">Your region. Your stories.</p></header><nav class="archive-nav"><a href="/">Home</a><a href="/archive/">Archive</a><a href="/about/">About</a><a href="/editorial-policy/">Editorial policy</a><a href="/contact/">Contact</a></nav><main class="panel"><article class="article-view"><h1>'+esc(title)+'</h1>'+body+'</article></main><footer><a href="/feed.xml">RSS</a><a href="/contact/">Contact and corrections</a></footer></div></body></html>\n';}
function build(root,options={}){
  const fs=require('node:fs'),path=require('node:path'),put=(p,s)=>{const dest=path.join(root,p);if(fs.existsSync(dest)&&fs.readFileSync(dest,'utf8')===s)return false;fs.mkdirSync(path.dirname(dest),{recursive:true});fs.writeFileSync(dest,s);return true;};
  const records=fs.readdirSync(path.join(root,'articles')).filter(x=>/^[ag][a-z0-9]{6,63}$/.test(x)).map(id=>JSON.parse(fs.readFileSync(path.join(root,'articles',id,'record.json'),'utf8')));
  const now=options.now||new Date().toISOString(),news=newsSitemaps(records,now);let writes=0;
  for(const [p,s] of news.files)writes+=put(p,s);
  // Remove obsolete split files only when they were generated by this module.
  const previousPath=path.join(root,'data/seo-state.json'),previous=fs.existsSync(previousPath)?JSON.parse(fs.readFileSync(previousPath,'utf8')):null;
  for(const old of previous?.news_files||[])if(/^news\/sitemap-\d+\.xml$/.test(old)&&!news.files.has(old)){fs.rmSync(path.join(root,old),{force:true});writes++;}
  if(writes||!previous)put('data/seo-state.json',JSON.stringify({schema_version:1,as_of:now,recent_articles:news.count,news_files:[...news.files.keys()]},null,2)+'\n');
  const pages=[
    ['About East Anglia Brief','/about/','Who publishes East Anglia Brief and how its short Norfolk and Suffolk news briefings are produced.',
      '<p>East Anglia Brief is an independently maintained local news briefing website covering Norfolk and Suffolk. The publication and publisher are East Anglia Brief.</p><p>Our pages provide short, original English summaries and direct links to the reporting or official announcement behind each briefing. They are a starting point for reading the original source, not a replacement for it.</p><p>Briefings are published under the East Anglia Brief organisational byline. This identifies the service responsible for the summary; it does not attribute the original reporting to us or imply that we employ the source publisher’s journalists.</p><p>Publication software also prepares narrowly checked summaries of official announcements. Uncertain or complex candidates are held for editorial review. A source’s inclusion in the directory does not mean all of its stories are collected or published.</p><p>The public project is maintained through <a href="https://github.com/scarab0793/eastangliabrief">scarab0793/eastangliabrief on GitHub</a>. See our <a href="/editorial-policy/">editorial policy</a> and <a href="/contact/">contact and corrections channel</a>.</p>'],
    ['Contact and corrections','/contact/','How to contact East Anglia Brief or report an error in one of its local news briefings.',
      '<p>For editorial queries, source suggestions, accessibility problems or correction requests, use the <a href="https://github.com/scarab0793/eastangliabrief/issues/new">East Anglia Brief public issue form</a>. The project’s <a href="https://github.com/scarab0793/eastangliabrief/issues">existing reports</a> are also public.</p><p>Include the briefing’s URL, the point you believe is inaccurate, and a reliable source supporting the correction. This route creates a public report: do not include private contact details, sensitive personal information or material you do not want published.</p><p>No private email address or response-time guarantee is currently advertised by this publication. A correction request is not itself evidence that the report is wrong. Source publishers handle questions about their own original articles.</p>'],
    ['Editorial policy','/editorial-policy/','East Anglia Brief’s approach to sources, original summaries, automation, dates, corrections and transparency.',
      '<h2>Sources and attribution</h2><p>We write short factual briefings in our own words and identify the original sources. We do not reproduce full publisher articles, verbatim quotations or source photographs. Official notices are labelled “official release”; a “subscription source” label refers to the external publisher, while our briefing remains free to read.</p><h2>Verification and automation</h2><p>Statements must be supported by the accessible original source. Automatic publication uses bounded factual templates and source checks. Plans are described as plans; allegations are attributed, and suspension or investigation is not treated as a finding of wrongdoing. Complex stories need editorial review. Directory listings and successful feed checks do not guarantee coverage.</p><h2>Dates and bylines</h2><p>East Anglia Brief is responsible for the independently written summary under its organisational byline. Where our publication timestamp is recorded it is shown explicitly. Some older briefings have only a recorded source date or an unverified date label. We preserve that uncertainty and do not invent publication dates to make old stories appear fresh.</p><h2>Scope and exclusions</h2><p>Coverage concerns Norfolk and Suffolk. County-wide reporting is distinguished from town-specific news. Adult content, crimes against children and particularly gruesome details are excluded.</p><h2>Corrections and commercial transparency</h2><p>Report factual errors through our <a href="/contact/">contact and corrections channel</a>, identifying the article and supporting evidence. Material corrections should be explained on the article and must not silently change the original publication time. Any sponsored or paid promotional material must be clearly identified as such.</p>']
  ];
  for(const [title,p,description,body] of pages)writes+=put(p.slice(1)+'index.html',publicPage(title,p,description,body));
  const homePath=path.join(root,'index.html');let home=fs.readFileSync(homePath,'utf8');
  const homeHead=head(NAME,'/','Independent local news briefings for Norfolk and Suffolk, with original summaries, source links and a permanent article archive.');
  if(home.includes('<!-- seo:start -->'))home=home.replace(/<!-- seo:start -->[\s\S]*?<!-- seo:end -->/,'<!-- seo:start -->'+homeHead+'<!-- seo:end -->');
  else home=home.replace(/<title>[\s\S]*?<\/title>/,'').replace(/<meta\s+(?:name="description"|property="og:[^"]+")[^>]*>/g,'').replace(/<link rel="alternate" type="application\/rss\+xml"[^>]*>/g,'').replace('</head>','<!-- seo:start -->'+homeHead+'<!-- seo:end -->\n</head>');
  const verificationFile=path.join(root,'data/search-console.json');
  if(fs.existsSync(verificationFile)){
    const token=JSON.parse(fs.readFileSync(verificationFile,'utf8')).verification_token;
    if(token!=null){
      if(typeof token!=='string'||!/^[-_a-zA-Z0-9]{20,200}$/.test(token))throw Error('Invalid Search Console verification token');
      const tag='<meta name="google-site-verification" content="'+esc(token)+'">';
      // Preserve other owners' verification tags and any existing verification files.
      if(!home.includes(tag))home=home.replace('</head>',tag+'\n</head>');
    }
  }
  writes+=put('index.html',home);
  writes+=put('robots.txt','User-agent: *\nAllow: /\nSitemap: '+DOMAIN+'/sitemap.xml\nSitemap: '+DOMAIN+'/news-sitemap.xml\n');
  return {articles:records.length,recent_news:news.count,changed_files:writes};
}
module.exports={head,published,articleSchema,newsSitemaps,build,DOMAIN,esc};
if(require.main===module)console.log('SEO_BUILD '+JSON.stringify(build(require('node:path').resolve(__dirname,'..'))));
