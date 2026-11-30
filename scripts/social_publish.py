"""Write-ahead, at-most-once social publishing. Disabled until exact EAB targets are configured."""
import argparse,datetime as dt,hashlib,json,os,pathlib,re,subprocess,urllib.request,urllib.parse,uuid
import social
class PublishError(Exception):pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def request(url,method='GET',body=None,token=None):
 headers={'Accept':'application/json','User-Agent':'EastAngliaBrief/1.0'}
 if token:headers['Authorization']='Bearer '+token
 data=None
 if body is not None:headers['Content-Type']='application/json';data=json.dumps(body).encode()
 try:
  with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url,data=data,headers=headers,method=method),timeout=25) as res:return json.load(res)
 except Exception as err:raise PublishError('Remote request failed; credentials and response bodies are withheld') from None

def binding(channel,cfg):
 if not cfg.get('enabled'):raise PublishError('Channel is disabled; confirm the East Anglia Brief profile first')
 if channel=='facebook':
  if not re.fullmatch(r'\d+',str(cfg.get('page_id') or '')) or not re.fullmatch(r'v\d+\.\d+',str(cfg.get('graph_version') or '')):raise PublishError('Exact Facebook page ID and Graph API version required')
  return {'page_id':str(cfg['page_id']),'graph_version':cfg['graph_version']}
 if channel=='bluesky':
  if cfg.get('pds')!='https://bsky.social' or not re.fullmatch(r'[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',str(cfg.get('handle') or '')) or not re.fullmatch(r'did:(?:plc|web):[a-zA-Z0-9.:%_-]+',str(cfg.get('did') or '')):raise PublishError('Exact Bluesky handle/DID and supported PDS required')
  return {k:cfg[k] for k in ('handle','did','pds')}
 raise PublishError('This channel has export drafts but no activated direct API adapter')

def reserve(queue,config,ledger,channel,now,approvals,run_id):
 cfg=config['channels'][channel];target=binding(channel,cfg);today=now.astimezone(social.ZoneInfo('Europe/London'));entries=ledger.setdefault('entries',{});plans=[]
 used=sum(1 for e in entries.values() if e['channel']==channel and e['date']==today.date().isoformat() and e['kind']=='article')
 for p in queue['posts']:
  key=channel+':'+p['key']
  if key in entries:continue
  actual=social.digest_hash({k:v for k,v in p.items() if k!='content_hash'})
  if p['content_hash']!=actual:raise PublishError('Queue content hash mismatch')
  stamp=social.parse(p['published_at'])
  if not stamp or stamp>now or now-stamp>dt.timedelta(days=7 if p['kind']=='weekly' else 1):continue
  if p['review_required'] and p['content_hash'] not in approvals:continue
  if p['kind']=='daily' and today.hour<config['daily_digest_hour']:continue
  if p['kind']=='weekly' and (today.weekday()!=config['weekly_digest_weekday'] or today.hour<config['daily_digest_hour']):continue
  if p['kind']=='article' and used>=config['max_articles_per_day']:continue
  intent={'id':str(uuid.uuid4()),'key':key,'channel':channel,'kind':p['kind'],'date':today.date().isoformat(),'state':'reserved','content_hash':p['content_hash'],'reserved_at':social.iso(now),'run_id':run_id,'target':target}
  entries[key]=intent;plans.append({'intent':intent.copy(),'post':p})
  if p['kind']=='article':used+=1
 return {'schema_version':1,'channel':channel,'run_id':run_id,'items':plans}

def send_one(channel,cfg,p,intent,environ,transport=request):
 if binding(channel,cfg)!=intent['target']:raise PublishError('Target changed after reservation')
 if channel=='facebook':
  token=environ.get('EAB_FACEBOOK_PAGE_TOKEN')
  if not token:raise PublishError('Facebook credential missing')
  root='https://graph.facebook.com/'+cfg['graph_version']
  identity=transport(root+'/me?fields=id,name',token=token)
  if str(identity.get('id'))!=str(cfg['page_id']) or identity.get('name','').strip().casefold()!='east anglia brief':raise PublishError('Token does not identify the configured East Anglia Brief Page')
  res=transport(root+'/'+str(cfg['page_id'])+'/feed','POST',{'message':p['variants'][channel]['text'],'link':p['url'],'published':True},token)
  if not res.get('id'):raise PublishError('Publication was not confirmed')
  return str(res['id'])
 password=environ.get('EAB_BLUESKY_APP_PASSWORD')
 if not password:raise PublishError('Bluesky app credential missing')
 session=transport(cfg['pds']+'/xrpc/com.atproto.server.createSession','POST',{'identifier':cfg['handle'],'password':password})
 if session.get('did')!=cfg['did'] or session.get('handle','').casefold()!=cfg['handle'].casefold() or not session.get('accessJwt'):raise PublishError('Bluesky session does not match the configured account')
 profile=transport('https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor='+urllib.parse.quote(cfg['did'],safe=''))
 if profile.get('displayName','').strip().casefold()!='east anglia brief':raise PublishError('Bluesky display name does not identify East Anglia Brief')
 text=p['variants']['bluesky']['text'];url=p['url'];at=text.rfind(url)
 if at<0:raise PublishError('First-party link missing')
 record={'$type':'app.bsky.feed.post','text':text,'createdAt':social.iso(dt.datetime.now(dt.timezone.utc)),'langs':['en'],'facets':[{'index':{'byteStart':len(text[:at].encode()),'byteEnd':len(text[:at+len(url)].encode())},'features':[{'$type':'app.bsky.richtext.facet#link','uri':url}]}]}
 rkey=hashlib.sha256(intent['key'].encode()).hexdigest()[:24]
 result=transport(cfg['pds']+'/xrpc/com.atproto.repo.createRecord','POST',{'repo':cfg['did'],'collection':'app.bsky.feed.post','rkey':rkey,'record':record},session['accessJwt'])
 if not str(result.get('uri','')).startswith('at://'+cfg['did']+'/app.bsky.feed.post/'):raise PublishError('Publication was not confirmed')
 return result['uri']

def send(plan,config,ledger,environ,transport=request):
 for item in plan['items']:
  intent=item['intent'];entry=ledger['entries'].get(intent['key'])
  if not entry or entry['id']!=intent['id'] or entry['state']!='reserved' or entry['run_id']!=plan['run_id']:raise PublishError('Missing committed reservation; refusing send')
  if item['post']['content_hash']!=entry['content_hash'] or social.digest_hash({k:v for k,v in item['post'].items() if k!='content_hash'})!=entry['content_hash']:raise PublishError('Reserved content changed')
  try:entry.update(state='published',remote_id=send_one(plan['channel'],config['channels'][plan['channel']],item['post'],intent,environ,transport),confirmed_at=social.iso(dt.datetime.now(dt.timezone.utc)))
  except Exception:entry.update(state='unconfirmed',reason='No automatic retry. Check the remote profile before reconciling this entry.')
 return ledger

def main():
 ap=argparse.ArgumentParser();ap.add_argument('command',choices=['dry-run','reserve','send']);ap.add_argument('--channel',required=True,choices=['facebook','bluesky']);ap.add_argument('--plan',default='social-control/plan.json');args=ap.parse_args();root=social.ROOT
 config=json.loads((root/'data/social/config.json').read_text());queue=json.loads((root/'data/social/queue.json').read_text());ledger_path=root/'data/social/ledger.json';ledger=json.loads(ledger_path.read_text());approvals=json.loads((root/'data/social/approvals.json').read_text())['approved_hashes'];now=dt.datetime.now(dt.timezone.utc)
 if args.command=='dry-run':
  # A disabled target can still be inspected without inventing account IDs.
  print(json.dumps({'channel':args.channel,'enabled':config['channels'][args.channel]['enabled'],'candidate_posts':len(queue['posts']),'external_requests':0}));return
 if args.command=='reserve':
  plan=reserve(queue,config,ledger,args.channel,now,approvals,os.environ.get('GITHUB_RUN_ID',str(uuid.uuid4())))
  target=root/args.plan;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(plan,indent=2)+'\n')
  ledger_path.write_text(json.dumps(ledger,indent=2)+'\n');print('Reserved',len(plan['items']),'posts; commit and push the ledger before send');return
 plan=json.loads((root/args.plan).read_text())
 # An API call must never precede its durable remote write-ahead record.
 head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root).decode().strip()
 remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/main'],cwd=root).decode().split()[0]
 committed=json.loads(subprocess.check_output(['git','show','HEAD:data/social/ledger.json'],cwd=root))
 if head!=remote or committed!=ledger:raise SystemExit('Ledger is not the committed remote main state; nothing sent')
 ledger=send(plan,config,ledger,os.environ)
 ledger_path.write_text(json.dumps(ledger,indent=2)+'\n')
 unconfirmed=sum(i['state']=='unconfirmed' for i in ledger['entries'].values());print(json.dumps({'unconfirmed':unconfirmed,'attempted':len(plan['items'])}))
 if unconfirmed:raise SystemExit(1)
if __name__=='__main__':
 try:main()
 except PublishError as e:raise SystemExit(str(e))
