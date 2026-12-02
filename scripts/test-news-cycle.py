import copy,datetime as dt,unittest
from news_cycle import operation_status
N=dt.datetime(2026,12,2,16,tzinfo=dt.timezone.utc);news={'cities':[{'items':[{'id':'old'}]}],'collector_last_publication':'2026-11-30T12:00:00Z'}
class Tests(unittest.TestCase):
 def test_source_check_is_not_claimed_as_new_publication(self):
  s=operation_status(N,news,news,{'providers':{'bbc':{'status':'ok'}},'review_count':48},{},{})
  self.assertEqual(s['new_count'],0);self.assertEqual(s['last_publication_at'],'2026-11-30T12:00:00Z');self.assertEqual(s['awaiting_review'],48)
 def test_total_source_failure_does_not_advance_success_clock(self):
  s=operation_status(N,news,news,{'providers':{'bbc':{'status':'unavailable'}}},{'collection':'failed'},{'last_successful_cycle':'2026-12-01T12:00:00Z'})
  self.assertEqual(s['cycle_status'],'failed');self.assertEqual(s['last_successful_cycle'],'2026-12-01T12:00:00Z')
 def test_actual_new_articles_are_counted_and_errors_remain_visible(self):
  after=copy.deepcopy(news);after['cities'][0]['items'].append({'id':'new'})
  s=operation_status(N,news,after,{'providers':{'bbc':{'status':'ok'}}},{'national':'unavailable'},{})
  self.assertEqual(s['new_count'],1);self.assertEqual(s['published_ids'],['new']);self.assertEqual(s['cycle_status'],'partial')
if __name__=='__main__':unittest.main()
