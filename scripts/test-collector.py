import importlib.util,json,unittest
from pathlib import Path
from datetime import datetime,timezone
from copy import deepcopy
from unittest.mock import patch
spec=importlib.util.spec_from_file_location("collector",Path(__file__).with_name("collect-news.py"))
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
config=json.loads((c.ROOT/"data/collector-config.json").read_text())
registry=json.loads((c.ROOT/"data/sources.json").read_text())
old=json.loads((c.ROOT/"data/news.json").read_text())
now=datetime(2026,11,30,10,tzinfo=timezone.utc)
names={x["id"]:x["name"] for x in old["cities"]}
url="https://www.gov.uk/government/news/test-local-flood-project"
detail={"url":url,"title":"Work begins on flood defences in Lowestoft","description":"Work begins on flood defences in Lowestoft.","body":"Construction has begun.","date":"2026-11-30T08:00:00Z","publisher":"Environment Agency","content_id":"fixture-only"}
class Fake:
    def article(self,url): pass
class Tests(unittest.TestCase):
    def test_config(self): self.assertTrue(c.validate_config(config,registry))
    def test_licence(self):
        r=deepcopy(registry)
        next(s for s in r["sources"] if s["id"]=="govuk-news")["terms"]["checked_on"]=None
        with self.assertRaises(c.CollectorError):c.validate_config(config,r)
    def test_place(self): self.assertEqual(c.find_towns("King’s Lynn",config),["kings-lynn"])
    def test_fact(self):
        f,e=c.fact_template(detail["title"],detail["description"],detail["body"],config,detail["publisher"],names)
        self.assertIsNone(e);self.assertEqual(f["town"],"lowestoft");self.assertEqual(f["category"],"environment")
    def test_excluded(self):
        for body in ["child abuse","sexual offence","fatal accident","work cancelled"]:
            f,e=c.fact_template(detail["title"],detail["description"],body,config,detail["publisher"],names)
            self.assertIsNone(f)
    def test_ambiguous(self):
        f,e=c.fact_template("Work begins on flood defences in Lowestoft and Ipswich","","",config,"Environment Agency",names)
        self.assertIsNone(f)
    def test_future(self):
        f,e=c.fact_template("Work begins on flood defences in Lowestoft next year if approved","","",config,"Environment Agency",names)
        self.assertIsNone(f)
    def test_unrelated_host(self): self.assertFalse(c.news_link("https://example.com/government/news/test",config["providers"][0]))
    def test_corporate_fine_incident_not_court(self):
        title="Anglian Water fined £600,000 for Norfolk pollution"
        body="Anglian Water has been fined £600,000 following sewage pollution. Fish died in the River Yare on the outskirts of Norwich. Great Yarmouth magistrates heard the case. A children's canoeing event was diverted."
        f,e=c.fact_template(title,"",body,config,"Environment Agency",names)
        self.assertIsNone(e);self.assertEqual(f["town"],"norwich");self.assertEqual(f["event"],"corporate_environmental_fine")
        self.assertNotIn("canoe",f["summary"]);self.assertNotIn("Great Yarmouth",f["summary"])
    def test_corporate_fine_amount_unconfirmed(self):
        title="Anglian Water fined £600,000 for Norfolk pollution"
        body="Anglian Water has been fined £500,000. Sewage polluted a river near Norwich."
        self.assertIsNone(c.fact_template(title,"",body,config,"Environment Agency",names)[0])
    def test_corporate_fine_ambiguous(self):
        title="Anglian Water fined £600,000 for Norfolk pollution"
        body="Anglian Water has been fined £600,000. Sewage polluted a river near Norwich. A discharge polluted a river near Ipswich."
        self.assertIsNone(c.fact_template(title,"",body,config,"Environment Agency",names)[0])
    def test_end_to_end(self):
        with patch.object(c,"govuk_candidates",return_value=[{"url":url,"title":detail["title"],"description":detail["description"]}]),patch.object(c,"govuk_detail",return_value=(detail,None)):
            new,report=c.collect(config,registry,old,Fake(),now)
            snapshot,review=c.collect(config,registry,old,Fake(),now,discovery_only=True)
            self.assertEqual(snapshot,old);self.assertEqual(review["new_count"],0)
            self.assertEqual(review["review_queue"][0]["reason"],"owner_review_required")
            self.assertEqual(report["new_count"],1)
            c.validate_merge(old,new,1)
            again,report2=c.collect(config,registry,new,Fake(),now)
            self.assertEqual(report2["new_count"],0);self.assertEqual(again,new)
    def test_failure_preserves(self):
        with patch.object(c,"govuk_candidates",side_effect=c.CollectorError("fixture failure")):
            new,report=c.collect(config,registry,old,Fake(),now)
            self.assertEqual(new,old);self.assertEqual(report["status"],"failed")
    def test_article_failure_preserves(self):
        with patch.object(c,"govuk_candidates",return_value=[{"url":url,"title":detail["title"],"description":detail["description"]}]),patch.object(c,"govuk_detail",return_value=(detail,None)),patch.object(Fake,"article",side_effect=c.CollectorError("HTTP 503")):
            new,report=c.collect(config,registry,old,Fake(),now)
            self.assertEqual(new,old);self.assertEqual(report["status"],"failed")
if __name__=="__main__":unittest.main()
