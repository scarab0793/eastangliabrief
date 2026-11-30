"""Canonical article categorisation. Latest is a derived view, never a stored tag."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
TAXONOMY=json.loads((ROOT/"data/categories.json").read_text(encoding="utf-8"))
IDS={s["id"] for s in TAXONOMY["sections"] if s["id"]!="latest"}
def classify(primary,topic):
    if primary not in IDS:raise ValueError("invalid primary category")
    return list(dict.fromkeys([primary]+TAXONOMY["automatic_topic_tags"].get(topic,[])))
def validate_article(item):
    tags=item.get("categories")
    if not isinstance(tags,list) or not tags or any(not isinstance(x,str) or x not in IDS for x in tags) or len(tags)!=len(set(tags)) or item.get("category")!=tags[0]:
        raise ValueError("invalid article categories")
    if item.get("category_classification")=="verified_subject_v1" and tags!=classify(item["category"],item.get("collector",{}).get("topic")):
        raise ValueError("category evidence mismatch")
def validate_archive(news):
    ids=set();urls=set()
    for city in news["cities"]:
        for item in city["items"]:
            validate_article(item)
            if item["id"] in ids or item["url"] in urls:raise ValueError("duplicate archive record")
            ids.add(item["id"]);urls.add(item["url"])
    return len(ids)
