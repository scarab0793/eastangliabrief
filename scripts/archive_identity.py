"""Exact archive identity lookup: same 256 FNV-1a buckets as archive-news.cjs."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
def shard(key):
    h=2166136261
    for ch in key:h=((h^ord(ch))*16777619)&0xffffffff
    return f"{h&255:02x}"
class ArchiveIdentity:
    def __init__(self):
        p=ROOT/"data/archive/catalog.json"
        self.catalog=json.loads(p.read_text()) if p.exists() else None
        self.cache={}
    def lookup(self,key):
        if self.catalog is None:return None
        s=shard(key)
        if s not in self.cache:
            p=ROOT/"data/archive/identity"/(s+".json")
            if s in self.catalog["shards"] and not p.exists():raise ValueError("missing archive identity shard")
            self.cache[s]=json.loads(p.read_text()) if p.exists() else {}
        return self.cache[s].get(key)
