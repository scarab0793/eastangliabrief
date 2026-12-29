#!/usr/bin/env python3
"""Regional discovery and narrowly verified independent factual reporting.

Feed text and original HTML exist in memory only. Publisher feeds are discovery
sources, never a republication licence. Public output contains our own prose;
complex stories remain in a persistent metadata-only editorial queue.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('collector', ROOT/'scripts/collect-news.py')
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
gate_spec=importlib.util.spec_from_file_location('editorial',ROOT/'scripts/editorial_gate.py')
gate=importlib.util.module_from_spec(gate_spec);gate_spec.loader.exec_module(gate)
UTC = timezone.utc
POLICY = 'eab-regional-facts-1'

def dump(value): return json.dumps(value, ensure_ascii=False, indent=2)+'\n'
def sha(value): return hashlib.sha256(value.encode()).hexdigest()
def load(path, default=None): return json.loads(path.read_text()) if path.exists() else default

class Page(HTMLParser):
    """Only the original article's headline/paragraphs, plus identity metadata."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[]; self.article=0; self.skip=0; self.p=None; self.head=[]
        self.in_head=False; self.paragraphs=[]; self.links=[]; self.structured=[]
        self.ld=None; self.canonical=None
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=='script' and a.get('type')=='application/ld+json': self.ld=[]
        if tag in {'script','style','noscript','blockquote','figure','nav','aside'}: self.skip+=1
        if tag=='article': self.article+=1
        if tag=='link' and a.get('rel')=='canonical': self.canonical=a.get('href')
        if tag=='a' and a.get('href'): self.links.append(a['href'])
        if not self.skip:
            if tag=='h1': self.in_head=True
            if tag=='p' and self.article: self.p=[]
    def handle_endtag(self, tag):
        if tag=='script' and self.ld is not None:
            try: self.structured.append(json.loads(''.join(self.ld)))
            except ValueError: pass
            self.ld=None
        if tag in {'script','style','noscript','blockquote','figure','nav','aside'}:
            self.skip=max(0,self.skip-1)
        if tag=='article': self.article=max(0,self.article-1)
        if tag=='h1': self.in_head=False
        if tag=='p' and self.p is not None:
            t=' '.join(''.join(self.p).split())
            if len(t)>25: self.paragraphs.append(t)
            self.p=None
    def handle_data(self, text):
        if self.ld is not None: self.ld.append(text)
        if self.skip: return
        if self.in_head: self.head.append(text)
        if self.p is not None: self.p.append(text)
    @property
    def title(self): return ' '.join(''.join(self.head).split())

def nodes(value):
    if isinstance(value,dict):
        yield value
        for v in value.values(): yield from nodes(v)
    elif isinstance(value,list):
        for v in value: yield from nodes(v)

def original_url(value, provider):
    url=c.canonical(value)
    if not url or urlsplit(url).hostname!=provider['article_host']: return None
    return url if re.fullmatch(provider['article_path'],urlsplit(url).path) else None

def providers_checked(config,registry):
    if config.get('schema_version')!=1 or not 1<=config.get('lookback_days',0)<=14 or not 1<=config.get('max_new_per_run',0)<=24:
        raise ValueError('invalid regional bounds')
    sources={s['id']:s for s in registry['sources']}
    providers=config['providers']; seen=set()
    for p in providers:
        s=sources.get(p['id'])
        if not s or p['id'] in seen or s['review']['status']=='needs_review' or s['collection']['mode']=='hold':
            raise ValueError('unreviewed regional source')
        seen.add(p['id'])
        if p['mode'] not in {'discovery','independent_facts'} or not p.get('reviewed_on'):
            raise ValueError('invalid regional permission mode')
        if p['mode']=='independent_facts' and not p.get('facts_review'):
            raise ValueError('missing factual reporting review')
        if not any(e['url']==p['endpoint'] and e.get('regional_discovery_enabled') for e in s['endpoints']):
            raise ValueError('regional endpoint not reviewed in registry')
        if urlsplit(p['endpoint']).hostname!=p['endpoint_host'] or not c.canonical(p['endpoint']):
            raise ValueError('invalid regional endpoint')
        re.compile(p['article_path'])
    return providers

class Network(c.Network):
    def __init__(self, providers):
        super().__init__()
        self.hosts={p[k] for p in providers for k in ('endpoint_host','article_host')}
    def raw(self,url,limit=c.MAX_BYTES,method='GET'):
        if not c.canonical(url) or urlsplit(url).hostname not in self.hosts:
            raise c.CollectorError('unapproved regional host')
        # The original collector's separate process retains its own allowlist.
        before=c.HOSTS
        try:
            c.HOSTS=self.hosts
            return super().raw(url,limit,method)
        finally: c.HOSTS=before

def discover(net,p,since,now):
    headers,body=net.get(p['endpoint'])
    if p['kind']=='rss':
        if b'<!doctype' in body.lower() or b'<!entity' in body.lower(): raise c.CollectorError('unsafe XML')
        try: channel=ET.fromstring(body).find('channel')
        except ET.ParseError as e: raise c.CollectorError('invalid RSS') from e
        if channel is None: raise c.CollectorError('missing RSS channel')
        items=channel.findall('item')
        result=[]
        for item in items[:100]:
            url=original_url(item.findtext('link'),p)
            dt=c.parse_date(item.findtext('pubDate'))
            if not url or not dt or not since<=dt<=now+timedelta(minutes=5): continue
            result.append({'url':url,'title':c.plain(item.findtext('title')),
                           'description':c.plain(item.findtext('description')),
                           'feed_date':c.iso(dt)})
        return result,len(items)
    if 'html' not in headers.get('Content-Type',''): raise c.CollectorError('expected news listing')
    page=Page(); page.feed(body.decode('utf8','replace'))
    links=list(dict.fromkeys(filter(None,(original_url(urljoin(p['endpoint'],v),p) for v in page.links))))
    return [{'url':u,'title':'','description':''} for u in links[:p.get('max_articles',12)]],len(links)

def read_original(net,p,url,since,now):
    headers,body=net.get(url)
    if 'html' not in headers.get('Content-Type',''): raise c.ArticleUnavailable('original is not HTML')
    page=Page();page.feed(body.decode('utf8','replace'))
    if original_url(page.canonical,p)!=url: raise c.ArticleUnavailable('original identity mismatch')
    articles=[n for root in page.structured for n in nodes(root)
              if any(t in {'NewsArticle','ReportageNewsArticle'} for t in
                     (n.get('@type',[]) if isinstance(n.get('@type'),list) else [n.get('@type')]))]
    dates={n.get('datePublished') for n in articles if n.get('datePublished')}
    if len(dates)!=1: raise c.ArticleUnavailable('original publication date missing or ambiguous')
    stamp=next(iter(dates))
    if not isinstance(stamp,str): raise c.ArticleUnavailable('invalid original publication date')
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}',stamp):
        day=datetime.strptime(stamp,'%Y-%m-%d').date()
        if not since.date()<=day<=now.date(): raise c.ArticleUnavailable('original date outside window')
    else:
        dt=c.parse_date(stamp)
        if not dt or not since<=dt<=now+timedelta(minutes=5): raise c.ArticleUnavailable('original date outside window')
    if not page.title or not page.paragraphs: raise c.ArticleUnavailable('article content missing')
    if not any(c.normal(n.get('headline','')).casefold()==c.normal(page.title).casefold() for n in articles):
        raise c.ArticleUnavailable('original headline mismatch')
    return page,stamp,sha(body.decode('utf8','replace'))

def woodland_proposal(page,p,news_config):
    """A plan stays a plan; never claim works, funding or benefits are delivered."""
    text=' '.join(page.paragraphs)
    if c.EXCLUDED.search(page.title+' '+text): return None,'excluded_topic'
    if c.REVIEW.search(page.title+' '+text): return None,'sensitive_or_complex'
    if not re.search(r'\bplans?\b',page.title,re.I): return None,'editorial_review'
    # A single early sentence must explicitly name the site, town, proposal and
    # both subjects. Do not infer geography from the publisher's headquarters.
    for paragraph in page.paragraphs[:3]:
        m=re.match(r"Plans for (?P<site>[A-Z][A-Za-z'’ -]{2,60}) in (?P<town>[A-Z][A-Za-z'’ -]{2,35}) will improve access, biodiversity and (?:natural )?flood management\b",c.normal(paragraph))
        if not m: continue
        town=c.find_towns(m['town'],news_config)
        if len(town)!=1 or news_config['county_by_town'][town[0]]!=p['county'] or p.get('towns') and town[0] not in p['towns'] or m['site'].casefold() not in c.normal(page.title).casefold(): continue
        if not re.search(r'\b(?:wood|woods|woodland)\b',m['site'],re.I): continue
        return {'town':town[0],'site':m['site'],'topic':'woodland access and habitat management','category':'environment'},None
    return None,'editorial_review'

def source_facts(page,p,news_config):
    facts,reason=woodland_proposal(page,p,news_config)
    if facts or reason in {'excluded_topic','sensitive_or_complex'}: return facts,reason
    # Reuse the independently tested project grammar, including tense,
    # corroboration and geography checks; do not relax the national pipeline.
    names={city['id']:city['name'] for city in load(ROOT/'data/news.json')['cities']}
    try:
        facts=gate.claim(page.title,page.paragraphs,' '.join(page.paragraphs),news_config,names)
        if news_config['county_by_town'][facts['town']]!=p['county'] or p.get('towns') and facts['town'] not in p['towns']:
            return None,'publisher_scope_mismatch'
        return {**facts,'kind':'closed_project'},None
    except gate.Hold as e: return None,str(e)

def item_from(facts,page,stamp,evidence,p,now):
    url=original_url(page.canonical,p);publisher=p['publisher']
    town=load(ROOT/'data/news.json')['cities']
    name=next(t['name'] for t in town if t['id']==facts['town'])
    if facts.get('kind')=='closed_project':
        title=f"{name}: {facts['heading']} — {facts['topic']}"
        summary=f"{publisher} {facts['verb']} {facts['topic']} in the {name} area. The original announcement gives the scope and any conditions."
    else:
        site=facts['site']
        title=f'{name}: woodland access and habitat proposals for {site}'
        summary=f'{publisher} has outlined proposals for access, habitat management and flood resilience at {site} in {name}. These are plans, rather than a report of completed works.'
    return {'id':'a'+sha(url)[:23], 'when':f'{now.day} {c.MONTHS[now.month-1]}',
        'published_at':c.iso(now), 'source_published_on':stamp[:10], 'collected_at':c.iso(now),
        'title':title,'summary':summary,
        'body':f'The council announcement is dated {stamp[:10]}. Its original notice provides further details. This briefing reports only the event directly supported by the headline and the opening paragraphs.',
        'source':publisher,'url':url,'official':True,'paywall':False,
        'category':facts['category'],'categories':[facts['category']],
        'category_classification':'independent_facts_v1',
        'sources':[{'label':publisher+' — original announcement','url':url}],
        'attribution':'Independent factual briefing. The original text and photographs are not reproduced.',
        'collector':{'provider_id':p['id'],'method':'regional_verified_fact_v1','topic':facts['topic'],'source_checked_at':c.iso(now)},
        'editorial':{'decision':'approved','policy':POLICY,'verified_at':c.iso(now),
          'evidence_sha256':evidence,'checks':['reviewed_endpoint','original_identity','original_publication_date','headline_and_lead','explicit_place','proposal_not_outcome','independent_prose','content_policy']}}

def run(config,registry,old,previous,net,now,*,discovery_only=False):
    providers=providers_checked(config,registry)
    nc=load(ROOT/'data/collector-config.json')
    since=now-timedelta(days=config['lookback_days'])
    known={c.canonical(i['url']) for city in old['cities'] for i in city['items']}
    known.update(c.canonical(s['url']) for city in old['cities'] for i in city['items'] for s in i.get('sources',[]) if s.get('url'))
    history=c.ArchiveIdentity()
    queue={r['url']:r for r in previous.get('items',[]) if r.get('url') not in known and c.parse_date(r.get('last_seen_at','')) and c.parse_date(r['last_seen_at'])>=since}
    report={'checked_at':c.iso(now),'status':'ok','providers':{},'published':[],'ai_calls':0}
    new=deepcopy(old)
    for p in providers:
        status={'status':'ok','mode':p['mode'],'discovered':0,'recent_candidates':0,'review_count':0,'new_count':0,'excluded_count':0}
        report['providers'][p['id']]=status
        try:
            candidates,count=discover(net,p,since,now)
            status.update(discovered=count,recent_candidates=len(candidates))
            for candidate in candidates:
                url=candidate['url']
                if url in known or history.lookup('url:'+url): queue.pop(url,None);continue
                title=candidate['title'];description=candidate['description']
                if c.EXCLUDED.search(title+' '+description):
                    status['excluded_count']+=1;queue.pop(url,None);continue
                reason='editorial_review';facts=None;source_date=None
                # Discovery does not imply permission for article extraction.
                if p['mode']=='independent_facts':
                    try:
                        page,source_date,evidence=read_original(net,p,url,since,now)
                        title=page.title
                        facts,reason=source_facts(page,p,nc)
                    except c.CollectorError as e:
                        reason=str(e)
                        if reason=='original date outside window':
                            status['recent_candidates']-=1;queue.pop(url,None);continue
                if reason=='excluded_topic':
                    status['excluded_count']+=1;queue.pop(url,None);continue
                if facts and discovery_only:
                    facts,reason=None,'owner_review_required'
                if facts and len(report['published'])<config['max_new_per_run']:
                    item=item_from(facts,page,source_date,evidence,p,now)
                    c.validate_article(item)
                    next(city for city in new['cities'] if city['id']==facts['town'])['items'].append(item)
                    known.add(url);queue.pop(url,None);status['new_count']+=1
                    report['published'].append({'id':item['id'],'url':url,'town':facts['town']})
                else:
                    first=queue.get(url,{}).get('first_seen_at',c.iso(now))
                    queue[url]={'url':url,'source_id':p['id'],'county':p['county'],
                      'towns':c.find_towns(title+' '+description,nc),'source_date':source_date,
                      'feed_timestamp':candidate.get('feed_date'),
                      'topic':'council_leadership' if re.search(r'\b(?:leader|resign\w*|chief executive)\b',title+' '+description,re.I) else 'local_news',
                      'first_seen_at':first,'last_seen_at':c.iso(now),
                      'priority':'high' if re.search(r'\b(?:leader|resign\w*|suspend\w*|council|chief executive)\b',title+' '+description,re.I) else 'normal',
                      'reason':reason or 'publication_limit'}
                    status['review_count']+=1
        except (c.CollectorError, ValueError) as e:
            status.update(status='unavailable',reason=str(e)[:180]);report['status']='partial'
    if report['published']:
        for city in new['cities']: city['items'].sort(key=lambda i:c.legacy_date(i,now),reverse=True)
        new['updated']=now.strftime('%A')+f' {now.day} '+now.strftime('%B %Y')
        new['collector_last_publication']=c.iso(now)
    c.validate_merge(old,new,len(report['published']))
    report['new_count']=len(report['published'])
    report['review_count']=len(queue)
    report['high_priority_reviews']=sum(r['priority']=='high' for r in queue.values())
    report['coverage_status']='review_needed' if queue else ('checked' if report['status']=='ok' else 'sources_unavailable')
    rows=sorted(queue.values(),key=lambda r:(r['priority']=='high',r['last_seen_at']),reverse=True)[:400]
    return new,{'checked_at':c.iso(now),'items':rows},report

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--publish',action='store_true');ap.add_argument('--out',type=Path,default=ROOT/'regional-out');args=ap.parse_args()
    cfg=load(ROOT/'data/regional-config.json');reg=load(ROOT/'data/sources.json');old=load(ROOT/'data/news.json');previous=load(ROOT/'data/editorial-queue.json',{'items':[]})
    providers=providers_checked(cfg,reg)
    now=datetime.now(UTC);new,queue,report=run(cfg,reg,old,previous,Network(providers),now,discovery_only=True)
    args.out.mkdir(parents=True,exist_ok=True)
    for name,value in [('news.json',new),('queue.json',queue),('report.json',report)]: (args.out/name).write_text(dump(value))
    if args.publish:
        (ROOT/'data/editorial-queue.json').write_text(dump(queue))
        (ROOT/'data/news-health.json').write_text(dump(report))
    if report['high_priority_reviews']: print('::warning title=Local news requires review::'+str(report['high_priority_reviews'])+' high-priority local stories await editorial review; see data/editorial-queue.json.')
    if not report['new_count']: print('::warning title=No new regional articles published::Feed checks succeeded only where marked ok; discovery and publication counts are reported separately.')
    print(dump(report))
    return 1 if all(p['status']!='ok' for p in report['providers'].values()) else 0
if __name__=='__main__': raise SystemExit(main())
