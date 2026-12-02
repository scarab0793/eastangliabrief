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
