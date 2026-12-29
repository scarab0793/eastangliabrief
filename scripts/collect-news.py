#!/usr/bin/env python3
"""East Anglia Brief: permission-gated, bounded official-news collection.

No article text, pictures, or raw feed bodies are persisted. Uncertain stories go
to a metadata-only review report. Network failures never replace the news file.
"""
from __future__ import annotations
import argparse
from categories import classify, validate_article, validate_archive
from archive_identity import ArchiveIdentity
from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit, urljoin, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
UTC = timezone.utc
AGENT = "EastAngliaBriefNewsCollector/1.0 (+https://eastangliabrief.co.uk/)"
HOSTS = {"www.gov.uk", "www.england.nhs.uk"}
MAX_BYTES = 3_000_000
TIMEOUT = 12
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
NEWS_TYPES = {"news_story", "press_release"}
# Conservative publication gate: ambiguous or sensitive material never auto-publishes.
EXCLUDED = re.compile(r"\b(?:porn\w*|sexual|sex offender\w*|rape\w*|paedophil\w*|pedophil\w*|grooming|child abuse|child cruelty|child exploitation|indecent|obscene|adult entertainment|casino|gambling|gamstop|murder\w*|manslaughter|dismember\w*|torture\w*)\b", re.I)
REVIEW = re.compile(r"\b(?:arrest\w*|charged|prosecut\w*|convict\w*|sentenc\w*|court|inquest|alleg\w*|suspect\w*|assault\w*|victim\w*|fatal\w*|death\w*|died|injur\w*|attack\w*|crime|criminal\w*|fraud\w*|police investigation|missing person|abuse|strike action|election\w*|referendum|political party|party political|clinical|vaccin\w*|medication|dosage|patient\w*|cancer|diagnos\w*|outbreak|case stud\w*|copyright holder|third.party copyright|all rights reserved)\b", re.I)
TOPICS = [
 ("environment", "coastal erosion", r"\b(?:coastal erosion|coastal change|coast(?:al)? defences?)\b"),
 ("environment", "flood protection", r"\b(?:flood defences?|flood protection|flood resilience|flood alleviation|flood schemes?)\b"),
 ("environment", "nature restoration", r"\b(?:nature restoration|nature recovery|habitat restoration|wetland\w*|wildlife habitat\w*|chalk streams?|biodiversity)\b"),
 ("environment", "water quality", r"\b(?:water quality|river restoration|river clean.up|waterway clean.up)\b"),
 ("travel", "rail infrastructure", r"\b(?:railway|rail infrastructure|rail station|train station|rail service)\b"),
 ("travel", "road infrastructure", r"\b(?:roadworks|road works|road improvements?|road schemes?|road safety|road upgrades?|junction improvements?|road bridge\w*)\b"),
 ("travel", "walking and cycling routes", r"\b(?:cycle route\w*|cycleways?|active travel|walking and cycling|cycle lanes?)\b"),
 ("travel", "bus services", r"\b(?:bus service\w*|bus route\w*|bus network\w*|bus station)\b"),
 ("education", "school facilities", r"\b(?:school buildings?|school facilities|new school|school expansion|primary school|secondary school)\b"),
 ("education", "skills and training", r"\b(?:apprenticeship\w*|skills training|training facilities|skills centre)\b"),
 ("health", "hospital infrastructure", r"\b(?:new hospital\w*|hospital building\w*|hospital rebuild\w*|hospital construction|hospital development)\b"),
 ("property", "housing development", r"\b(?:housing development|affordable homes?|new homes?|housing scheme\w*|housing project\w*)\b"),
 ("community", "town centre regeneration", r"\b(?:town centre regeneration|town centre improvement\w*|regeneration project\w*|high street regeneration)\b"),
 ("community", "community facilities", r"\b(?:community centre\w*|community hub\w*|community facilities|community projects?)\b"),
 ("community", "heritage conservation", r"\b(?:heritage conservation|historic building\w*|heritage restoration|heritage project\w*|listed building\w*)\b"),
 ("business", "broadband infrastructure", r"\b(?:broadband|full.fibre|gigabit connectivity|fibre network)\b"),
 ("business", "business support", r"\b(?:business support|support for businesses|business grants?|business funding)\b"),
 ("events", "arts and culture", r"\b(?:arts centre\w*|cultural centre\w*|cultural venue\w*|museum\w*|theatre\w*)\b"),
]
# Each event describes exactly a supported action, not a forecast or inferred impact.
EVENTS = [
 ("consultation_open", "Consultation opened", r"\b(?:consultation (?:has |is )?(?:open(?:ed|s)?|launch(?:ed|es))|(?:launch(?:ed|es)|open(?:ed|s)) (?:a |the )?(?:public )?consultation|seek(?:s|ing)? views|have your say)\b", "is seeking views on"),
 ("funding_awarded", "Funding awarded", r"\b(?:funding|grant\w*)\b.{0,55}\b(?:awarded|allocated|secured|approved)\b|\b(?:awards?|allocated|secured|receives?|approved)\b.{0,55}\b(?:funding|grant\w*)\b", "reports that funding has been awarded for"),
 ("funding_announced", "Funding announcement", r"\b(?:new funding|funding boost|new investment|funding announcement|announces? (?:new )?(?:funding|investment)|investment announcement)\b", "has announced funding-related plans for"),
 ("work_started", "Work begins", r"\b(?:work(?:s)? (?:has |have )?(?:begun|started|starts?|begins?)|construction (?:has |have )?(?:begun|started|starts?|begins?)|(?:starts?|begins?) (?:construction|work))\b", "reports that work has started on"),
 ("work_completed", "Work completed", r"\b(?:work(?:s)? (?:has |have )?(?:finished|been completed|completed)|construction (?:has |have )?(?:finished|been completed|completed)|completion of (?:work|construction))\b", "reports completion of work on"),
 ("opening", "Opening announced", r"\b(?:opens?|opened|reopens?|reopened)\b", "reports an opening connected with"),
 ("proposal", "Plans outlined", r"\b(?:plans? (?:for|to)|proposals? (?:for|to)|(?:proposed|planned) (?:new |improved )?)\b", "has outlined proposals concerning"),
 ("launch", "Project launched", r"\b(?:launch(?:es|ed)|project (?:starts?|begins?))\b", "reports the launch of a project concerning"),
]
UNCONFIRMED = re.compile(r"\b(?:could|may|might|if approved|subject to|set to|due to|expected to|will|would|proposed|planned|plans? to|seeks? to|bid for|application for)\b",re.I)
FOREIGN = re.compile(r"\b(?:Connecticut|Norfolk,? Virginia|Norfolk County,? Massachusetts|Suffolk County,? New York|Norwich,? Vermont|Norwich,? Ontario|Ipswich,? (?:Queensland|Massachusetts)|New South Wales|Australia|United States|USA)\b", re.I)

class CollectorError(Exception): pass
class ArticleUnavailable(CollectorError): pass
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.parts=[]; self.ignore=0
    def handle_starttag(self, tag, attrs):
        if tag in {"script","style","noscript","figure","blockquote"}: self.ignore+=1
        elif tag in {"p","li","br","div","h1","h2","h3"}: self.parts.append(" ")
    def handle_endtag(self, tag):
        if tag in {"script","style","noscript","figure","blockquote"}: self.ignore=max(0,self.ignore-1)
        elif tag in {"p","li","div","h1","h2","h3"}: self.parts.append(" ")
    def handle_data(self, data):
        if not self.ignore: self.parts.append(data)

def plain(s):
    p=Text();p.feed(str(s or ""));return " ".join("".join(p.parts).split())

def iso(t): return t.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00","Z")
def parse_date(s):
    if not isinstance(s,str) or not s.strip(): return None
    try: d=datetime.fromisoformat(s.replace("Z","+00:00"))
    except ValueError:
        try: d=parsedate_to_datetime(s)
        except (TypeError,ValueError,OverflowError): return None
    return d.astimezone(UTC) if d.tzinfo else None

def normal(s):
    return str(s or "").replace("\u2019","'").replace("\u2018","'").replace("\u2013","-").replace("\u2014","-")
def canonical(url):
    try:
        p=urlsplit(url)
        if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443): return None
        return "https://"+p.hostname.lower()+p.path.rstrip("/")
    except (ValueError,TypeError): return None
def allowed(url,host=None):
    c=canonical(url)
    return bool(c and urlsplit(c).hostname in HOSTS and (host is None or urlsplit(c).hostname==host))
def news_link(url,provider):
    c=canonical(url)
    if not allowed(c): return None
    p=urlsplit(c)
    if provider["kind"]=="govuk_search":
        if p.hostname!="www.gov.uk" or not re.fullmatch(r"/government/news/[a-z0-9-]+",p.path):return None
    else:
        if p.hostname!=provider.get("allowed_host") or not re.fullmatch(r"/east-of-england/\d{4}/\d{2}/\d{2}/[a-z0-9-]+",p.path):return None
    return c

class Network:
    def __init__(self):
        self.opener=build_opener(NoRedirect());self.robots={};self.last=0.0;self.requests=0
    def raw(self,url,limit=MAX_BYTES,method="GET"):
        if not allowed(url):raise CollectorError("unapproved host")
        wait=.25-(time.monotonic()-self.last)
        if wait>0:time.sleep(wait)
        self.last=time.monotonic();self.requests+=1
        try:
            req=Request(url,headers={"User-Agent":AGENT,"Accept":"application/json, application/rss+xml, application/atom+xml, text/xml, text/html, text/plain;q=0.8","Accept-Encoding":"identity"},method=method)
            with self.opener.open(req,timeout=TIMEOUT) as res:
                body=res.read(limit+1)
                if len(body)>limit:raise CollectorError("response exceeds byte limit")
                return res.status,res.headers,body
        except HTTPError as e:
            return e.code,e.headers,b""
        except (URLError,TimeoutError,OSError) as e:
            raise CollectorError("network error: "+type(e).__name__) from e
    def robots_ok(self,url):
        p=urlsplit(url);host=p.hostname
        if host not in self.robots:
            st,h,b=self.raw("https://"+host+"/robots.txt",128000)
            if st==404 or st==410:self.robots[host]=None
            elif st==200 and ("text/plain" in h.get("Content-Type","").lower() or re.search(br"(?im)^\s*user-agent\s*:",b)):
                rp=RobotFileParser();rp.parse(b.decode("utf-8","replace").splitlines());self.robots[host]=rp
            else:raise CollectorError("robots.txt not verifiable (HTTP "+str(st)+")")
        rp=self.robots[host]
        if rp and (not rp.can_fetch(AGENT,url) or rp.crawl_delay(AGENT) or rp.request_rate(AGENT)):
            raise CollectorError("robots or rate policy restricts request")
    def get(self,url,limit=MAX_BYTES,method="GET"):
        self.robots_ok(url)
        st,h,b=self.raw(url,limit,method)
        if st in (301,302,303,307,308):
            # Never follow unapproved redirects; redirect targets need explicit review.
            raise ArticleUnavailable("redirect: "+str(st))
        if st in (404,410):raise ArticleUnavailable("article/endpoint unavailable: "+str(st))
        if st!=200:raise CollectorError("HTTP "+str(st))
        return h,b
    def json(self,url):
        h,b=self.get(url)
        if "json" not in h.get("Content-Type","").lower():raise CollectorError("expected JSON")
        try:return json.loads(b)
        except (ValueError,UnicodeError) as e:raise CollectorError("invalid JSON") from e
    def article(self,url):
        # HEAD is enough for HTTP reachability; GET only if HEAD is unsupported.
        self.robots_ok(url)
        st,h,b=self.raw(url,0,method="HEAD")
        if st==405 or st==501:
            # Bounded GET; stop on redirects, denial or too-large body.
            h,b=self.get(url,MAX_BYTES)
        elif st in (404,410,301,302,303,307,308):raise ArticleUnavailable("source article missing or redirected: "+str(st))
        elif st!=200:raise CollectorError("source article check failed HTTP "+str(st))
        if "html" not in h.get("Content-Type","").lower():raise ArticleUnavailable("unexpected article content type")

def validate_config(config,registry):
    if config.get("schema_version")!=1 or not config.get("enabled"):raise CollectorError("collector disabled or unsupported config")
    active={t["id"] for t in registry["towns"] if t["active"]}
    if set(config["regions"])!=active:raise CollectorError("active towns do not match registry")
    if config.get("licence")!=OGL or config["policy"].get("ai_enabled") is not False:raise CollectorError("unsupported licence or AI setting")
    if not 1<=config["lookback_days"]<=14 or not 1<=config["initial_lookback_days"]<=30:raise CollectorError("invalid lookback")
    if not 1<=config["max_candidates"]<=100 or not 1<=config["max_new_per_run"]<=50:raise CollectorError("invalid limits")
    sources={s["id"]:s for s in registry["sources"]}
    seen=set();enabled=[]
    for p in config["providers"]:
        if p["id"] in seen or p["id"] not in sources:raise CollectorError("unknown or duplicate provider")
        seen.add(p["id"])
        if p["licence"]!="OGL-3.0" or not allowed(p["endpoint"]) or not p.get("reviewed_on"):raise CollectorError("provider permission gate")
        s=sources[p["id"]]
        if p["enabled"]:
            if s["collection"]["mode"]=="hold" or s["review"]["status"]=="needs_review":raise CollectorError("held source enabled")
            if s["terms"]["status"]!="open_licence_with_exceptions" or s["terms"].get("checked_on")!=p["reviewed_on"]:raise CollectorError("licence unverified")
            if not s["collection"].get("news_enabled") or not any(e.get("news_enabled") and e.get("url")==p["endpoint"] and e.get("permission")=="open_government_licence" for e in s["endpoints"]):raise CollectorError("registry endpoint not explicitly approved")
            enabled.append(p)
    if not enabled:raise CollectorError("no enabled providers")
    if {s["id"] for s in sources.values() if s["collection"].get("news_enabled")}!={p["id"] for p in enabled}:raise CollectorError("registry and collector allowlist differ")
    return enabled

def find_towns(text,config):
    text=normal(text)
    return [id for id,aliases in config["regions"].items() if any(re.search(r"(?<![\w-])"+re.escape(normal(a))+r"(?![\w-])",text,re.I) for a in aliases)]
def get_event(text):
    for id,title,pattern,verb in EVENTS:
        if re.search(pattern,text,re.I):
            if id in {"work_started","work_completed","opening","funding_awarded","launch","consultation_open"} and UNCONFIRMED.search(text):continue
            return id,title,verb
    return None
def get_topic(text):
    found=[(cat,label) for cat,label,pat in TOPICS if re.search(pat,text,re.I)]
    return found[0] if len(found)==1 else None

def corporate_environmental_fine(title,body,publisher,config,city_names):
    # Only a completed corporate fine reported by the regulator itself. No
    # personal names, individual allegations, appeal predictions or copied text.
    if publisher.lower()!="environment agency":return None
    match=re.fullmatch(r"(Anglian Water(?: Services(?: Ltd| Limited)?)?|Essex (?:and|&) Suffolk Water) (?:has been )?fined (£[\d,]+) for (?:[A-Za-z -]{0,60} )?pollution",normal(title).strip(),re.I)
    if not match:return None
    company,amount=match.groups()
    lead=normal(body)[:2400]
    if not re.search(re.escape(company)+r"\s+(?:has been|was)\s+fined\s+"+re.escape(amount)+r"(?![\d,])",lead,re.I):return None
    if re.search(r"\b(?:appeal(?:ed|s|ing)?|alleged|pending|sexual|fatal|human death|injur\w*)\b",lead,re.I):return None
    towns=set()
    # An incident-location sentence must connect the local place to water
    # pollution. Court location and unrelated past incidents are not evidence.
    for sentence in re.split(r"(?<=[.!?])\s+",lead):
        if not re.search(r"\b(?:pollution|sewage|discharge|river|waterway)\b",sentence,re.I):continue
        if not re.search(r"\b(?:fined|poured?|pour|pollut\w*|discharg\w*|died|killed|spill\w*|overflow\w*)\b",sentence,re.I):continue
        if re.search(r"\b(?:court|magistrate\w*|hearing|prosecut\w*|previous|earlier|elsewhere)\b",sentence,re.I):continue
        for town,aliases in config["regions"].items():
            if any(re.search(r"\b(?:in|near|outside|on the outskirts of|close to|at)\s+(?:the\s+)?"+re.escape(normal(alias))+r"(?!\w)",sentence,re.I) for alias in aliases):
                towns.add(town)
    if len(towns)!=1:return None
    town=next(iter(towns))
    name=city_names[town]
    return {"town":town,"title":f"{name}: {amount} pollution fine for {company}","summary":f"The Environment Agency reports that {company} has been fined {amount} over water pollution in the {name} area.","category":"environment","event":"corporate_environmental_fine","topic":"water pollution"}

def fact_template(title,description,body,config,publisher,city_names):
    # Locality, event and subject must coexist in a single short factual clause
    # in the title or description. Body is used for safety/rights checks only.
    all_text=normal(" ".join([title,description,body]))
    if EXCLUDED.search(all_text):return None,"excluded_topic"
    if re.search(r"\b(?:not approved|not awarded|no funding|no plans|cancelled|canceled|withdrawn|delayed|rejected|refused|postponed|closed permanently|not going ahead)\b",all_text,re.I):return None,"negated_or_changed_event"
    if FOREIGN.search(all_text):return None,"ambiguous_geography"
    fine=corporate_environmental_fine(title,body,publisher,config,city_names)
    if fine:return fine,None
    if REVIEW.search(all_text):return None,"sensitive_or_complex"
    primary=find_towns(title,config)
    if len(primary)>1:return None,"multi_town_review"
    # If a national release simply mentions a town elsewhere, do not assign it.
    clauses=[normal(title)]+re.split(r"(?<=[.!?])\s+",normal(description))
    if primary or re.search(r"\b(?:Norfolk|Suffolk|East Anglia)\b",title,re.I):
        clauses+=re.split(r"(?<=[.!?])\s+",normal(body)[:1600])[:4]
    for clause in clauses:
        if len(clause)>450:continue
        towns=find_towns(clause,config)
        if len(towns)!=1 or (primary and primary!=towns):continue
        town=towns[0]
        # Explicit place or title containing the place; reject incidental mentions.
        if not any(re.search(r"\b(?:in|at|for|near|across|around|to|of)\s+(?:the\s+)?"+re.escape(normal(alias))+r"(?!\w)",clause,re.I) for alias in config["regions"][town]):
            continue
        # A clause with other named local towns is ambiguous; county-wide totals
        # or national totals are not presented as local awards.
        if re.search(r"\b(?:nationwide|across England|across the UK|national programme|among \d+|one of \d+|including)\b",clause,re.I):continue
        topic,event=get_topic(clause),get_event(clause)
        if not topic or not event:continue
        cat,label=topic;event_id,event_title,verb=event
        name=city_names[town]
        title_out=f"{name}: {event_title} — {label}"
        summary=f"{publisher} {verb} {label} in the {name} area."
        # Only include an amount explicitly tied to this local subject in the same
        # source clause, never assign a national total to a local authority.
        amounts=[] # Never infer local monetary allocations.
        if len(amounts)==1 and event_id=="funding_awarded" and re.search(r"\b(?:local|in|at|for)\b",clause,re.I) and not re.search(r"\b(?:total|share|across|national|region|including|up to|part of|million across)\b",clause,re.I):
            # Report amount as stated in release, not an inferred per-town split.
            summary+=f" The release cites {amounts[0]} in connection with the announcement."
        return {"town":town,"title":title_out,"summary":summary,"category":cat,"event":event_id,"topic":label},None
    return None,"no_unambiguous_fact_template"

def govuk_candidates(net,p,config,since):
    out={}
    # Query each town separately. First-publication dates are checked using the
    # Content API, never the search index's last-update timestamp alone.
    for town,aliases in list(config["regions"].items())+[("norfolk",["Norfolk"]),("suffolk",["Suffolk"])]:
        for term in aliases:
            q=urlencode({"q":term,"count":20,"filter_organisations":p["approved_organisations"],"order":"-public_timestamp","filter_content_store_document_type":["news_story","press_release"],"filter_public_timestamp":"from:"+since.date().isoformat(),"fields":["title","description","link","public_timestamp","content_store_document_type"]},doseq=True)
            result=net.json(p["endpoint"]+"?"+q)
            if not isinstance(result,dict) or not isinstance(result.get("results"),list):raise CollectorError("search response schema changed")
            for item in result["results"]:
                if not isinstance(item,dict):raise CollectorError("invalid search result")
                link=item.get("link")
                if not isinstance(link,str) or not link.startswith("/government/news/"):continue
                url=news_link("https://www.gov.uk"+link,p)
                if url:out[url]={"url":url,"title":plain(item.get("title")),"description":plain(item.get("description")),"index_date":item.get("public_timestamp"),"provider":p["id"]}
    return list(out.values())

def rss_candidates(net,p,config,since):
    h,body=net.get(p["endpoint"])
    if b"<!doctype" in body.lower() or b"<!entity" in body.lower():raise CollectorError("unsafe XML")
    try:root=ET.fromstring(body)
    except ET.ParseError as e:raise CollectorError("invalid RSS/Atom") from e
    if root.tag!="rss":raise CollectorError("expected RSS channel")
    channel=root.find("channel")
    if channel is None:raise CollectorError("RSS channel missing")
    out=[]
    for node in channel.findall("item"):
        url=news_link(node.findtext("link"),p)
        if not url:continue
        date=parse_date(node.findtext("pubDate"))
        if not date or date<since:continue
        # Full feed text inspected in memory only, not stored or copied.
        out.append({"url":url,"title":plain(node.findtext("title")),"description":plain(node.findtext("description")),"body":plain(node.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or node.findtext("description")),"date":iso(date),"provider":p["id"]})
    return out,len(channel.findall("item"))

def govuk_detail(net,c,p):
    path=urlsplit(c["url"]).path
    x=net.json("https://www.gov.uk/api/content"+path)
    if not isinstance(x,dict) or x.get("document_type") not in NEWS_TYPES or x.get("base_path")!=path or x.get("withdrawn_notice") or x.get("locale","en")!="en" or x.get("details",{}).get("political"):
        return None,"not_live_news"
    orgs=x.get("links",{}).get("organisations",[])
    allowed_orgs=set(p["approved_organisations"])
    valid=[o for o in orgs if isinstance(o,dict) and str(o.get("base_path","")).rstrip("/").rsplit("/",1)[-1] in allowed_orgs]
    if not valid:return None,"publisher_not_approved"
    publisher=plain(valid[0].get("title"))
    if not publisher or len(publisher)>150:return None,"publisher_unverified"
    body=plain(x.get("details",{}).get("body"))
    if not body or not x.get("title"):return None,"missing_article_content"
    if re.search(r"\b(?:third.party copyright|copyright holder|all rights reserved|not covered by the Open Government Licence)\b",body,re.I):return None,"rights_review_required"
    return {"url":c["url"],"title":plain(x["title"]),"description":plain(x.get("description")),"body":body,"date":x.get("first_published_at"),"publisher":publisher,"content_id":x.get("content_id") or ""},None

def fingerprint(text):
    return set(re.findall(r"[a-z0-9]+",normal(text).lower()))-{"a","an","the","of","in","for","on","and","to","is","has","will","with","by","at","from","new"}
def similar(a,b):
    a,b=fingerprint(a),fingerprint(b)
    return bool(len(a)>=5 and len(b)>=5 and len(a&b)/len(a|b)>=.75)
def legacy_date(item,ref):
    d=parse_date(item.get("published_at"))
    if d:return d
    m=re.fullmatch(r"(\d{1,2})\s+([A-Z][a-z]{2})",str(item.get("when","")))
    if m and m[2] in MONTHS:
        try:
            d=datetime(ref.year,MONTHS.index(m[2])+1,int(m[1]),tzinfo=UTC)
            return d.replace(year=ref.year-1) if d>ref+timedelta(days=2) else d
        except ValueError:pass
    return datetime.min.replace(tzinfo=UTC)

def new_item(facts,detail,p,dt,now):
    url=detail["url"];publisher=detail["publisher"];id="g"+hashlib.sha256(url.encode()).hexdigest()[:23]
    label=publisher+(" (GOV.UK)" if p["kind"]=="govuk_search" else "")
    source_label="Original official release — "+label
    attribution="Contains public sector information licensed under the Open Government Licence v3.0."
    if p["kind"]=="rss":attribution+=" "+p["attribution"]+"."
    return {"id":id,"when":f"{dt.day} {MONTHS[dt.month-1]}","published_at":iso(dt),"site_published_at":iso(now),"collected_at":iso(now),"title":facts["title"],"summary":facts["summary"],"body":f"The official notice was first published on {dt.day} {MONTHS[dt.month-1]} {dt.year}. For the full announcement, its scope and any conditions, follow the original source below.","source":label,"url":url,"official":True,"paywall":False,"category":facts["category"],"categories":classify(facts["category"],facts["topic"]),"category_classification":"verified_subject_v1","sources":[{"label":source_label,"url":url},{"label":"Open Government Licence v3.0","url":OGL}],"attribution":attribution,"collector":{"provider_id":p["id"],"content_id":detail.get("content_id",""),"method":"verified_fact_template_v1","event":facts["event"],"topic":facts["topic"],"source_checked_at":iso(now)}}

def validate_new(item,dt,now,p,config):
    validate_article(item)
    if not news_link(item["url"],p) or not item["official"] or item["paywall"] or "image" in item:raise CollectorError("publication validation: source")
    if not item["title"] or len(item["title"])>170 or not 20<=len(item["summary"])<=350 or EXCLUDED.search(item["title"]+" "+item["summary"]):raise CollectorError("publication validation: text")
    if not now-timedelta(days=config["initial_lookback_days"])<=dt<=now+timedelta(minutes=5):raise CollectorError("publication validation: date")
    if not item["sources"] or item["sources"][0]["url"]!=item["url"] or item["sources"][1]["url"]!=OGL:raise CollectorError("publication validation: attribution")

def validate_merge(old,new,added):
    validate_archive(new)
    if [c["id"] for c in old["cities"]]!=[c["id"] for c in new["cities"]]:raise CollectorError("city routes changed")
    before={c["id"]:c for c in old["cities"]}
    for city in new["cities"]:
        original=before[city["id"]]
        if {k:v for k,v in original.items() if k!="items"}!={k:v for k,v in city.items() if k!="items"}:raise CollectorError("city metadata changed")
        existing={i["id"]:i for i in city["items"]}
        if len(existing)!=len(city["items"]):raise CollectorError("duplicate IDs")
        if any(existing.get(i["id"])!=i for i in original["items"]):raise CollectorError("existing article altered or removed")
    if sum(len(c["items"]) for c in new["cities"])-sum(len(c["items"]) for c in old["cities"])!=added:raise CollectorError("unexpected publication count")

def collect(config,registry,old,net,now,initial=False,probe=False,*,discovery_only=False):
    providers=validate_config(config,registry)
    city_names={c["id"]:c["name"] for c in old["cities"]}
    if set(city_names)!=set(config["regions"]):raise CollectorError("news routes mismatch")
    since=now-timedelta(days=config["initial_lookback_days"] if initial else config["lookback_days"])
    report={"schema_version":1,"checked_at":iso(now),"status":"ok","providers":{},"review_queue":[],"reasons":{},"published":[],"new_count":0,"ai_calls":0}
    history=ArchiveIdentity()
    all_existing=[i for c in old["cities"] for i in c["items"]]
    urls={canonical(i.get("url")) for i in all_existing}
    ids={i["id"] for i in all_existing};content_ids={i.get("collector",{}).get("content_id") for i in all_existing}-{None,""}
    known=[i.get("title","") for i in all_existing]
    result=deepcopy(old);reasons=Counter();candidates=[]
    for p in providers:
        try:
            if p["kind"]=="govuk_search":items=govuk_candidates(net,p,config,since);count=len(items)
            elif p["kind"]=="rss":items,count=rss_candidates(net,p,config,since)
            else:raise CollectorError("unsupported provider")
            report["providers"][p["id"]]={"status":"ok","discovered":count,"recent_candidates":len(items)}
            candidates.extend((c,p) for c in items)
        except CollectorError as e:
            report["providers"][p["id"]]={"status":"error","reason":str(e)}
            report["status"]="failed"
    if probe:
        for p in config["providers"]:
            if p.get("probe") and not p["enabled"]:
                try:
                    if p["kind"]!="rss":continue
                    items,count=rss_candidates(net,p,config,since)
                    report["providers"][p["id"]]={"status":"probe_ok","feed_items":count,"recent_candidates":len(items),"enabled":False}
                except CollectorError as e:report["providers"][p["id"]]={"status":"probe_unavailable","reason":str(e),"enabled":False}
    if report["status"]=="failed":return old,report
    # Only consider URLs with credible regional metadata first; unlocalised items
    # are reviewed rather than fetching every national announcement repeatedly.
    candidates.sort(key=lambda x:(bool(find_towns(x[0]["title"]+" "+x[0].get("description",""),config) or re.search(r"\b(?:Norfolk|Suffolk|East Anglia)\b",x[0]["title"]+" "+x[0].get("description",""),re.I)),str(x[0].get("index_date") or x[0].get("date") or "")),reverse=True)
    seen_candidates=set(); examined=0
    for c,p in candidates:
        url=c["url"]
        if url in seen_candidates or url in urls or history.lookup('url:'+str(canonical(url))):reasons["duplicate_url"]+=1;continue
        seen_candidates.add(url)
        if examined>=config["max_candidates"]:reasons["candidate_limit"]+=1;continue
        examined+=1
        if len(report["published"])>=config["max_new_per_run"]:reasons["publication_limit"]+=1;continue
        # GOV.UK search matches full documents, not just title and description.
        if p["kind"]!="govuk_search" and not find_towns(c["title"]+" "+c.get("description",""),config):
            reasons["no_local_metadata"]+=1;continue
        try:
            if p["kind"]=="govuk_search":detail,reason=govuk_detail(net,c,p)
            else:
                detail={**c,"publisher":p["publisher"]};reason=None
            if not detail:
                reasons[reason]+=1;continue
            dt=parse_date(detail["date"])
            if not dt or dt<since or dt>now+timedelta(minutes=5):reasons["date_outside_window"]+=1;continue
            if detail.get("content_id") and (detail["content_id"] in content_ids or history.lookup("content:"+detail["content_id"])):reasons["duplicate_content_id"]+=1;continue
            facts,reason=fact_template(detail["title"],detail["description"],detail["body"],config,detail["publisher"],city_names)
            if not facts:
                if not find_towns(detail["title"]+" "+detail["description"]+" "+detail["body"],config) and not re.search(r"\b(?:Norfolk|Suffolk)\b",detail["title"]+" "+detail["description"],re.I):
                    reasons["no_local_relevance"]+=1;continue
                reasons[reason]+=1
                if reason!="excluded_topic" and len(report["review_queue"])<100:report["review_queue"].append({"url":url,"source":p["id"],"published_at":iso(dt),"reason":reason})
                continue
            if any(similar(detail["title"],t) for t in known) or any(similar(facts["title"],t) for t in known):
                reasons["possible_duplicate_title"]+=1;continue
            net.article(url)
            if discovery_only:
                reasons["owner_review_required"]+=1
                if len(report["review_queue"])<100:
                    report["review_queue"].append({"url":url,"source":p["id"],"published_at":iso(dt),"reason":"owner_review_required"})
                continue
            item=new_item(facts,detail,p,dt,now)
            validate_new(item,dt,now,p,config)
            if item["id"] in ids or history.lookup("id:"+item["id"]):reasons["duplicate_id"]+=1;continue
            next_city=next(x for x in result["cities"] if x["id"]==facts["town"])
            next_city["items"].append(item)
            urls.add(url);ids.add(item["id"]);known.extend([detail["title"],item["title"]])
            if detail.get("content_id"):content_ids.add(detail["content_id"])
            report["published"].append({"id":item["id"],"town":facts["town"],"url":url,"published_at":iso(dt),"category":facts["category"],"title":item["title"]})
        except ArticleUnavailable as e:
            reasons["article_unavailable"]+=1
            if len(report["review_queue"])<100:report["review_queue"].append({"url":url,"source":p["id"],"reason":str(e)})
        except CollectorError as e:
            report["status"]="failed";report["failure"]={"provider":p["id"],"reason":str(e)}
            break
    report["reasons"]=dict(reasons)
    if report["status"]=="failed":
        report["discarded_candidates"]=len(report["published"]);report["published"]=[];return old,report
    added=len(report["published"]);report["new_count"]=added
    if added:
        for c in result["cities"]:
            c["items"].sort(key=lambda i:legacy_date(i,now),reverse=True)
        result["updated"]=now.strftime("%A")+" "+str(now.day)+" "+now.strftime("%B %Y")
        result["note"]="Independent local news coverage based on verified sources. Automatically collected official notices are brief, attributed summaries; read the original release for full details."
        result["collector_last_publication"]=iso(now)
    validate_merge(old,result,added)
    return result,report

def verify_live_control(net,p,config,registry,old):
    # A known real official release proves the search and content adapters
    # return actual documents. Never pass this control to the publisher.
    path="/government/news/anglian-water-fined-600000-for-norfolk-pollution"
    url="https://www.gov.uk"+path
    query=urlencode({"filter_link":path,"filter_content_store_document_type":["news_story","press_release"],"count":1,"fields":["link","title","content_store_document_type"]},doseq=True)
    response=net.json(p["endpoint"]+"?"+query)
    if not isinstance(response,dict) or not any(isinstance(x,dict) and x.get("link")==path for x in response.get("results",[])):
        raise CollectorError("live control: known official news not found")
    detail,reason=govuk_detail(net,{"url":url},p)
    if not detail or not parse_date(detail.get("date")) or not detail.get("body"):
        raise CollectorError("live control: known article details unavailable: "+str(reason))
    net.article(url)
    dt=parse_date(detail["date"])
    facts,why=fact_template(detail["title"],detail["description"],detail["body"],config,detail["publisher"],{x["id"]:x["name"] for x in old["cities"]})
    if not facts or facts["town"]!="norwich":raise CollectorError("live control: locality/template mismatch "+str(why))
    item=new_item(facts,detail,p,dt,dt+timedelta(minutes=1))
    validate_new(item,dt,dt+timedelta(minutes=1),p,config)
    return {"status":"ok","url":url,"first_published_at":detail["date"],"town":facts["town"],"category":facts["category"],"publication":"independent test only; never published"}
    
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,default=ROOT/"collector-out")
    ap.add_argument("--initial",action="store_true")
    ap.add_argument("--probe",action="store_true")
    ap.add_argument("--live-control",action="store_true")
    args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    old_bytes=(ROOT/"data/news.json").read_bytes()
    old=json.loads(old_bytes)
    now=datetime.now(UTC)
    try:
        config=json.loads((ROOT/"data/collector-config.json").read_text())
        registry=json.loads((ROOT/"data/sources.json").read_text())
        net=Network()
        control_result=verify_live_control(net,next(p for p in validate_config(config,registry) if p["kind"]=="govuk_search"),config,registry,old) if args.live_control else None
        new,report=collect(config,registry,old,net,now,args.initial,args.probe,discovery_only=True)
        if control_result:report["live_control"]=control_result
        report["requests"]=net.requests
    except Exception as e:
        new=old;report={"schema_version":1,"checked_at":iso(now),"status":"failed","new_count":0,"ai_calls":0,"failure":{"reason":str(e)[:300]}}
    report["base_news_sha256"]=hashlib.sha256(old_bytes).hexdigest()
    # CLI collection produces review metadata and an unchanged snapshot.
    (args.out/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    if report["status"]!="ok":
        print("::error title=News collection failed::"+json.dumps(report.get("failure",report.get("providers",{})),ensure_ascii=True));return 1
    (args.out/"news.json").write_text(json.dumps(new,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:report[k] for k in ["status","new_count","providers","reasons","ai_calls","requests"] + (["live_control"] if "live_control" in report else [])},ensure_ascii=False))
    return 0
if __name__=="__main__":sys.exit(main())
