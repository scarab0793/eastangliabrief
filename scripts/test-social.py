import copy,datetime as dt,importlib.util,json,pathlib,tempfile,unittest
import social,social_publish as pub
NOW=dt.datetime(2026,11,30,20,tzinfo=dt.timezone.utc)
def record(id='afixture1234',title='Norwich woodland plans',summary='The council has announced habitat proposals.',**kwargs):
 return {'town':'norwich','item':{'id':id,'title':title,'summary':summary,'categories':['environment'],'published_at':social.iso(NOW-dt.timedelta(hours=1)),'editorial':{'decision':'approved','policy':'eab-manual-1','evidence_sha256':'a'*64},**kwargs}}
def configuration():return {'max_articles_per_day':3,'daily_digest_hour':18,'weekly_digest_weekday':6,'channels':{'facebook':{'enabled':True,'page_id':'12345','graph_version':'v27.0'},'bluesky':{'enabled':True,'handle':'eastangliabrief.bsky.social','did':'did:plc:example','pds':'https://bsky.social'}}}
class SocialTests(unittest.TestCase):
 def test_unknown_dates_policies_and_future_are_not_fresh_news(self):
  for changes in [{'published_at':'5 Nov'},{'published_at':social.iso(NOW+dt.timedelta(hours=1))},{'editorial':{'decision':'pending'}},{'published_at':social.iso(NOW-dt.timedelta(days=2))}]:self.assertEqual(social.approved([record(**changes)],NOW),[])
 def test_related_background_does_not_replace_current_update(self):
  rows=[record('afixture1234',story_group='group'),record('afixture5678',title='Background: a longer story',story_group='group')]
  result=social.approved(rows,NOW);self.assertEqual(len(result),1);self.assertEqual(result[0]['id'],'afixture1234')
 def test_copy_limits_links_and_sensitive_hold(self):
  p=social.build([record(title='A very long title '*70,summary='An investigation has been announced.')],NOW)[0]
  self.assertTrue(p['review_required']);self.assertLessEqual(len(p['variants']['x']['text']),280);self.assertLessEqual(len(p['variants']['bluesky']['text']),300);self.assertTrue(p['variants']['x']['text'].endswith(p['url']));self.assertLessEqual(len(p['variants']['threads']['text']),500);self.assertLessEqual(len(p['variants']['instagram']['text']),2200)
 def test_missing_channels_and_disabled_targets_fail_before_network(self):
  with self.assertRaises(pub.PublishError):pub.binding('facebook',{'enabled':False})
  with self.assertRaises(pub.PublishError):pub.binding('facebook',{'enabled':True,'page_id':'https://evil'})
 def test_dry_reservation_is_idempotent_and_caps_daily_article_sends(self):
  q={'posts':[social.build([record(id='afixture'+str(i))],NOW)[0] for i in range(1000,1005)]};l={'entries':{}};c=configuration();first=pub.reserve(q,c,l,'facebook',NOW,[],'run1');self.assertEqual(len(first['items']),3);self.assertEqual(pub.reserve(q,c,l,'facebook',NOW,[],'run2')['items'],[])
 def test_sensitivity_requires_matching_content_approval(self):
  q={'posts':[social.build([record(summary='An allegation is being investigated.')],NOW)[0]]};p=q['posts'][0]
  self.assertEqual(pub.reserve(q,configuration(),{'entries':{}},'facebook',NOW,[],'run')['items'],[])
  self.assertEqual(len(pub.reserve(q,configuration(),{'entries':{}},'facebook',NOW,[p['content_hash']],'run')['items']),1)
 def test_timeout_is_unconfirmed_and_never_requeued(self):
  q={'posts':social.build([record()],NOW)[:1]};l={'entries':{}};c=configuration();plan=pub.reserve(q,c,l,'facebook',NOW,[],'run')
  def bad(*a,**k):raise TimeoutError()
  pub.send(plan,c,l,{'EAB_FACEBOOK_PAGE_TOKEN':'test-only'},bad);self.assertEqual(next(iter(l['entries'].values()))['state'],'unconfirmed');self.assertEqual(pub.reserve(q,c,l,'facebook',NOW,[],'again')['items'],[])
 def test_wrong_page_identity_never_writes(self):
  q={'posts':social.build([record()],NOW)[:1]};l={'entries':{}};c=configuration();plan=pub.reserve(q,c,l,'facebook',NOW,[],'run');calls=[]
  def fake(url,method='GET',**kw):calls.append(method);return {'id':'different','name':'Other brand'}
  pub.send(plan,c,l,{'EAB_FACEBOOK_PAGE_TOKEN':'test-only'},fake);self.assertEqual(calls,['GET']);self.assertEqual(next(iter(l['entries'].values()))['state'],'unconfirmed')
 def test_facebook_success_needs_matching_account_and_post_confirmation(self):
  q={'posts':social.build([record()],NOW)[:1]};l={'entries':{}};c=configuration();plan=pub.reserve(q,c,l,'facebook',NOW,[],'run');calls=[]
  def fake(url,method='GET',body=None,token=None):calls.append(method);return {'id':'12345','name':'East Anglia Brief'} if method=='GET' else {'id':'12345_post'}
  pub.send(plan,c,l,{'EAB_FACEBOOK_PAGE_TOKEN':'test-only'},fake);self.assertEqual(calls,['GET','POST']);self.assertEqual(next(iter(l['entries'].values()))['state'],'published')
 def test_mutated_approval_payload_is_rejected(self):
  p=social.build([record()],NOW)[0];p['summary']='Tampered';
  with self.assertRaises(pub.PublishError):pub.reserve({'posts':[p]},configuration(),{'entries':{}},'facebook',NOW,[],'run')
 def test_bluesky_identity_and_utf8_link_facets(self):
  q={'posts':social.build([record(title='Norwich café woodland plans')],NOW)[:1]};l={'entries':{}};c=configuration();plan=pub.reserve(q,c,l,'bluesky',NOW,[],'run');records=[]
  def fake(url,method='GET',body=None,token=None):
   if url.endswith('createSession'):return {'did':'did:plc:example','handle':'eastangliabrief.bsky.social','accessJwt':'test-only'}
   if 'getProfile' in url:return {'displayName':'East Anglia Brief'}
   records.append(body);return {'uri':'at://did:plc:example/app.bsky.feed.post/test'}
  pub.send(plan,c,l,{'EAB_BLUESKY_APP_PASSWORD':'test-only'},fake)
  rec=records[0]['record'];ix=rec['facets'][0]['index'];self.assertEqual(rec['text'].encode()[ix['byteStart']:ix['byteEnd']].decode(),q['posts'][0]['url']);self.assertEqual(next(iter(l['entries'].values()))['state'],'published')
 def test_send_rejects_changed_reserved_copy(self):
  q={'posts':social.build([record()],NOW)[:1]};l={'entries':{}};c=configuration();plan=pub.reserve(q,c,l,'facebook',NOW,[],'run');plan['items'][0]['post']['variants']['facebook']['text']='Changed after reservation'
  with self.assertRaises(pub.PublishError):pub.send(plan,c,l,{},lambda *a,**k:self.fail('Must not call API'))
 def test_xml_and_html_escape_publisher_text(self):
  import xml.etree.ElementTree as ET
  page=social.page('<script>bad</script>','https://eastangliabrief.co.uk/briefings/','<p>Body</p>');self.assertNotIn('<title><script>',page);self.assertIn('&lt;script&gt;',page)
 def test_weekly_issue_stays_in_current_london_week(self):
  before=record('afixtureold1',published_at='2026-11-29T12:00:00Z');posts=social.build([record(),before],NOW);weekly=next(p for p in posts if p['kind']=='weekly');self.assertEqual(weekly['article_ids'],['afixture1234']);self.assertIn('Week of 30 November',weekly['title'])
 def test_full_issue_build_and_card_render_are_repeatable(self):
  from PIL import Image
  import xml.etree.ElementTree as ET
  with tempfile.TemporaryDirectory() as temp:
   root=pathlib.Path(temp);records=[record()];posts=social.build(records,NOW);config=configuration();config['channels']['facebook']['enabled']=False;config['channels']['bluesky']['enabled']=False
   social.write(root,posts,records,NOW,config)
   for file in ['feed.xml','weekly.xml','sitemap.xml']:ET.parse(root/'briefings'/file)
   self.assertEqual(len(ET.parse(root/'briefings/weekly.xml').findall('./channel/item')),0)
   with Image.open(next((root/'social/cards').glob('*.png'))) as img:self.assertEqual(img.size,(1080,1080))
   first={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()};social.write(root,posts,records,NOW,config)
   self.assertEqual(first,{str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()})
if __name__=='__main__':unittest.main()
