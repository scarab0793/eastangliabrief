import importlib.util
import json
from pathlib import Path
from copy import deepcopy
from datetime import datetime, timezone
import unittest

spec=importlib.util.spec_from_file_location('regional',Path(__file__).with_name('regional_news.py'))
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
config=r.load(r.ROOT/'data/regional-config.json');registry=r.load(r.ROOT/'data/sources.json')
news=r.load(r.ROOT/'data/news.json');nc=r.load(r.ROOT/'data/collector-config.json')
now=datetime(2026,11,30,23,0,tzinfo=timezone.utc)

class Net:
    def __init__(self, pages): self.pages=pages;self.calls=[]
    def get(self,url):
        self.calls.append(url)
        if url not in self.pages: raise r.c.CollectorError('fixture unavailable')
        return self.pages[url]

def feed(p,title='Council leader plans to resign',description='Norfolk County Council leadership update',date='Mon, 30 Nov 2026 12:00:00 GMT',url=None):
    return {'Content-Type':'application/rss+xml'},f'<rss><channel><item><title>{title}</title><description>{description}</description><link>{url or "https://www.bbc.co.uk/news/articles/cfixture123"}</link><pubDate>{date}</pubDate></item></channel></rss>'.encode()

def article(p,stamp='2026-11-30',lead='Plans for Test Wood in Norwich will improve access, biodiversity and natural flood management at this green space.',title='Plans improve biodiversity and access at Test Wood'):
    url=p['endpoint']+'/2026/fixture-woodland'
    ld={'@type':'NewsArticle','datePublished':stamp,'dateModified':'2026-11-30','headline':title}
    html=f'<link rel="canonical" href="{url}"><script type="application/ld+json">{json.dumps(ld)}</script><article><h1>{title}</h1><p>{lead}</p></article>'
    return url,({'Content-Type':'text/html'},html.encode())

class Tests(unittest.TestCase):
    def test_registry_endpoint_required(self):
        bad=deepcopy(config);bad['providers'][0]['endpoint']='https://feeds.bbci.co.uk/unknown.xml'
        with self.assertRaises(ValueError):r.providers_checked(bad,registry)
    def test_url_host_and_path(self):
        p=config['providers'][0]
        for url in ['https://example.com/news/articles/cabc','https://www.bbc.co.uk.evil.test/news/articles/cabc','http://www.bbc.co.uk/news/articles/cabc','https://user:pass@www.bbc.co.uk/news/articles/cabc','https://www.bbc.co.uk/sport/articles/cabc']:
            self.assertIsNone(r.original_url(url,p))
    def test_leadership_discovered_without_copying(self):
        cfg=deepcopy(config);cfg['providers']=cfg['providers'][:1];p=cfg['providers'][0]
        original=deepcopy(news)
        new,q,rep=r.run(cfg,registry,news,{'items':[]},Net({p['endpoint']:feed(p)}),now)
        self.assertEqual(new,original);self.assertEqual(rep['new_count'],0)
        self.assertEqual(q['items'][0]['priority'],'high');self.assertEqual(q['items'][0]['topic'],'council_leadership')
        self.assertNotIn('Council leader plans to resign',json.dumps(q))
        self.assertIsNone(q['items'][0]['source_date']) # Feed date may be a modification date.
    def test_queue_survives_one_source_failure_and_deduplicates(self):
        cfg=deepcopy(config);cfg['providers']=cfg['providers'][:2];p=cfg['providers'][0]
        net=Net({p['endpoint']:feed(p)})
        _,q,rep=r.run(cfg,registry,news,{'items':[]},net,now)
        self.assertEqual(rep['status'],'partial');self.assertEqual(len(q['items']),1)
        _,q2,_=r.run(cfg,registry,news,q,net,now)
        self.assertEqual(len(q2['items']),1);self.assertEqual(q2['items'][0]['first_seen_at'],q['items'][0]['first_seen_at'])
    def test_excluded_and_undated_never_publish(self):
        cfg=deepcopy(config);cfg['providers']=cfg['providers'][:1];p=cfg['providers'][0]
        for text,date in [('Child abuse investigation','Mon, 30 Nov 2026 12:00:00 GMT'),('News item','')]:
            new,q,rep=r.run(cfg,registry,news,{'items':[]},Net({p['endpoint']:feed(p,text,date=date)}),now)
            self.assertEqual(new,news);self.assertEqual(len(q['items']),0)
    def test_feed_time_does_not_replace_first_publication_date(self):
        p=config['providers'][-1];url,page=article(p,stamp='2020-01-01')
        with self.assertRaises(r.c.ArticleUnavailable):r.read_original(Net({url:page}),p,url,now.replace(day=23),now)
    def test_plan_is_not_a_completed_project(self):
        p=config['providers'][-1];url,html=article(p)
        page,stamp,digest=r.read_original(Net({url:html}),p,url,now.replace(day=23),now)
        facts,reason=r.woodland_proposal(page,p,nc)
        self.assertIsNone(reason);self.assertEqual(facts['town'],'norwich')
        item=r.item_from(facts,page,stamp,digest,p,now)
        self.assertIn('proposals',item['title']);self.assertIn('rather than a report of completed works',item['summary'])
        self.assertNotIn(page.title,item['title']);self.assertNotIn(page.paragraphs[0],json.dumps(item))
        self.assertNotIn('Open Government Licence',json.dumps(item))
    def test_false_place_and_missing_corroboration(self):
        p=config['providers'][-1]
        for lead in ['Plans for Test Wood in Norwich may improve access and biodiversity.', 'Plans for Test Wood in Ipswich will improve access, biodiversity and natural flood management.']:
            url,html=article(p,lead=lead)
            page,_,_=r.read_original(Net({url:html}),p,url,now.replace(day=23),now)
            facts,_=r.woodland_proposal(page,p,nc)
            self.assertIsNone(facts) # A different county is outside the reviewed provider scope.
    def test_canonical_mismatch(self):
        p=config['providers'][-1];url,html=article(p)
        with self.assertRaises(r.c.ArticleUnavailable):r.read_original(Net({url+'-other':html}),p,url+'-other',now.replace(day=23),now)
    def test_end_to_end_approved_facts_and_repeat(self):
        cfg=deepcopy(config);cfg['providers']=[cfg['providers'][-1]];p=cfg['providers'][0]
        url,html=article(p)
        pages={p['endpoint']:({'Content-Type':'text/html'},f'<a href="{url}">News</a>'.encode()),url:html}
        snapshot,queue,report=r.run(cfg,registry,news,{'items':[]},Net(pages),now,discovery_only=True)
        self.assertEqual(snapshot,news);self.assertEqual(report['new_count'],0)
        self.assertEqual(queue['items'][0]['reason'],'owner_review_required')
        new,q,rep=r.run(cfg,registry,news,{'items':[]},Net(pages),now)
        self.assertEqual(rep['new_count'],1);self.assertEqual(q['items'],[])
        again,_,rep2=r.run(cfg,registry,new,q,Net(pages),now)
        self.assertEqual(rep2['new_count'],0);self.assertEqual(again,new)

if __name__=='__main__':unittest.main()
