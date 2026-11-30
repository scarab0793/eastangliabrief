"""Deterministic social copy and newsletters from immutable, approved first-party records."""
import argparse,datetime as dt,email.utils,hashlib,html,json,pathlib,re,textwrap,xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo
ROOT=pathlib.Path(__file__).resolve().parents[1]
DOMAIN='https://eastangliabrief.co.uk'
POLICIES={'eab-manual-1','eab-regional-facts-1','eab-editorial-1'}
NETWORKS=('facebook','x','instagram','bluesky','threads')
SENSITIVE=re.compile(r'\b(arrest\w*|alleg\w*|suspend\w*|suspension|investigat\w*|misconduct|murder\w*|rape|fraud\w*|accus\w*)\b',re.I)
def iso(t):return t.astimezone(dt.timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')
def parse(s):
 try:
  x=dt.datetime.fromisoformat(str(s).replace('Z','+00:00'))
  return x.astimezone(dt.timezone.utc) if x.tzinfo else None
 except (ValueError,TypeError):return None
def clip(s,n):
 s=' '.join(str(s).split())
 return s if len(s)<=n else s[:n-1].rsplit(' ',1)[0]+'…'
def digest_hash(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def approved(records,now,days=1):
 rows=[]
 for rec in records:
  i=rec.get('item',{});e=i.get('editorial',{});stamp=parse(i.get('site_published_at') or (i.get('published_at') if e.get('policy') in POLICIES else None))
  if e.get('decision')!='approved' or e.get('policy') not in POLICIES or not re.fullmatch(r'[ag][a-z0-9]{6,63}',str(i.get('id',''))):continue
  if not stamp or not now-dt.timedelta(days=days)<stamp<=now or not re.fullmatch(r'[0-9a-f]{64}',str(e.get('evidence_sha256',''))):continue
  if not isinstance(i.get('title'),str) or not isinstance(i.get('summary'),str) or not i['title'].strip():continue
  rows.append({'id':i['id'],'title':' '.join(i['title'].split()),'summary':' '.join(i['summary'].split()),'url':DOMAIN+'/articles/'+i['id']+'/','published_at':iso(stamp),'town':rec['town'],'county':i.get('coverage',{}).get('counties',[]),'scope':i.get('coverage',{}).get('scope','town'),'categories':i.get('categories',[i.get('category')]),'group':i.get('story_group') or i['id']})
 # Current updates precede background explainers. Related articles do not flood feeds.
 rows.sort(key=lambda x:(x['published_at'],not x['title'].lower().startswith('background:'),x['id']),reverse=True)
 result=[];seen=set()
 for x in rows:
  if x['group'] in seen:continue
  seen.add(x['group']);result.append(x)
 return result

def variants(title,summary,url,image):
 # Short network copy carries an intact first-party link; no source headline rewriting by AI.
 short=clip(title,270-len(url))+'\n'+url
 long=title+'\n\n'+clip(summary,400)+'\n\nRead our briefing: '+url
 return {'facebook':{'text':long,'link':url},'x':{'text':short,'link':url},'bluesky':{'text':short,'link':url},'threads':{'text':clip(title,min(300,495-len(url)-90))+'\n\n'+clip(summary,90)+'\n'+url,'link':url},'instagram':{'text':clip(title,500)+'\n\n'+clip(summary,600)+'\n\nRead the full briefing at eastangliabrief.co.uk (link in bio).\n'+url,'image_url':image,'alt':clip(title+' — East Anglia Brief text summary card. Decorative layout, not a photograph of the event.',1000)}}

def make_post(key,kind,title,summary,url,rows,now):
 image=DOMAIN+'/social/cards/'+digest_hash([key,title,summary])[:20]+'.png'
 vs=variants(title,summary,url,image)
 review=bool(SENSITIVE.search(title+' '+summary))
 body={'key':key,'kind':kind,'title':title,'summary':summary,'url':url,'article_ids':[x['id'] for x in rows],'image_url':image,'variants':vs,'review_required':review,'review_reasons':['sensitive_claim_in_social_copy'] if review else [],'published_at':iso(now) if kind!='article' else rows[0]['published_at']}
 body['content_hash']=digest_hash(body)
 return body

def build(records,now):
 day=now.astimezone(ZoneInfo('Europe/London')).date();recent=approved(records,now);monday=day-dt.timedelta(days=day.weekday());week=[x for x in approved(records,now,7) if parse(x['published_at']).astimezone(ZoneInfo('Europe/London')).date()>=monday];posts=[]
 for row in recent:posts.append(make_post('article:'+row['id'],'article',row['title'],row['summary'],row['url'],[row],now))
 for kind,rows,key in [('daily',recent,day.isoformat()),('weekly',week,'week-'+(day-dt.timedelta(days=day.weekday())).isoformat())]:
  if not rows:continue
  title=('Daily Briefing · '+day.strftime('%d %B %Y')) if kind=='daily' else 'Weekly Briefing · Week of '+monday.strftime('%d %B %Y')
  summary='Norfolk and Suffolk: '+str(len(rows))+' new verified '+('briefing' if len(rows)==1 else 'briefings')+'. '+ ' · '.join(x['title'] for x in rows[:3])
  posts.append(make_post(kind+':'+key,kind,title,summary,DOMAIN+'/briefings/'+key+'/',rows,now))
 return posts

def page(title,url,body,image=None):
 e=html.escape
 return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+e(title)+' | East Anglia Brief</title><meta name="description" content="'+e(title+' — independently written local briefings from Norfolk and Suffolk.',quote=True)+'"><link rel="canonical" href="'+e(url,quote=True)+'"><meta property="og:title" content="'+e(title,quote=True)+'"><meta property="og:type" content="website"><meta property="og:url" content="'+e(url,quote=True)+'"><meta property="og:image" content="'+e(image or DOMAIN+'/assets/branding/social-share.png',quote=True)+'"><meta name="twitter:card" content="summary_large_image"><link rel="stylesheet" href="/assets/site.css"><link rel="stylesheet" href="/assets/briefings.css"><link rel="alternate" type="application/rss+xml" href="/briefings/feed.xml" title="Daily Briefings"><script defer src="/assets/analytics-config.js?v=20261130-11"></script><script defer src="/assets/analytics.js"></script><script defer src="/assets/permanent.js"></script></head><body><div class="wrap"><header class="mast"><a class="brand-home archive-brand" href="/">East Anglia Brief</a><p>Your region. Your stories.</p></header><nav class="archive-nav"><a href="/">Latest news</a><a href="/archive/">Article archive</a><a href="/briefings/">Daily & weekly briefings</a></nav><main class="panel briefing-page"><h1>'+e(title)+'</h1>'+body+'</main><footer><a href="/about/">About</a><a href="/contact/">Contact</a><a href="/editorial-policy/">Editorial policy</a><a href="/feed.xml">News RSS</a></footer></div></body></html>\n'

def listing(rows):
 return ''.join('<article><h2><a href="'+html.escape(x['url'],quote=True)+'">'+html.escape(x['title'])+'</a></h2><p>'+html.escape(x['summary'])+'</p><p><a href="'+html.escape(x['url'],quote=True)+'">Read the full briefing and original sources</a></p></article>' for x in rows)

def card(path,title,summary,label):
 from PIL import Image,ImageDraw,ImageFont
 fonts=pathlib.Path('/usr/share/fonts/truetype/dejavu')
 regular=lambda size:ImageFont.truetype(str(fonts/'DejaVuSans.ttf'),size)
 bold=lambda size:ImageFont.truetype(str(fonts/'DejaVuSans-Bold.ttf'),size)
 im=Image.new('RGB',(1080,1080),'#102d43');d=ImageDraw.Draw(im);d.rectangle((0,0,1080,20),fill='#3cc7b4')
 d.text((70,64),'EAST ANGLIA BRIEF',font=bold(34),fill='white');d.text((70,130),label.upper(),font=regular(27),fill='#7ee0d2')
 size=54
 while size>32:
  f=bold(size);lines=textwrap.wrap(title,width=int(30*54/size),break_long_words=True)
  if len(lines)*size*1.35<410:break
  size-=2
 y=225
 for line in lines:d.text((70,y),line,font=f,fill='white');y+=int(size*1.35)
 y+=44
 for line in textwrap.wrap(clip(summary,270),width=49)[:6]:d.text((70,y),line,font=regular(29),fill='#d7e4ed');y+=43
 d.line((70,920,1010,920),fill='#3cc7b4',width=3);d.text((70,956),'eastangliabrief.co.uk',font=bold(29),fill='white');d.text((70,1006),'Original summaries · Links to the sources',font=regular(22),fill='#b5cbd8')
 path.parent.mkdir(parents=True,exist_ok=True);im.save(path,optimize=True)

def write(root,posts,records,now,config):
 def put(p,s):
  f=root/p;f.parent.mkdir(parents=True,exist_ok=True)
  if not f.exists() or f.read_text()!=s:f.write_text(s)
 # Keep queue clock stable when the article/content set did not change.
 state_path=root/'data/social/queue.json';old=json.loads(state_path.read_text()) if state_path.exists() else {}
 queue={'schema_version':1,'generated_at':iso(now),'posts':posts}
 if old.get('posts')==posts:queue['generated_at']=old.get('generated_at',iso(now))
 put('data/social/queue.json',json.dumps(queue,ensure_ascii=False,indent=2)+'\n')
 rows={x['id']:x for x in approved(records,now,7)}
 for post in posts:
  # Content-addressed manifest keeps old approval hashes invalid after a copy change.
  name=post['image_url'].rsplit('/',1)[1];path=root/'social/cards'/name
  stamp=path.with_suffix('.json');image_signature=digest_hash([post['title'],post['summary']])
  if not path.exists() or not stamp.exists() or json.loads(stamp.read_text()).get('signature')!=image_signature:
   card(path,post['title'],post['summary'],post['kind']+' briefing' if post['kind']!='article' else 'Local news');put('social/cards/'+stamp.name,json.dumps({'signature':image_signature})+'\n')
  if post['kind']=='article':continue
  selected=[rows[x] for x in post['article_ids'] if x in rows];body='<p>Independent Norfolk and Suffolk news summaries. '+html.escape('Published '+post['published_at'][:10])+'.</p>'+listing(selected)
  base=post['url'].removeprefix(DOMAIN).strip('/')
  put(base+'/index.html',page(post['title'],post['url'],body,post['image_url']))
  put(base+'/newsletter.txt',post['title']+'\n\n'+'\n\n'.join(x['title']+'\n'+x['summary']+'\n'+x['url'] for x in selected)+'\n\nEast Anglia Brief · '+DOMAIN+'\n')
 # Discover retained digest pages, including earlier days after they leave the queue.
 all_pages=[]
 for f in sorted((root/'briefings').glob('*/index.html'),reverse=True):
  key=f.parent.name
  if not re.fullmatch(r'(?:week-)?\d{4}-\d{2}-\d{2}',key):continue
  all_pages.append((key,DOMAIN+'/briefings/'+key+'/'))
 links=''.join('<li><a href="'+u+'">'+html.escape(('Week of ' if k.startswith('week-') else 'Daily briefing · ')+k.removeprefix('week-'))+'</a></li>' for k,u in all_pages)
 body='<p>Read recent local summaries in one place, with links to every full briefing and its original sources.</p><p><a href="/briefings/feed.xml">Daily briefing RSS</a> · <a href="/briefings/weekly.xml">Weekly briefing RSS</a></p><ul>'+links+'</ul>'
 if not all_pages:body+='<p>No recent verified briefings are available yet.</p>'
 put('briefings/index.html',page('Daily & weekly briefings',DOMAIN+'/briefings/',body))
 for kind,filename in [('daily','feed.xml'),('weekly','weekly.xml')]:
  rss=ET.Element('rss',version='2.0');ch=ET.SubElement(rss,'channel')
  for name,text in [('title','East Anglia Brief · '+kind.title()+' Briefings'),('link',DOMAIN+'/briefings/'),('description','Independent local news from Norfolk and Suffolk'),('language','en-gb')]:ET.SubElement(ch,name).text=text
  # Feed history uses a durable entry manifest rather than dropping old issues at midnight.
  manifest=root/'data/social/issues.json';issues=json.loads(manifest.read_text()) if manifest.exists() else {}
  for p in posts:
   if p['kind']==kind and now.astimezone(ZoneInfo('Europe/London')).hour>=config['daily_digest_hour'] and (kind!='weekly' or now.astimezone(ZoneInfo('Europe/London')).weekday()==config['weekly_digest_weekday']):issues[p['key']]={'kind':kind,'title':p['title'],'url':p['url'],'published_at':p['published_at'],'description':p['summary']}
  put('data/social/issues.json',json.dumps(issues,ensure_ascii=False,indent=2)+'\n')
  for key,p in sorted(issues.items(),key=lambda t:t[1]['published_at'],reverse=True):
   if p['kind']!=kind:continue
   it=ET.SubElement(ch,'item')
   for name,text in [('title',p['title']),('link',p['url']),('guid',p['url']),('description',p['description']),('pubDate',email.utils.format_datetime(parse(p['published_at'])))]:ET.SubElement(it,name).text=text
  put('briefings/'+filename,ET.tostring(rss,encoding='unicode',xml_declaration=True)+'\n')
 urls=ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
 for u in [DOMAIN+'/briefings/']+[u for _,u in all_pages]:ET.SubElement(ET.SubElement(urls,'url'),'loc').text=u
 put('briefings/sitemap.xml',ET.tostring(urls,encoding='unicode',xml_declaration=True)+'\n')
 status={'schema_version':1,'enabled_channels':[k for k,v in config['channels'].items() if v.get('enabled')],'draft_posts':len(posts),'review_required':sum(p['review_required'] for p in posts),'newsletter_delivery':'not_configured','note':'Draft generation is automatic. External publishing requires a confirmed East Anglia Brief profile and its credentials.'}
 put('data/social/status.json',json.dumps(status,indent=2)+'\n')
 return status

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--now');args=ap.parse_args();now=parse(args.now) if args.now else dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
 if now is None:raise SystemExit('Invalid aware timestamp')
 records=[json.loads(p.read_text()) for p in sorted((ROOT/'articles').glob('*/record.json'))]
 config=json.loads((ROOT/'data/social/config.json').read_text());posts=build(records,now)
 # Existing daily/weekly issue publication timestamps are stable; updating an issue does not rebroadcast it.
 old_path=ROOT/'data/social/queue.json';old=json.loads(old_path.read_text()) if old_path.exists() else {};prior={p['key']:p for p in old.get('posts',[])}
 for p in posts:
  if p['kind']!='article' and p['key'] in prior:p['published_at']=prior[p['key']]['published_at'];p['content_hash']=digest_hash({k:v for k,v in p.items() if k!='content_hash'})
 print('SOCIAL_PREPARE',json.dumps(write(ROOT,posts,records,now,config)))
if __name__=='__main__':main()
