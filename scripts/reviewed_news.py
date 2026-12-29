"""Bridge individually reviewed original-source summaries into the permanent archive.
No language-model API is called here. This verifier does not replace source reading.
"""
import argparse,datetime as dt,hashlib,json,pathlib,re,sys
from zoneinfo import ZoneInfo
import regional_news as r
c=r.c
ROOT=r.ROOT
CHECKS={'original_source_read','canonical_identity','publication_date','explicit_geography','each_claim_supported','independent_english','content_policy'}
class ReviewError(ValueError):pass
class ReviewedPage(r.Page):
 def __init__(self):super().__init__();self.bullets=[];self.li=None
 def handle_starttag(self,tag,attrs):
  super().handle_starttag(tag,attrs)
  if tag=='li' and self.article and not self.skip:self.li=[]
 def handle_data(self,text):
  super().handle_data(text)
  if self.li is not None and not self.skip:self.li.append(text)
 def handle_endtag(self,tag):
  if tag=='li' and self.li is not None:
   s=c.normal(''.join(self.li))
   if s:self.bullets.append(s)
   self.li=None
  super().handle_endtag(tag)
def fingerprint(source):return r.sha(json.dumps({k:source[k] for k in ['url','title','structured_headline','source_date','paragraphs','bullets']},sort_keys=True,ensure_ascii=False))
def inspect_source(provider,url,now,net=None):
 if r.original_url(url,provider)!=url:raise ReviewError('source URL outside reviewed publisher scope')
 net=net or r.Network([provider]);headers,body=net.get(url)
 if 'html' not in headers.get('Content-Type',''):raise ReviewError('source is not HTML')
 page=ReviewedPage();page.feed(body.decode('utf8','replace'))
 if r.original_url(page.canonical,provider)!=url:raise ReviewError('original canonical mismatch')
 articles=[n for root in page.structured for n in r.nodes(root) if any(t in {'NewsArticle','ReportageNewsArticle'} for t in (n.get('@type',[]) if isinstance(n.get('@type'),list) else [n.get('@type')]))]
 stamps={n.get('datePublished') for n in articles if n.get('datePublished')}
 if len(stamps)!=1:raise ReviewError('original publication date missing or ambiguous')
 stamp=next(iter(stamps));date=c.parse_date(stamp) if len(stamp)>10 else dt.datetime.fromisoformat(stamp).replace(tzinfo=dt.timezone.utc)
 if not date or not now-dt.timedelta(days=7)<=date<=now+dt.timedelta(minutes=5):raise ReviewError('source outside seven-day window')
 headlines={c.normal(n.get('headline','')) for n in articles if n.get('headline')}
 if len(headlines)!=1 or not page.title or not page.paragraphs:raise ReviewError('original article content or identity is incomplete')
 # BBC can legitimately use different display and structured headlines. Both are
 # retained in temporary review output; an editor must read the actual body.
 paragraphs=[]
 for paragraph in page.paragraphs:
  if re.match(r'(?:Do you have a story suggestion|Follow (?:Norfolk|Suffolk) news)',paragraph,re.I):break
  paragraphs.append(paragraph)
 bullets=[] if provider['id'].startswith('bbc-') else page.bullets
 s={'provider_id':provider['id'],'url':url,'publisher':provider['publisher'],'title':page.title,'structured_headline':next(iter(headlines)),'source_date':stamp,'paragraphs':paragraphs,'bullets':bullets,'checked_at':c.iso(now)}
 s['evidence_sha256']=fingerprint(s);return s

def validate(row,source,provider,config,now):
 def need(test,reason):
  if not test:raise ReviewError(reason)
 need(row.get('url')==source['url'] and row.get('provider_id')==provider['id'],'source identity changed')
 verified=c.parse_date(row.get('checked_at',''));need(verified and now-dt.timedelta(minutes=90)<=verified<=now+dt.timedelta(minutes=5),'review is stale')
 need(row.get('source_date')==source['source_date'] and row.get('evidence_sha256')==source['evidence_sha256'],'source facts changed; reread the original')
 review=row.get('review',{});need(review.get('decision')=='approved' and CHECKS<=set(review.get('checks',[])),'individual source review is missing')
 town=row.get('town');need(town in config['regions'] and config['county_by_town'][town]==provider['county'],'invalid town or county')
 original=' '.join([source['title'],source['structured_headline'],*source['paragraphs'],*source['bullets']]);need(town in c.find_towns(original,config),'town is not explicit in original article')
 title=row.get('title','');summary=row.get('summary','');body=row.get('body','')
 need(all(isinstance(s,str) and s.strip() and '<' not in s and '>' not in s for s in [title,summary,body]),'invalid original prose')
 need(len(title)<=180 and len(summary)<=1000 and len(body)<=5000,'summary exceeds bounded review format')
 output=' '.join([title,summary,body]);need(not c.EXCLUDED.search(original+' '+output),'excluded subject');need(not c.REVIEW.search(output),'sensitive claims need separate interactive editorial review')
 need(title.casefold() not in {source['title'].casefold(),source['structured_headline'].casefold()},'source headline must not be republished')
 words=lambda s:re.findall(r"[\w’']+",s.casefold())
 out=words(output);src=words(original);source_spans={tuple(src[i:i+12]) for i in range(max(0,len(src)-11))};need(not any(tuple(out[i:i+12]) in source_spans for i in range(max(0,len(out)-11))),'source prose overlap is too long')
 for value in re.findall(r'(?<!\w)\d[\d,]*(?:\.\d+)?(?!\w)',output):need(value in original+' '+source['source_date'],'number not supported by original')
 categories=row.get('categories',[]);item={'id':'a'+r.sha(row['url'])[:23],'when':f'{now.day} {c.MONTHS[now.month-1]}','published_at':c.iso(now),'site_published_at':c.iso(now),'collected_at':c.iso(now),'source_published_on':source['source_date'][:10],'title':title.strip(),'summary':summary.strip(),'body':body.strip(),'url':row['url'],'source':provider['publisher'],'official':provider['id'].endswith('-council'),'paywall':False,'category':categories[0] if categories else '', 'categories':categories,'category_classification':'individual_source_review_v1','sources':[{'label':provider['publisher']+' — original report','url':row['url']}],'editorial':{'decision':'approved','policy':'eab-manual-1','reviewer':'assistant','method':'individual_original_source_review','verified_at':c.iso(now),'evidence_sha256':source['evidence_sha256'],'checks':sorted(CHECKS)},'collector':{'provider_id':provider['id'],'method':'assisted_original_review_v1','source_checked_at':c.iso(now)}}
 c.validate_article(item);return item

def apply_rows(rows,providers,config,news,queue,receipts,now,fetcher=inspect_source,history=None):
 history=history or c.ArchiveIdentity();known={c.canonical(i['url']) for city in news['cities'] for i in city['items']};known.update(c.canonical(s['url']) for city in news['cities'] for i in city['items'] for s in i.get('sources',[]) if s.get('url'))
 pending=[];seen=set()
 for row in rows:
  url=row.get('url','')
  if url in known or url in seen or history.lookup('url:'+url):continue
  p=providers.get(row.get('provider_id')); 
  if not p:raise ReviewError('publisher is not in the reviewed regional registry')
  source=fetcher(p,url,now);item=validate(row,source,p,config,now);pending.append((row['town'],item));seen.add(url)
 # Validate the complete batch before changing any public record.
 from copy import deepcopy
 out=deepcopy(news);before=deepcopy(news)
 for town,item in pending:next(x for x in out['cities'] if x['id']==town)['items'].insert(0,item)
 if pending:out['updated']=now.strftime('%A')+f' {now.day} '+now.strftime('%B %Y');out['collector_last_publication']=c.iso(now)
 c.validate_merge(before,out,len(pending))
 for town,item in pending:receipts['items'][item['url']]={'id':item['id'],'town':town,'published_at':c.iso(now),'state':'published','evidence_sha256':item['editorial']['evidence_sha256']}
 queue['items']=[q for q in queue.get('items',[]) if q['url'] not in seen]
 return out,queue,receipts,len(pending)

def approval_digest(row):
 # The operator records consent after the private review. Bind it to the
 # precise text, provenance and evidence, without storing private messages.
 return r.sha(json.dumps({k:v for k,v in row.items() if k not in ('owner_approval','checked_at')},
                         sort_keys=True,ensure_ascii=False))

def approved_row(document,news,now):
 if document.get('schema_version')!=1 or len(document.get('items',[]))!=1:
  raise ReviewError('one explicitly approved article per submission required')
 row=document['items'][0]
 approval=row.get('owner_approval') or {}
 if approval.get('decision')!='approved' or approval.get('sha256')!=approval_digest(row):
  raise ReviewError('missing owner approval or changed article')
 if not {'added_local_value','supplementary_source_read'}<=set(row.get('review',{}).get('checks',[])):
  raise ReviewError('local contribution and additional source review required')
 london=ZoneInfo('Europe/London')
 today=now.astimezone(london).date()
 dates=(c.parse_date(item.get('site_published_at') or item.get('published_at')) for city in news['cities'] for item in city['items'])
 if sum(1 for stamp in dates if stamp and stamp.astimezone(london).date()==today)>=3:
  raise ReviewError('London daily publication limit reached')
 return row

def main():
 ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest='command',required=True);inspect=sub.add_parser('inspect');inspect.add_argument('--provider',required=True);inspect.add_argument('--url',required=True);sub.add_parser('apply').add_argument('--file',required=True);args=ap.parse_args()
 cfg=r.load(ROOT/'data/regional-config.json');reg=r.load(ROOT/'data/sources.json');providers={p['id']:p for p in r.providers_checked(cfg,reg)};now=dt.datetime.now(dt.timezone.utc)
 if args.command=='inspect':print(r.dump(inspect_source(providers[args.provider],args.url,now)));return
 if pathlib.Path(args.file).name!=args.file or not args.file.endswith('.json'):raise ReviewError('invalid inbox filename')
 p=ROOT/'data/reviewed-inbox'/args.file
 if p.is_symlink() or not p.is_file():raise ReviewError('invalid inbox document')
 rows=[approved_row(r.load(p),r.load(ROOT/'data/news.json'),now)]
 news,queue,receipts,count=apply_rows(rows,providers,r.load(ROOT/'data/collector-config.json'),r.load(ROOT/'data/news.json'),r.load(ROOT/'data/editorial-queue.json',{'items':[]}),r.load(ROOT/'data/reviewed-news-receipts.json',{'schema_version':1,'items':{}}),now)
 if count:
  for path,data in [('data/news.json',news),('data/editorial-queue.json',queue),('data/reviewed-news-receipts.json',receipts)]: (ROOT/path).write_text(r.dump(data))
 print('REVIEWED_PUBLISHED='+str(count))
if __name__=='__main__':
 try:main()
 except (ReviewError,c.CollectorError,ValueError) as e:raise SystemExit('Reviewed publication held: '+str(e))
