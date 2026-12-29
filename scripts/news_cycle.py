"""One serial collection/review/publication cycle, independent of UI rebuilds."""
import datetime as dt,json,os,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def load(path,default=None):
 p=ROOT/path
 return json.loads(p.read_text()) if p.exists() else default

def operation_status(now,before,after,health,errors,old):
 old_ids={i['id'] for c in before['cities'] for i in c['items']};new=[i for c in after['cities'] for i in c['items'] if i['id'] not in old_ids]
 available=any(p.get('status')=='ok' for p in health.get('providers',{}).values()) or bool(new);stamp=now.isoformat(timespec='seconds').replace('+00:00','Z')
 return {'schema_version':1,'checked_at':stamp,'last_successful_cycle':stamp if available else old.get('last_successful_cycle'),'cycle_status':'partial' if available and errors else 'ok' if available else 'failed','new_count':len(new),'published_ids':[i['id'] for i in new],'awaiting_review':health.get('review_count',0),'high_priority_reviews':health.get('high_priority_reviews',0),'errors':errors,'last_publication_at':stamp if new else old.get('last_publication_at') or after.get('collector_last_publication'),'recovery':'GitHub schedule plus an independent hourly supervisor; no guaranteed exact delivery interval'}

def approved_inbox(event_name,event):
 # Recovery requests, timers and generic pushes cannot ingest pending submissions.
 if event_name!='push' or event.get('ref')!='refs/heads/main':return None
 message=(event.get('head_commit') or {}).get('message','')
 prefix='Publish owner-approved article: '
 if not message.startswith(prefix):return None
 name=message[len(prefix):].strip()
 if pathlib.Path(name).name!=name or not name.endswith('.json'):return None
 return name

def main():
 before=load('data/news.json');errors={};old=load('data/news-operations.json',{})
 def run(stage,args,required=False):
  result=subprocess.run(args,cwd=ROOT)
  if result.returncode:
   errors[stage]='Stage returned exit status '+str(result.returncode)
   if required:raise SystemExit(result.returncode)
  return result.returncode==0
 event_path=os.environ.get('GITHUB_EVENT_PATH')
 inbox=approved_inbox(os.environ.get('GITHUB_EVENT_NAME'),load(event_path) if event_path else {})
 if inbox:
  run('individual_reviews',[sys.executable,'scripts/reviewed_news.py','apply','--file',inbox])
 if run('national_collection',[sys.executable,'scripts/collect-news.py','--probe']):
  run('national_editorial',[sys.executable,'scripts/editorial_gate.py'])
 run('regional_collection',[sys.executable,'scripts/regional_news.py','--publish'])
 # Any invalid archive identity or publication record prevents the entire commit.
 run('archive',['node','scripts/archive-news.cjs'],True);run('archive_check',['node','scripts/archive-news.cjs','--check'],True)
 run('social_drafts',[sys.executable,'scripts/social.py'])
 health=load('data/news-health.json',{});after=load('data/news.json');now=dt.datetime.now(dt.timezone.utc)
 # A stale retained health report is not evidence that this cycle checked sources.
 checked=health.get('checked_at','')
 if not checked or checked<(now-dt.timedelta(minutes=30)).isoformat(timespec='seconds').replace('+00:00','Z'):health={**health,'providers':{}}
 national=load('collector-out/report.json',{})
 if national.get('checked_at','')>=(now-dt.timedelta(minutes=30)).isoformat(timespec='seconds').replace('+00:00','Z'):
  health={**health,'providers':{**health.get('providers',{}),**{'national:'+k:v for k,v in national.get('providers',{}).items()}}}
 if health.get('status')=='partial':errors['regional_sources']='Some regional sources could not be checked'

 result=operation_status(now,before,after,health,errors,old);(ROOT/'data/news-operations.json').write_text(json.dumps(result,indent=2)+'\n')
 print('NEWS_CYCLE',json.dumps(result));
 if result['cycle_status']=='failed':raise SystemExit(1)
if __name__=='__main__':main()
