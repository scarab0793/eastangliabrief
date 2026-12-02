(async function () {
  var data; try { var response=await fetch('data/news.json',{cache:'no-cache'}); if(!response.ok)throw Error('News data unavailable'); data=await response.json(); if(!Array.isArray(data.cities))throw Error('Invalid news data'); } catch(e) { var fallback=document.getElementById('news-data'); if(fallback){data=JSON.parse(fallback.textContent);}else{document.getElementById('panel').textContent='News temporarily unavailable. Please reload.';return;} }
  var taxonomy;try{var tr=await fetch('data/categories.json',{cache:'no-cache'});if(!tr.ok)throw Error();taxonomy=await tr.json();if(taxonomy.sections.length!==14)throw Error();}catch(e){document.getElementById('panel').textContent='Section directory temporarily unavailable. Please reload.';return;}
  var sections=new Map(taxonomy.sections.map(s=>[s.id,s]));
  function tags(it){return Array.isArray(it.categories)?it.categories.filter(x=>sections.has(x)&&x!=='latest'):sections.has(it.category)?[it.category]:[];}
  var nav=document.getElementById('section-nav');
  taxonomy.sections.forEach(s=>{var a=document.createElement('a');a.href='#'+s.id;a.textContent=s.title;nav.appendChild(a);});
  var tabsEl = document.getElementById('tabs');
  var panel = document.getElementById('panel');

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  document.getElementById('stamp').textContent = 'Norfolk & Suffolk news · Updated ' + data.updated;
  var freshness=el('p','news-freshness','Checking news freshness…');freshness.setAttribute('aria-live','polite');document.getElementById('stamp').insertAdjacentElement('afterend',freshness);
  fetch('data/news-operations.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw Error();return r.json();}).then(function(op){
    var checked=Date.parse(op.checked_at||'');if(!Number.isFinite(checked)||checked>Date.now()+300000)throw Error();
    var label=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}).format(new Date(checked));
    if(op.cycle_status==='failed'||Date.now()-checked>5400000){freshness.classList.add('is-overdue');freshness.textContent='News checks delayed · Last checked '+label+' UK time.';}
    else freshness.textContent='Sources checked '+label+' UK time · '+(Number(op.new_count)||0)+' new briefings in that check.';
  }).catch(function(){freshness.textContent='News-check time could not be confirmed.';});


  var ids = ['all'].concat(data.cities.map(function (c) { return c.id; }));

  function buildTabs(active) {
    tabsEl.replaceChildren();
    var selected=data.cities.find(c=>c.id===active);
    var all=el('a',null,'All');all.href='#all';if(active==='all')all.setAttribute('aria-current','page');tabsEl.appendChild(all);
    [['NFK','Norfolk'],['SFK','Suffolk']].forEach(function(pair){
      var group=el('div','county-menu'),a=el('a',null,pair[1]);a.href='#'+pair[1].toLowerCase();
      if(active===pair[1].toLowerCase()||(selected&&selected.county===pair[0]))a.setAttribute('aria-current','page');
      var select=el('select','county-select');select.setAttribute('aria-label',pair[1]+' town');var placeholder=el('option',null,'Choose a town');placeholder.value='';select.appendChild(placeholder);
      data.cities.filter(c=>c.county===pair[0]).forEach(c=>{var o=el('option',null,c.name);o.value=c.id;select.appendChild(o);});
      select.value=selected&&selected.county===pair[0]?selected.id:'';
      select.addEventListener('change',()=>{if(select.value)location.hash=select.value;});
      group.append(a,select);tabsEl.appendChild(group);
    });
  }

  var legacyLinks={"norwich":["a59s1ayna1lms","au4t0yu10oo7rq","ax068axbjzzp1","ahl02wwsnjoaa","ayy5imsmt442g","a3im8neeizx76","a1d3xbyu14zp20k","a1uwot9s965pkq","a1e25p2j14lajpx"],"great-yarmouth":["a1cppdoh1jr64kp","a1qzlewci8c0y8","a4zhqssmrj29i","a1nxzvg01taut32","a1ldbhs77safxv","a60jwly1rhbp0w","a1q9964zmd635j","a7pzzppfqlf8f","a1sdyl9o1jveulu","a1sq1iix1s05wfx"],"kings-lynn":["a1qy07je86yuly","a1uhtuh2h68bae","a1kdod3l1xf7t5t","aixx2o119cbtkj","a1okk6otthj401","a10pjg091otmhax","aepv6ri1ioi9t6","arccz9n6presr","ab4wkj211qwjeg"],"lowestoft":["aloc2qgsoyyk0","a18ku41jyeuco3","ackbgyu11tyswm","a7lcn2l1t3fphv","a14fur601jtxg5s","a1hbk6yts3eca","a1apjjhu12w2b08","a3rhs651iw141d","am5k7d61eafmhe","a12mvs2lo7chh9","a1y8vbqeb1fcg","a1c1eo261ck9xci","a1i5xgu9qcoa29"],"ipswich":["a9ezwc8j4vktg","a1y9lm3c1b2iuye","ak31x7kb3kzf","a14uazewvcxvea","aoqokk4lrjoeo","a13byrcs1e1phuc","a1vsaey0m21bui","a1u8bz5hlu6qhf","a1dxhf8m7zctr6","ajug1b0196o85s","a3cxkkqo4gmpu"],"bury":["a51a85b1mirlp7","a1x5c0021ygwp0e","ag27z053rbx8","a1vgosoj1d2tnf9","a1ijrbjuiopmam","a10sh4qi1is48ds","a5aim91b9egfp","at4qeal16i3qwh","ax3pef51g96e6v"]};
  function stableId(it){if(it.id)return it.id;var s=it.url||it.title,a=2166136261,b=5381;for(var i=0;i<s.length;i++){a=Math.imul(a^s.charCodeAt(i),16777619);b=Math.imul(b,33)^s.charCodeAt(i);}return 'a'+(a>>>0).toString(36)+(b>>>0).toString(36);}
  function story(item) {
    var row = el('article', 'story');
    row.appendChild(el('div', 'when' + (false ? ' today' : ''), data.archive_dates?.[item.id]?.label||item.when));
    var body = el('div');
    if(isCounty(item))body.appendChild(el('div','region-label',item.coverage.counties.map(id=>id[0].toUpperCase()+id.slice(1)).join(' & ')+' · County-wide'));
    else if(item._city) { var town=data.cities.find(function(c){return c.id===item._city;}); if(town) body.appendChild(el('div','region-label',town.name)); }
    if(item.image && item.imageLicence && item.imageCredit){var im=el('img');im.src=item.image;im.alt=item.imageAlt||'';im.loading='lazy';body.appendChild(im);body.appendChild(el('div','image-credit',item.imageCredit+' · '+item.imageLicence));}
    var h = el('h4'); var a = el('a', null, item.title);
    a.href = '/articles/' + encodeURIComponent(stableId(item)) + '/'; h.appendChild(a);
    body.appendChild(h);
    if (item.summary) body.appendChild(el('p', null, item.summary));
    var src = el('div', 'src');
    if (item.official) src.appendChild(el('span', 'tag off', 'official release'));
    if (item.paywall) src.appendChild(el('span', 'tag pay', 'subscription'));
    tags(item).forEach(id=>{var link=el('a','section-tag',sections.get(id).title);link.href='#'+id;src.appendChild(link);});
    body.appendChild(src);
    row.appendChild(body);
    return row;
  }

  function sourceLinks(city) {
    var box = el('div', 'links');
    city.sources.forEach(function (s) {
      var a = el('a', null, s.label + ' ↗'); if(!/^https:\/\//i.test(s.url||''))return; a.href = s.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
      box.appendChild(a);
    });
    return box;
  }

  function skylineFallback(city){var box=el('div','city-banner');var ns='http://www.w3.org/2000/svg';var svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 900 150');svg.setAttribute('preserveAspectRatio','xMidYMid slice');svg.setAttribute('role','img');svg.setAttribute('aria-label','Stylised regional skyline for '+city.name);var shapes={norwich:'M0 125H90V95H150V110H220V70H250V110H340V60H380V110H425V45H445L460 5L475 45H495V110H570V80H640V110H730V65H770V125H900V150H0Z','great-yarmouth':'M0 120H100V95H170V120H250V70H280V120H350V95H450V120H530V65H560V120H650V95H740V120H900V150H0Z','kings-lynn':'M0 125H100V90H170V125H240V75H300V125H380V55H405V35H430V55H455V125H540V80H610V125H700V90H770V125H900V150H0Z',lowestoft:'M0 125H100V95H180V125H260V75H280V125H350V105H450V125H540V65H555V30H575V65H590V125H690V95H780V125H900V150H0Z',ipswich:'M0 125H90V80H170V125H230V65H300V125H360V45H420V125H490V85H560V125H630V55H650V125H730V80H800V125H900V150H0Z',bury:'M0 125H100V90H190V125H270V75H340V125H400V50H425V35H450V50H475V125H550V85H630V125H700V75H780V125H900V150H0Z'};var p=document.createElementNS(ns,'path');p.setAttribute('d',shapes[city.id]||shapes.norwich);p.setAttribute('fill','#b7c9d7');svg.appendChild(p);box.appendChild(svg);box.appendChild(el('div','city-caption',city.name+' · Generic decorative skyline illustration (not a depiction of the town)'));return box;}
  var cityPhotos={"norwich":["Norwich Skyline.jpg","Andrew Hurley","CC BY-SA 2.0","2.0"],"great-yarmouth":["Great Yarmouth seafront - geograph.org.uk - 847466.jpg","Ray Stanton","CC BY-SA 2.0","2.0"],"kings-lynn":["King's Lynn ^ Custom House as seen from West Lynn - geograph.org.uk - 6682938.jpg","Colin Park","CC BY-SA 2.0","2.0"],"lowestoft":["Lowestoft Beach from the promenade - geograph.org.uk - 8425889.jpg","DS Pugh","CC BY-SA 2.0","2.0"],"ipswich":["Ipswich waterfront - geograph.org.uk - 1468058.jpg","Andrew Hill","CC BY-SA 2.0","2.0"],"bury":["StEdmundsburyAbbeyPanorama.jpg","JohnArmagh","Public domain","pd"]};
  function cityBanner(city){var p=cityPhotos[city.id];if(!p)return skylineFallback(city);var box=el('figure','city-banner');var im=el('img');var file=encodeURIComponent(p[0].replace(/ /g,'_'));im.src='https://commons.wikimedia.org/wiki/Special:FilePath/'+file+'?width=1200';im.alt=p[0].split(' - geograph')[0].replace(/\.jpg$/i,'');im.decoding='async';im.referrerPolicy='no-referrer';im.addEventListener('error',function(){box.replaceWith(skylineFallback(city));},{once:true});box.appendChild(im);var cap=el('figcaption','city-caption');var source=el('a',null,p[0]+' — '+p[1]);source.href='https://commons.wikimedia.org/wiki/File:'+file;source.target='_blank';source.rel='noopener noreferrer';cap.appendChild(source);cap.appendChild(document.createTextNode(' · '));var license=el('a',null,p[2]);license.href=p[3]==='pd'?'https://creativecommons.org/publicdomain/mark/1.0/':p[3]==='by'?'https://creativecommons.org/licenses/by/2.0/':'https://creativecommons.org/licenses/by-sa/2.0/';cap.appendChild(license);cap.appendChild(document.createTextNode(' · Resized and displayed with crop'));box.appendChild(cap);return box;}
  function renderCity(city) {
    panel.textContent = '';
    var head = el('div', 'panel-head');
    head.appendChild(el('h2', null, city.name));
    head.appendChild(el('p', null, city.blurb));
    panel.appendChild(head);
    panel.appendChild(cityBanner(city));
    var weather=el('a','town-weather-link','Weather in '+city.name+' →');weather.href='#weather/'+city.id;panel.appendChild(weather);
    var local=el('details','town-sources');local.appendChild(el('summary',null,'Local sources'));local.appendChild(sourceLinks(city));panel.appendChild(local);
    var grid=el("div","news-grid"); panel.appendChild(grid);
    var localItems=townItems(city);
    if (!localItems.length) { panel.appendChild(el('p', 'empty', 'No verified stories published yet. Check the local sources above for the latest information.')); return; }
    localItems.forEach(function (it, i) { it._city = city.id; it._index = i; grid.appendChild(story(it)); });
  }

  function isCounty(item){return item.coverage?.scope==='county'&&Array.isArray(item.coverage.counties);}
  function townItems(city){return city.items.filter(it=>!isCounty(it));}

  function renderAll(county) {
    panel.textContent = '';
    var head = el('div', 'panel-head');
    head.appendChild(el('h2', null, county?(county==='NFK'?'Norfolk':'Suffolk')+' news':'Today at a glance'));
    head.appendChild(el('p', null, 'County-wide coverage and the three latest stories for each town. Select a town to see all of its news.'));
    panel.appendChild(head);
    var featured=allItems().filter(it=>!county||data.cities.find(c=>c.id===it._city).county===county).slice(0,4);
    if(featured.length){var hero=el('div','hero-grid');hero.appendChild(story(featured[0]));var side=el('div','hero-side');featured.slice(1).forEach(function(it){side.appendChild(story(it));});hero.appendChild(side);panel.appendChild(hero);}
    var regional=allItems().filter(it=>isCounty(it)&&(!county||it.coverage.counties.includes(county==='NFK'?'norfolk':'suffolk')));
    if(regional.length){var section=el('section','county-stories');section.appendChild(el('h3',null,'Across '+(county?(county==='NFK'?'Norfolk':'Suffolk'):'the counties')));var regionalGrid=el('div','news-grid');regional.forEach(it=>regionalGrid.appendChild(story(it)));section.appendChild(regionalGrid);panel.appendChild(section);}
    data.cities.filter(c=>!county||c.county===county).forEach(function (c) {
      var sh = el('div', 'section-head');
      var h3 = el('h3', null, c.name); h3.appendChild(el('small', null, c.county));
      sh.appendChild(h3);
      var more = el('a', 'more', 'All ' + townItems(c).length + ' stories →'); more.href = '#' + c.id;
      sh.appendChild(more);
      panel.appendChild(sh);
      var grid=el('div','news-grid');panel.appendChild(grid);var localItems=townItems(c);if(!localItems.length)grid.appendChild(el('p','empty','No verified stories published yet.'));localItems.slice(0,3).forEach(function(it,i){it._city=c.id;it._index=i;grid.appendChild(story(it));});
    });
  }

  function renderArticle(city, item) {
    panel.textContent = '';
    var article = el('article', 'article-view');
    var back = el('a', 'back-link', '← Back to ' + city.name);
    back.href = '#' + city.id; article.appendChild(back);
    article.appendChild(el('div', 'stamp', city.name.toUpperCase() + ' / ' + city.county));
    article.appendChild(el('h2', null, item.title));
    article.appendChild(el('div', 'article-meta', (data.archive_dates?.[item.id]?.label||item.when) + (item.official ? ' · official release' : '') + (item.paywall ? ' · subscription source' : '')));
    if (item.image && item.imageLicence) {
      var fig = el('figure', 'article-figure');
      var img = el('img'); img.src = item.image; img.alt = item.imageAlt || ''; img.loading = 'lazy';
      fig.appendChild(img);
      fig.appendChild(el('figcaption', null, item.imageCredit || item.imageLicence));
      article.appendChild(fig);
    }
    var labels=el('div','article-tags');tags(item).forEach(id=>{var a=el('a','section-tag',sections.get(id).title);a.href='#'+id;labels.appendChild(a);});article.appendChild(labels);
    if (item.summary) article.appendChild(el('p', 'article-lead', item.summary));
    if (item.body) article.appendChild(el('div', 'article-copy', item.body));
    else article.appendChild(el('p', 'article-copy', 'This is a short briefing based on the information currently verified. Further details will be added when reliable sources are available.'));
    var sources = el('div', 'article-sources');
    sources.appendChild(el('h3', null, 'Sources'));
    var links = Array.isArray(item.sources) && item.sources.length ? item.sources : [{label:item.source,url:item.url}];
    links.forEach(function (source) {
      if (!source.url || !/^https:\/\//.test(source.url)) return;
      var p = el('p'); var a = el('a', null, source.label || 'Read original source');
      a.href = source.url; a.target = '_blank'; a.rel = 'noopener noreferrer'; p.appendChild(a); sources.appendChild(p);
    });
    if(item.attribution)sources.appendChild(el('p','registry-meta',item.attribution));article.appendChild(sources);var share=el('div','share');[['Facebook','https://www.facebook.com/sharer/sharer.php?u='],['WhatsApp','https://wa.me/?text='],['X','https://twitter.com/intent/tweet?url=']].forEach(function(s){var a=el('a',null,'Share on '+s[0]);a.href=s[1]+encodeURIComponent(location.href);a.target='_blank';a.rel='noopener noreferrer';share.appendChild(a);});article.appendChild(share);panel.appendChild(article);
  }

  function allItems(){var items=[];data.cities.forEach(function(c){c.items.forEach(function(it,i){it._city=c.id;it._index=i;items.push(it);});});var months=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];function key(it){if(data.archive_dates?.[it.id])return data.archive_dates[it.id].sort;var stamp=Date.parse(it.published_at||'');if(Number.isFinite(stamp))return stamp;var p=String(it.when).split(' '),m=months.indexOf(p[1]);var ref=new Date();var year=Number((String(data.updated).match(/\b20\d{2}\b/)||[])[0])||ref.getUTCFullYear();if(m<0)return 0;var legacy=Date.UTC(year,m,Number(p[0])||1);if(legacy>Date.now()+172800000)legacy=Date.UTC(year-1,m,Number(p[0])||1);return legacy;}return items.sort(function(a,b){return key(b)-key(a);});}
  function listing(query){panel.textContent='';panel.appendChild(el('h2',null,query?'Search results':'Latest news & archive'));var grid=el('div','news-grid');var items=allItems().filter(function(it){return !query||[it.title,it.summary,it.body,it._city].join(' ').toLowerCase().includes(query.toLowerCase());});items.forEach(function(it){grid.appendChild(story(it));});if(!items.length)grid.appendChild(el('p','empty','No matching stories.'));panel.appendChild(grid);var a=el('a',null,'Browse the full archive');a.href='/archive/';panel.appendChild(a);}
  async function directory(){panel.textContent='';var view=el('section','registry-view');panel.appendChild(view);view.appendChild(el('h2',null,'Our sources'));view.appendChild(el('p',null,'Loading regional source directory…'));try{var replies=await Promise.all([fetch('data/sources.json',{cache:'no-cache'}),fetch('data/source-checks.json',{cache:'no-cache'}).catch(()=>null)]);if(!replies[0].ok)throw Error('Registry unavailable');var registry=await replies[0].json();var audit=replies[1]&&replies[1].ok?await replies[1].json():null;if(!view.isConnected)return;view.textContent='';view.appendChild(el('h2',null,'Our sources'));view.appendChild(el('p','category-intro','Regional source directory for Norfolk and Suffolk. Candidate listings are not endorsements or permission to reuse content.'));var controls=el('div','registry-controls'), results=el('div','registry-results'), count=el('p','registry-count');count.setAttribute('aria-live','polite');var q=el('input');q.type='search';q.placeholder='Search sources';q.setAttribute('aria-label','Search sources');function select(label,values){var l=el('label',null,label+' '),v=el('select');v.setAttribute('aria-label',label);values.forEach(function(pair){var o=el('option',null,pair[1]);o.value=pair[0];v.appendChild(o);});l.appendChild(v);controls.appendChild(l);return v;}controls.appendChild(q);var county=select('County',[['','All counties'],['norfolk','Norfolk'],['suffolk','Suffolk']]);var town=select('Town',[['','All towns']].concat(registry.towns.map(t=>[t.id,t.name])));var group=select('Source type',[['','All types']].concat(Object.entries(registry.groups)));var status=select('Review',[['','All statuses'],['page_reviewed','Page reviewed'],['identity_confirmed','Identity confirmed'],['needs_review','Awaiting review']]);var checks=new Map((audit&&audit.registry_edition===registry.edition&&Array.isArray(audit.records)?audit.records:[]).map(x=>[x.source_id,x.page]));function draw(){results.textContent='';var matches=registry.sources.filter(s=>(!county.value||s.coverage.counties.includes(county.value))&&(!town.value||s.coverage.towns.includes(town.value))&&(!group.value||s.group===group.value)&&(!status.value||s.review.status===status.value)&&(!q.value||[s.name,s.news_url,s.group].join(' ').toLowerCase().includes(q.value.toLowerCase())));count.textContent=matches.length+' of '+registry.sources.length+' sources';matches.forEach(function(s){var card=el('article','registry-card');var h=el('h3',null,s.name);card.appendChild(h);card.appendChild(el('p','registry-meta',registry.groups[s.group]+' · '+s.coverage.counties.join(', ')+' · '+s.review.status.replaceAll('_',' ')));var check=checks.get(s.id);if(check&&check.url!==s.news_url)check=null;var a=el('a',null,'Visit source');var blocked=check&&['not_found','restricted_or_error_page','redirect_review','invalid_url','unexpected_content','redirect_loop'].includes(check.status);if(s.collection.mode!=='hold'&&s.review.status!=='needs_review'&&!blocked&&/^https:\/\//.test(s.news_url)){a.href=s.news_url;a.target='_blank';a.rel='noopener noreferrer';card.appendChild(a);}else{card.appendChild(el('p','registry-meta','Direct link withheld pending verification.'));}card.appendChild(el('p','registry-meta','Availability: '+(check?check.status.replaceAll('_',' ')+' · '+check.checked_at:'not yet checked')));card.appendChild(el('p','registry-meta','Access: '+s.paywall.status.replaceAll('_',' ')+' · News coverage: '+(s.collection.news_enabled?'approved official publication':s.collection.independent_facts_enabled?'verified factual templates and editorial review':s.collection.regional_discovery_enabled?'feed monitored for editorial review':'manual review')));var details=el('details','registry-meta');details.appendChild(el('summary',null,'Source details'));details.appendChild(el('p',null,'Last identity review: '+(s.review.last_verified_on||'not verified')));details.appendChild(el('p',null,s.review.note));details.appendChild(el('p',null,'Coverage: '+s.coverage.towns.map(id=>(registry.towns.find(t=>t.id===id)||{name:id}).name).join(', ')));details.appendChild(el('p',null,'Categories: '+s.categories.join(', ')));details.appendChild(el('p',null,'Reuse terms: '+s.terms.status.replaceAll('_',' ')+' · '+(s.terms.checked_on||'not reviewed')));details.appendChild(el('p',null,s.terms.note));details.appendChild(el('p',null,'Data endpoints: '+(s.endpoints.length?s.endpoints.map(e=>e.kind.toUpperCase()+' ('+e.permission.replaceAll('_',' ')+', '+e.status.replaceAll('_',' ')+')').join('; '):'none documented')));card.appendChild(details);results.appendChild(card);});if(!matches.length)results.appendChild(el('p',null,'No matching sources.'));}view.appendChild(controls);view.appendChild(count);view.appendChild(results);[q,county,town,group,status].forEach(x=>x.addEventListener(x===q?'input':'change',draw));draw();}catch(e){if(!view.isConnected)return;view.textContent='';view.appendChild(el('h2',null,'Our sources'));view.appendChild(el('p',null,'Regional directory temporarily unavailable. Original town links are listed below.'));data.cities.forEach(c=>{view.appendChild(el('h3',null,c.name));view.appendChild(sourceLinks(c));});}}
  function renderWeather(force,town) { window.EABServices.renderWeather(panel, force,town); }
  function sectionArchive(parent,kind,heading){
    var view=el('section','section-archive');view.dataset.section=kind;parent.appendChild(view);
    if(heading)view.appendChild(el('h3',null,heading));
    var controls=el('div','section-filters'),county=el('select'),town=el('select');
    county.setAttribute('aria-label','Filter by county');town.setAttribute('aria-label','Filter by town');
    [['','All counties'],['NFK','Norfolk'],['SFK','Suffolk']].forEach(pair=>{var o=el('option',null,pair[1]);o.value=pair[0];county.appendChild(o);});
    controls.append(county,town);view.appendChild(controls);
    var count=el('p','registry-count');count.setAttribute('aria-live','polite');view.appendChild(count);
    var grid=el('div','news-grid');view.appendChild(grid);var archiveLink=el('a','back-link','Browse the full archive');archiveLink.href='/archive/';view.appendChild(archiveLink);
    function towns(){town.replaceChildren();var o=el('option',null,'All towns');o.value='';town.appendChild(o);data.cities.filter(c=>!county.value||c.county===county.value).forEach(c=>{var o=el('option',null,c.name);o.value=c.id;town.appendChild(o);});}
    function draw(){grid.replaceChildren();var seen=new Set();var items=allItems().filter(it=>{var c=data.cities.find(c=>c.id===it._city);if(!c||county.value&&c.county!==county.value||town.value&&(c.id!==town.value||isCounty(it))||kind!=='latest'&&!tags(it).includes(kind)||seen.has(stableId(it)))return false;seen.add(stableId(it));return true;});count.textContent=items.length+' '+(items.length===1?'story':'stories');items.forEach(it=>grid.appendChild(story(it)));if(!items.length)grid.appendChild(el('p','empty','No matching verified articles currently available.'));}
    county.addEventListener('change',()=>{towns();draw();});town.addEventListener('change',draw);towns();draw();
  }
  function categoryPage(kind){
    panel.replaceChildren();
    if(kind==='popular'){
      panel.appendChild(el('h2',null,'Most Read'));
      panel.appendChild(el('p','category-intro','Article page views over the last seven days from readers who allow measurement. Each listed article has at least three distinct measured browsers.'));
      var grid=el('div','news-grid');grid.appendChild(el('p','empty','Loading readership totals…'));panel.appendChild(grid);
      (window.EABAnalytics?window.EABAnalytics.mostRead():Promise.resolve({status:'unavailable',items:[]})).then(function(result){
        if(!grid.isConnected)return;grid.replaceChildren();
        result.items.forEach(function(item){if(!/^[a-z0-9]{8,64}$/.test(item.id)||typeof item.title!=='string')return;var row=el('article','news-card');var h=el('h3'),a=el('a',null,item.title);a.href='/articles/'+encodeURIComponent(item.id)+'/';h.appendChild(a);row.appendChild(h);row.appendChild(el('p','most-read-count',Math.max(0,Number(item.views)||0)+' measured views'));grid.appendChild(row)});
        if(!grid.childNodes.length)grid.appendChild(el('p','empty',result.status==='setup'?'Readership measurement is being prepared. The shared ranking will appear after collection starts.':result.status==='unavailable'?'Readership totals are temporarily unavailable. Please try again later.':'No articles have reached the publication threshold yet. Rankings will appear as measured readership grows.'));
      });return;
    }
    var section=sections.get(kind);panel.appendChild(el('h2',null,section.title));panel.appendChild(el('p','category-intro',section.description));sectionArchive(panel,kind);
  }
  function renderTravel(){window.EABTravel.render(panel);sectionArchive(panel.querySelector('.travel-view')||panel,'travel','Local transport news');}
  function route() {
    var h = (location.hash || '').replace('#', '');
    nav.querySelectorAll('a').forEach(a=>{if(a.getAttribute('href')==='#'+h.split('/')[0])a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
    if(h==='popular'||sections.has(h)&&!['weather','travel'].includes(h)){buildTabs('');categoryPage(h);window.scrollTo(0,0);return;}
    if(h==='travel'){buildTabs('');renderTravel();window.scrollTo(0,0);return;}
    if(h==='weather'||h.startsWith('weather/')){buildTabs('');renderWeather(false,h.split('/')[1]);sectionArchive(panel.querySelector('.weather-view')||panel,'weather','Local weather news');window.scrollTo(0,0);return;}
    if(h==='sources'||h==='latest'){buildTabs('');if(h==='sources')directory();else listing('');window.scrollTo(0,0);return;}
    if (h.indexOf('article/') === 0) {
      var parts = h.split('/');
      var city = data.cities.find(function (c) { return c.id === (parts[1] || ''); });
      var token=parts[2]||'', id=/^\d+$/.test(token)?(legacyLinks[city&&city.id]||[])[Number(token)]:token;
      var item=city&&city.items.find(function(it){return stableId(it)===id;});
      if(city&&/^[ag][a-z0-9]{6,63}$/.test(id||'')){location.replace('/articles/'+encodeURIComponent(id)+'/');return;}
      panel.textContent='';buildTabs(city?city.id:'all');panel.appendChild(el('h2',null,'Article unavailable'));var back=el('a',null,'Return to latest news');back.href='#latest';panel.appendChild(back);return;
    }
    if(h==='norfolk'||h==='suffolk'){buildTabs(h);renderAll(h==='norfolk'?'NFK':'SFK');window.scrollTo(0,0);return;}
    if (ids.indexOf(h) === -1) h = 'all';
    buildTabs(h);
    if (h === 'all') renderAll();
    else renderCity(data.cities.filter(function (c) { return c.id === h; })[0]);
    var sel = tabsEl.querySelector('[aria-current="page"]');
    if (sel && sel.scrollIntoView) { try { sel.scrollIntoView({ block: 'nearest', inline: 'center' }); } catch (e) {} }
    window.scrollTo(0, 0);
  }

  var foot = document.getElementById('foot');

  var footerBrand=el('div','site-footer-brand');var footerLogo=el('img');footerLogo.src='assets/brand-mark.svg';footerLogo.alt='';footerLogo.width=40;footerLogo.height=40;footerBrand.appendChild(footerLogo);var footerText=el('div');footerText.appendChild(el('strong',null,'East Anglia Brief'));footerText.appendChild(el('div',null,'© '+new Date().getFullYear()+' · Norfolk & Suffolk'));footerBrand.appendChild(footerText);foot.appendChild(footerBrand);
  var sourceNav=el('a',null,'Our sources');sourceNav.href='#sources';foot.appendChild(sourceNav);
  var search=document.getElementById('search');search.addEventListener('input',function(){if(search.value.trim())listing(search.value.trim());else route();});
  var theme=document.getElementById('theme');try{var saved=localStorage.getItem('eab-theme');if(saved)document.documentElement.dataset.theme=saved;}catch(e){}
  theme.addEventListener('click',function(){var dark=document.documentElement.dataset.theme==='dark'||(!document.documentElement.dataset.theme&&matchMedia('(prefers-color-scheme:dark)').matches);var next=dark?'light':'dark';document.documentElement.dataset.theme=next;try{localStorage.setItem('eab-theme',next);}catch(e){}});
  window.addEventListener('hashchange',function(){search.value='';route();});
  route();
})();
