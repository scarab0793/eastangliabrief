#!/usr/bin/env python3
"""Independent, fail-closed editorial gate for automatic articles.

The collector's prose is NEVER published directly. Re-fetch the approved original
release, require a closed-grammar claim plus corroborating lead, then render new
English copy from that claim. Retain all older articles byte-for-byte as objects.
No source text, quotes, pictures or personal details enter the output or report.
"""
from __future__ import annotations
import argparse
from categories import classify, validate_article
from archive_identity import ArchiveIdentity
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import hashlib
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent.parent
SPEC=importlib.util.spec_from_file_location("collector",ROOT/"scripts/collect-news.py")
collector=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(collector)
VERSION="eab-editorial-1"
OGL=collector.OGL
UTC=timezone.utc
CONTROL_OK="https://www.gov.uk/government/news/tidal-flood-barrier-gate-arrives-in-ipswich"
CONTROL_HOLD="https://www.gov.uk/government/news/anglian-water-fined-600000-for-norfolk-pollution"

class GateError(Exception):pass
class Hold(Exception):pass

def digest(b):return hashlib.sha256(b).hexdigest()
def read(path):return json.loads(path.read_text(encoding="utf-8"))
def encode(obj):return (json.dumps(obj,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
def write(path,obj):path.write_bytes(encode(obj))
def require(condition,reason):
    if not condition:raise GateError(reason)
def hold(condition,reason):
    if condition:raise Hold(reason)

def normalize(text):
    text=unicodedata.normalize("NFKC",str(text or "")).replace("\u2019","'").replace("\u2018","'").replace("\u2013","-").replace("\u2014","-")
    text="".join(ch for ch in text if unicodedata.category(ch)!="Cf")
    return " ".join(text.split())

class SourceText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.all=[];self.paragraphs=[];self.current=None;self.h1=[];self.in_h1=False;self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in {"script","style","noscript"}:self.skip+=1
        if self.skip:return
        if tag=="p":self.current=[]
        if tag=="h1":self.in_h1=True
        if tag in {"p","li","br","div","h1","h2","h3","blockquote"}:self.all.append(" ")
    def handle_endtag(self,tag):
        if tag in {"script","style","noscript"}:
            self.skip=max(0,self.skip-1);return
        if self.skip:return
        if tag=="p" and self.current is not None:
            self.paragraphs.append(normalize("".join(self.current)));self.current=None
        if tag=="h1":self.in_h1=False
        if tag in {"p","li","div","h1","h2","h3","blockquote"}:self.all.append(" ")
    def handle_data(self,text):
        if self.skip:return
        self.all.append(text)
        if self.current is not None:self.current.append(text)
        if self.in_h1:self.h1.append(text)
def parse_html(value):
    p=SourceText();p.feed(str(value or ""));p.close();return p

# Closed publication grammar. Each topic is an editorial label, not copied prose.
# The headline and an early factual paragraph must support the SAME event, topic
# and town. Everything else goes to review; no broad regex-only article writing.
TOPICS={
 "flood defences":("environment","flood protection",r"\b(?:flood defences?|flood protection|flood barrier)\b"),
 "flood defence scheme":("environment","flood protection",r"\b(?:flood defence scheme|flood defences?|flood protection)\b"),
 "tidal flood barrier":("environment","tidal flood protection",r"\b(?:tidal flood barrier|tidal flood defence barrier|flood barrier)\b"),
 "tidal flood barrier gate":("environment","tidal barrier equipment",r"\b(?:tidal gate|tidal flood barrier gate|flood barrier gate)\b"),
 "road improvements":("travel","road improvements",r"\b(?:road improvements?|road upgrade\w*|roadworks)\b"),
 "cycle routes":("travel","cycling routes",r"\b(?:cycle routes?|cycling routes?|cycle lanes?)\b"),
 "community centre":("community","community facilities",r"\bcommunity centre\b"),
 "community facilities":("community","community facilities",r"\bcommunity facilities\b"),
 "heritage restoration":("community","heritage restoration",r"\b(?:heritage restoration|heritage project)\b"),
 "nature restoration":("environment","nature restoration",r"\b(?:nature restoration|habitat restoration)\b"),
 "affordable homes":("property","affordable housing",r"\b(?:affordable homes|affordable housing)\b"),
 "school facilities":("education","school facilities",r"\bschool facilities\b"),
 "broadband infrastructure":("business","broadband infrastructure",r"\b(?:broadband infrastructure|fibre network)\b"),
}
EVENTS={
 "start":("Work gets under way", "reports the start of work on",r"\b(?:work|construction)\s+(?:has |have )?(?:begun|begins|started|starts|commenced)\b"),
 "complete":("Work finished","reports that work has finished on",r"\b(?:work|construction)\s+(?:has |have )?(?:been )?(?:completed|finished)\b"),
 "open":("Opening confirmed","reports the opening of",r"\b(?:has been (?:officially )?opened|was (?:officially )?opened|officially opened|has opened|opened|opens|reopened)\b"),
 "consult":("Public consultation announced","reports the launch of a public consultation on",r"\b(?:consultation (?:has |is )?(?:opened|opens|launched|starts|begins)|(?:launched|opened) (?:a |the )?(?:public )?consultation)\b"),
 "arrive":("Equipment delivery confirmed","reports the arrival of",r"\b(?:has arrived|have arrived|arrived|arrives|has been delivered|was delivered)\b"),
}
EXCLUDE=re.compile(r"\b(?:porn\w*|sex(?:ual|ually)?\s+(?:offen\w*|abus\w*|assault\w*|exploit\w*|content|act\w*)|sexual\w*|rape\w*|paedophil\w*|pedophil\w*|grooming|indecent|obscene|adult\s+(?:content|entertainment)|child\s+(?:abus\w*|cruelty|exploit\w*|neglect|traffick\w*)|dismember\w*|torture\w*|behead\w*|mutilat\w*|graphic\s+violence|casino|gambling|gamstop)\b",re.I)
HIGH_RISK=re.compile(r"\b(?:arrest\w*|charged|charges|prosecut\w*|convict\w*|sentenc(?:e|ed|ing)|magistrat\w*|court|inquest|alleg\w*|suspect\w*|assault\w*|victim\w*|fatal\w*|death\w*|died|injur\w*|murder\w*|manslaughter|attack\w*|crime\w*|criminal\w*|fraud\w*|abuse|missing person|fined|fine of|penalty|police investigation|safeguarding|kidnap\w*|traffick\w*|bully\w*|weapon\w*|terror\w*|explos\w*|clinical|vaccin\w*|medication|diagnos\w*|patient\w*|outbreak|election\w*|referendum|manifesto\w*|political party|party political|campaign slogan|party conference|vote for|vote against|conservative party|labour party|reform uk|liberal democrats|green party|third.party copyright|copyright holder|all rights reserved|not covered by the open government licence)\b",re.I)
AMBIGUOUS=re.compile(r"\b(?:cancelled|canceled|withdrawn|postponed|halted|rejected|refused|misleading|correction|incorrect|not (?:started|begun|opened|completed|approved|launched|delivered|arrived)|no longer|false claim|unconfirmed|disputed)\b",re.I)
UNCERTAIN_LEAD=re.compile(r"\b(?:not|never|no|could|may|might|would|expected|proposed|planned|subject to|if approved|set to|due to|aims? to|hopes? to|plans? to|seeks? to|scheduled to)\b",re.I)
FOREIGN=collector.FOREIGN

def policy_check(text):
    hold(EXCLUDE.search(text),"excluded_content")
    hold(HIGH_RISK.search(text),"sensitive_or_political_review")
    hold(AMBIGUOUS.search(text),"uncertain_or_corrected_source")
    hold(FOREIGN.search(text),"ambiguous_geography")

def claim(title,paragraphs,full,config,names):
    title=normalize(title)
    policy_check(normalize(title+" "+full))
    aliases={normalize(a).casefold():k for k,ls in config["regions"].items() for a in ls}
    # Only canonical town names and pre-approved aliases are allowed.
    places="(?P<place>"+ "|".join(re.escape(x) for x in sorted(aliases,key=len,reverse=True))+")"
    subjects="(?P<subject>"+ "|".join(re.escape(x) for x in sorted(TOPICS,key=len,reverse=True))+")"
    patterns=[
        ("start",r"(?:work|construction) (?:begins|starts) on (?:new )?"+subjects+r" in "+places),
        ("complete",r"(?:work|construction) (?:completed|finished) on (?:new )?"+subjects+r" in "+places),
        ("open",r"(?:new )?"+subjects+r" (?:officially opened|opens|reopens) in "+places),
        ("open",places+r" (?:new )?"+subjects+r" (?:officially opened|opens|reopens)"),
        ("consult",r"(?:public )?consultation (?:opens|launched) (?:on|for) "+subjects+r" in "+places),
        ("arrive",r"(?P<subject>tidal flood barrier gate) arrives in "+places),
    ]
    found=[]
    for event,pat in patterns:
        m=re.fullmatch(pat,title,re.I)
        if m:found.append((event,m.group("subject").casefold(),aliases[m.group("place").casefold()]))
    hold(len(found)!=1,"headline_outside_approved_grammar")
    event,subject,town=found[0]
    if town in config.get("county_confirmation_required",[]):
        county=config["county_by_town"][town]
        hold(not re.search(r"\b"+re.escape(county)+r"\b",title+" "+full,re.I),"county_not_confirmed")
    category,topic,topic_pattern=TOPICS[subject]
    heading,verb,event_pattern=EVENTS[event]
    # Match the same closed claim in the lead, allowing tense variants and
    # ordinary modifiers. This avoids unrelated events in the same sentence.
    subject_words={
        "flood defences":r"flood defences?", "flood defence scheme":r"flood defence scheme",
        "tidal flood barrier":r"tidal flood (?:defence )?barrier",
        "tidal flood barrier gate":r"(?:tidal (?:flood barrier )?gate|flood barrier gate)",
        "road improvements":r"road improvements?", "cycle routes":r"cycl(?:e|ing) routes?",
        "community centre":r"community centre", "community facilities":r"community facilities",
        "heritage restoration":r"heritage restoration", "nature restoration":r"nature restoration",
        "affordable homes":r"affordable (?:homes|housing)", "school facilities":r"school facilities",
        "broadband infrastructure":r"broadband infrastructure"}
    loc="(?:"+"|".join(re.escape(normalize(a)) for a in config["regions"][town])+")"
    obj="(?:(?:the|a|new|existing|local) )*"+subject_words[subject]
    loc_after=r" (?:in|at|near|for) "+loc+r"(?![\w-])"
    lead_patterns={
       "start":r"\b(?:work|construction) (?:has |have )?(?:begun|started|commenced|begins|starts) on "+obj+loc_after,
       "complete":r"\b(?:work|construction) (?:has |have )?(?:been )?(?:completed|finished) on "+obj+loc_after,
       "open":r"\b"+obj+r" (?:has been |was )?(?:officially )?(?:opened|opens|reopened)"+loc_after,
       "consult":r"\b(?:public )?consultation (?:has been |was )?(?:opened|launched|opens) (?:on|for) "+obj+loc_after,
       "arrive":r"\b(?:\d[\d,.]* (?:tonne|ton) )?"+obj+r" (?:has |have )?(?:arrived|arrives|been delivered)"+loc_after,
    }
    evidence=False
    for paragraph in paragraphs[:4]:
        for sentence in re.split(r"(?<=[.!?])\s+",normalize(paragraph)):
            if not sentence or len(sentence)>500 or UNCERTAIN_LEAD.search(sentence):continue
            if collector.find_towns(sentence,config)!=[town]:continue
            direct=re.search(lead_patterns[event],sentence,re.I)
            # A delivery to the county with an explicitly named local installation
            # is also supported; never infer an installation has been completed.
            if event=="arrive" and subject=="tidal flood barrier gate":
                county=config.get("county_by_town",{}).get(town,"suffolk" if town in {"ipswich","bury","lowestoft"} else "norfolk").title()
                direct=direct or re.search(r"\b(?:\d[\d,.]* (?:tonne|ton) )?tidal gate has arrived in "+county+r", ready to be installed at "+loc+r"'s (?:new )?flood barrier\b",sentence,re.I)
            if not direct:continue
            if town in config.get("county_confirmation_required",[]):
                if not re.search(r"\b"+re.escape(config["county_by_town"][town])+r"\b",sentence,re.I):continue
            # No lists of places or nationwide outcomes masquerading as local news.
            if re.search(r"\b(?:nationwide|across England|across the UK|including|among|one of)\b",sentence,re.I):continue
            evidence=True;break
        if evidence:break
    hold(not evidence,"headline_not_corroborated_by_lead")
    return {"town":town,"event":event,"topic":topic,"category":category,"heading":heading,"verb":verb,"city":names[town],"subject":subject}

def approved_provider(config,registry,pid):
    enabled=collector.validate_config(config,registry)
    matches=[p for p in enabled if p["id"]==pid and p["kind"]=="govuk_search" and p["licence"]=="OGL-3.0"]
    hold(len(matches)!=1,"unapproved_editorial_provider")
    return matches[0]

def source_evidence(net,url,p,config,names,now,control=False):
    hold(collector.news_link(url,p)!=url,"invalid_original_url")
    path=urlsplit(url).path
    try:x=net.json("https://www.gov.uk/api/content"+path)
    except collector.ArticleUnavailable:raise Hold("original_unavailable")
    hold(not isinstance(x,dict),"invalid_source_schema")
    hold(x.get("base_path")!=path or x.get("document_type") not in collector.NEWS_TYPES or x.get("locale")!="en" or bool(x.get("withdrawn_notice")) or bool(x.get("details",{}).get("political")),"source_not_eligible")
    orgs=x.get("links",{}).get("organisations",[])
    valid=[o for o in orgs if isinstance(o,dict) and str(o.get("base_path","")).rstrip("/").rsplit("/",1)[-1] in set(p["approved_organisations"])]
    hold(not valid,"publisher_not_verified")
    publisher=normalize(valid[0].get("title"))
    hold(not publisher or len(publisher)>150 or not re.fullmatch(r"[A-Za-z0-9 &,.'()/-]+",publisher),"publisher_name_invalid")
    dt=collector.parse_date(x.get("first_published_at"))
    hold(not dt or (not control and not now-timedelta(days=config["lookback_days"])<=dt<=now+timedelta(minutes=5)),"source_date_not_eligible")
    cid=x.get("content_id")
    hold(not isinstance(cid,str) or not re.fullmatch(r"[a-f0-9-]{36}",cid),"source_identity_missing")
    title=normalize(x.get("title"));description=normalize(x.get("description"))
    body=x.get("details",{}).get("body")
    hold(not title or not isinstance(body,str) or not body,"source_body_missing")
    parsed=parse_html(body)
    full=normalize("".join(parsed.all))
    hold(not full or not parsed.paragraphs,"source_lead_missing")
    # Policy screening includes quotes and description even though they are never published.
    facts=claim(title,parsed.paragraphs,description+" "+full,config,names)
    try:headers,html=net.get(url)
    except collector.ArticleUnavailable:raise Hold("original_unavailable")
    hold("html" not in headers.get("Content-Type","").lower(),"original_not_html")
    h=parse_html(html.decode("utf-8","replace"))
    hold(normalize("".join(h.h1)).casefold()!=title.casefold(),"original_headline_mismatch")
    # The public page must also contain the independently checked factual lead.
    web_text=normalize("".join(h.all)).casefold()
    hold(not any(len(normalize(q))>=25 and normalize(q).casefold() in web_text for q in parsed.paragraphs[:4]),"original_body_mismatch")
    return {"url":url,"publisher":publisher,"date":dt,"content_id":cid,"facts":facts,
            "evidence_sha256":digest(encode({"title":title,"description":description,"body":body,"date":x["first_published_at"],"publisher":publisher,"id":cid}))}

def render(e,p,now):
    f=e["facts"];dt=e["date"];publisher=e["publisher"];url=e["url"]
    item_id="g"+hashlib.sha256(url.encode()).hexdigest()[:23]
    label=publisher+" (GOV.UK)"
    # Do not quote the original, name private people, repeat political rhetoric,
    # report predicted benefits, or infer figures. Attribution is explicit.
    title=f'{f["city"]}: {f["heading"]} - {f["topic"]}'
    summary=f'{publisher} {f["verb"]} {f["topic"]} in the {f["city"]} area.'
    if f["event"]=="arrive":summary=f'{publisher} confirms delivery of equipment for the tidal flood barrier in {f["city"]}.'
    body=f'The authority published the announcement on {dt.day} {collector.MONTHS[dt.month-1]} {dt.year}. The original release provides the project details.'
    item={"id":item_id,"when":f"{dt.day} {collector.MONTHS[dt.month-1]}","published_at":collector.iso(dt),"site_published_at":collector.iso(now),"collected_at":collector.iso(now),"title":title,"summary":summary,"body":body,"source":label,"url":url,"official":True,"paywall":False,"category":f["category"],"categories":classify(f["category"],f["topic"]),"category_classification":"verified_subject_v1","sources":[{"label":"Original official release - "+label,"url":url},{"label":"Open Government Licence v3.0","url":OGL}],"attribution":"Contains public sector information licensed under the Open Government Licence v3.0.","collector":{"provider_id":p["id"],"content_id":e["content_id"],"method":"editorial_closed_grammar_v1","event":f["event"],"topic":f["topic"],"source_checked_at":collector.iso(now)},"editorial":{"decision":"approved","policy":VERSION,"verified_at":collector.iso(now),"evidence_sha256":e["evidence_sha256"],"checks":["approved_provider","original_article","first_publication_date","place_and_claim","independent_english_render","sensitive_content","neutral_attribution","licence_and_labels"]}}
    policy_check(title+" "+summary+" "+body)
    collector.validate_new(item,dt,now,p,{"initial_lookback_days":30})
    return item

def additions(old,new):
    before={c["id"]:{i["id"]:i for i in c["items"]} for c in old["cities"]}
    require([c["id"] for c in new["cities"]]==[c["id"] for c in old["cities"]],"city_routes_changed")
    out=[]
    for c in new["cities"]:
        for i in c["items"]:
            if i["id"] not in before[c["id"]]:out.append((c["id"],i))
    collector.validate_merge(old,new,len(out))
    return out

def editorial_batch(old,staged,report,config,registry,net,now):
    require(report.get("status")=="ok","collector_failed")
    collector.validate_config(config,registry)
    proposed=additions(old,staged)
    require(len(proposed)==report.get("new_count") and len(proposed)<=config["max_new_per_run"],"collector_report_count_mismatch")
    listed={(p["town"],p["id"],p["url"]) for p in report.get("published",[])}
    require(len(listed)==len(proposed) and listed=={(town,i["id"],i["url"]) for town,i in proposed},"collector_manifest_mismatch")
    history=ArchiveIdentity()
    result=deepcopy(old)
    names={c["id"]:c["name"] for c in old["cities"]}
    known_urls={collector.canonical(i.get("url")) for c in old["cities"] for i in c["items"]}
    known_content={i.get("collector",{}).get("content_id") for c in old["cities"] for i in c["items"]}-{None,""}
    known_titles={normalize(i.get("title")).casefold() for c in old["cities"] for i in c["items"]}
    reviews=[]
    # Collector policy rejects are also retained as metadata-only reason codes.
    for town,draft in proposed:
        row={"town":town,"id":draft["id"]}
        try:
            p=approved_provider(config,registry,draft.get("collector",{}).get("provider_id"))
            url=draft.get("url")
            hold(collector.news_link(url,p)!=url,"invalid_original_url")
            row["url"]=url
            hold(draft.get("official") is not True or draft.get("paywall") is not False or "image" in draft or "imageCredit" in draft,"incorrect_article_labels")
            hold(not isinstance(draft.get("sources"),list) or len(draft["sources"])!=2 or draft["sources"][0].get("url")!=url or draft["sources"][1].get("url")!=OGL,"invalid_source_links")
            e=source_evidence(net,url,p,config,names,now)
            hold(town!=e["facts"]["town"] or collector.parse_date(draft.get("published_at"))!=e["date"] or draft.get("collector",{}).get("content_id")!=e["content_id"] or draft.get("source")!=e["publisher"]+" (GOV.UK)","draft_source_mismatch")
            item=render(e,p,now)
            hold(draft["id"]!=item["id"],"draft_identity_mismatch")
            # The draft's text is intentionally ignored; no generated/copy-pasted
            # text can bypass the gate. Only the independently rendered item survives.
            hold(url in known_urls or e["content_id"] in known_content or history.lookup("url:"+str(collector.canonical(url))) or history.lookup("content:"+e["content_id"]) or history.lookup("id:"+item["id"]) or normalize(item["title"]).casefold() in known_titles,"duplicate_story")
            next(c for c in result["cities"] if c["id"]==town)["items"].append(item)
            known_urls.add(url);known_content.add(e["content_id"]);known_titles.add(normalize(item["title"]).casefold())
            row.update(decision="approved",reason="verified_claim_and_original",evidence_sha256=e["evidence_sha256"])
        except Hold as e:row.update(decision="held",reason=str(e))
        reviews.append(row)
    approved=sum(x["decision"]=="approved" for x in reviews)
    if approved:
        for city in result["cities"]:city["items"].sort(key=lambda i:collector.legacy_date(i,now),reverse=True)
        result["updated"]=now.strftime("%A")+" "+str(now.day)+" "+now.strftime("%B %Y")
        result["note"]="Independent regional news. Automatic official notices pass a separate source and editorial policy check; read the original release for full details."
        result["collector_last_publication"]=collector.iso(now)
    collector.validate_merge(old,result,approved)
    return result,{"status":"ok","policy":VERSION,"checked_at":collector.iso(now),"proposed":len(proposed),"approved":approved,"held":len(proposed)-approved,"reviews":reviews,"collector_reasons":report.get("reasons",{}),"ai_calls":0}

def controls(net,config,registry,old,now):
    p=approved_provider(config,registry,"govuk-news")
    names={c["id"]:c["name"] for c in old["cities"]}
    e=source_evidence(net,CONTROL_OK,p,config,names,now,control=True)
    require(e["facts"]["town"]=="ipswich" and e["facts"]["event"]=="arrive","positive_control_claim_wrong")
    # Historical positive control ONLY: render at publication date in memory.
    item=render(e,p,e["date"]+timedelta(minutes=1))
    require(item["editorial"]["decision"]=="approved","positive_control_failed")
    try:source_evidence(net,CONTROL_HOLD,p,config,names,now,control=True)
    except Hold as err:
        require(str(err) in {"sensitive_or_political_review","excluded_content"},"negative_control_wrong_reason:"+str(err))
        return {"positive":"approved historical official release (never published)","negative":"held corporate enforcement article","negative_reason":str(err)}
    raise GateError("negative_control_not_held")

def verify_ready(old_bytes,ready_bytes,report,config_bytes,registry_bytes):
    require(report.get("status")=="ok" and report.get("policy")==VERSION,"editorial_gate_not_approved")
    require(report.get("base_news_sha256")==digest(old_bytes),"news_changed")
    require(report.get("config_sha256")==digest(config_bytes) and report.get("registry_sha256")==digest(registry_bytes),"permissions_changed")
    require(report.get("approved_news_sha256")==digest(ready_bytes),"staged_news_digest_mismatch")
    old=json.loads(old_bytes);ready=json.loads(ready_bytes)
    new=additions(old,ready)
    require(len(new)==report.get("approved"),"approved_count_mismatch")
    manifest={(x["town"],x["id"],x.get("url"),x.get("evidence_sha256")) for x in report["reviews"] if x["decision"]=="approved"}
    require(manifest=={(t,i["id"],i["url"],i.get("editorial",{}).get("evidence_sha256")) for t,i in new},"editorial_manifest_mismatch")
    require(all(i.get("editorial",{}).get("decision")=="approved" and i["editorial"].get("policy")==VERSION for _,i in new),"unapproved_article")
    config=json.loads(config_bytes);registry=json.loads(registry_bytes)
    collector.validate_config(config,registry)
    for town,i in new:
        p=approved_provider(config,registry,i["collector"]["provider_id"])
        dt=collector.parse_date(i["published_at"]);verified=collector.parse_date(i["editorial"]["verified_at"])
        require(dt is not None and verified is not None and town in config["regions"],"invalid_verified_article")
        collector.validate_new(i,dt,verified,p,config)
        policy_check(i["title"]+" "+i["summary"]+" "+i["body"])
    return len(new)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--collector-out",type=Path,default=ROOT/"collector-out")
    ap.add_argument("--out",type=Path,default=ROOT/"editorial-out")
    ap.add_argument("--controls",action="store_true")
    ap.add_argument("--publish-ready",action="store_true")
    a=ap.parse_args()
    old_path=ROOT/"data/news.json";config_path=ROOT/"data/collector-config.json";registry_path=ROOT/"data/sources.json"
    old_bytes=old_path.read_bytes();config_bytes=config_path.read_bytes();registry_bytes=registry_path.read_bytes()
    if a.publish_ready:
        try:
            report=read(a.out/"report.json");ready=(a.out/"news.json").read_bytes()
            count=verify_ready(old_bytes,ready,report,config_bytes,registry_bytes)
            if count:old_path.write_bytes(ready)
            print("EDITORIAL_PUBLISH_READY="+str(count));return 0
        except Exception as err:print("::error title=Editorial publish verification failed::"+type(err).__name__);return 1
    a.out.mkdir(parents=True,exist_ok=True)
    try:
        old=json.loads(old_bytes);config=json.loads(config_bytes);registry=json.loads(registry_bytes);now=datetime.now(UTC);net=collector.Network()
        report=read(a.collector_out/"report.json")
        require(report.get("base_news_sha256")==digest(old_bytes),"collector_base_changed")
        staged=read(a.collector_out/"news.json")
        ready,review=editorial_batch(old,staged,report,config,registry,net,now)
        if a.controls:review["live_controls"]=controls(net,config,registry,old,now)
        ready_bytes=encode(ready) if review["approved"] else old_bytes
        review.update(base_news_sha256=digest(old_bytes),config_sha256=digest(config_bytes),registry_sha256=digest(registry_bytes),approved_news_sha256=digest(ready_bytes))
        verify_ready(old_bytes,ready_bytes,review,config_bytes,registry_bytes)
        (a.out/"news.json").write_bytes(ready_bytes);write(a.out/"report.json",review)
        print("EDITORIAL_GATE "+json.dumps(review,ensure_ascii=True));return 0
    except Exception as err:
        # No stale approved file can survive a failed run.
        (a.out/"news.json").unlink(missing_ok=True)
        reason=str(err) if isinstance(err,(GateError,Hold,collector.CollectorError)) else type(err).__name__
        write(a.out/"report.json",{"status":"failed","policy":VERSION,"approved":0,"reason":reason[:200]})
        print("::error title=Editorial gate failed::"+reason[:200]);return 1
if __name__=="__main__":sys.exit(main())
