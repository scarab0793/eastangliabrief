import copy,datetime as dt,json,pathlib,unittest
import reviewed_news as w
r=w.r;c=w.c
NOW=dt.datetime(2026,12,2,15,0,tzinfo=dt.timezone.utc)
CFG=r.load(r.ROOT/'data/collector-config.json');NEWS=r.load(r.ROOT/'data/news.json');PROVIDER=next(p for p in r.load(r.ROOT/'data/regional-config.json')['providers'] if p['id']=='ipswich-council')
def source():
 s={'provider_id':'ipswich-council','url':'https://www.ipswich.gov.uk/ipswich-newsroom/2026/test-reviewed','publisher':'Ipswich Borough Council','title':'Executive meeting decisions','structured_headline':'Executive decisions in Ipswich','source_date':'2026-12-02','paragraphs':['Ipswich Borough Council has approved recommendations on conservation and recycling.'],'bullets':[],'checked_at':c.iso(NOW)};s['evidence_sha256']=w.fingerprint(s);return s
def row():
 s=source();return {k:s[k] for k in ['provider_id','url','source_date','checked_at','evidence_sha256']}|{'town':'ipswich','title':'Ipswich councillors agree recycling and conservation recommendations','summary':'The executive has agreed a set of recommendations covering local services.','body':'The council has published the decisions alongside links to the meeting papers.','categories':['politics'],'review':{'decision':'approved','checks':sorted(w.CHECKS)}}
class NoHistory:
 def lookup(self,key):return None
class Tests(unittest.TestCase):
 def test_only_explicit_owner_submission_push_is_eligible(self):
  from news_cycle import approved_inbox
  event={'ref':'refs/heads/main','head_commit':{'message':'Publish owner-approved article: local.json'}}
  self.assertIsNone(approved_inbox('schedule',event))
  self.assertIsNone(approved_inbox('workflow_dispatch',event))
  self.assertEqual(approved_inbox('push',event),'local.json')
  for message in ('Request recovery','Publish owner-approved article: ../file.json'):
   event['head_commit']['message']=message
   self.assertIsNone(approved_inbox('push',event))
 def test_owner_consent_is_specific_and_limited_across_towns(self):
  x=row();doc={'schema_version':1,'items':[x]}
  x['review']['checks']+=['added_local_value','supplementary_source_read']
  news={'cities':[{'items':[]},{'items':[]}]}
  with self.assertRaises(w.ReviewError):w.approved_row(doc,news,NOW)
  x['owner_approval']={'decision':'approved','sha256':w.approval_digest(x)}
  self.assertEqual(w.approved_row(doc,news,NOW),x)
  x['body']+=' Modified.'
  with self.assertRaises(w.ReviewError):w.approved_row(doc,news,NOW)
  x['owner_approval']['sha256']=w.approval_digest(x)
  now=dt.datetime(2027,7,2,6,tzinfo=dt.timezone.utc)
  stamp={'site_published_at':'2027-07-01T23:10:00Z'}
  news['cities'][0]['items']=[stamp,stamp]
  self.assertEqual(w.approved_row(doc,news,now),x)
  news['cities'][1]['items']=[stamp]
  with self.assertRaises(w.ReviewError):w.approved_row(doc,news,now)
 def test_individual_review_creates_known_editorial_record(self):
  i=w.validate(row(),source(),PROVIDER,CFG,NOW);self.assertEqual(i['editorial']['policy'],'eab-manual-1');self.assertEqual(i['editorial']['reviewer'],'assistant');self.assertEqual(i['source_published_on'],'2026-12-02')
 def test_stale_missing_review_and_changed_source_are_held(self):
  for field,value in [('checked_at','2026-12-01T12:00:00Z'),('review',{}),('evidence_sha256','0'*64),('source_date','2026-12-01')]:
   q=row();q[field]=value
   with self.assertRaises(w.ReviewError):w.validate(q,source(),PROVIDER,CFG,NOW)
 def test_geography_number_sensitivity_and_copy_are_not_relaxed(self):
  for field,value in [('town','norwich'),('summary','The council received 9000 pounds.'),('summary','Someone has been arrested.'),('title',source()['title'])]:
   q=row();q[field]=value
   with self.assertRaises(w.ReviewError):w.validate(q,source(),PROVIDER,CFG,NOW)
 def test_success_removes_only_published_url_and_is_idempotent(self):
  queue={'items':[{'url':row()['url']},{'url':'https://example.invalid/kept'}]};receipts={'items':{}};n,q,p,count=w.apply_rows([row()],{'ipswich-council':PROVIDER},CFG,NEWS,queue,receipts,NOW,lambda *args:source(),NoHistory());self.assertEqual(count,1);self.assertEqual(len(q['items']),1);self.assertEqual(sum(len(x['items']) for x in n['cities']),sum(len(x['items']) for x in NEWS['cities'])+1)
  _,_,_,count=w.apply_rows([row()],{'ipswich-council':PROVIDER},CFG,n,q,p,NOW,lambda *args:self.fail('Duplicate must not be fetched'),NoHistory());self.assertEqual(count,0)
 def test_batch_failure_does_not_partially_change_news(self):
  original=copy.deepcopy(NEWS);bad=row();bad['url']='https://wrong.invalid/article'
  with self.assertRaises(w.ReviewError):w.apply_rows([row(),bad],{'ipswich-council':PROVIDER},CFG,NEWS,{'items':[]},{'items':{}},NOW,lambda *args:source(),NoHistory())
  self.assertEqual(NEWS,original)
 def test_quoted_lists_and_outside_content_not_part_of_evidence(self):
  page=w.ReviewedPage();page.feed('<nav><li>Ignore navigation</li></nav><article><h1>Decisions</h1><p>This is the actual article introduction.</p><ul><li>Budget monitoring</li><li>Housing update</li></ul><blockquote><p>Ignore quotations in source verification.</p></blockquote></article>');self.assertEqual(page.bullets,['Budget monitoring','Housing update']);self.assertNotIn('Ignore quotations',str(page.paragraphs))
if __name__=='__main__':unittest.main()
