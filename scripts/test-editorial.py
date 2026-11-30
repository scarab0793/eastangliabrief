import importlib.util,json,unittest
from pathlib import Path
from datetime import datetime,timezone
from copy import deepcopy
spec=importlib.util.spec_from_file_location("gate",Path(__file__).with_name("editorial_gate.py"))
g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
c=g.collector
config=g.read(g.ROOT/"data/collector-config.json");registry=g.read(g.ROOT/"data/sources.json");old=g.read(g.ROOT/"data/news.json")
now=datetime(2026,11,30,14,tzinfo=timezone.utc)
names={x["id"]:x["name"] for x in old["cities"]}
p=g.approved_provider(config,registry,"govuk-news")
url="https://www.gov.uk/government/news/fixture-flood-project"
title="Work begins on flood defences in Lowestoft"
lead="Construction has begun on flood defences in Lowestoft."
cid="12345678-1234-1234-1234-123456789abc"
def source():
    return {"base_path":"/government/news/fixture-flood-project","document_type":"news_story","locale":"en","title":title,"description":"Local infrastructure update.","first_published_at":"2026-11-30T10:00:00Z","content_id":cid,"links":{"organisations":[{"base_path":"/government/organisations/environment-agency","title":"Environment Agency"}]},"details":{"body":"<p>"+lead+"</p>"}}
class Net:
    def __init__(self,x=None):self.x=x or source()
    def json(self,url):return self.x
    def get(self,url):return {"Content-Type":"text/html"},("<h1>"+self.x["title"]+"</h1>"+self.x["details"]["body"]).encode()
def batch(draft=None,net=None):
    net=net or Net()
    if draft is None:
        e=g.source_evidence(Net(),url,p,config,names,now)
        draft=g.render(e,p,now)
    staged=deepcopy(old)
    next(x for x in staged["cities"] if x["id"]=="lowestoft")["items"].append(draft)
    report={"status":"ok","new_count":1,"published":[{"town":"lowestoft","id":draft["id"],"url":draft["url"]}]}
    return g.editorial_batch(old,staged,report,config,registry,net,now)
class Tests(unittest.TestCase):
    def test_positive(self):
        new,rep=batch();self.assertEqual(rep["approved"],1)
        i=next(i for x in new["cities"] for i in x["items"] if i.get("editorial"))
        self.assertEqual(i["editorial"]["decision"],"approved");self.assertNotEqual(i["title"],title)
    def test_policy(self):
        for text in ["adult entertainment","child abuse","torture","sexual offence","charged with theft","political party manifesto","unconfirmed","court hearing","fined"]:
            with self.subTest(text=text),self.assertRaises(g.Hold):g.claim(title,[lead],lead+" "+text,config,names)
    def test_false_location(self):
        with self.assertRaises(g.Hold):g.claim(title,["Construction has begun on flood defences in Ipswich."],lead,config,names)
    def test_future(self):
        with self.assertRaises(g.Hold):g.claim(title,["Construction may have begun on flood defences in Lowestoft."],lead,config,names)
    def test_unrelated_event(self):
        with self.assertRaises(g.Hold):g.claim(title,["Construction has begun on a hotel beside flood defences in Lowestoft."],lead,config,names)
    def test_wrong_date(self):
        x=source();x["first_published_at"]="2025-01-01T10:00:00Z"
        with self.assertRaises(g.Hold):g.source_evidence(Net(x),url,p,config,names,now)
    def test_withdrawn(self):
        x=source();x["withdrawn_notice"]={"explanation":"withdrawn"}
        with self.assertRaises(g.Hold):g.source_evidence(Net(x),url,p,config,names,now)
    def test_publisher(self):
        x=source();x["links"]["organisations"]=[]
        with self.assertRaises(g.Hold):g.source_evidence(Net(x),url,p,config,names,now)
    def test_draft_replaced(self):
        d=g.render(g.source_evidence(Net(),url,p,config,names,now),p,now)
        d["summary"]="Unverified political propaganda";new,r=batch(d)
        self.assertEqual(r["approved"],1);self.assertNotIn("Unverified political propaganda",json.dumps(new))
    def test_labels(self):
        d=g.render(g.source_evidence(Net(),url,p,config,names,now),p,now);d["paywall"]=True
        new,r=batch(d);self.assertEqual(r["approved"],0);self.assertEqual(new,old)
    def test_bad_link(self):
        d=g.render(g.source_evidence(Net(),url,p,config,names,now),p,now);d["sources"][0]["url"]="https://example.org/"
        new,r=batch(d);self.assertEqual(r["approved"],0);self.assertEqual(new,old)
    def test_hold_source(self):
        x=source();x["details"]["body"]+="<p>A court hearing took place.</p>"
        new,r=batch(net=Net(x));self.assertEqual(r["held"],1);self.assertEqual(new,old)
    def test_html_mismatch(self):
        class Wrong(Net):
            def get(self,url):return {"Content-Type":"text/html"},b"<h1>Different title</h1>"
        new,r=batch(net=Wrong());self.assertEqual(r["held"],1);self.assertEqual(new,old)
    def test_network_failure(self):
        class Broken(Net):
            def json(self,url):raise c.CollectorError("fixture network error")
        with self.assertRaises(c.CollectorError):batch(net=Broken())
    def test_manifest_tamper(self):
        new,r=batch();ob=g.encode(old);nb=g.encode(new);cb=g.encode(config);rb=g.encode(registry)
        r.update(base_news_sha256=g.digest(ob),approved_news_sha256=g.digest(nb),config_sha256=g.digest(cb),registry_sha256=g.digest(rb))
        self.assertEqual(g.verify_ready(ob,nb,r,cb,rb),1)
        with self.assertRaises(g.GateError):g.verify_ready(ob,nb+b" ",r,cb,rb)
        with self.assertRaises(g.GateError):g.verify_ready(ob,nb,r,cb+b" ",rb)
    def test_old_preserved(self):
        new,r=batch();c.validate_merge(old,new,1)
    def test_report_mismatch(self):
        with self.assertRaises(g.GateError):g.editorial_batch(old,old,{"status":"ok","new_count":1,"published":[]},config,registry,Net(),now)
if __name__=="__main__":unittest.main()
