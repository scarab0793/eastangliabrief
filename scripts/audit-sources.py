#!/usr/bin/env python3
"""Phase 04: bounded, robots-aware source metadata audit, never a news crawler."""
from __future__ import annotations
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET
from threading import Lock

ROOT=Path(__file__).resolve().parent.parent
AGENT="EastAngliaBriefSourceAudit/1.0 (+https://eastangliabrief.co.uk/)"
LIMIT=384*1024
TIMEOUT=8
ROBOT_LOCK=Lock()
ROBOTS={}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
OPENER=build_opener(NoRedirect())

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")

def valid_url(value):
    try:
        p=urlsplit(value)
        return p.scheme=="https" and bool(p.hostname) and "." in p.hostname and not p.username and not p.password and p.port in (None,443) and not re.fullmatch(r"[\d.]+",p.hostname) and not p.hostname.endswith((".localhost",".local",".internal"))
    except (ValueError,TypeError): return False

def validate(data):
    assert data["schema_version"]==1
    assert isinstance(data["policy"]["news_collection_enabled"],bool)
    assert isinstance(data["policy"]["automatic_publication"],bool)
    assert not data["policy"]["automatic_publication"] or data["policy"]["news_collection_enabled"]
    ids=[s["id"] for s in data["sources"]]
    assert len(ids)==len(set(ids)) and all(re.fullmatch(r"[a-z0-9-]+",x) for x in ids)
    towns={t["id"]:t for t in data["towns"]}
    assert len(towns)==28 and sum(t["active"] for t in towns.values())==28
    assert len(data["categories"])==14
    assert set(t["county"] for t in towns.values())=={"norfolk","suffolk"}
    seen=set()
    for s in data["sources"]:
        assert s["group"] in data["groups"] and s["name"] and valid_url(s["news_url"]) and valid_url(s["homepage"])
        assert s["news_url"] not in seen, "Duplicate exact destination"
        seen.add(s["news_url"])
        assert s["coverage"]["towns"] and set(s["coverage"]["towns"])<=set(towns)
        assert set(s["coverage"]["counties"])=={towns[t]["county"] for t in s["coverage"]["towns"]}
        assert s["categories"] and set(s["categories"])<=set(data["categories"])
        assert s["paywall"]["status"] in ("public_listing","unknown","possible_subscription")
        assert s["terms"]["status"] and s["terms"]["note"]
        assert s["terms"]["url"] is None or valid_url(s["terms"]["url"])
        assert isinstance(s["collection"]["news_enabled"],bool)
        if s["collection"]["news_enabled"]:
            assert data["policy"]["news_collection_enabled"] and s["collection"]["mode"]!="hold" and s["review"]["status"]!="needs_review"
            assert s["terms"]["status"]=="open_licence_with_exceptions" and s["terms"]["checked_on"]
            assert any(e["news_enabled"] for e in s["endpoints"])
        assert s["collection"]["mode"] in ("manual_review","discovery_only","service_only","hold")
        assert s["review"]["status"] in ("page_reviewed","identity_confirmed","needs_review")
        assert s["review"]["last_reviewed_on"]
        if s["review"]["status"]=="needs_review": assert s["review"]["last_verified_on"] is None
        else: assert s["review"]["last_verified_on"] and valid_url(s["review"]["evidence_url"])
        for e in s["endpoints"]:
            assert e["kind"] in ("rss","atom","api","embed","html")
            assert e["url"] is None or valid_url(e["url"])
            assert e["documentation_url"] is None or valid_url(e["documentation_url"])
            assert isinstance(e["news_enabled"],bool) and e["permission"]
            if e["news_enabled"]: assert s["collection"]["news_enabled"] and e["permission"]=="open_government_licence" and e["reviewed_on"]
    assert all(any(t in s["coverage"]["towns"] and s["group"]=="council"  for s in data["sources"]) for t in towns)
    return {"sources":len(ids),"towns":len(towns),"groups":dict(Counter(s["group"] for s in data["sources"]))}

def request(url, limit=LIMIT):
    if not valid_url(url): return (None,{},b"","invalid_url")
    try:
        with OPENER.open(Request(url,headers={"User-Agent":AGENT,"Accept":"text/html,application/rss+xml,application/atom+xml,application/json,text/plain,application/xml;q=0.8,*/*;q=0.1"}),timeout=TIMEOUT) as r:
            return (r.status,dict(r.headers.items()),r.read(limit),"")
    except HTTPError as e:
        return (e.code,dict(e.headers.items()),b"","http_error")
    except (URLError,TimeoutError,OSError,ValueError):
        return (None,{},b"","network_error")

def header(headers,key):
    return next((v for k,v in headers.items() if k.lower()==key.lower()),"")

def robot_state(url):
    p=urlsplit(url)
    origin=p.scheme+"://"+p.netloc
    # Fetch a single robots file per origin; avoid parallel requests to the same host.
    with ROBOT_LOCK:
        if origin not in ROBOTS:
            status,headers,body,error=request(origin+"/robots.txt",limit=128*1024)
            if status in (301,302,303,307,308):
                loc=urljoin(origin+"/robots.txt",header(headers,"Location"))
                if valid_url(loc) and urlsplit(loc).hostname.removeprefix("www.")==p.hostname.removeprefix("www."):
                    status,headers,body,error=request(loc,limit=128*1024)
            if status==404 or status==410:
                ROBOTS[origin]=(None,"no_robots_file")
            elif status==200 and ("text/plain" in header(headers,"Content-Type").lower() or re.search(br"(?im)^\s*(user-agent|disallow|allow)\s*:",body)):
                parser=RobotFileParser()
                parser.parse(body.decode("utf-8",errors="replace").splitlines())
                ROBOTS[origin]=(parser,"robots_read")
            else:
                ROBOTS[origin]=(None,"robots_unavailable")
        parser,state=ROBOTS[origin]
    if state=="robots_unavailable": return state
    if parser and not parser.can_fetch(AGENT,url): return "robots_disallowed"
    # Honour explicit crawl delays and request-rate policies by deferring to manual review.
    if parser and (parser.crawl_delay(AGENT) or parser.request_rate(AGENT)): return "robots_rate_limited"
    return "allowed"

class Metadata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title=[]
        self.in_title=False
        self.feed_links=[]
        self.terms_links=[]
        self.site_name=""
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="title": self.in_title=True
        if tag=="meta" and a.get("property")=="og:site_name": self.site_name=(a.get("content") or "")[:160]
        if tag=="link" and "alternate" in (a.get("rel") or "").lower().split() and any(x in (a.get("type") or "").lower() for x in ("rss","atom")):
            if a.get("href"): self.feed_links.append(a["href"])
        if tag=="a" and a.get("href") and re.search(r"(?i)(terms(?:-and-conditions|-of-use|-conditions)?|copyright|legal)(?:/|\.html?|$)",urlsplit(a["href"]).path): self.terms_links.append(a["href"])
    def handle_endtag(self,tag):
        if tag=="title": self.in_title=False
    def handle_data(self,data):
        if self.in_title: self.title.append(data)

def audit_url(url,kind="page"):
    result={"url":url,"checked_at":now(),"status":"not_checked","http_status":None,"final_url":None,"title":None,"discovered_rss":[],"discovered_terms":[]}
    if not valid_url(url):
        result["status"]="invalid_url"; return result
    initial_host=urlsplit(url).hostname.removeprefix("www.")
    for _ in range(4):
        state=robot_state(url)
        if state!="allowed":
            result["status"]=state;return result
        status,headers,body,error=request(url)
        result["http_status"]=status
        result["final_url"]=url
        if status in (301,302,303,307,308):
            target=urljoin(url,header(headers,"Location"))
            result["redirect_target"]=target
            if not valid_url(target) or urlsplit(target).hostname.removeprefix("www.")!=initial_host:
                result["status"]="redirect_review";return result
            url=target;continue
        if status!=200:
            result["status"]="network_error" if status is None else "restricted" if status in (401,403,429) else "not_found" if status in (404,410) else "http_error"
            return result
        ctype=header(headers,"Content-Type").lower()
        if kind in ("rss","atom"):
            try:
                if b"<!doctype" in body.lower() or b"<!entity" in body.lower(): raise ValueError()
                root=ET.fromstring(body)
                if root.tag not in ("rss","{http://www.w3.org/2005/Atom}feed","{http://www.w3.org/1999/02/22-rdf-syntax-ns#}RDF"): raise ValueError()
                result["status"]="feed_valid"
            except (ValueError,ET.ParseError): result["status"]="unexpected_feed_format"
            return result
        if kind=="api":
            try:
                value=json.loads(body)
                result["status"]="api_json_valid" if isinstance(value,(list,dict)) else "unexpected_api_format"
            except (UnicodeError,ValueError): result["status"]="unexpected_api_format"
            return result
        if "html" not in ctype and b"<html" not in body.lower():
            result["status"]="unexpected_content";return result
        try:
            m=Metadata();m.feed(body.decode("utf-8",errors="replace"))
            title=" ".join("".join(m.title).split())[:200]
            result["title"]=title or m.site_name or None
            if re.search(r"(?i)(access denied|just a moment|forbidden|captcha|verify you are human|attention required|domain for sale|casino|gamstop|betting|page not found|404 not found)",title):
                result["status"]="restricted_or_error_page";return result
            for key,values in (("discovered_rss",m.feed_links),("discovered_terms",m.terms_links)):
                result[key]=list(dict.fromkeys(x for v in values if valid_url(x:=urljoin(url,v))))[:10]
            result["status"]="reachable" if result["title"] else "reachable_title_missing"
        except (ValueError,TypeError): result["status"]="metadata_error"
        return result
    result["status"]="redirect_loop";return result

def audit_source(s):
    # The BBC and local publishers are not authorised for automated article extraction.
    # Metadata-only link audits still obey robots; no news text is read into the report.
    check=audit_url(s["news_url"])
    eps=[]
    for e in s["endpoints"]:
        if e["url"] and e["kind"] in ("rss","atom","api") and e["permission"] in ("open_government_licence","existing_service_only"):
            ep=audit_url(e["url"],e["kind"])
        else: ep={"url":e["url"],"checked_at":None,"status":"not_checked_permission_or_parameters"}
        ep["kind"]=e["kind"];eps.append(ep)
    return {"source_id":s["id"],"page":check,"endpoints":eps,"automation_allowed":False}

def audit(data):
    # Group by hostname to avoid multiple concurrent requests to the same publisher.
    grouped={}
    for s in data["sources"]: grouped.setdefault(urlsplit(s["news_url"]).hostname,[]).append(s)
    def one_group(items): return [audit_source(s) for s in items]
    with ThreadPoolExecutor(max_workers=10) as ex:
        records=[x for batch in ex.map(one_group,grouped.values()) for x in batch]
    order={s["id"]:i for i,s in enumerate(data["sources"])}
    records.sort(key=lambda x:order[x["source_id"]])
    return {"schema_version":1,"registry_edition":data["edition"],"generated_at":now(),"records":records,"counts":dict(Counter(r["page"]["status"] for r in records)),"note":"Reachability and RSS discovery are technical checks only, never licence, editorial approval, article access or feed freshness."}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--validate-only",action="store_true")
    ap.add_argument("--output",type=Path,default=ROOT/"data/source-checks.json")
    args=ap.parse_args()
    data=json.loads((ROOT/"data/sources.json").read_text())
    print(json.dumps(validate(data),sort_keys=True))
    if args.validate_only:return
    result=audit(data)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=args.output.parent,delete=False) as f:
        json.dump(result,f,indent=2,ensure_ascii=False);f.write("\n");tmp=Path(f.name)
    tmp.replace(args.output)
    print(json.dumps({"source_checks":result["counts"],"total":len(result["records"]),"endpoint_checks":dict(Counter(e["status"] for r in result["records"] for e in r["endpoints"]))},sort_keys=True))
if __name__=="__main__":main()
