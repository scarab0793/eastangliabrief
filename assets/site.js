(async function () {
  var data; try { var response=await fetch('data/news.json',{cache:'no-cache'}); if(!response.ok)throw Error('News data unavailable'); data=await response.json(); if(!Array.isArray(data.cities))throw Error('Invalid news data'); } catch(e) { var fallback=document.getElementById('news-data'); if(fallback){data=JSON.parse(fallback.textContent);}else{document.getElementById('panel').textContent='News temporarily unavailable. Please reload.';return;} }
  var tabsEl = document.getElementById('tabs');
  var panel = document.getElementById('panel');

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  document.getElementById('stamp').textContent = 'Norfolk & Suffolk news · Updated ' + data.updated;

  var ids = ['all'].concat(data.cities.map(function (c) { return c.id; }));

  function buildTabs(active) {
    tabsEl.textContent = '';
    var all = el('a'); all.href = '#all'; all.setAttribute('role', 'tab');
    all.setAttribute('aria-selected', active === 'all');
    all.appendChild(el('small', null, 'NFK + SFK')); all.appendChild(el('b', null, 'All'));
    tabsEl.appendChild(all);
    data.cities.forEach(function (c) {
      var a = el('a'); a.href = '#' + c.id; a.setAttribute('role', 'tab');
      a.setAttribute('aria-selected', active === c.id);
      a.appendChild(el('small', null, c.county)); a.appendChild(el('b', null, c.name));
      tabsEl.appendChild(a);
    });
  }

  var legacyLinks={"norwich":["a59s1ayna1lms","au4t0yu10oo7rq","ax068axbjzzp1","ahl02wwsnjoaa","ayy5imsmt442g","a3im8neeizx76","a1d3xbyu14zp20k","a1uwot9s965pkq","a1e25p2j14lajpx"],"great-yarmouth":["a1cppdoh1jr64kp","a1qzlewci8c0y8","a4zhqssmrj29i","a1nxzvg01taut32","a1ldbhs77safxv","a60jwly1rhbp0w","a1q9964zmd635j","a7pzzppfqlf8f","a1sdyl9o1jveulu","a1sq1iix1s05wfx"],"kings-lynn":["a1qy07je86yuly","a1uhtuh2h68bae","a1kdod3l1xf7t5t","aixx2o119cbtkj","a1okk6otthj401","a10pjg091otmhax","aepv6ri1ioi9t6","arccz9n6presr","ab4wkj211qwjeg"],"lowestoft":["aloc2qgsoyyk0","a18ku41jyeuco3","ackbgyu11tyswm","a7lcn2l1t3fphv","a14fur601jtxg5s","a1hbk6yts3eca","a1apjjhu12w2b08","a3rhs651iw141d","am5k7d61eafmhe","a12mvs2lo7chh9","a1y8vbqeb1fcg","a1c1eo261ck9xci","a1i5xgu9qcoa29"],"ipswich":["a9ezwc8j4vktg","a1y9lm3c1b2iuye","ak31x7kb3kzf","a14uazewvcxvea","aoqokk4lrjoeo","a13byrcs1e1phuc","a1vsaey0m21bui","a1u8bz5hlu6qhf","a1dxhf8m7zctr6","ajug1b0196o85s","a3cxkkqo4gmpu"],"bury":["a51a85b1mirlp7","a1x5c0021ygwp0e","ag27z053rbx8","a1vgosoj1d2tnf9","a1ijrbjuiopmam","a10sh4qi1is48ds","a5aim91b9egfp","at4qeal16i3qwh","ax3pef51g96e6v"]};
  function stableId(it){if(it.id)return it.id;var s=it.url||it.title,a=2166136261,b=5381;for(var i=0;i<s.length;i++){a=Math.imul(a^s.charCodeAt(i),16777619);b=Math.imul(b,33)^s.charCodeAt(i);}return 'a'+(a>>>0).toString(36)+(b>>>0).toString(36);}
  function story(item) {
    var row = el('article', 'story');
    row.appendChild(el('div', 'when' + (item.when === 'today' || item.when === 'tonight' ? ' today' : ''), item.when));
    var body = el('div');
    if(item._city) { var town=data.cities.find(function(c){return c.id===item._city;}); if(town) body.appendChild(el('div','region-label',town.name)); }
    if(item.image && item.imageLicence && item.imageCredit){var im=el('img');im.src=item.image;im.alt=item.imageAlt||'';im.loading='lazy';body.appendChild(im);body.appendChild(el('div','image-credit',item.imageCredit+' · '+item.imageLicence));}
    var h = el('h4'); var a = el('a', null, item.title);
    a.href = '#article/' + encodeURIComponent(item._city || '') + '/' + encodeURIComponent(stableId(item)); h.appendChild(a);
    body.appendChild(h);
    if (item.summary) body.appendChild(el('p', null, item.summary));
    var src = el('div', 'src');
    if (item.official) src.appendChild(el('span', 'tag off', 'official release'));
    if (item.paywall) src.appendChild(el('span', 'tag pay', 'subscription'));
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

  function skylineFallback(city){var box=el('div','city-banner');var ns='http://www.w3.org/2000/svg';var svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 900 150');svg.setAttribute('preserveAspectRatio','xMidYMid slice');svg.setAttribute('role','img');svg.setAttribute('aria-label','Stylised regional skyline for '+city.name);var shapes={norwich:'M0 125H90V95H150V110H220V70H250V110H340V60H380V110H425V45H445L460 5L475 45H495V110H570V80H640V110H730V65H770V125H900V150H0Z','great-yarmouth':'M0 120H100V95H170V120H250V70H280V120H350V95H450V120H530V65H560V120H650V95H740V120H900V150H0Z','kings-lynn':'M0 125H100V90H170V125H240V75H300V125H380V55H405V35H430V55H455V125H540V80H610V125H700V90H770V125H900V150H0Z',lowestoft:'M0 125H100V95H180V125H260V75H280V125H350V105H450V125H540V65H555V30H575V65H590V125H690V95H780V125H900V150H0Z',ipswich:'M0 125H90V80H170V125H230V65H300V125H360V45H420V125H490V85H560V125H630V55H650V125H730V80H800V125H900V150H0Z',bury:'M0 125H100V90H190V125H270V75H340V125H400V50H425V35H450V50H475V125H550V85H630V125H700V75H780V125H900V150H0Z'};var p=document.createElementNS(ns,'path');p.setAttribute('d',shapes[city.id]||shapes.norwich);p.setAttribute('fill','#b7c9d7');svg.appendChild(p);box.appendChild(svg);box.appendChild(el('div','city-caption',city.name+' · Original stylised skyline illustration (not a photograph)'));return box;}
  var cityPhotos={"norwich":["Norwich Skyline.jpg","Andrew Hurley","CC BY-SA 2.0","2.0"],"great-yarmouth":["Great Yarmouth seafront - geograph.org.uk - 847466.jpg","Ray Stanton","CC BY-SA 2.0","2.0"],"kings-lynn":["King's Lynn ^ Custom House as seen from West Lynn - geograph.org.uk - 6682938.jpg","Colin Park","CC BY-SA 2.0","2.0"],"lowestoft":["Lowestoft Beach from the promenade - geograph.org.uk - 8425889.jpg","DS Pugh","CC BY-SA 2.0","2.0"],"ipswich":["Ipswich waterfront - geograph.org.uk - 1468058.jpg","Andrew Hill","CC BY-SA 2.0","2.0"],"bury":["StEdmundsburyAbbeyPanorama.jpg","JohnArmagh","Public domain","pd"]};
  function cityBanner(city){var p=cityPhotos[city.id];if(!p)return skylineFallback(city);var box=el('figure','city-banner');var im=el('img');var file=encodeURIComponent(p[0].replace(/ /g,'_'));im.src='https://commons.wikimedia.org/wiki/Special:FilePath/'+file+'?width=1200';im.alt=p[0].split(' - geograph')[0].replace(/\.jpg$/i,'');im.decoding='async';im.referrerPolicy='no-referrer';im.addEventListener('error',function(){box.replaceWith(skylineFallback(city));},{once:true});box.appendChild(im);var cap=el('figcaption','city-caption');var source=el('a',null,p[0]+' — '+p[1]);source.href='https://commons.wikimedia.org/wiki/File:'+file;source.target='_blank';source.rel='noopener noreferrer';cap.appendChild(source);cap.appendChild(document.createTextNode(' · '));var license=el('a',null,p[2]);license.href=p[3]==='pd'?'https://creativecommons.org/publicdomain/mark/1.0/':p[3]==='by'?'https://creativecommons.org/licenses/by/2.0/':'https://creativecommons.org/licenses/by-sa/2.0/';cap.appendChild(license);cap.appendChild(document.createTextNode(' · Resized and displayed with crop'));box.appendChild(cap);return box;}
  function renderCity(city) {
    panel.textContent = '';
    var head = el('div', 'panel-head');
    head.appendChild(el('h2', null, city.name));
    head.appendChild(el('p', null, city.blurb));
    panel.appendChild(head);
    panel.appendChild(cityBanner(city));
    var grid=el("div","news-grid"); panel.appendChild(grid);
    if (!city.items.length) { panel.appendChild(el('p', 'empty', 'No new stories for this town today.')); return; }
    city.items.forEach(function (it, i) { it._city = city.id; it._index = i; grid.appendChild(story(it)); });
  }

  function renderAll() {
    panel.textContent = '';
    var head = el('div', 'panel-head');
    head.appendChild(el('h2', null, 'Today at a glance'));
    head.appendChild(el('p', null, 'The three latest stories for each town. Select a town to see all of its news.'));
    panel.appendChild(head);
    var featured=allItems().slice(0,4);
    if(featured.length){var hero=el('div','hero-grid');hero.appendChild(story(featured[0]));var side=el('div','hero-side');featured.slice(1).forEach(function(it){side.appendChild(story(it));});hero.appendChild(side);panel.appendChild(hero);}
    data.cities.forEach(function (c) {
      var sh = el('div', 'section-head');
      var h3 = el('h3', null, c.name); h3.appendChild(el('small', null, c.county));
      sh.appendChild(h3);
      var more = el('a', 'more', 'All ' + c.items.length + ' stories →'); more.href = '#' + c.id;
      sh.appendChild(more);
      panel.appendChild(sh);
      var grid=el('div','news-grid');panel.appendChild(grid);c.items.slice(0,3).forEach(function(it,i){it._city=c.id;it._index=i;grid.appendChild(story(it));});
    });
  }

  function renderArticle(city, item) {
    panel.textContent = '';
    var article = el('article', 'article-view');
    var back = el('a', 'back-link', '← Back to ' + city.name);
    back.href = '#' + city.id; article.appendChild(back);
    article.appendChild(el('div', 'stamp', city.name.toUpperCase() + ' / ' + city.county));
    article.appendChild(el('h2', null, item.title));
    article.appendChild(el('div', 'article-meta', item.when + (item.official ? ' · official release' : '') + (item.paywall ? ' · subscription source' : '')));
    if (item.image && item.imageLicence) {
      var fig = el('figure', 'article-figure');
      var img = el('img'); img.src = item.image; img.alt = item.imageAlt || ''; img.loading = 'lazy';
      fig.appendChild(img);
      fig.appendChild(el('figcaption', null, item.imageCredit || item.imageLicence));
      article.appendChild(fig);
    }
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
    article.appendChild(sources);var share=el('div','share');[['Facebook','https://www.facebook.com/sharer/sharer.php?u='],['WhatsApp','https://wa.me/?text='],['X','https://twitter.com/intent/tweet?url=']].forEach(function(s){var a=el('a',null,'Share on '+s[0]);a.href=s[1]+encodeURIComponent(location.href);a.target='_blank';a.rel='noopener noreferrer';share.appendChild(a);});article.appendChild(share);panel.appendChild(article);
  }

  function allItems(){var items=[];data.cities.forEach(function(c){c.items.forEach(function(it,i){it._city=c.id;it._index=i;items.push(it);});});var months=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];function key(it){var p=String(it.when).split(' ');return (months.indexOf(p[1])+1)*32+(Number(p[0])||0);}return items.sort(function(a,b){return key(b)-key(a);});}
  function listing(query){panel.textContent='';panel.appendChild(el('h2',null,query?'Search results':'Latest news & archive'));var grid=el('div','news-grid');var items=allItems().filter(function(it){return !query||[it.title,it.summary,it.body,it._city].join(' ').toLowerCase().includes(query.toLowerCase());});items.forEach(function(it){grid.appendChild(story(it));});if(!items.length)grid.appendChild(el('p','empty','No matching stories.'));panel.appendChild(grid);}
  function directory(){panel.textContent='';panel.appendChild(el('h2',null,'Our sources'));data.cities.forEach(function(c){panel.appendChild(el('h3',null,c.name));panel.appendChild(sourceLinks(c));});}
  var weatherCache=null, weatherPending=null;
  var weatherPlaces=[['Norwich',52.6309,1.2974],['Great Yarmouth',52.6083,1.7305],["King's Lynn",52.7517,0.3952],['Lowestoft',52.4752,1.7517],['Ipswich',52.0567,1.1482],['Bury St Edmunds',52.2463,0.7111]];
  function weatherCode(code,night){if(code===0)return [night?'☾':'☀️','Clear'];if(code===1||code===2)return ['⛅','Partly cloudy'];if(code===3)return ['☁️','Overcast'];if(code===45||code===48)return ['🌫️','Fog'];if(code>=71&&code<=77||code===85||code===86)return ['❄️','Snow'];if(code>=95)return ['⛈️','Thunderstorms'];if(code>=51&&code<=57)return ['🌦️','Drizzle'];if(code>=61&&code<=82)return ['🌧️','Rain'];return ['—','Unavailable'];}
  function weatherValue(v,suffix){return typeof v==='number'&&Number.isFinite(v)?Math.round(v)+suffix:'—';}
  function weatherFetch(force){if(weatherPending)return weatherPending;if(!force&&weatherCache&&Date.now()-weatherCache.at<600000)return Promise.resolve(weatherCache);var params=new URLSearchParams({latitude:weatherPlaces.map(function(p){return p[1];}).join(','),longitude:weatherPlaces.map(function(p){return p[2];}).join(','),current:'temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,wind_gusts_10m,is_day',daily:'weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max',timezone:'Europe/London',forecast_days:'5',wind_speed_unit:'mph'});weatherPending=fetch('https://api.open-meteo.com/v1/forecast?'+params.toString()).then(function(r){if(!r.ok)throw Error('Weather service unavailable');return r.json();}).then(function(rows){if(!Array.isArray(rows)||rows.length!==weatherPlaces.length||rows.some(function(r){return !r.current||!r.daily;}))throw Error('Incomplete weather data');weatherCache={at:Date.now(),rows:rows};return weatherCache;}).finally(function(){weatherPending=null;});return weatherPending;}
  function renderWeather(force){panel.textContent='';var view=el('section','weather-view');panel.appendChild(view);view.appendChild(el('h2',null,'Norfolk & Suffolk weather'));view.appendChild(el('p','weather-detail','Current conditions and five-day local forecasts. Temperatures in °C, wind in mph.'));var refresh=el('button','weather-refresh','Refresh forecast');refresh.type='button';refresh.addEventListener('click',function(){renderWeather(true);});view.appendChild(refresh);var status=el('p','weather-detail','Loading forecast…');status.setAttribute('role','status');view.appendChild(status);var grid=el('div','weather-grid');view.appendChild(grid);var note=el('p','weather-note','Forecast data: ');var source=el('a',null,'Open-Meteo');source.href='https://open-meteo.com/';source.target='_blank';source.rel='noopener noreferrer';note.appendChild(source);note.appendChild(document.createTextNode(' · For official severe weather warnings, see '));var warning=el('a',null,'Met Office');warning.href='https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings';warning.target='_blank';warning.rel='noopener noreferrer';note.appendChild(warning);view.appendChild(note);refresh.disabled=true;
  weatherFetch(force).then(function(result){if(!view.isConnected)return;status.textContent='Forecast retrieved '+new Date(result.at).toLocaleString('en-GB',{timeZone:'Europe/London'})+' UK time';result.rows.forEach(function(r,i){var card=el('article','weather-card'),c=r.current,d=r.daily,w=weatherCode(c.weather_code,c.is_day===0);card.appendChild(el('h3',null,weatherPlaces[i][0]));card.appendChild(el('div','weather-now',w[0]+' '+weatherValue(c.temperature_2m,'°C')));card.appendChild(el('div',null,w[1]));card.appendChild(el('p','weather-detail','Feels like '+weatherValue(c.apparent_temperature,'°C')+' · Humidity '+weatherValue(c.relative_humidity_2m,'%')));card.appendChild(el('p','weather-detail','Wind '+weatherValue(c.wind_speed_10m,' mph')+' · Gusts '+weatherValue(c.wind_gusts_10m,' mph')));var days=el('div','weather-days');d.time.forEach(function(t,j){var day=el('div','weather-day'),wc=weatherCode(d.weather_code[j]);day.appendChild(el('strong',null,new Date(t+'T12:00:00Z').toLocaleDateString('en-GB',{weekday:'short',timeZone:'Europe/London'})));var symbol=el('span','symbol',wc[0]);symbol.title=wc[1];symbol.setAttribute('aria-label',wc[1]);day.appendChild(symbol);day.appendChild(el('span',null,weatherValue(d.temperature_2m_max[j],'°')+' / '+weatherValue(d.temperature_2m_min[j],'°')));day.appendChild(el('span','weather-detail','Rain '+weatherValue(d.precipitation_probability_max[j],'%')));days.appendChild(day);});card.appendChild(days);grid.appendChild(card);});}).catch(function(){if(view.isConnected)status.textContent='Forecast temporarily unavailable. Please try again or consult the Met Office.';}).finally(function(){refresh.disabled=false;});}
  function articleKey(it){return it.url||it.title;}
  function readCounts(){try{return JSON.parse(localStorage.getItem('eab-read-counts')||'{}')||{};}catch(e){return {};}}
  function recordRead(it){try{var counts=readCounts(),key=articleKey(it);counts[key]=(Number(counts[key])||0)+1;localStorage.setItem('eab-read-counts',JSON.stringify(counts));}catch(e){}}
  function categoryPage(kind){var config={politics:['Local Politics','Council decisions, public budgets, elections and local government.',/\b(council|councillor|election|mayor|planning committee|budget|local government|parliament)\b/i],business:['Business','Local employers, investment, shops and the regional economy.',/\b(business|company|companies|investment|jobs|retail|shop|acquisition|acquires|economy|employer|factory|development)\b/i],events:['What’s On','Local events and cultural news. Check the original organiser for dates and availability.',/\b(event|festival|concert|exhibition|market|fair|theatre|christmas|performance|arts centre|show)\b/i]};panel.textContent='';var items=allItems();if(kind==='popular'){panel.appendChild(el('h2',null,'Most Read — on this device'));panel.appendChild(el('p','category-intro','Based on article opens recorded in this browser only. Site-wide readership statistics are not yet available.'));var counts=readCounts();items=items.filter(function(it){return counts[articleKey(it)]>0;}).sort(function(a,b){return counts[articleKey(b)]-counts[articleKey(a)];}).slice(0,20);}else{var c=config[kind];panel.appendChild(el('h2',null,c[0]));panel.appendChild(el('p','category-intro',c[1]));items=items.filter(function(it){return it.category===kind||c[2].test(it.title+' '+it.summary);});}var grid=el('div','news-grid');items.forEach(function(it){grid.appendChild(story(it));});if(!items.length)grid.appendChild(el('p','empty',kind==='popular'?'Open an article to start your reading history.':'No matching articles currently available.'));panel.appendChild(grid);if(kind==='events'){var links=el('div','live-links');[['Visit Norfolk','https://www.visitnorfolk.co.uk/'],['Visit Suffolk','https://www.visitsuffolk.com/']].forEach(function(l){var a=el('a',null,l[0]);a.href=l[1];a.target='_blank';a.rel='noopener noreferrer';links.appendChild(a);});panel.appendChild(links);}}
  function renderTravel(){
    panel.textContent='';var view=el('section','travel-view');panel.appendChild(view);view.appendChild(el('h2',null,'Traffic & Travel'));view.appendChild(el('p','weather-detail','Roadworks, closures, rail disruption and public transport across Norfolk and Suffolk. Live information is provided on the linked operators’ websites; this page does not independently monitor incidents.'));
    var groups=[['Norfolk roads','Norwich, Great Yarmouth, King’s Lynn · A47, A11, A10, A149',[['Norfolk County Council — roads and transport','https://www.norfolk.gov.uk/roads-and-transport'],['Roadworks and closures map','https://one.network/']]],['Suffolk roads','Lowestoft, Ipswich, Bury St Edmunds · A12, A14, A143, A146',[['Suffolk County Council — roads and transport','https://www.suffolk.gov.uk/roads-and-transport'],['Roadworks and closures map','https://one.network/']]],['Major roads','Motorways and strategic A roads',[['National Highways — traffic information','https://www.trafficengland.com/'],['National Highways — travel updates','https://nationalhighways.co.uk/travel-updates/']]],['Rail services','Check departures, cancellations and engineering works before travelling.',[['National Rail — service disruptions','https://www.nationalrail.co.uk/status-and-disruptions/'],['Greater Anglia — service alterations','https://www.greateranglia.co.uk/travel-information/service-alterations'],['Great Northern — service updates','https://www.greatnorthernrail.com/travel-information/plan-your-journey/service-updates'],['East Midlands Railway','https://www.eastmidlandsrailway.co.uk/']]],['Bus services','Local timetables and operator announcements.',[['First Bus — Norfolk & Suffolk','https://www.firstbus.co.uk/norfolk-suffolk'],['Lynx','https://www.lynxbus.co.uk/'],['Konectbus','https://www.konectbus.co.uk/'],['Sanders Coaches','https://sanderscoaches.com/'],['Ipswich Buses','https://www.ipswichbuses.co.uk/'],['BorderBus','https://www.border-bus.co.uk/'],['Stephensons','https://stephensonsofessex.com/']]],['Journey planning','Compare public transport options across the region.',[['Traveline','https://www.traveline.info/'],['Bus Times','https://bustimes.org/']]]];
    var grid=el('div','travel-grid');groups.forEach(function(g){var card=el('article','travel-card');card.appendChild(el('h3',null,g[0]));card.appendChild(el('p',null,g[1]));g[2].forEach(function(l){var a=el('a',null,l[0]+' ↗');a.href=l[1];a.target='_blank';a.rel='noopener noreferrer';card.appendChild(a);});grid.appendChild(card);});view.appendChild(grid);
    view.appendChild(el('h2',null,'Live traffic map'));
    view.appendChild(el('p','category-intro','Open the external live map for current roadworks and incidents. The embedded provider may restrict access; use the direct link if it does not load.'));
    var live=el('div','live-links');var link=el('a',null,'Open live roadworks map');link.href='https://one.network/';link.target='_blank';link.rel='noopener noreferrer';live.appendChild(link);view.appendChild(live);
    var frame=el('iframe','live-frame');frame.src='https://one.network/';frame.title='External roadworks and traffic map';frame.loading='lazy';frame.referrerPolicy='no-referrer';view.appendChild(frame);
    view.appendChild(el('h2',null,'Local transport news'));var stories=allItems().filter(function(it){return /\b(roadworks?|road closure|traffic|railway|train services?|bus|buses|transport|diversion|bridge closure)\b/i.test(it.title+' '+it.summary);});var news=el('div','news-grid');stories.slice(0,12).forEach(function(it){news.appendChild(story(it));});if(!stories.length)news.appendChild(el('p','empty','No matching transport articles in the current news archive.'));view.appendChild(news);
  }
  function route() {
    var h = (location.hash || '').replace('#', '');
    if(['politics','business','events','popular'].indexOf(h)!==-1){buildTabs('');categoryPage(h);window.scrollTo(0,0);return;}
    if(h==='travel'){buildTabs('');renderTravel();window.scrollTo(0,0);return;}
    if(h==='weather'){buildTabs('');renderWeather(false);window.scrollTo(0,0);return;}
    if(h==='sources'||h==='latest'){buildTabs('');if(h==='sources')directory();else listing('');window.scrollTo(0,0);return;}
    if (h.indexOf('article/') === 0) {
      var parts = h.split('/');
      var city = data.cities.find(function (c) { return c.id === (parts[1] || ''); });
      var token=parts[2]||'', id=/^\d+$/.test(token)?(legacyLinks[city&&city.id]||[])[Number(token)]:token;
      var item=city&&city.items.find(function(it){return stableId(it)===id;});
      if(item){if(token!==id)history.replaceState(null,'','#article/'+city.id+'/'+id);buildTabs(city.id);recordRead(item);renderArticle(city,item);window.scrollTo(0,0);return;}
      panel.textContent='';buildTabs(city?city.id:'all');panel.appendChild(el('h2',null,'Article unavailable'));var back=el('a',null,'Return to latest news');back.href='#latest';panel.appendChild(back);return;
    }
    if (ids.indexOf(h) === -1) h = 'all';
    buildTabs(h);
    if (h === 'all') renderAll();
    else renderCity(data.cities.filter(function (c) { return c.id === h; })[0]);
    var sel = tabsEl.querySelector('[aria-selected="true"]');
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
